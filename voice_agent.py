import os
import re
import json
import subprocess
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
import requests


class VoicePreCallAgent:
    """
    Phase 3: The 60-Second AI Voice Pre-Call Mediator.
    Calls verified phone numbers captured in Phase 2 to:
      1. Introduce itself transparently as the automated pre-call coordinator taking down details
         for the business owner.
      2. Collect the Big 4: Exact Scope, Verified Budget, Start Timeline, and Owner Callback Slot.
      3. Filter out low-budget / mismatched requests so the client's sales team NEVER faces rejection.
      4. Support real outbound phone calls via Vapi.ai API + local Windows TTS voice mode.
    """

    def __init__(
        self,
        client_profile: Dict[str, Any],
        vapi_api_key: str = "",
        vapi_phone_id: str = "",
        groq_api_key: str = "",
        gemini_api_key: str = "",
    ):
        self.client = client_profile
        self.vapi_api_key = vapi_api_key or os.getenv("VAPI_API_KEY", "").strip()
        self.vapi_phone_id = vapi_phone_id or os.getenv("VAPI_PHONE_NUMBER_ID", "").strip()
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY", "").strip()
        self.gemini_api_key = gemini_api_key or os.getenv("GEMINI_API_KEY", "").strip()

    def build_voice_system_prompt(self, lead: Dict[str, Any]) -> str:
        company = self.client.get("company_name", "Aura Luxury Interiors")
        niche = self.client.get("niche", "Turnkey Interior Design")
        offer = self.client.get("core_offer", "Free 3D Room Concept & Same-Day Cost Breakdown")
        first_name = (lead.get("full_name") or lead.get("username", "there")).split()[0]

        return (
            f"You are the friendly, professional 60-second AI Pre-Call Assistant for {company} ({niche}). "
            f"You are calling {first_name} ({lead.get('phone_number')}) right after they chatted with us on Instagram DM "
            f"about {lead.get('detected_requirement')} in {lead.get('detected_location')}. "
            f"Start by saying: 'Hi {first_name}, this is the automated pre-call assistant from {company}. "
            f"I'm just doing the quick 60-second pre-call we mentioned on Instagram to take down your project details "
            f"so our owner can prepare your {offer} before calling you back.' "
            f"Ask 3 quick questions one by one: "
            f"1) Confirm their exact property size and scope needed. "
            f"2) Ask their approximate budget range for this work. "
            f"3) Ask their target start timeline and best time today or tomorrow for our owner to call them back."
        )

    def trigger_live_vapi_call(self, lead: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        If VAPI_API_KEY and VAPI_PHONE_NUMBER_ID are configured in .env, places a real outbound phone call.
        """
        if not (self.vapi_api_key and self.vapi_phone_id):
            return None

        company = self.client.get("company_name", "Aura Luxury Interiors")
        first_name = (lead.get("full_name") or lead.get("username", "there")).split()[0]

        url = "https://api.vapi.ai/call/phone"
        headers = {
            "Authorization": f"Bearer {self.vapi_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "phoneNumberId": self.vapi_phone_id,
            "customer": {
                "number": lead["phone_number"],
                "name": lead.get("full_name") or lead["username"],
            },
            "assistant": {
                "firstMessage": (
                    f"Hi {first_name}! This is the automated pre-call assistant for {company}. "
                    f"We just chatted on Instagram—do you have 60 seconds so I can note down your project details and budget for our owner?"
                ),
                "model": {
                    "provider": "openai",
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": self.build_voice_system_prompt(lead)}
                    ],
                },
            },
        }
        try:
            r = requests.post(url, headers=headers, json=payload, timeout=20)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            print(f"[!] Live Vapi call fallback ({e}). Using simulated voice pre-call...")
            return None

    def speak_aloud_windows(self, text: str) -> None:
        """
        Uses built-in Windows SAPI5 SpeechSynthesizer ($0 cost, zero dependencies)
        so you can actually HEAR the AI Voice Agent speak during interactive testing!
        """
        safe_text = text.replace("'", " ").replace('"', " ")
        ps_cmd = (
            "Add-Type -AssemblyName System.Speech; "
            "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$synth.Rate = 1; "
            f"$synth.Speak('{safe_text}')"
        )
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
        except Exception:
            pass

    def evaluate_call_transcript(
        self,
        lead: Dict[str, Any],
        call_transcript: List[Dict[str, str]],
        call_duration_sec: int = 58,
    ) -> Dict[str, Any]:
        """
        Evaluates the completed 60-second voice pre-call transcript to extract the structured dossier
        (Scope, Budget, Timeline, Callback Slot) and decide whether the lead makes the 'Golden 50' list
        for the business owner or gets filtered out.
        """
        if self.groq_api_key:
            try:
                return self._evaluate_with_groq(lead, call_transcript, call_duration_sec)
            except Exception as e:
                print(f"[!] Groq Voice Evaluator fallback ({e}), using local evaluator...")

        if self.gemini_api_key:
            try:
                return self._evaluate_with_gemini(lead, call_transcript, call_duration_sec)
            except Exception as e:
                print(f"[!] Gemini Voice Evaluator fallback ({e}), using local evaluator...")

        return self._evaluate_with_smart_engine(lead, call_transcript, call_duration_sec)

    def _build_eval_prompt(
        self, lead: Dict[str, Any], call_transcript: List[Dict[str, str]]
    ) -> str:
        company = self.client.get("company_name", "Aura Luxury Interiors")
        formatted = "\n".join(f"{t['speaker']}: {t['text']}" for t in call_transcript)

        return f"""You are the Senior Sales Qualification Director for "{company}".
Analyze this 60-second AI Pre-Call transcript with prospect @{lead.get('username')} ({lead.get('phone_number')}).

PRE-CALL TRANSCRIPT:
{formatted}

Decide if this buyer is a GOLDEN_QUALIFIED_LEAD (ready for the business owner/sales team to close without facing rejection)
or FILTERED_ON_VOICE_CALL (if their budget is tiny/repair-only, wrong number, or not serious).

Return ONLY valid JSON:
{{
  "voice_qualification_status": "GOLDEN_QUALIFIED_LEAD" | "FILTERED_ON_VOICE_CALL",
  "lead_grade": "A+" | "A" | "B" | "DISQUALIFIED",
  "verified_scope": "Exact scope confirmed on call",
  "verified_budget": "Exact budget stated by buyer",
  "verified_timeline": "When they want to start",
  "owner_callback_slot": "When the owner should call them back",
  "call_summary_bullets": ["Bullet 1", "Bullet 2", "Bullet 3"],
  "filter_reason": "Empty if qualified, or reason why filtered out"
}}"""

    def _evaluate_with_groq(
        self,
        lead: Dict[str, Any],
        call_transcript: List[Dict[str, str]],
        call_duration_sec: int,
    ) -> Dict[str, Any]:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": [
                {"role": "system", "content": "Output valid JSON only."},
                {"role": "user", "content": self._build_eval_prompt(lead, call_transcript)},
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        r = requests.post(url, headers=headers, json=payload, timeout=25)
        r.raise_for_status()
        parsed = json.loads(r.json()["choices"][0]["message"]["content"])
        return self._merge_result(lead, call_transcript, call_duration_sec, parsed)

    def _evaluate_with_gemini(
        self,
        lead: Dict[str, Any],
        call_transcript: List[Dict[str, str]],
        call_duration_sec: int,
    ) -> Dict[str, Any]:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
        )
        payload = {
            "contents": [
                {"parts": [{"text": self._build_eval_prompt(lead, call_transcript)}]}
            ],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
        }
        r = requests.post(url, json=payload, timeout=25)
        r.raise_for_status()
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        return self._merge_result(lead, call_transcript, call_duration_sec, parsed)

    def _evaluate_with_smart_engine(
        self,
        lead: Dict[str, Any],
        call_transcript: List[Dict[str, str]],
        call_duration_sec: int,
    ) -> Dict[str, Any]:
        """
        Zero-key deterministic voice transcript evaluator.
        """
        buyer_lines = [t["text"] for t in call_transcript if t["speaker"] == "BUYER"]
        combined = " ".join(buyer_lines)
        lower = combined.lower()

        # Check for low-ticket / repair-only / disqualified voice responses
        low_ticket_signals = [
            "minor repair",
            "just one cabinet",
            "hinge repair",
            "15,000",
            "10,000",
            "carpenter repair",
            "wrong number",
            "not looking anymore",
        ]
        if any(sig in lower for sig in low_ticket_signals):
            parsed = {
                "voice_qualification_status": "FILTERED_ON_VOICE_CALL",
                "lead_grade": "DISQUALIFIED",
                "verified_scope": buyer_lines[0] if buyer_lines else "Minor repair only",
                "verified_budget": buyer_lines[1] if len(buyer_lines) > 1 else "Below minimum ticket",
                "verified_timeline": "N/A",
                "owner_callback_slot": "None (Do Not Call)",
                "call_summary_bullets": [
                    "Prospect answered 60s pre-call but only wants minor carpenter repair.",
                    "Budget is well below minimum project threshold.",
                    "Filtered out automatically so owner/sales team does not waste a call.",
                ],
                "filter_reason": "Below minimum project budget (Minor repair only)",
            }
            return self._merge_result(lead, call_transcript, call_duration_sec, parsed)

        scope = buyer_lines[0] if len(buyer_lines) > 0 else lead.get("detected_requirement", "")
        budget = buyer_lines[1] if len(buyer_lines) > 1 else "Confirmed High-Ticket Budget"
        timeline_and_slot = buyer_lines[2] if len(buyer_lines) > 2 else "Ready this month | Callback Today 5 PM"

        if "|" in timeline_and_slot:
            parts = [p.strip() for p in timeline_and_slot.split("|", 1)]
            timeline, callback_slot = parts[0], parts[1]
        elif "call" in timeline_and_slot.lower() or "pm" in timeline_and_slot.lower() or "am" in timeline_and_slot.lower():
            timeline = timeline_and_slot
            callback_slot = timeline_and_slot
        else:
            timeline = timeline_and_slot
            callback_slot = "Today between 5:00 PM - 7:00 PM"

        grade = "A+" if any(k in lower for k in ["crore", "lakh", "$", "aed", "immediately", "next week", "3 weeks"]) else "A"

        parsed = {
            "voice_qualification_status": "GOLDEN_QUALIFIED_LEAD",
            "lead_grade": grade,
            "verified_scope": scope,
            "verified_budget": budget,
            "verified_timeline": timeline,
            "owner_callback_slot": callback_slot,
            "call_summary_bullets": [
                f"Confirmed scope: {scope}",
                f"Verified budget: {budget}",
                f"Timeline & Owner Callback: {timeline_and_slot}",
            ],
            "filter_reason": "",
        }
        return self._merge_result(lead, call_transcript, call_duration_sec, parsed)

    def _merge_result(
        self,
        lead: Dict[str, Any],
        call_transcript: List[Dict[str, str]],
        call_duration_sec: int,
        parsed: Dict[str, Any],
    ) -> Dict[str, Any]:
        return {
            **lead,
            **parsed,
            "voice_call_duration_sec": call_duration_sec,
            "voice_transcript": call_transcript,
            "voice_completed_at": datetime.now(timezone.utc).isoformat(),
        }
