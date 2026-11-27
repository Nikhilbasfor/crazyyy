import os
import re
import json
from typing import Dict, Any, List, Optional
import requests


class InDMMediator:
    """
    Phase 2 — Step B: The In-DM AI Chat Mediator.
    Acts as an intelligent pre-screening concierge inside Instagram DMs:
      1. Answers initial questions about the client's offer, city availability, and delivery guarantee.
      2. Filters out time-wasters, students, or zero-budget window shoppers (DISQUALIFIED_IN_DM).
      3. Pitches the 60-second AI Voice Pre-Call transparently ("so our automated assistant can take down
         all your details and the owner can get right back to you with an exact quote").
      4. Extracts & normalizes the buyer's phone number to trigger Phase 3 (AI Voice Pre-Call).
    """

    PHONE_REGEX = re.compile(
        r"\+?\d[\d\s\-\.\(\)]{7,16}\d"
    )

    def __init__(
        self,
        client_profile: Dict[str, Any],
        groq_api_key: str = "",
        gemini_api_key: str = "",
    ):
        self.client = client_profile
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY", "").strip()
        self.gemini_api_key = gemini_api_key or os.getenv("GEMINI_API_KEY", "").strip()

    def extract_phone_number(self, text: str) -> Optional[str]:
        """
        Extracts and cleans phone numbers (supports India +91, UAE +971, US +1, UK +44, etc.).
        Ignores numbers that are clearly budgets or flat sizes (e.g., 3BHK, 50000).
        """
        # Remove common non-phone tokens like prices/currencies first
        cleaned_text = re.sub(r"(?:rs\.?|inr|aed|usd|\$|₹)\s*\d+[\d,]*", "", text, flags=re.I)
        candidates = self.PHONE_REGEX.findall(cleaned_text)
        for cand in candidates:
            digits_only = re.sub(r"\D", "", cand)
            if 9 <= len(digits_only) <= 13:
                if cand.strip().startswith("+"):
                    return "+" + digits_only
                if len(digits_only) == 10 and digits_only[0] in "6789":
                    return "+91" + digits_only
                if len(digits_only) == 10:
                    return "+1" + digits_only
                return "+" + digits_only
        return None

    def process_buyer_reply(
        self,
        lead_state: Dict[str, Any],
        buyer_message: str,
    ) -> Dict[str, Any]:
        """
        Processes a new DM reply from the buyer, updates conversation history,
        checks for phone number capture or disqualification, and generates the next AI response.
        """
        history = lead_state.get("chat_history", [])
        if not history:
            history.append({"sender": "AI_MEDIATOR", "text": lead_state.get("opening_dm", "")})

        history.append({"sender": "BUYER", "text": buyer_message})
        extracted_phone = self.extract_phone_number(buyer_message) or lead_state.get("phone_number")

        if self.groq_api_key:
            try:
                result = self._mediate_with_groq(lead_state, history, extracted_phone)
                history.append({"sender": "AI_MEDIATOR", "text": result["ai_reply"]})
                lead_state.update(result)
                lead_state["chat_history"] = history
                return lead_state
            except Exception as e:
                print(f"[!] Groq Mediator fallback ({e}), using local AI mediator...")

        if self.gemini_api_key:
            try:
                result = self._mediate_with_gemini(lead_state, history, extracted_phone)
                history.append({"sender": "AI_MEDIATOR", "text": result["ai_reply"]})
                lead_state.update(result)
                lead_state["chat_history"] = history
                return lead_state
            except Exception as e:
                print(f"[!] Gemini Mediator fallback ({e}), using local AI mediator...")

        result = self._mediate_with_smart_engine(lead_state, buyer_message, extracted_phone)
        history.append({"sender": "AI_MEDIATOR", "text": result["ai_reply"]})
        lead_state.update(result)
        lead_state["chat_history"] = history
        return lead_state

    def _build_mediator_prompt(
        self,
        lead_state: Dict[str, Any],
        history: List[Dict[str, str]],
        extracted_phone: Optional[str],
    ) -> str:
        company = self.client.get("company_name", "Aura Luxury Interiors")
        niche = self.client.get("niche", "Turnkey Interior Design")
        offer = self.client.get("core_offer", "Free 3D Room Concept & Same-Day Cost Breakdown")
        transcript = "\n".join(f"{m['sender']}: {m['text']}" for m in history)

        return f"""You are the In-DM AI Intake Mediator for "{company}" ({niche}).
You reached out to @{lead_state.get('username')} after they commented on {lead_state.get('snatched_from')} about:
"{lead_state.get('detected_requirement')} in {lead_state.get('detected_location')}".

CONVERSATION SO FAR:
{transcript}

DETECTED PHONE NUMBER SO FAR: {extracted_phone or "NONE"}

YOUR MISSION AS MEDIATOR:
1. If the user says they have no budget, are just a student browsing, or aren't interested, politely thank them, close the chat, and mark status = "DISQUALIFIED_IN_DM".
2. If the user provided a phone number ({extracted_phone}), thank them warmly, confirm that our AI Pre-Call Assistant is calling them right now for a quick 60-second intake so the owner/director can prepare their exact quote, and mark status = "QUALIFIED_FOR_VOICE_PRECALL".
3. If the user is interested or asks a question (about pricing, timeline, or portfolio) but HAS NOT given their phone number yet:
   - Answer their question helpfully and concisely using our Core Offer ({offer}).
   - Explain clearly that our automated pre-call coordinator does a quick 60-second phone intake to collect their exact details so the owner can get right back to them with an accurate quote.
   - Ask for their best phone number and mark status = "AWAITING_PHONE_NUMBER".

Return ONLY valid JSON:
{{
  "mediation_status": "QUALIFIED_FOR_VOICE_PRECALL" | "AWAITING_PHONE_NUMBER" | "DISQUALIFIED_IN_DM",
  "phone_number": "{extracted_phone or ''}",
  "extracted_notes": "Key details learned from the buyer in this message",
  "disqualification_reason": "Reason if disqualified, else empty string",
  "ai_reply": "Your natural, concise Instagram DM response"
}}"""

    def _mediate_with_groq(
        self,
        lead_state: Dict[str, Any],
        history: List[Dict[str, str]],
        extracted_phone: Optional[str],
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
                {
                    "role": "user",
                    "content": self._build_mediator_prompt(lead_state, history, extracted_phone),
                },
            ],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }
        r = requests.post(url, headers=headers, json=payload, timeout=25)
        r.raise_for_status()
        parsed = json.loads(r.json()["choices"][0]["message"]["content"])
        if extracted_phone and not parsed.get("phone_number"):
            parsed["phone_number"] = extracted_phone
        return parsed

    def _mediate_with_gemini(
        self,
        lead_state: Dict[str, Any],
        history: List[Dict[str, str]],
        extracted_phone: Optional[str],
    ) -> Dict[str, Any]:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": self._build_mediator_prompt(
                                lead_state, history, extracted_phone
                            )
                        }
                    ]
                }
            ],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        r = requests.post(url, json=payload, timeout=25)
        r.raise_for_status()
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        if extracted_phone and not parsed.get("phone_number"):
            parsed["phone_number"] = extracted_phone
        return parsed

    def _mediate_with_smart_engine(
        self,
        lead_state: Dict[str, Any],
        buyer_message: str,
        extracted_phone: Optional[str],
    ) -> Dict[str, Any]:
        """
        Zero-key local conversational state machine for Phase 2 DM mediation.
        """
        lower = buyer_message.lower()
        company = self.client.get("company_name", "Aura Luxury Interiors")
        offer = self.client.get("core_offer", "Free 3D Room Concept & Same-Day Cost Breakdown")
        first_name = (lead_state.get("full_name") or lead_state.get("username", "there")).split()[0]
        location = lead_state.get("detected_location", "your city")
        req = lead_state.get("detected_requirement", "your project")

        # Case 1: Disqualification (Time-wasters, window shoppers, students, rejections)
        disqualify_signals = [
            "just browsing",
            "no budget",
            "student",
            "not interested",
            "already hired",
            "just looking for ideas",
            "don't need",
            "stop",
        ]
        if any(sig in lower for sig in disqualify_signals):
            return {
                "mediation_status": "DISQUALIFIED_IN_DM",
                "phone_number": "",
                "extracted_notes": f"Filtered out in DM: Buyer indicated '{buyer_message}'",
                "disqualification_reason": "No budget / window-shopping / not ready to hire",
                "ai_reply": (
                    f"Totally understand, {first_name}! Thanks for letting me know. "
                    f"Whenever you're ready to start a project in the future, feel free to reach out to {company}. Wishing you the best!"
                ),
            }

        # Case 2: Phone Number Captured -> Ready for Phase 3 Voice Pre-Call!
        if extracted_phone:
            return {
                "mediation_status": "QUALIFIED_FOR_VOICE_PRECALL",
                "phone_number": extracted_phone,
                "extracted_notes": f"Verified interest in {req} ({location}). Phone captured: {extracted_phone}.",
                "disqualification_reason": "",
                "ai_reply": (
                    f"Got it, thanks {first_name}! Our automated intake assistant will give you a quick 60-second pre-call on {extracted_phone} right now "
                    f"just to note down your exact room dimensions, budget range, and timeline so our lead director at {company} can get right back to you with your custom quote!"
                ),
            }

        # Case 3: Buyer asks a question or expresses interest, needs prompt to drop phone number
        return {
            "mediation_status": "AWAITING_PHONE_NUMBER",
            "phone_number": "",
            "extracted_notes": f"Buyer engaged in DM asking: '{buyer_message[:80]}'",
            "disqualification_reason": "",
            "ai_reply": (
                f"Absolutely, {first_name}! For {req} in {location}, we provide a {offer} so you see the exact numbers upfront. "
                f"To save you time typing back and forth, what's the best phone number to reach you on? "
                f"Our automated AI coordinator will do a quick 60-second pre-call to take down your details so our owner can get right back to you with an accurate quote."
            ),
        }
