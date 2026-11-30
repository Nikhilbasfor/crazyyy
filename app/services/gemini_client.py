import asyncio
import json
import re
import time
from typing import Any, Dict, Optional

import httpx

from app.core.config import settings


GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def _extract_json_block(text: str) -> Dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", cleaned)
        if match:
            return json.loads(match.group(0))
        raise


async def generate_content_async(
    prompt: str,
    system_instruction: Optional[str] = None,
    expect_json: bool = False,
    temperature: float = 0.65,
    max_tokens: int = 1024,
) -> Any:
    api_key = settings.GEMINI_API_KEY
    model = settings.GEMINI_MODEL or "gemini-2.5-flash"
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    url = f"{GEMINI_API_BASE}/{model}:generateContent?key={api_key}"
    payload: Dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max(max_tokens, 2048),
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    if expect_json:
        payload["generationConfig"]["responseMimeType"] = "application/json"
    if system_instruction:
        payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

    last_err: Optional[Exception] = None
    backoffs = [1.5, 3.0, 5.0]

    async with httpx.AsyncClient(timeout=45.0) as client:
        for attempt in range(len(backoffs) + 1):
            try:
                resp = await client.post(url, json=payload)
                if resp.status_code in (429, 500, 502, 503, 504):
                    if attempt < len(backoffs):
                        await asyncio.sleep(backoffs[attempt])
                        continue
                resp.raise_for_status()
                data = resp.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    raise RuntimeError(f"Empty Gemini response: {data}")
                parts = candidates[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts).strip()
                if not text:
                    raise RuntimeError("Gemini returned empty text.")
                return _extract_json_block(text) if expect_json else text
            except Exception as exc:
                last_err = exc
                if attempt < len(backoffs):
                    await asyncio.sleep(backoffs[attempt])
                else:
                    break

    raise RuntimeError(f"Gemini API request failed: {last_err}")


async def health_check_gemini() -> Dict[str, Any]:
    if not settings.GEMINI_API_KEY:
        return {"ok": False, "detail": "Missing GEMINI_API_KEY"}
    started = time.perf_counter()
    try:
        url = f"{GEMINI_API_BASE}/{settings.GEMINI_MODEL}?key={settings.GEMINI_API_KEY}"
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url)
            latency_ms = round((time.perf_counter() - started) * 1000)
            if resp.status_code == 200:
                return {"ok": True, "model": settings.GEMINI_MODEL, "latency_ms": latency_ms}
            return {"ok": False, "detail": f"HTTP {resp.status_code}", "latency_ms": latency_ms}
    except Exception as exc:
        return {"ok": False, "detail": str(exc)}
