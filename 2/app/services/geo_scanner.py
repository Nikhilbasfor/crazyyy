import re
import json
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, List, Optional
import requests

from app.core.config import settings


class GeoVisibilityScanner:
    """
    Live AI Search Visibility (GEO) Audit Engine.
    100% live data via Gemini 2.5 Flash + Google Search Grounding — zero dummy data.

    Workflow:
      1. Generate realistic, unbiased commercial buyer prompts for (Category + City + Price Tier).
      2. Execute each buyer prompt against Gemini with live Google Search Grounding enabled.
      3. Collect actual AI recommendation answers and exact cited web sources (groundingChunks).
      4. Run one batched structured analysis pass to extract:
         - Brand mention & rank per prompt
         - Winning competitor brands recommended instead
         - Top domains AI crawlers trusted & cited
         - Concrete gap diagnosis for the Execution Engine (Sprint 2)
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

    def _post_with_retry(self, payload: Dict[str, Any], timeout: int = 50, retries: int = 3) -> Dict[str, Any]:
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
        raise RuntimeError(f"Gemini request failed after {retries} attempts: {last_err}")

    def generate_buyer_prompts(
        self,
        category: str,
        city: str,
        price_tier: str = "",
        count: int = 6,
    ) -> List[Dict[str, str]]:
        """
        Generates realistic, unbiased questions that real new buyers type into ChatGPT / Gemini / Google AI.
        Never includes the target brand's name so the test is 100% honest.
        """
        tier_note = f" (price tier / focus: {price_tier})" if price_tier else ""
        prompt = f"""You are a consumer search behavior researcher.
Generate exactly {count} realistic, high-intent questions that a NEW buyer who has never heard of a specific brand would type into ChatGPT, Gemini, or Google AI when ready to buy or book:
- Category: {category}
- Location / Market: {city}{tier_note}

Cover diverse buying angles:
1. Direct "best of" recommendation
2. Specific feature / use-case query
3. Budget or value comparison query
4. Family / group / executive trust query
5. Top-rated / verified local pick query
6. Alternative / hidden gem recommendation query

Return ONLY valid JSON:
{{
  "prompts": [
    {{"prompt_text": "...", "intent_stage": "BEST_OF" | "USE_CASE" | "PRICE_VALUE" | "TRUST_REVIEWS" | "LOCAL_PICK" | "COMPARISON"}}
  ]
}}"""
        body = self._post_with_retry(
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
            },
            timeout=35,
        )
        data = json.loads(body["candidates"][0]["content"]["parts"][0]["text"])
        items = data.get("prompts", [])[:count]
        if not items:
            raise RuntimeError("Failed to generate buyer prompts from Gemini.")
        return items

    def query_grounded_ai(self, prompt_text: str) -> Dict[str, Any]:
        """
        Executes a single buyer prompt with LIVE Google Search Grounding enabled.
        Returns the real AI answer + real web domains cited by Google Search.
        """
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": (
                                f"{prompt_text}\n\n"
                                "Give a direct, helpful recommendation listing specific top brands, "
                                "properties, or providers by name with brief reasons why."
                            )
                        }
                    ]
                }
            ],
            "tools": [{"google_search": {}}],
        }
        body = self._post_with_retry(payload, timeout=50)
        cand = body.get("candidates", [{}])[0]
        parts = cand.get("content", {}).get("parts", [])
        answer_text = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()

        grounding = cand.get("groundingMetadata", {}) or {}
        chunks = grounding.get("groundingChunks", []) or []
        cited_sources = []
        seen = set()
        for ch in chunks:
            web = ch.get("web") or {}
            domain = (web.get("title") or "").strip()
            uri = (web.get("uri") or "").strip()
            if domain and domain not in seen:
                seen.add(domain)
                cited_sources.append({"domain": domain, "uri": uri})

        return {
            "prompt_text": prompt_text,
            "answer_text": answer_text,
            "cited_sources": cited_sources,
        }

    def analyze_audit_batch(
        self,
        brand_name: str,
        category: str,
        city: str,
        raw_results: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Single batched structured evaluation across all grounded AI answers:
        extracts whether the brand was recommended, exact rank, winning competitors,
        and concrete reasons why competitors won the AI citations.
        """
        compact = [
            {
                "idx": i,
                "prompt": item["prompt_text"],
                "intent_stage": item["intent_stage"],
                "ai_answer": item["answer_text"][:1600],
                "cited_domains": [s["domain"] for s in item["cited_sources"][:8]],
            }
            for i, item in enumerate(raw_results)
        ]

        prompt = f"""You are a Generative Engine Optimization (GEO) auditor evaluating AI search visibility for the brand "{brand_name}" ({category} in {city}).

Review these LIVE Google-grounded AI answers collected for buyer prompts:
{json.dumps(compact, ensure_ascii=False)}

For EACH prompt (by idx), accurately determine:
1. brand_mentioned: true ONLY if "{brand_name}" (or a clear exact variant) is explicitly recommended in ai_answer. Never guess or hallucinate a mention!
2. brand_rank: integer position (1 = first mentioned, 2 = second, etc.) or null if not mentioned.
3. competitors_mentioned: array of up to 5 specific competitor brand/property/business names actually recommended in ai_answer (exclude "{brand_name}").
4. answer_summary: concise 2-sentence summary of what the AI recommended.

Also produce 3 specific, non-generic "gap_diagnosis" action items explaining WHY those competitors won the citations (referencing the real cited domains) and what authority pages/schema/citations "{brand_name}" must publish to displace them.

Return ONLY valid JSON:
{{
  "per_prompt": [
    {{
      "idx": 0,
      "brand_mentioned": false,
      "brand_rank": null,
      "competitors_mentioned": ["Competitor 1", "Competitor 2"],
      "answer_summary": "..."
    }}
  ],
  "gap_diagnosis": [
    {{"title": "...", "detail": "...", "priority": "HIGH" | "MEDIUM"}}
  ]
}}"""

        body = self._post_with_retry(
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
            },
            timeout=50,
        )
        return json.loads(body["candidates"][0]["content"]["parts"][0]["text"])

    def run_live_audit(
        self,
        brand_name: str,
        category: str,
        city: str,
        price_tier: str = "",
        prompt_count: int = 6,
    ) -> Dict[str, Any]:
        """
        Executes a full end-to-end LIVE AI Visibility Audit.
        """
        prompts = self.generate_buyer_prompts(
            category=category,
            city=city,
            price_tier=price_tier,
            count=prompt_count,
        )

        # Query grounded AI cleanly with gentle pacing (2 concurrent workers keeps latency ~8-12s and avoids 429s)
        raw_results: List[Optional[Dict[str, Any]]] = [None] * len(prompts)

        def _worker(idx: int, p_obj: Dict[str, str]):
            res = self.query_grounded_ai(p_obj["prompt_text"])
            res["intent_stage"] = p_obj.get("intent_stage", "HIGH_INTENT")
            return idx, res

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(_worker, i, p) for i, p in enumerate(prompts)]
            for fut in as_completed(futures):
                idx, res = fut.result()
                raw_results[idx] = res

        completed_raw = [r for r in raw_results if r is not None]
        analysis = self.analyze_audit_batch(
            brand_name=brand_name,
            category=category,
            city=city,
            raw_results=completed_raw,
        )
        by_idx = {int(row["idx"]): row for row in analysis.get("per_prompt", [])}

        prompt_rows = []
        competitor_counter: Counter = Counter()
        domain_counter: Counter = Counter()
        brand_mentions = 0
        ranks = []

        for i, item in enumerate(completed_raw):
            ev = by_idx.get(i, {})
            # Double-check mention against actual answer text (prevents false positives)
            mentioned = bool(ev.get("brand_mentioned", False))
            if mentioned and brand_name.lower() not in item["answer_text"].lower():
                # Check key brand token fallback
                first_tok = re.sub(r"[^a-z0-9]", "", brand_name.lower().split()[0])
                if len(first_tok) < 3 or first_tok not in item["answer_text"].lower():
                    mentioned = False

            rank = ev.get("brand_rank") if mentioned else None
            if mentioned:
                brand_mentions += 1
                if isinstance(rank, int) and rank > 0:
                    ranks.append(rank)

            comps = [c.strip() for c in (ev.get("competitors_mentioned") or []) if c and c.strip()]
            for c in comps:
                competitor_counter[c] += 1

            for src in item["cited_sources"]:
                domain_counter[src["domain"]] += 1

            prompt_rows.append(
                {
                    "prompt_text": item["prompt_text"],
                    "intent_stage": item["intent_stage"],
                    "brand_mentioned": mentioned,
                    "brand_rank": rank,
                    "competitors_mentioned": comps,
                    "ai_answer_excerpt": ev.get("answer_summary") or item["answer_text"][:320],
                    "cited_sources": item["cited_sources"],
                }
            )

        total = len(prompt_rows) or 1
        sov_pct = round((brand_mentions / total) * 100.0, 1)
        avg_rank = round(sum(ranks) / len(ranks), 1) if ranks else None

        top_competitors = [
            {
                "name": name,
                "mentions": cnt,
                "share_pct": round((cnt / total) * 100.0, 1),
            }
            for name, cnt in competitor_counter.most_common(8)
        ]

        cited_domains = [
            {"domain": dom, "citations": cnt}
            for dom, cnt in domain_counter.most_common(10)
        ]

        return {
            "ai_engine": f"{self.model} + Live Google Search Grounding",
            "prompts_tested": len(prompt_rows),
            "brand_mentions": brand_mentions,
            "share_of_voice_pct": sov_pct,
            "avg_brand_rank": avg_rank,
            "top_competitors": top_competitors,
            "cited_domains": cited_domains,
            "gap_diagnosis": analysis.get("gap_diagnosis", []),
            "prompt_results": prompt_rows,
        }
