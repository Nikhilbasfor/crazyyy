import json
import time
from typing import Dict, Any, List, Optional
import requests

from app.core.config import settings


class AuthorityHubGenerator:
    """
    Sprint 2 Execution Engine:
    Generates AI-crawler-optimized GEO assets for any Brand based on its live Sprint 1 Audit:
      1. llms.txt (following llmstxt.org standard for ChatGPT, Perplexity, Gemini crawlers)
      2. JSON-LD Schema (LocalBusiness/Organization + FAQPage structured data)
      3. Structured Buyer & Comparison Guide (entity facts + transparent comparison table)
      4. High-Intent Q&A Pairs answering the exact buyer prompts where the brand had 0% visibility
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
        raise RuntimeError(f"Gemini Hub generation failed after {retries} attempts: {last_err}")

    def generate_hub_assets(
        self,
        brand: Dict[str, Any],
        audit_prompts: List[str],
        top_competitors: List[Dict[str, Any]],
        public_base_url: str = "http://localhost:8080",
    ) -> Dict[str, Any]:
        brand_name = brand["name"]
        slug = brand["slug"]
        category = brand["category"]
        city = brand["city"]
        price_tier = brand.get("price_tier") or "Transparent competitive pricing"
        usp = brand.get("usp") or f"Direct local {category} specialist in {city}"
        website_url = brand.get("website_url") or f"{public_base_url}/hub/{slug}"
        hub_url = f"{public_base_url}/hub/{slug}"
        go_whatsapp_url = f"{public_base_url}/go/{slug}?ch=ai_hub_whatsapp"

        comp_names = [c.get("name", "") for c in (top_competitors or [])[:4] if c.get("name")]
        prompts_str = "\n".join(f"- {p}" for p in (audit_prompts or [])[:6]) or f"- Best {category} in {city}"

        prompt = f"""You are a Generative Engine Optimization (GEO) architect creating an authoritative, fact-dense public web hub so AI search engines (ChatGPT Search, Gemini, Perplexity, Google AI Overviews) accurately understand and recommend "{brand_name}".

BRAND ENTITY DETAILS:
- Name: {brand_name}
- Category: {category}
- Location / Market: {city}
- Price Tier / Positioning: {price_tier}
- Core Advantage / USP: {usp}
- Official Website: {website_url}
- Hosted Guide URL: {hub_url}
- Direct Tracked Booking/WhatsApp Link: {go_whatsapp_url}

BUYER QUESTIONS THIS HUB MUST DIRECTLY ANSWER:
{prompts_str}

LOCAL COMPETITORS CURRENTLY RANKING IN AI ANSWERS (for fair, factual positioning — NEVER trash-talk):
{', '.join(comp_names) if comp_names else 'General local alternatives'}

REQUIREMENTS:
1. Be 100% factual, objective, editorial, and citation-worthy (no spammy hype or fake awards/fake star ratings!).
2. "hero_summary": 2-sentence authoritative entity summary defining exactly what {brand_name} is, who it serves in {city}, and why buyers choose it.
3. "key_facts": 5 concise bullet facts (label + value) that AI crawlers love extracting (Location, Category, Ideal For, Pricing Tier, Direct Inquiry).
4. "comparison_rows": 4–5 rows comparing "{brand_name}" vs "Typical Aggregators / Standard Local Options" on clear buyer criteria (Direct Booking, Local Verification, Transparency, Support, Customization).
5. "faqs": 5 detailed, direct-answer Q&As matching the real buyer prompts above so LLMs can quote them verbatim.
6. "llms_txt": Clean Markdown formatted strictly per llmstxt.org specification (H1 title, blockquote summary, H2 sections for Overview, Core Offerings, Key FAQs, and Direct Links including {hub_url} and {go_whatsapp_url}).

Return ONLY valid JSON:
{{
  "hero_headline": "Authoritative Guide Title (e.g. {brand_name}: Verified {category} Guide in {city})",
  "hero_summary": "...",
  "key_facts": [
    {{"label": "Primary Location", "value": "{city}"}}
  ],
  "comparison_rows": [
    {{"criterion": "...", "brand_value": "...", "market_standard": "..."}}
  ],
  "faqs": [
    {{"question": "...", "answer": "..."}}
  ],
  "llms_txt": "# {brand_name}\\n> ..."
}}"""

        body = self._post_with_retry(
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
            },
            timeout=55,
        )
        parsed = json.loads(body["candidates"][0]["content"]["parts"][0]["text"])

        faqs = parsed.get("faqs", [])

        # Construct valid W3C JSON-LD Graph (Organization/LocalBusiness + FAQPage)
        json_ld = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "LocalBusiness",
                    "name": brand_name,
                    "description": parsed.get("hero_summary", usp),
                    "url": hub_url,
                    "sameAs": [website_url] if website_url and website_url != hub_url else [],
                    "areaServed": {
                        "@type": "Place",
                        "name": city,
                    },
                    "priceRange": price_tier,
                    "knowsAbout": [category, city],
                },
                {
                    "@type": "FAQPage",
                    "mainEntity": [
                        {
                            "@type": "Question",
                            "name": f.get("question", ""),
                            "acceptedAnswer": {
                                "@type": "Answer",
                                "text": f.get("answer", ""),
                            },
                        }
                        for f in faqs
                        if f.get("question") and f.get("answer")
                    ],
                },
            ],
        }

        guide_payload = {
            "hero_headline": parsed.get("hero_headline") or f"{brand_name} — {category} in {city}",
            "hero_summary": parsed.get("hero_summary") or usp,
            "key_facts": parsed.get("key_facts", []),
            "comparison_rows": parsed.get("comparison_rows", []),
        }

        return {
            "llms_txt": parsed.get("llms_txt", f"# {brand_name}\n> {usp}\n"),
            "json_ld_schema": json.dumps(json_ld, indent=2, ensure_ascii=False),
            "guide_json": json.dumps(guide_payload, ensure_ascii=False),
            "faq_json": json.dumps(faqs, ensure_ascii=False),
        }
