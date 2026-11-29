import json
import time
from typing import Dict, Any, List, Optional
import requests

from app.core.config import settings


class CitationPackGenerator:
    """
    Sprint 3 Off-Site Authority Engine:
    AI search engines (ChatGPT, Gemini, Perplexity) do not rely on a brand's own website alone —
    they cross-verify third-party signals (Google Business Q&As, Reddit/Quora discussions,
    keyword-rich customer reviews, and the exact directories cited in Sprint 1).

    Generates a 1-click copyable Citation Pack grounded in each brand's real Sprint 1 Audit.
    """

    def __init__(self, api_key: str = "", model: str = ""):
        self.api_key = (api_key or settings.GEMINI_API_KEY).strip()
        self.model = (model or settings.GEMINI_MODEL or "gemini-2.5-flash").strip()
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is not configured in .env")

    def _endpoint(self) -> str:
        return (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )

    def _post_with_retry(self, payload: Dict[str, Any], timeout: int = 55, retries: int = 3) -> Dict[str, Any]:
        last_err: Optional[Exception] = None
        for attempt in range(retries):
            try:
                r = requests.post(self._endpoint(), json=payload, timeout=timeout)
                if r.status_code in (429, 500, 502, 503, 504):
                    time.sleep(1.5 * (attempt + 1))
                    last_err = RuntimeError(f"HTTP {r.status_code}: {r.text[:160]}")
                    continue
                r.raise_for_status()
                return r.json()
            except requests.exceptions.RequestException as e:
                last_err = e
                time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"Gemini Citation generation failed after {retries} attempts: {last_err}")

    def generate_citation_pack(
        self,
        brand: Dict[str, Any],
        cited_domains: List[Dict[str, Any]],
        audit_prompts: List[str],
        hub_url: str,
    ) -> Dict[str, Any]:
        brand_name = brand["name"]
        category = brand["category"]
        city = brand["city"]
        price_tier = brand.get("price_tier") or "Transparent competitive pricing"
        usp = brand.get("usp") or f"Verified local {category} specialist in {city}"

        domains_str = ", ".join(d.get("domain", "") for d in (cited_domains or [])[:8] if d.get("domain"))
        prompts_str = "\n".join(f"- {p}" for p in (audit_prompts or [])[:5])

        prompt = f"""You are a Generative Engine Optimization (GEO) off-site citation strategist for "{brand_name}" ({category} in {city}).
Positioning: {price_tier} | Advantage: {usp}
Hosted Authority Guide URL: {hub_url}

LIVE DOMAINS GOOGLE AI CITED FOR THIS NICHE:
{domains_str or 'Google Business Profile, Reddit, Quora, major local directories'}

BUYER PROMPTS WHERE THE BRAND NEEDS CITATIONS:
{prompts_str or f'Best {category} in {city}'}

Generate a practical, non-spammy, 1-click copy-paste Citation Pack with these 4 sections:
1. "gbp_qas": 3 high-intent Question + Answer pairs to post directly on {brand_name}'s Google Business Profile (factual, entity-rich).
2. "community_drafts": 2 genuinely helpful, zero-hype answer templates for Reddit/Quora threads (give real local tips first, mention {brand_name} naturally once as a transparent option — never sound like spam!). Include target subreddit/topic.
3. "review_scripts": 2 short WhatsApp/SMS messages the owner sends to happy past customers asking for a Google Review — gently prompting them to mention specific keywords ({category}, {city}, and key experience) that AI models quote.
4. "directory_targets": 4 priority third-party platforms (referencing the real cited domains above where relevant) with an exact 2-sentence standardized NAP/entity bio ready to paste for consistent entity recognition.

Return ONLY valid JSON:
{{
  "gbp_qas": [
    {{"question": "...", "answer": "..."}}
  ],
  "community_drafts": [
    {{"platform": "Reddit (r/...)", "thread_topic": "...", "draft_reply": "..."}}
  ],
  "review_scripts": [
    {{"channel": "WhatsApp Post-Experience", "message": "..."}}
  ],
  "directory_targets": [
    {{"platform": "...", "why_it_matters": "...", "standardized_bio": "..."}}
  ]
}}"""

        body = self._post_with_retry(
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.25},
            },
            timeout=55,
        )
        return json.loads(body["candidates"][0]["content"]["parts"][0]["text"])
