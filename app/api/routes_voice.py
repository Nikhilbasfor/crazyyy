import base64
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.api.schemas import (
    PublicVoiceDemoRequest,
    TtsRequest,
    VoiceSessionStartRequest,
    VoiceTurnRequest,
)
from app.core.security import require_admin
from app.db.database import get_db
from app.db.models import CallLog, Client
from app.services.voice_service import (
    NEURAL_VOICES,
    build_twiml_gather,
    get_client_greeting,
    process_receptionist_turn,
    send_lead_webhook_alert,
    synthesize_neural_speech,
)

router = APIRouter(tags=["voice"])


def _serialize_call(call: CallLog) -> Dict[str, Any]:
    return {
        "id": call.id,
        "client_id": call.client_id,
        "client_name": call.client.name if call.client else "",
        "client_slug": call.client.slug if call.client else "",
        "session_id": call.session_id,
        "channel": call.channel,
        "caller_name": call.caller_name,
        "caller_phone": call.caller_phone,
        "caller_email": call.caller_email,
        "intent_summary": call.intent_summary,
        "urgency": call.urgency,
        "booked_slot": call.booked_slot,
        "outcome": call.outcome,
        "duration_seconds": call.duration_seconds,
        "recording_url": call.recording_url,
        "notified": call.notified,
        "transcript": json.loads(call.transcript_json or "[]"),
        "created_at": call.created_at.isoformat() if call.created_at else None,
        "updated_at": call.updated_at.isoformat() if call.updated_at else None,
    }


@router.get("/api/voice/voices")
def list_neural_voices():
    return {"voices": NEURAL_VOICES}


@router.post("/api/voice/tts")
async def tts_endpoint(payload: TtsRequest):
    try:
        audio_bytes = await synthesize_neural_speech(payload.text, payload.voice_id)
        if not audio_bytes:
            raise HTTPException(status_code=500, detail="TTS produced empty audio.")
        return Response(content=audio_bytes, media_type="audio/mpeg")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Neural voice synthesis unavailable: {exc}")


@router.post("/api/voice/public-demo/turn")
async def public_voice_demo_turn(payload: PublicVoiceDemoRequest):
    """Live public receptionist demo on the showcase landing page — zero login required."""
    profile = {
        "name": payload.business_name.strip(),
        "industry": payload.industry.strip(),
        "city": payload.city.strip(),
        "ai_persona_name": payload.ai_persona_name.strip() or "Ava",
        "business_hours": "Mon–Sat, 8:00 AM – 6:00 PM (24/7 emergency dispatch)",
        "services_knowledge": payload.services_knowledge.strip()
        or (
            f"{payload.business_name} is a top-rated {payload.industry} provider in {payload.city}. "
            "We offer free on-site estimates, emergency same-day response, and flexible weekly bookings."
        ),
    }
    result = await process_receptionist_turn(
        client_profile=profile,
        transcript=payload.transcript,
        caller_message=payload.message.strip(),
    )
    audio_b64 = ""
    try:
        mp3 = await synthesize_neural_speech(result["reply"], payload.ai_voice_id)
        if mp3:
            audio_b64 = base64.b64encode(mp3).decode("ascii")
    except Exception:
        audio_b64 = ""

    return {
        "reply": result["reply"],
        "voice_id": payload.ai_voice_id,
        "audio_b64": audio_b64,
        "extracted": {
            "caller_name": result["caller_name"],
            "caller_phone": result["caller_phone"],
            "caller_email": result["caller_email"],
            "intent_summary": result["intent_summary"],
            "urgency": result["urgency"],
            "booked_slot": result["booked_slot"],
            "outcome": result["outcome"],
        },
        "should_end_call": result["should_end_call"],
    }


@router.post("/api/voice/session/start")
async def start_voice_session(payload: VoiceSessionStartRequest):
    from app.db.database import SessionLocal

    db = SessionLocal()
    try:
        client: Optional[Client] = None
        if payload.client_id:
            client = db.query(Client).filter(Client.id == payload.client_id).first()
        elif payload.client_slug:
            client = db.query(Client).filter(Client.slug == payload.client_slug).first()

        if not client:
            raise HTTPException(status_code=404, detail="Client workspace not found.")

        session_id = f"call_{uuid.uuid4().hex[:14]}"
        greeting = get_client_greeting(client)
        now_iso = datetime.now(timezone.utc).isoformat()
        initial_transcript = [{"role": "assistant", "text": greeting, "timestamp": now_iso}]

        call_log = CallLog(
            client_id=client.id,
            session_id=session_id,
            channel=payload.channel or "web_demo",
            caller_phone=payload.caller_phone.strip(),
            outcome="in_progress",
            transcript_json=json.dumps(initial_transcript),
        )
        db.add(call_log)
        db.commit()
        db.refresh(call_log)

        call_id = call_log.id
        client_name = client.name
        persona_name = client.ai_persona_name or "Ava"
        voice_id = client.ai_voice_id or "en-US-AvaNeural"
    finally:
        db.close()

    # Synthesize speech AFTER closing DB connection so Supabase slots stay free
    audio_b64 = ""
    try:
        mp3 = await synthesize_neural_speech(greeting, voice_id)
        if mp3:
            audio_b64 = base64.b64encode(mp3).decode("ascii")
    except Exception:
        audio_b64 = ""

    return {
        "session_id": session_id,
        "call_id": call_id,
        "client_name": client_name,
        "persona_name": persona_name,
        "voice_id": voice_id,
        "greeting": greeting,
        "audio_b64": audio_b64,
    }


@router.post("/api/voice/session/turn")
async def voice_session_turn(payload: VoiceTurnRequest):
    from app.db.database import SessionLocal

    # 1. Read session & client profile, then immediately release DB connection
    db = SessionLocal()
    try:
        call_log = db.query(CallLog).filter(CallLog.session_id == payload.session_id).first()
        if not call_log:
            raise HTTPException(status_code=404, detail="Call session not found.")
        client = db.query(Client).filter(Client.id == call_log.client_id).first()
        if not client:
            raise HTTPException(status_code=404, detail="Client not found.")

        transcript: List[Dict[str, Any]] = json.loads(call_log.transcript_json or "[]")
        voice_id = client.ai_voice_id or "en-US-AvaNeural"
        profile = {
            "name": client.name,
            "industry": client.industry,
            "city": client.city,
            "ai_persona_name": client.ai_persona_name,
            "business_hours": client.business_hours,
            "services_knowledge": client.services_knowledge,
            "booking_link": client.booking_link,
        }
    finally:
        db.close()

    # 2. Run Gemini + Neural TTS with ZERO open DB connections
    now_iso = datetime.now(timezone.utc).isoformat()
    ai_res = await process_receptionist_turn(
        client_profile=profile,
        transcript=transcript,
        caller_message=payload.message.strip(),
    )

    audio_b64 = ""
    try:
        mp3 = await synthesize_neural_speech(ai_res["reply"], voice_id)
        if mp3:
            audio_b64 = base64.b64encode(mp3).decode("ascii")
    except Exception:
        audio_b64 = ""

    # 3. Persist updated transcript & extracted lead in one brief DB transaction
    db = SessionLocal()
    try:
        call_log = db.query(CallLog).filter(CallLog.session_id == payload.session_id).first()
        if not call_log:
            raise HTTPException(status_code=404, detail="Call session not found.")
        client = db.query(Client).filter(Client.id == call_log.client_id).first()

        fresh_transcript: List[Dict[str, Any]] = json.loads(call_log.transcript_json or "[]")
        fresh_transcript.append({"role": "caller", "text": payload.message.strip(), "timestamp": now_iso})
        fresh_transcript.append({"role": "assistant", "text": ai_res["reply"], "timestamp": datetime.now(timezone.utc).isoformat()})
        call_log.transcript_json = json.dumps(fresh_transcript)

        if ai_res["caller_name"]:
            call_log.caller_name = ai_res["caller_name"][:160]
        if ai_res["caller_phone"]:
            call_log.caller_phone = ai_res["caller_phone"][:80]
        if ai_res["caller_email"]:
            call_log.caller_email = ai_res["caller_email"][:200]
        if ai_res["intent_summary"]:
            call_log.intent_summary = ai_res["intent_summary"]
        if ai_res["urgency"] in ("low", "medium", "high", "emergency"):
            call_log.urgency = ai_res["urgency"]
        if ai_res["booked_slot"]:
            call_log.booked_slot = ai_res["booked_slot"][:160]
        if ai_res["outcome"] in ("in_progress", "qualified", "booked", "answered"):
            call_log.outcome = ai_res["outcome"]

        if call_log.created_at:
            created = call_log.created_at
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            call_log.duration_seconds = max(1, int((datetime.now(timezone.utc) - created).total_seconds()))

        should_notify = bool(
            client and call_log.outcome in ("booked", "qualified") and not call_log.notified and client.notification_webhook
        )
        db.commit()
        db.refresh(call_log)
        serialized = _serialize_call(call_log)
    finally:
        db.close()

    if should_notify and client:
        sent = await send_lead_webhook_alert(client, call_log)
        if sent:
            db = SessionLocal()
            try:
                row = db.query(CallLog).filter(CallLog.session_id == payload.session_id).first()
                if row:
                    row.notified = True
                    db.commit()
            finally:
                db.close()

    return {
        "reply": ai_res["reply"],
        "voice_id": voice_id,
        "audio_b64": audio_b64,
        "should_end_call": ai_res["should_end_call"],
        "call": serialized,
    }


@router.get("/api/voice/calls")
def list_calls(
    client_id: Optional[int] = None,
    outcome: Optional[str] = None,
    limit: int = 100,
    _admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    q = db.query(CallLog)
    if client_id:
        q = q.filter(CallLog.client_id == client_id)
    if outcome and outcome != "all":
        q = q.filter(CallLog.outcome == outcome)
    calls = q.order_by(CallLog.created_at.desc()).limit(min(limit, 300)).all()
    return {"calls": [_serialize_call(c) for c in calls]}


@router.delete("/api/voice/calls/{call_id}")
def delete_call(call_id: int, _admin: str = Depends(require_admin), db: Session = Depends(get_db)):
    call = db.query(CallLog).filter(CallLog.id == call_id).first()
    if not call:
        raise HTTPException(status_code=404, detail="Call log not found.")
    db.delete(call)
    db.commit()
    return {"ok": True}


# ============================================================
# PRODUCTION PHONE WEBHOOKS: TWILIO & VAPI
# ============================================================

@router.post("/api/voice/twilio/incoming/{client_slug}")
async def twilio_incoming_call(client_slug: str, request: Request, db: Session = Depends(get_db)):
    """Twilio Voice Webhook — point any Twilio virtual number's Voice URL here."""
    client = db.query(Client).filter(Client.slug == client_slug).first()
    if not client:
        xml = build_twiml_gather("Sorry, this business line is not configured yet.", "", end_call=True)
        return Response(content=xml, media_type="application/xml")

    form = await request.form()
    call_sid = str(form.get("CallSid") or f"tw_{uuid.uuid4().hex[:12]}")
    from_number = str(form.get("From") or "")
    greeting = get_client_greeting(client)

    existing = db.query(CallLog).filter(CallLog.session_id == call_sid).first()
    if not existing:
        call_log = CallLog(
            client_id=client.id,
            session_id=call_sid,
            channel="twilio_phone",
            caller_phone=from_number,
            outcome="in_progress",
            transcript_json=json.dumps([
                {"role": "assistant", "text": greeting, "timestamp": datetime.now(timezone.utc).isoformat()}
            ]),
        )
        db.add(call_log)
        db.commit()

    base = str(request.base_url).rstrip("/")
    turn_url = f"{base}/api/voice/twilio/turn/{client_slug}?call_sid={call_sid}"
    xml = build_twiml_gather(greeting, turn_url, end_call=False)
    return Response(content=xml, media_type="application/xml")


@router.post("/api/voice/twilio/turn/{client_slug}")
async def twilio_speech_turn(client_slug: str, request: Request, call_sid: str = "", db: Session = Depends(get_db)):
    client = db.query(Client).filter(Client.slug == client_slug).first()
    if not client:
        xml = build_twiml_gather("Goodbye.", "", end_call=True)
        return Response(content=xml, media_type="application/xml")

    form = await request.form()
    sid = call_sid or str(form.get("CallSid") or "")
    speech_text = str(form.get("SpeechResult") or "").strip()

    call_log = db.query(CallLog).filter(CallLog.session_id == sid).first()
    if not call_log:
        call_log = CallLog(
            client_id=client.id,
            session_id=sid or f"tw_{uuid.uuid4().hex[:12]}",
            channel="twilio_phone",
            caller_phone=str(form.get("From") or ""),
            transcript_json="[]",
        )
        db.add(call_log)
        db.commit()
        db.refresh(call_log)

    base = str(request.base_url).rstrip("/")
    turn_url = f"{base}/api/voice/twilio/turn/{client_slug}?call_sid={call_log.session_id}"

    if not speech_text:
        xml = build_twiml_gather("Sorry, I didn't catch that. Could you repeat how I can help?", turn_url)
        return Response(content=xml, media_type="application/xml")

    transcript = json.loads(call_log.transcript_json or "[]")
    ai_res = await process_receptionist_turn(
        client_profile={
            "name": client.name,
            "industry": client.industry,
            "city": client.city,
            "ai_persona_name": client.ai_persona_name,
            "business_hours": client.business_hours,
            "services_knowledge": client.services_knowledge,
            "booking_link": client.booking_link,
        },
        transcript=transcript,
        caller_message=speech_text,
    )

    now_iso = datetime.now(timezone.utc).isoformat()
    transcript.append({"role": "caller", "text": speech_text, "timestamp": now_iso})
    transcript.append({"role": "assistant", "text": ai_res["reply"], "timestamp": now_iso})
    call_log.transcript_json = json.dumps(transcript)

    if ai_res["caller_name"]:
        call_log.caller_name = ai_res["caller_name"][:160]
    if ai_res["caller_phone"]:
        call_log.caller_phone = ai_res["caller_phone"][:80]
    if ai_res["intent_summary"]:
        call_log.intent_summary = ai_res["intent_summary"]
    if ai_res["booked_slot"]:
        call_log.booked_slot = ai_res["booked_slot"][:160]
    if ai_res["outcome"] in ("in_progress", "qualified", "booked", "answered"):
        call_log.outcome = ai_res["outcome"]

    if call_log.outcome in ("booked", "qualified") and not call_log.notified and client.notification_webhook:
        if await send_lead_webhook_alert(client, call_log):
            call_log.notified = True

    db.commit()
    xml = build_twiml_gather(ai_res["reply"], turn_url, end_call=ai_res["should_end_call"])
    return Response(content=xml, media_type="application/xml")


@router.post("/api/voice/vapi/webhook")
async def vapi_server_webhook(request: Request, client_slug: Optional[str] = None, db: Session = Depends(get_db)):
    """Vapi.ai Server URL webhook — logs end-of-call transcripts, recordings, and bookings."""
    body = await request.json()
    message = body.get("message") or body
    msg_type = message.get("type", "")

    if msg_type == "end-of-call-report":
        call_obj = message.get("call") or {}
        slug = client_slug or (call_obj.get("metadata") or {}).get("client_slug")
        client = (
            db.query(Client).filter(Client.slug == slug).first()
            if slug
            else db.query(Client).first()
        )
        if not client:
            return {"ok": False, "detail": "No matching client."}

        session_id = str(call_obj.get("id") or f"vapi_{uuid.uuid4().hex[:12]}")
        raw_messages = message.get("messages") or []
        transcript = [
            {
                "role": "caller" if m.get("role") == "user" else "assistant",
                "text": m.get("message") or m.get("content") or "",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            for m in raw_messages
            if m.get("role") in ("user", "bot", "assistant")
        ]

        analysis = message.get("analysis") or {}
        structured = analysis.get("structuredData") or {}
        customer = call_obj.get("customer") or {}

        call_log = CallLog(
            client_id=client.id,
            session_id=session_id,
            channel="vapi_phone",
            caller_name=str(structured.get("caller_name") or customer.get("name") or "")[:160],
            caller_phone=str(structured.get("caller_phone") or customer.get("number") or "")[:80],
            caller_email=str(structured.get("caller_email") or "")[:200],
            intent_summary=str(analysis.get("summary") or message.get("summary") or "")[:600],
            booked_slot=str(structured.get("booked_slot") or "")[:160],
            outcome="booked" if structured.get("booked_slot") else "answered",
            duration_seconds=int(message.get("durationSeconds") or 0),
            recording_url=str(message.get("recordingUrl") or ""),
            transcript_json=json.dumps(transcript),
        )
        db.add(call_log)
        db.commit()
        db.refresh(call_log)

        if client.notification_webhook:
            if await send_lead_webhook_alert(client, call_log):
                call_log.notified = True
                db.commit()

        return {"ok": True, "call_id": call_log.id}

    return {"ok": True, "received": msg_type}


# ============================================================
# STANDALONE EMBEDDABLE CLIENT WEBSITE VOICE WIDGET
# ============================================================

@router.get("/widget/{client_slug}.js")
def embeddable_voice_widget(client_slug: str, request: Request, db: Session = Depends(get_db)):
    client = db.query(Client).filter(Client.slug == client_slug).first()
    if not client:
        return PlainTextResponse("// Relay widget: client not found", media_type="application/javascript")

    origin = str(request.base_url).rstrip("/")
    biz_name_js = json.dumps(client.name)
    persona_js = json.dumps(client.ai_persona_name or "Ava")
    slug_js = json.dumps(client.slug)
    origin_js = json.dumps(origin)

    js = f"""(function(){{
  if (window.__relayWidgetMounted) return;
  window.__relayWidgetMounted = true;
  const ORIGIN = {origin_js};
  const SLUG = {slug_js};
  const BIZ = {biz_name_js};
  const PERSONA = {persona_js};
  let sessionId = null;
  let open = false;
  let busy = false;

  const host = document.createElement('div');
  host.style.cssText = 'position:fixed;bottom:24px;right:24px;z-index:999999;font-family:Inter,system-ui,-apple-system,sans-serif;';
  document.body.appendChild(host);

  const btn = document.createElement('button');
  btn.innerHTML = '<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#10B981;margin-right:10px;box-shadow:0 0 8px #10B981;"></span>Talk to ' + BIZ;
  btn.style.cssText = 'background:#09090B;color:#FAFAFA;border:1px solid rgba(255,255,255,0.14);padding:12px 18px;border-radius:999px;font-size:13px;font-weight:500;cursor:pointer;box-shadow:0 12px 32px rgba(0,0,0,0.35);display:flex;align-items:center;';
  host.appendChild(btn);

  const panel = document.createElement('div');
  panel.style.cssText = 'display:none;width:340px;max-width:calc(100vw - 32px);background:#09090B;color:#FAFAFA;border:1px solid rgba(255,255,255,0.12);border-radius:16px;overflow:hidden;box-shadow:0 24px 60px rgba(0,0,0,0.55);margin-bottom:12px;';
  panel.innerHTML = `
    <div style="padding:14px 16px;border-bottom:1px solid rgba(255,255,255,0.08);display:flex;justify-content:space-between;align-items:center;">
      <div>
        <div style="font-size:13px;font-weight:600;">${{BIZ}}</div>
        <div style="font-size:11px;color:#A1A1AA;">${{PERSONA}} · 24/7 Voice Receptionist</div>
      </div>
      <button id="rw-close" style="background:none;border:none;color:#A1A1AA;cursor:pointer;font-size:16px;">×</button>
    </div>
    <div id="rw-log" style="height:250px;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:10px;font-size:13px;"></div>
    <div style="padding:10px;border-top:1px solid rgba(255,255,255,0.08);display:flex;gap:8px;">
      <button id="rw-mic" title="Speak" style="background:#18181B;color:#10B981;border:1px solid rgba(255,255,255,0.1);border-radius:10px;padding:0 12px;cursor:pointer;font-size:13px;">Mic</button>
      <input id="rw-input" placeholder="Ask or book an appointment..." style="flex:1;background:#18181B;color:#FAFAFA;border:1px solid rgba(255,255,255,0.1);border-radius:10px;padding:9px 12px;font-size:13px;outline:none;"/>
      <button id="rw-send" style="background:#FAFAFA;color:#09090B;border:none;border-radius:10px;padding:0 14px;font-weight:600;cursor:pointer;font-size:12px;">Send</button>
    </div>`;
  host.insertBefore(panel, btn);

  const log = panel.querySelector('#rw-log');
  const input = panel.querySelector('#rw-input');
  const sendBtn = panel.querySelector('#rw-send');
  const micBtn = panel.querySelector('#rw-mic');

  function addMsg(role, text){{
    const d = document.createElement('div');
    d.textContent = text;
    d.style.cssText = role === 'caller'
      ? 'align-self:flex-end;background:#27272A;color:#FAFAFA;padding:8px 12px;border-radius:12px 12px 2px 12px;max-width:85%;line-height:1.45;'
      : 'align-self:flex-start;background:#141417;border:1px solid rgba(255,255,255,0.08);color:#E4E4E7;padding:8px 12px;border-radius:12px 12px 12px 2px;max-width:88%;line-height:1.45;';
    log.appendChild(d);
    log.scrollTop = log.scrollHeight;
  }}

  async function speak(text, voiceId){{
    try {{
      const r = await fetch(ORIGIN + '/api/voice/tts', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{text, voice_id: voiceId || 'en-US-AvaNeural'}})
      }});
      if (r.ok) {{
        const blob = await r.blob();
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        audio.play();
      }}
    }} catch(e){{}}
  }}

  async function ensureSession(){{
    if (sessionId) return;
    const r = await fetch(ORIGIN + '/api/voice/session/start', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{client_slug: SLUG, channel: 'website_widget'}})
    }});
    const data = await r.json();
    sessionId = data.session_id;
    addMsg('assistant', data.greeting);
    speak(data.greeting, data.voice_id);
  }}

  async function send(text){{
    if (!text.trim() || busy) return;
    busy = true;
    addMsg('caller', text);
    input.value = '';
    try {{
      await ensureSession();
      const r = await fetch(ORIGIN + '/api/voice/session/turn', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{session_id: sessionId, message: text}})
      }});
      const data = await r.json();
      addMsg('assistant', data.reply);
      speak(data.reply, data.voice_id);
    }} finally {{
      busy = false;
    }}
  }}

  btn.onclick = () => {{
    open = !open;
    panel.style.display = open ? 'block' : 'none';
    if (open) ensureSession();
  }};
  panel.querySelector('#rw-close').onclick = () => {{ open = false; panel.style.display = 'none'; }};
  sendBtn.onclick = () => send(input.value);
  input.onkeydown = (e) => {{ if (e.key === 'Enter') send(input.value); }};
  micBtn.onclick = () => {{
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {{ alert('Voice input requires Chrome or Edge.'); return; }}
    const rec = new SR();
    rec.lang = 'en-US';
    rec.continuous = false;
    rec.interimResults = true;
    let latest = '';
    micBtn.textContent = 'Listening...';
    rec.onresult = (e) => {{
      let txt = '';
      for (let i = 0; i < e.results.length; i++) txt += e.results[i][0].transcript;
      latest = txt.trim();
      input.value = latest;
    }};
    rec.onerror = () => {{ micBtn.textContent = 'Mic'; }};
    rec.onend = () => {{
      micBtn.textContent = 'Mic';
      if (latest) send(latest);
    }};
    rec.start();
  }};
}})();
"""
    return PlainTextResponse(js, media_type="application/javascript")
