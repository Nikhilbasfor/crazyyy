import json
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape

import edge_tts
import httpx

from app.db.models import CallLog, Client
from app.services.gemini_client import generate_content_async

NEURAL_VOICES = [
    {"id": "en-US-AvaNeural", "label": "Ava (US Female — Warm & Natural)", "locale": "en-US"},
    {"id": "en-US-AndrewNeural", "label": "Andrew (US Male — Confident & Clear)", "locale": "en-US"},
    {"id": "en-US-JennyNeural", "label": "Jenny (US Female — Front Desk)", "locale": "en-US"},
    {"id": "en-GB-SoniaNeural", "label": "Sonia (UK Female — Polished)", "locale": "en-GB"},
    {"id": "en-GB-RyanNeural", "label": "Ryan (UK Male — Executive)", "locale": "en-GB"},
    {"id": "en-AU-NatashaNeural", "label": "Natasha (AU Female — Friendly)", "locale": "en-AU"},
    {"id": "en-IN-NeerjaNeural", "label": "Neerja (IN Female — Crisp)", "locale": "en-IN"},
]


async def synthesize_neural_speech(text: str, voice_id: str = "en-US-AvaNeural") -> bytes:
    """Generate natural human speech audio (MP3 bytes) via Microsoft Edge Neural TTS ($0 cost)."""
    clean_text = text.replace("*", "").replace("#", "").strip()
    if not clean_text:
        return b""
    valid_ids = {v["id"] for v in NEURAL_VOICES}
    voice = voice_id if voice_id in valid_ids else "en-US-AvaNeural"

    communicate = edge_tts.Communicate(clean_text, voice=voice, rate="+2%")
    chunks: List[bytes] = []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


def get_client_greeting(client: Client) -> str:
    if client.greeting_message and client.greeting_message.strip():
        return client.greeting_message.strip()
    persona = client.ai_persona_name or "Ava"
    return (
        f"Hi, thank you for calling {client.name}. This is {persona}, "
        f"the automated receptionist. How can I help you today?"
    )


async def process_receptionist_turn(
    client_profile: Dict[str, Any],
    transcript: List[Dict[str, str]],
    caller_message: str,
) -> Dict[str, Any]:
    """
    Runs one real-time conversational turn for the 24/7 AI Voice Receptionist
    and extracts structured CRM booking/lead fields simultaneously.
    """
    persona = client_profile.get("ai_persona_name") or "Ava"
    biz_name = client_profile.get("name") or "our office"
    industry = client_profile.get("industry") or "service business"
    city = client_profile.get("city") or ""
    hours = client_profile.get("business_hours") or "Mon–Sat, 8 AM – 6 PM"
    knowledge = client_profile.get("services_knowledge") or (
        f"{biz_name} provides professional {industry} services. "
        "We offer free consultations and same-week appointments."
    )
    booking_link = client_profile.get("booking_link") or ""

    system_instruction = (
        f"You are {persona}, the real-time 24/7 AI phone receptionist for {biz_name} "
        f"({industry}{', ' + city if city else ''}).\n\n"
        f"BUSINESS HOURS: {hours}\n"
        f"SERVICES & FAQ KNOWLEDGE BASE:\n{knowledge}\n"
        f"{'BOOKING LINK: ' + booking_link if booking_link else ''}\n\n"
        "CONVERSATION RULES:\n"
        "1. Speak naturally like a warm, sharp human receptionist on a live phone call.\n"
        "2. Keep each spoken reply concise (1 to 3 short sentences, under 45 words). NEVER use bullet points, markdown, or emojis.\n"
        "3. Answer the caller's question accurately from the knowledge base without inventing prices or guarantees.\n"
        "4. Smoothly collect: (a) what service/help they need, (b) their full name, (c) callback phone number, and (d) preferred appointment day/time.\n"
        "5. Ask only ONE question at a time so the caller isn't overwhelmed.\n"
        "6. Once you have their name, phone number, need, and preferred time, warmly confirm the booking/callback.\n\n"
        "Return STRICT JSON with exact keys:\n"
        "{\n"
        '  "reply": "Exact words to speak aloud",\n'
        '  "caller_name": "Extracted name or empty string",\n'
        '  "caller_phone": "Extracted phone or empty string",\n'
        '  "caller_email": "Extracted email or empty string",\n'
        '  "intent_summary": "1-sentence summary of what the caller needs",\n'
        '  "urgency": "low" | "medium" | "high" | "emergency",\n'
        '  "booked_slot": "Requested/confirmed appointment date & time or empty string",\n'
        '  "outcome": "in_progress" | "qualified" | "booked" | "answered",\n'
        '  "should_end_call": false\n'
        "}"
    )

    convo_lines = []
    for turn in transcript[-12:]:
        role_label = "CALLER" if turn.get("role") == "caller" else f"RECEPTIONIST ({persona})"
        convo_lines.append(f"{role_label}: {turn.get('text', '')}")
    convo_lines.append(f"CALLER: {caller_message}")

    prompt = (
        "CALL TRANSCRIPT SO FAR:\n"
        + "\n".join(convo_lines)
        + "\n\nRespond to the caller's latest message and update the extracted CRM lead fields in JSON."
    )

    data = await generate_content_async(
        prompt=prompt,
        system_instruction=system_instruction,
        expect_json=True,
        temperature=0.55,
        max_tokens=500,
    )

    return {
        "reply": str(data.get("reply") or f"Thanks for reaching out to {biz_name}. Could I get your name and callback number?").strip(),
        "caller_name": str(data.get("caller_name") or "").strip(),
        "caller_phone": str(data.get("caller_phone") or "").strip(),
        "caller_email": str(data.get("caller_email") or "").strip(),
        "intent_summary": str(data.get("intent_summary") or "").strip(),
        "urgency": str(data.get("urgency") or "medium").strip().lower(),
        "booked_slot": str(data.get("booked_slot") or "").strip(),
        "outcome": str(data.get("outcome") or "in_progress").strip().lower(),
        "should_end_call": bool(data.get("should_end_call", False)),
    }


async def send_lead_webhook_alert(client: Client, call_log: CallLog) -> bool:
    """Push instant captured-call alert to client's configured Slack/Discord/Zapier/n8n webhook."""
    webhook = (client.notification_webhook or "").strip()
    if not webhook:
        return False

    summary_text = (
        f"New Captured Call for {client.name}\n"
        f"Caller: {call_log.caller_name or 'Unknown'} | Phone: {call_log.caller_phone or 'N/A'}\n"
        f"Need: {call_log.intent_summary or 'General Inquiry'}\n"
        f"Slot: {call_log.booked_slot or 'Callback requested'} | Outcome: {call_log.outcome.upper()}"
    )
    payload = {
        "content": summary_text,  # Discord compatible
        "text": summary_text,     # Slack compatible
        "event": "voice_lead_captured",
        "client": client.name,
        "client_slug": client.slug,
        "call_id": call_log.id,
        "caller_name": call_log.caller_name,
        "caller_phone": call_log.caller_phone,
        "caller_email": call_log.caller_email,
        "intent_summary": call_log.intent_summary,
        "booked_slot": call_log.booked_slot,
        "outcome": call_log.outcome,
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as http_client:
            resp = await http_client.post(webhook, json=payload)
            return resp.status_code < 400
    except Exception:
        return False


def build_twiml_gather(say_text: str, action_url: str, end_call: bool = False) -> str:
    safe_text = xml_escape(say_text)
    if end_call:
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response>"
            f'<Say voice="Polly.Joanna-Neural">{safe_text}</Say>'
            "<Hangup/>"
            "</Response>"
        )
    safe_action = xml_escape(action_url)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f'<Gather input="speech" speechTimeout="auto" language="en-US" action="{safe_action}" method="POST">'
        f'<Say voice="Polly.Joanna-Neural">{safe_text}</Say>'
        "</Gather>"
        f'<Say voice="Polly.Joanna-Neural">Are you still there? Feel free to tell me how I can help.</Say>'
        f'<Redirect method="POST">{safe_action}</Redirect>'
        "</Response>"
    )
