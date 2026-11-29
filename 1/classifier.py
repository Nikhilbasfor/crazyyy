import os
import re
import json
from typing import Dict, Any, List
import requests


class LeadIntentClassifier:
    """
    Phase 1 AI Brain:
    Analyzes raw competitor comments to:
      1. Filter out 95% junk (emojis, compliments, students, spam bots).
      2. Score commercial buying intent from 1 to 10.
      3. Extract location, requested service, and urgency signals.
      4. Generate a classy, respectful first-contact Instagram DM hook that positions
         our client's company without mocking or trashing the competitor.
    """

    def __init__(
        self,
        client_profile: Dict[str, Any],
        groq_api_key: str = "",
        gemini_api_key: str = "",
    ):
        self.client = client_profile
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY", "").strip()
        self.gemini_api_key = gemini_api_key or os.getenv("GEMINI_API_KEY", "").strip()

    def analyze_comment(self, comment_item: Dict[str, Any]) -> Dict[str, Any]:
        """
        Routes the comment to Groq Llama-3 ($0 tier), Gemini Flash ($0 tier),
        or the local Smart Heuristic Engine if no API key is configured yet.
        """
        if self.groq_api_key:
            try:
                return self._analyze_with_groq(comment_item)
            except Exception as e:
                print(f"[!] Groq API fallback ({e}), using local AI rules...")

        if self.gemini_api_key:
            try:
                return self._analyze_with_gemini(comment_item)
            except Exception as e:
                print(f"[!] Gemini API fallback ({e}), using local AI rules...")

        return self._analyze_with_smart_engine(comment_item)

    def _build_prompt(self, comment_item: Dict[str, Any]) -> str:
        company = self.client.get("company_name", "Our Company")
        niche = self.client.get("niche", "Specialized Services")
        offer = self.client.get("core_offer", "Free Consultation & Same-Day Estimate")
        advantage = self.client.get("unique_advantage", "Direct bespoke service with zero waitlist")

        return f"""You are an elite B2B/B2C sales intent analyzer for "{company}" ({niche}).
We are analyzing a public comment left on a competitor's Instagram post (@{comment_item.get('competitor_handle')}).

COMMENT DETAILS:
- Commenter Username: @{comment_item.get('commenter_username')}
- Commenter Full Name: {comment_item.get('commenter_full_name') or 'There'}
- Post Context: {comment_item.get('post_caption')}
- Comment Text: "{comment_item.get('comment_text')}"

OUR CLIENT OFFER:
- Company: {company}
- Core Offer: {offer}
- Unique Advantage: {advantage}

RULES FOR DM HOOK:
1. NEVER make fun of or trash-talk the competitor.
2. Position our client respectfully: tell them they don't have to wait around in a long queue when they can get direct, white-glove service and better custom attention from {company}.
3. Briefly introduce what {company} does and offer our Core Offer ({offer}).
4. End with a low-friction question to start the DM chat (so our Phase 2 DM Mediator can collect their phone number for the AI Pre-Call).

Return ONLY valid JSON with these exact keys:
{{
  "is_buyer": true/false,
  "intent_score": 1-10,
  "intent_category": "PRICING_INQUIRY" | "UNANSWERED_LEAD" | "LOCATION_AVAILABILITY" | "URGENT_PROJECT" | "COMPLIMENT_OR_NOISE" | "SPAM",
  "detected_location": "City or Unspecified",
  "detected_requirement": "Summary of what they want to buy",
  "urgency_level": "HIGH" | "MEDIUM" | "LOW" | "NONE",
  "reasoning": "1-sentence explanation of score",
  "dm_hook": "The exact Instagram DM to send them (empty string if intent_score < 7)"
}}"""

    def _analyze_with_groq(self, comment_item: Dict[str, Any]) -> Dict[str, Any]:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.groq_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": [
                {"role": "system", "content": "You output strict JSON only."},
                {"role": "user", "content": self._build_prompt(comment_item)},
            ],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }
        r = requests.post(url, headers=headers, json=payload, timeout=25)
        r.raise_for_status()
        content = r.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        parsed["engine_used"] = "Groq (Llama-3.3-70B)"
        return {**comment_item, **parsed}

    def _analyze_with_gemini(self, comment_item: Dict[str, Any]) -> Dict[str, Any]:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": self._build_prompt(comment_item)}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }
        r = requests.post(url, json=payload, timeout=25)
        r.raise_for_status()
        content = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(content)
        parsed["engine_used"] = "Google Gemini 2.0 Flash"
        return {**comment_item, **parsed}

    def _analyze_with_smart_engine(self, comment_item: Dict[str, Any]) -> Dict[str, Any]:
        """
        Zero-API-key deterministic NLP intent scorer & hook generator.
        Ensures Phase 1 works out-of-the-box with $0 cost and 0 setup friction.
        """
        text = comment_item.get("comment_text", "")
        lower = text.lower()
        name_parts = (comment_item.get("commenter_full_name") or "").strip().split()
        if not name_parts:
            first_name = comment_item.get("commenter_username", "there").split("_")[0].capitalize()
        elif name_parts[0].lower() in ("dr.", "dr", "mr.", "mr", "mrs.", "mrs", "ms.", "ms") and len(name_parts) > 1:
            first_name = f"{name_parts[0]} {name_parts[1]}"
        else:
            first_name = name_parts[0]

        company = self.client.get("company_name", "Aura Luxury Interiors")
        niche = self.client.get("niche", "Turnkey Interior Design")
        offer = self.client.get("core_offer", "Free 3D Room Concept & Same-Day Cost Breakdown")

        # 1. Detect Spam
        spam_keywords = ["earn $", "crypto", "forex", "dm me to earn", "weekly from mobile"]
        if any(k in lower for k in spam_keywords):
            return {
                **comment_item,
                "is_buyer": False,
                "intent_score": 1,
                "intent_category": "SPAM",
                "detected_location": "None",
                "detected_requirement": "None (Spam Bot)",
                "urgency_level": "NONE",
                "reasoning": "Detected promotional/crypto spam pattern.",
                "dm_hook": "",
                "engine_used": "Local Smart NLP Engine ($0)",
            }

        # 2. Detect curiosity / peer questions (non-buyers)
        peer_keywords = ["which software", "what camera", "tutorial", "wish my room"]
        if any(k in lower for k in peer_keywords):
            return {
                **comment_item,
                "is_buyer": False,
                "intent_score": 2,
                "intent_category": "COMPLIMENT_OR_NOISE",
                "detected_location": "Unspecified",
                "detected_requirement": "None (Casual viewer / student question)",
                "urgency_level": "NONE",
                "reasoning": "Viewer asking about software or casual compliment with no buying intent.",
                "dm_hook": "",
                "engine_used": "Local Smart NLP Engine ($0)",
            }

        # 3. Extract Location
        known_cities = [
            "Bangalore", "Whitefield", "Mumbai", "Bandra", "Gurgaon", "Noida",
            "Delhi", "Dubai", "Dubai Hills", "Austin", "Dallas", "Miami", "London"
        ]
        detected_location = "your area"
        for city in known_cities:
            if city.lower() in lower:
                detected_location = city
                break

        # 4. Extract Requirement
        req_patterns = [
            (r"5-bedroom villa|5bhk", "5-Bedroom Villa Turnkey Interior"),
            (r"4bhk villa|4bhk", "4BHK Villa Turnkey Interior"),
            (r"3bhk", "Full 3BHK Home Interior Setup"),
            (r"dental clinic", "Luxury Commercial Clinic & Residential Interior"),
            (r"modular kitchen.*wardrobes|l-shaped modular kitchen", "Modular Kitchen & Custom Wardrobes"),
            (r"living \+ kitchen|remodel", "Living Room & Kitchen Remodeling"),
        ]
        detected_req = "Custom Interior Design & Execution"
        for pattern, label in req_patterns:
            if re.search(pattern, lower):
                detected_req = label
                break

        # 5. Score Commercial Intent Signals
        score = 2
        category = "COMPLIMENT_OR_NOISE"
        urgency = "LOW"
        reasons = []

        if any(w in lower for w in ["cost", "price", "quote", "estimate", "pricing"]):
            score += 4
            category = "PRICING_INQUIRY"
            reasons.append("Direct pricing/quote request")

        if any(w in lower for w in ["dmed you", "waiting for", "still waiting", "call back"]):
            score += 5
            category = "UNANSWERED_LEAD"
            urgency = "HIGH"
            reasons.append("Frustrated buyer waiting days for a callback")

        if any(w in lower for w in ["next month", "this week", "3 weeks", "asap", "possession", "handover", "finalize"]):
            score += 3
            urgency = "HIGH"
            if category == "COMPLIMENT_OR_NOISE":
                category = "URGENT_PROJECT"
            reasons.append("Immediate project timeline / handover ready")

        if detected_location != "your area":
            score += 2
            if category == "COMPLIMENT_OR_NOISE":
                category = "LOCATION_AVAILABILITY"
            reasons.append(f"Specified target market ({detected_location})")

        score = min(score, 10)
        is_buyer = score >= 7

        if not is_buyer:
            return {
                **comment_item,
                "is_buyer": False,
                "intent_score": score,
                "intent_category": "COMPLIMENT_OR_NOISE",
                "detected_location": detected_location,
                "detected_requirement": "None",
                "urgency_level": "NONE",
                "reasoning": "Generic praise or emoji reaction without commercial buying signal.",
                "dm_hook": "",
                "engine_used": "Local Smart NLP Engine ($0)",
            }

        # 6. Build Classy, Respectful, High-Converting DM Hook
        loc_phrase = f" in {detected_location}" if detected_location != "your area" else ""
        dm_hook = (
            f"Hi {first_name}! Saw your comment regarding {detected_req}{loc_phrase}. "
            f"Why wait around for a callback when you can get direct, bespoke service from {company}? "
            f"Here's a quick intro to what we do: we specialize in {niche}{loc_phrase} and offer a "
            f"{offer}. Would you be open to a quick chat so we can share an exact estimate for your space?"
        )

        return {
            **comment_item,
            "is_buyer": True,
            "intent_score": score,
            "intent_category": category,
            "detected_location": detected_location,
            "detected_requirement": detected_req,
            "urgency_level": urgency,
            "reasoning": " + ".join(reasons),
            "dm_hook": dm_hook,
            "engine_used": "Local Smart NLP Engine ($0)",
        }
