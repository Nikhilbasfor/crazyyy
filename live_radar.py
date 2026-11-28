import os
import re
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional
import requests
from dotenv import load_dotenv


class AutonomousLiveRadar:
    """
    Zero-Dummy, Dynamic Autonomous Instagram Radar:
      1. Takes ANY Category + City + Brand Offer (e.g., Homestays/Airbnb + Cherrapunji, Meghalaya).
      2. Uses Gemini to pick targeted local + niche hashtags (or uses custom hashtags/post URLs).
      3. Runs Apify Instagram Hashtag Scraper to discover real active/viral posts with comments.
      4. Runs Apify Instagram Comment Scraper to pull REAL RECENT comments + commenter IG IDs.
      5. Runs a single batched Gemini Flash call to check Category Relevance + Buying Intent
         (supports English + Hinglish) and generates a Meta-safe text-only DM #1 (no links).
    """

    def __init__(self, apify_token: str = "", gemini_api_key: str = ""):
        load_dotenv()
        self.apify_token = (apify_token or os.getenv("APIFY_API_TOKEN", "")).strip()
        self.gemini_api_key = (gemini_api_key or os.getenv("GEMINI_API_KEY", "")).strip()

    def generate_hashtags(self, category: str, city: str, extra_keywords: str = "") -> List[str]:
        """
        Dynamically builds 5 high-yield Instagram hashtags for ANY category + city.
        """
        if self.gemini_api_key:
            try:
                url = (
                    "https://generativelanguage.googleapis.com/v1beta/models/"
                    f"gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
                )
                prompt = f"""Generate 5 active Instagram hashtags (no # symbol, lowercase, no spaces) where real customers in "{city}" look for "{category}" (extra context: "{extra_keywords}").
Mix 2 specific niche+location tags (e.g. cherrapunjihomestay, meghalayahomestay) and 3 higher-volume local discovery tags where buyers ask for recommendations/prices (e.g. cherrapunji, meghalayatourism, meghalayastays).
Return ONLY valid JSON: {{"hashtags": ["tag1", "tag2", "tag3", "tag4", "tag5"]}}"""
                r = requests.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
                    },
                    timeout=20,
                )
                if r.status_code == 200:
                    data = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                    tags = [
                        re.sub(r"[^a-z0-9]", "", t.lower())
                        for t in data.get("hashtags", [])
                        if t
                    ]
                    tags = [t for t in tags if len(t) >= 3]
                    if tags:
                        return tags[:5]
            except Exception as e:
                print(f"[!] Hashtag AI fallback: {e}")

        # Clean deterministic fallback (works for ANY category + city)
        cat_clean = re.sub(r"[^a-z0-9]", "", category.lower().split(",")[0].split("/")[0])
        city_tokens = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in re.split(r"[\s,]+", city) if len(w) > 2]
        tags = []
        for ct in city_tokens[:2]:
            if cat_clean:
                tags.append(f"{ct}{cat_clean}")
            tags.append(ct)
        if extra_keywords:
            for kw in re.split(r"[\s,]+", extra_keywords):
                k = re.sub(r"[^a-z0-9]", "", kw.lower())
                if len(k) >= 4 and k not in tags:
                    tags.append(k)
        return list(dict.fromkeys(tags))[:5]

    def discover_active_posts(
        self,
        hashtags: List[str],
        posts_per_tag: int = 12,
        max_posts_to_mine: int = 6,
    ) -> List[Dict[str, Any]]:
        """
        Uses Apify Instagram Hashtag Scraper to discover real Instagram posts with active comments.
        """
        if not self.apify_token:
            raise ValueError("APIFY_API_TOKEN is missing in environment variables.")

        url = (
            "https://api.apify.com/v2/acts/apify~instagram-hashtag-scraper/"
            f"run-sync-get-dataset-items?token={self.apify_token}"
        )
        payload = {
            "hashtags": hashtags,
            "resultsLimit": posts_per_tag,
        }
        r = requests.post(url, json=payload, timeout=120)
        r.raise_for_status()
        raw_posts = r.json()

        # Deduplicate by post URL and keep posts with comments
        seen_urls = set()
        candidates = []
        for p in raw_posts:
            if not isinstance(p, dict) or p.get("error"):
                continue
            post_url = p.get("url")
            if not post_url or post_url in seen_urls:
                continue
            seen_urls.add(post_url)
            comments_count = int(p.get("commentsCount") or 0)
            likes_count = int(p.get("likesCount") or 0)
            if comments_count >= 1:
                candidates.append(
                    {
                        "url": post_url,
                        "owner_username": p.get("ownerUsername") or "instagram_creator",
                        "caption": (p.get("caption") or "").strip()[:220],
                        "comments_count": comments_count,
                        "likes_count": likes_count,
                        "timestamp": p.get("timestamp") or "",
                        "hashtag": p.get("hashtag") or "",
                        "latest_comments_preview": p.get("latestComments") or [],
                    }
                )

        # Rank by comments_count (prioritize posts with real active discussions) + recency
        candidates.sort(key=lambda x: (x["comments_count"], x["timestamp"]), reverse=True)
        return candidates[:max_posts_to_mine]

    def harvest_recent_comments(
        self,
        posts: List[Dict[str, Any]],
        max_comments_total: int = 60,
    ) -> List[Dict[str, Any]]:
        """
        Scrapes REAL recent comments from discovered Instagram post URLs via Apify Comment Scraper.
        """
        post_urls = [p["url"] for p in posts if p.get("url")]
        if not post_urls:
            return []

        post_lookup = {p["url"].rstrip("/"): p for p in posts}

        url = (
            "https://api.apify.com/v2/acts/apify~instagram-comment-scraper/"
            f"run-sync-get-dataset-items?token={self.apify_token}"
        )
        per_post_limit = max(10, min(30, max_comments_total // max(1, len(post_urls)) + 5))
        payload = {
            "directUrls": post_urls,
            "resultsLimit": per_post_limit,
        }
        r = requests.post(url, json=payload, timeout=120)
        r.raise_for_status()
        raw_comments = r.json()

        harvested = []
        seen_ids = set()
        for idx, c in enumerate(raw_comments):
            if not isinstance(c, dict) or c.get("error"):
                continue
            text = (c.get("text") or "").strip()
            username = (c.get("ownerUsername") or "").strip().lstrip("@")
            if not text or not username:
                continue

            cid = str(c.get("id") or f"{username}_{idx}")
            if cid in seen_ids:
                continue
            seen_ids.add(cid)

            post_url = (c.get("postUrl") or c.get("inputUrl") or "").rstrip("/")
            post_meta = post_lookup.get(post_url, {})

            # Skip the post creator replying to their own post
            post_owner = (post_meta.get("owner_username") or "").strip().lstrip("@")
            if post_owner and username.lower() == post_owner.lower():
                continue

            harvested.append(
                {
                    "comment_id": cid,
                    "commenter_username": username,
                    "commenter_profile_url": f"https://www.instagram.com/{username}/",
                    "ig_dm_link": f"https://ig.me/m/{username}",
                    "comment_text": text,
                    "timestamp": c.get("timestamp") or "",
                    "likes_count": int(c.get("likesCount") or 0),
                    "post_url": post_url or (post_urls[0] if post_urls else ""),
                    "post_owner": post_owner or "creator",
                    "post_caption": post_meta.get("caption", ""),
                }
            )

        # Sort newest comments FIRST so the user gets the most recent active commenters!
        harvested.sort(key=lambda x: x.get("timestamp") or "", reverse=True)
        return harvested[:max_comments_total]

    def _quick_noise_filter(self, text: str) -> bool:
        """
        Returns True if comment is pure emoji/punctuation/1-word praise with zero words of intent.
        """
        alpha_only = re.sub(r"[^a-zA-Z0-9\s]", "", text).strip().lower()
        if not alpha_only:
            return True
        trivial = {
            "nice", "wow", "awesome", "beautiful", "amazing", "super", "superb",
            "love", "lovely", "great", "cool", "fire", "lit", "osm", "op", "best",
            "fantastic", "gorgeous", "stunning", "pretty", "heaven", "dream",
        }
        words = alpha_only.split()
        if len(words) <= 2 and all(w in trivial for w in words):
            return True
        return False

    def classify_comments_batch(
        self,
        comments: List[Dict[str, Any]],
        category: str,
        city: str,
        brand_name: str = "",
        brand_offer: str = "",
    ) -> List[Dict[str, Any]]:
        """
        Batched Gemini Flash classifier: checks relevance to Category + City, scores buying intent (1-10),
        handles English + Hinglish, and generates a Meta-safe text-only DM #1 (NO links in Message #1!).
        """
        if not comments:
            return []

        results = []
        to_classify = []
        for c in comments:
            if self._quick_noise_filter(c["comment_text"]):
                results.append(
                    {
                        **c,
                        "is_buyer": False,
                        "is_relevant": False,
                        "intent_score": 1,
                        "intent_category": "EMOJI_OR_PRAISE",
                        "reasoning": "Pure emoji or generic 1-word praise.",
                        "dm_opener_no_link": "",
                        "engine_used": "Pre-Filter ($0)",
                    }
                )
            else:
                to_classify.append(c)

        if not to_classify:
            return results

        # Process in batches of 25 so we make 1-2 Gemini calls total (zero 429 rate-limit hits!)
        batch_size = 25
        for i in range(0, len(to_classify), batch_size):
            batch = to_classify[i : i + batch_size]
            classified_batch = self._classify_batch_with_gemini(
                batch, category, city, brand_name, brand_offer
            )
            results.extend(classified_batch)

        # Sort: Buyers first (highest score), then most recent timestamp
        results.sort(
            key=lambda x: (1 if x.get("is_buyer") else 0, x.get("intent_score", 0), x.get("timestamp", "")),
            reverse=True,
        )
        return results

    def _classify_batch_with_gemini(
        self,
        batch: List[Dict[str, Any]],
        category: str,
        city: str,
        brand_name: str,
        brand_offer: str,
    ) -> List[Dict[str, Any]]:
        brand_ctx = brand_name or f"our {category} in {city}"
        offer_ctx = brand_offer or f"verified {category} stays & instant booking in {city}"

        compact_items = [
            {
                "id": item["comment_id"],
                "user": item["commenter_username"],
                "post_caption": item["post_caption"][:120],
                "comment": item["comment_text"][:220],
            }
            for item in batch
        ]

        if self.gemini_api_key:
            try:
                url = (
                    "https://generativelanguage.googleapis.com/v1beta/models/"
                    f"gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
                )
                prompt = f"""You are a strict commercial lead analyst for "{brand_ctx}" ({category} in {city}).
Offer: {offer_ctx}.

Analyze each real Instagram comment below (English or Hinglish) and determine:
1. Is this person showing REAL interest in visiting, booking, staying, or buying "{category}" in/around "{city}"?
   - HIGH INTENT (7-10): Asking for price/tariff/cost ("price?", "kitna?", "per night?"), stay name/location ("which homestay?", "place name?", "location?", "kahan hai?"), contact/booking ("contact?", "how to book?", "dm details", "interested"), or actively planning a trip ("planning Dec trip", "going next week", "suggest homestays").
   - MEDIUM/WARM (5-6): Tagging friends saying "let's go here", "we must visit", "saving this for our trip".
   - NOISE/IRRELEVANT (1-4): Generic compliments ("nice view", "beautiful"), bots/spam ("promote on my page"), giveaway bait, or unrelated topics.
2. For any comment scoring >= 6, write a short, natural, human **Message #1** (max 2 sentences, **TEXT ONLY — ABSOLUTELY NO LINKS OR URLS** to obey Meta's cold DM rule). Do NOT trash-talk anyone. Just be warm and ask 1 easy question so they accept the DM request!

COMMENTS TO ANALYZE:
{json.dumps(compact_items, ensure_ascii=False)}

Return ONLY valid JSON:
{{
  "results": [
    {{
      "id": "comment_id",
      "is_relevant": true/false,
      "is_buyer": true/false,
      "intent_score": 1-10,
      "intent_category": "BOOKING_OR_PRICE" | "LOCATION_OR_STAY_QUERY" | "TRIP_PLANNING" | "WARM_TAGGING" | "COMPLIMENT_NOISE" | "SPAM",
      "reasoning": "Short 1-sentence reason",
      "dm_opener_no_link": "Short friendly text-only opener without any link (empty if score < 6)"
    }}
  ]
}}"""
                r = requests.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.15},
                    },
                    timeout=45,
                )
                if r.status_code == 200:
                    parsed = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                    by_id = {str(row["id"]): row for row in parsed.get("results", [])}
                    out = []
                    for orig in batch:
                        row = by_id.get(str(orig["comment_id"]))
                        if row:
                            score = int(row.get("intent_score") or 1)
                            out.append(
                                {
                                    **orig,
                                    "is_relevant": bool(row.get("is_relevant")),
                                    "is_buyer": score >= 6,
                                    "intent_score": score,
                                    "intent_category": row.get("intent_category", "COMPLIMENT_NOISE"),
                                    "reasoning": row.get("reasoning", ""),
                                    "dm_opener_no_link": row.get("dm_opener_no_link", "") if score >= 6 else "",
                                    "engine_used": "Google Gemini 2.5 Flash (Live)",
                                }
                            )
                        else:
                            out.append(self._fallback_classify_one(orig, category, city, brand_ctx))
                    return out
            except Exception as e:
                print(f"[!] Gemini batch classify fallback: {e}")

        return [self._fallback_classify_one(item, category, city, brand_ctx) for item in batch]

    def _fallback_classify_one(
        self, item: Dict[str, Any], category: str, city: str, brand_ctx: str
    ) -> Dict[str, Any]:
        lower = item["comment_text"].lower()
        score = 2
        cat = "COMPLIMENT_NOISE"
        reason = "No explicit booking or inquiry signal."

        high_signals = [
            "price", "cost", "tariff", "rate", "kitna", "kitne", "charge",
            "book", "booking", "available", "contact", "number", "dm", "details",
            "location", "where", "which place", "which stay", "homestay", "airbnb",
            "stay", "hotel", "resort", "kahan", "address", "name of", "interested",
            "itinerary", "planning", "trip", "december", "january", "next week", "next month",
        ]
        warm_signals = ["let's go", "lets go", "chalo", "plan", "visit", "need to go", "@"]

        if any(s in lower for s in high_signals):
            score = 8
            cat = "BOOKING_OR_PRICE"
            reason = "Comment asks about pricing, location, booking, or trip planning."
        elif any(s in lower for s in warm_signals) and len(lower) > 6:
            score = 6
            cat = "WARM_TAGGING"
            reason = "Commenter planning or tagging someone for a trip."

        dm = ""
        if score >= 6:
            dm = (
                f"Hey {item['commenter_username']}! Saw you're checking out {category} around {city} — "
                f"are you planning dates soon or still shortlisting stays? Happy to share local options & rates!"
            )

        return {
            **item,
            "is_relevant": score >= 6,
            "is_buyer": score >= 6,
            "intent_score": score,
            "intent_category": cat,
            "reasoning": reason,
            "dm_opener_no_link": dm,
            "engine_used": "Keyword Rules Fallback",
        }

    def run_full_live_scan(
        self,
        category: str,
        city: str,
        brand_name: str = "",
        brand_offer: str = "",
        extra_keywords: str = "",
        custom_hashtags: Optional[List[str]] = None,
        custom_post_urls: Optional[List[str]] = None,
        max_posts: int = 5,
        max_comments: int = 50,
    ) -> Dict[str, Any]:
        """
        End-to-end LIVE scan (ZERO dummy data).
        """
        started_at = datetime.now(timezone.utc).isoformat()
        hashtags = (
            [re.sub(r"[^a-z0-9]", "", h.lower()) for h in custom_hashtags if h.strip()]
            if custom_hashtags
            else self.generate_hashtags(category, city, extra_keywords)
        )

        posts = []
        if custom_post_urls:
            posts = [
                {
                    "url": u.strip(),
                    "owner_username": "target_post",
                    "caption": f"{category} in {city}",
                    "comments_count": 50,
                    "likes_count": 0,
                    "timestamp": started_at,
                }
                for u in custom_post_urls
                if u.strip().startswith("http")
            ]
        else:
            posts = self.discover_active_posts(
                hashtags=hashtags,
                posts_per_tag=12,
                max_posts_to_mine=max_posts,
            )

        comments = self.harvest_recent_comments(posts=posts, max_comments_total=max_comments)
        classified = self.classify_comments_batch(
            comments=comments,
            category=category,
            city=city,
            brand_name=brand_name,
            brand_offer=brand_offer,
        )

        buyers = [c for c in classified if c.get("is_buyer")]
        noise = [c for c in classified if not c.get("is_buyer")]

        result = {
            "scan_mode": "100% LIVE INSTAGRAM DATA",
            "scanned_at": datetime.now(timezone.utc).isoformat(),
            "query": {
                "category": category,
                "city": city,
                "brand_name": brand_name,
                "brand_offer": brand_offer,
                "extra_keywords": extra_keywords,
                "hashtags_searched": hashtags,
            },
            "stats": {
                "posts_discovered": len(posts),
                "total_real_comments": len(comments),
                "buyer_ids_found": len(buyers),
                "noise_filtered": len(noise),
            },
            "discovered_posts": posts,
            "buyer_leads": buyers,
            "all_comments": classified,
        }

        out_dir = Path(__file__).parent / "output"
        out_dir.mkdir(exist_ok=True)
        with open(out_dir / "live_radar_results.json", "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        return result


if __name__ == "__main__":
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    radar = AutonomousLiveRadar()
    res = radar.run_full_live_scan(
        category="Homestays & Airbnb",
        city="Cherrapunji, Meghalaya",
        brand_name="CherraStay",
        brand_offer="Verified scenic homestays & cottages in Cherrapunji with instant booking",
        extra_keywords="homestay, airbnb, sohra, meghalaya trip",
        max_posts=5,
        max_comments=50,
    )
    print("\n=== LIVE RADAR SCAN COMPLETE ===")
    print("Hashtags Searched:", res["query"]["hashtags_searched"])
    print("Stats:", res["stats"])
    print("\nTop Real Recent Commenter IDs Found:")
    for b in res["buyer_leads"][:15]:
        print(
            f"  [{b['intent_score']}/10 | {b['timestamp'][:10]}] @{b['commenter_username']} "
            f"-> \"{b['comment_text'][:75]}\" | Post: {b['post_url']}"
        )
