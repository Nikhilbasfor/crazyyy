import os
import json
import time
from datetime import datetime, timezone
from typing import List, Dict, Any
import requests


class CompetitorCommentScraper:
    """
    Phase 1 Radar Scraper: Extracts recent comments from competitor Instagram profiles/posts.
    Supports:
      1. Apify Free Tier API (apify/instagram-comment-scraper)
      2. Direct Instagram Web GraphQL / Public JSON fetch (with optional IG_SESSION_ID)
      3. Built-in Realistic Live Feed Simulator (works immediately with $0 and 0 keys for testing & live client demos)
    """

    def __init__(self, apify_token: str = "", ig_session_id: str = ""):
        self.apify_token = apify_token or os.getenv("APIFY_API_TOKEN", "").strip()
        self.ig_session_id = ig_session_id or os.getenv("IG_SESSION_ID", "").strip()

    def fetch_comments(
        self,
        competitors: List[Dict[str, Any]],
        max_comments: int = 50,
        force_demo: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Fetches the newest comments across target competitor accounts.
        Automatically selects live API if configured, or realistic live stream in demo mode.
        """
        if not force_demo and self.apify_token:
            try:
                return self._fetch_via_apify(competitors, max_comments)
            except Exception as e:
                print(f"[!] Apify scrape fallback ({e}). Switching to backup stream...")

        if not force_demo and self.ig_session_id:
            try:
                return self._fetch_via_direct_ig(competitors, max_comments)
            except Exception as e:
                print(f"[!] Direct IG session fallback ({e}). Switching to demo stream...")

        return self._get_realistic_test_stream()

    def _fetch_via_apify(
        self, competitors: List[Dict[str, Any]], max_comments: int
    ) -> List[Dict[str, Any]]:
        """
        Uses Apify's free-tier Instagram Comment Scraper actor.
        """
        direct_urls = [
            f"https://www.instagram.com/{c['handle'].strip()}/"
            for c in competitors
        ]
        url = (
            "https://api.apify.com/v2/acts/apify~instagram-scraper/"
            f"run-sync-get-dataset-items?token={self.apify_token}"
        )
        payload = {
            "directUrls": direct_urls,
            "resultsType": "comments",
            "resultsLimit": max_comments,
        }
        resp = requests.post(url, json=payload, timeout=90)
        resp.raise_for_status()
        items = resp.json()

        normalized = []
        for idx, item in enumerate(items):
            # Parse commenter username robustly across different Apify actor schemas
            commenter = (
                item.get("ownerUsername")
                or (item.get("owner") if isinstance(item.get("owner"), dict) else {}).get("username")
                or item.get("username")
                or f"user_{idx}"
            )
            full_name = (
                item.get("ownerFullName")
                or (item.get("owner") if isinstance(item.get("owner"), dict) else {}).get("full_name")
                or item.get("fullName", "")
            )
            text = item.get("text") or item.get("comment") or item.get("caption", "")
            comp_handle = (
                item.get("postOwnerUsername")
                or item.get("inputUrl", "").rstrip("/").split("/")[-1]
                or (competitors[0]["handle"] if competitors else "competitor")
            )
            post_url = item.get("postUrl") or item.get("url") or "https://www.instagram.com"
            caption = item.get("postCaption") or item.get("caption") or "Competitor Post"

            if text.strip():
                normalized.append(
                    {
                        "comment_id": str(item.get("id", f"apify_{idx}")),
                        "competitor_handle": comp_handle.strip().lstrip("@"),
                        "post_url": post_url,
                        "post_caption": caption[:140],
                        "commenter_username": commenter.strip().lstrip("@"),
                        "commenter_full_name": full_name.strip(),
                        "comment_text": text.strip(),
                        "timestamp": item.get("timestamp", datetime.now(timezone.utc).isoformat()),
                    }
                )
        return normalized

    def _fetch_via_direct_ig(
        self, competitors: List[Dict[str, Any]], max_comments: int
    ) -> List[Dict[str, Any]]:
        """
        Uses direct Instagram Web API headers + session cookie for zero-cost scraping.
        """
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            "X-IG-App-ID": "936619743392459",
            "Cookie": f"sessionid={self.ig_session_id};",
        }
        results = []
        for comp in competitors:
            handle = comp["handle"].strip()
            api_url = f"https://www.instagram.com/api/v1/users/web_profile_info/?username={handle}"
            r = requests.get(api_url, headers=headers, timeout=15)
            r.raise_for_status()
            data = r.json()
            edges = (
                data.get("data", {})
                .get("user", {})
                .get("edge_owner_to_timeline_media", {})
                .get("edges", [])
            )
            for edge in edges[:3]:
                node = edge.get("node", {})
                shortcode = node.get("shortcode", "")
                caption_edges = node.get("edge_media_to_caption", {}).get("edges", [])
                caption = caption_edges[0]["node"]["text"] if caption_edges else ""
                comment_edges = node.get("edge_media_to_comment", {}).get("edges", [])
                for c_edge in comment_edges:
                    c_node = c_edge.get("node", {})
                    results.append(
                        {
                            "comment_id": str(c_node.get("id", "")),
                            "competitor_handle": handle,
                            "post_url": f"https://www.instagram.com/p/{shortcode}/",
                            "post_caption": caption[:140],
                            "commenter_username": c_node.get("owner", {}).get("username", "unknown"),
                            "commenter_full_name": "",
                            "comment_text": c_node.get("text", ""),
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    )
                    if len(results) >= max_comments:
                        return results
        return results

    def _get_realistic_test_stream(self) -> List[Dict[str, Any]]:
        """
        Realistic raw comment stream simulating what we pull off top competitor reels/posts.
        Includes 90% typical social media noise + high-value commercial buyers waiting to be snatched.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        return [
            {
                "comment_id": "c_101",
                "competitor_handle": "livspace",
                "post_url": "https://www.instagram.com/p/C8x91LmK1/",
                "post_caption": "Modern 3BHK Italian Marble & Fluted Glass Kitchen Transformation",
                "commenter_username": "rohan_mehta_dxb",
                "commenter_full_name": "Rohan Mehta",
                "comment_text": "🔥😍 stunning lighting work!",
                "timestamp": now_iso,
            },
            {
                "comment_id": "c_102",
                "competitor_handle": "livspace",
                "post_url": "https://www.instagram.com/p/C8x91LmK1/",
                "post_caption": "Modern 3BHK Italian Marble & Fluted Glass Kitchen Transformation",
                "commenter_username": "priya.sharma.homes",
                "commenter_full_name": "Priya Sharma",
                "comment_text": "What is the approximate cost for this full 3BHK setup? We just got possession of our flat in Whitefield Bangalore and want to start work next month.",
                "timestamp": now_iso,
            },
            {
                "comment_id": "c_103",
                "competitor_handle": "homelane_india",
                "post_url": "https://www.instagram.com/p/C8y44PqR9/",
                "post_caption": "Walk-in Wardrobe & Master Bedroom Luxury Finish",
                "commenter_username": "design_lover_99",
                "commenter_full_name": "Ananya",
                "comment_text": "Which software do you use for rendering?",
                "timestamp": now_iso,
            },
            {
                "comment_id": "c_104",
                "competitor_handle": "homelane_india",
                "post_url": "https://www.instagram.com/p/C8y44PqR9/",
                "post_caption": "Walk-in Wardrobe & Master Bedroom Luxury Finish",
                "commenter_username": "vikram_oberoi_realty",
                "commenter_full_name": "Vikram Oberoi",
                "comment_text": "I DMed you guys 4 days ago about doing turnkey interiors for my 4BHK villa in Gurgaon, still waiting for someone to share a quote or call back.",
                "timestamp": now_iso,
            },
            {
                "comment_id": "c_105",
                "competitor_handle": "architecturaldigest",
                "post_url": "https://www.instagram.com/p/C8z10VvB2/",
                "post_caption": "Minimalist Warm Mediterranean Villa Makeover",
                "commenter_username": "sarah.jenkins.atx",
                "commenter_full_name": "Sarah Jenkins",
                "comment_text": "Does anyone know a design firm that executes this exact warm minimalist aesthetic in Austin or Dallas? Looking to remodel our living + kitchen area asap.",
                "timestamp": now_iso,
            },
            {
                "comment_id": "c_106",
                "competitor_handle": "livspace",
                "post_url": "https://www.instagram.com/p/C8x91LmK1/",
                "post_caption": "Modern 3BHK Italian Marble & Fluted Glass Kitchen Transformation",
                "commenter_username": "crypto_bot_fx",
                "comment_text": "DM me to earn $5000 weekly from mobile 🚀💰",
                "commenter_full_name": "FX Signals",
                "timestamp": now_iso,
            },
            {
                "comment_id": "c_107",
                "competitor_handle": "homelane_india",
                "post_url": "https://www.instagram.com/p/C8y44PqR9/",
                "post_caption": "Walk-in Wardrobe & Master Bedroom Luxury Finish",
                "commenter_username": "dr_farhan_clinic",
                "commenter_full_name": "Dr. Farhan Siddiqui",
                "comment_text": "Do you guys handle commercial/luxury dental clinic and residential flat projects in Mumbai (Bandra)? Please share pricing and timeline.",
                "timestamp": now_iso,
            },
            {
                "comment_id": "c_108",
                "competitor_handle": "architecturaldigest",
                "post_url": "https://www.instagram.com/p/C8z10VvB2/",
                "post_caption": "Minimalist Warm Mediterranean Villa Makeover",
                "commenter_username": "tariq_al_mansoor",
                "commenter_full_name": "Tariq Al Mansoor",
                "comment_text": "Need a turnkey interior team in Dubai Hills for a 5-bedroom villa handover in 3 weeks. Can you DM portfolio and estimate?",
                "timestamp": now_iso,
            },
            {
                "comment_id": "c_109",
                "competitor_handle": "livspace",
                "post_url": "https://www.instagram.com/p/C8x91LmK1/",
                "post_caption": "Modern 3BHK Italian Marble & Fluted Glass Kitchen Transformation",
                "commenter_username": "neha_k_07",
                "commenter_full_name": "Neha Kapoor",
                "comment_text": "So pretty!! Wish my room looked like this haha",
                "timestamp": now_iso,
            },
            {
                "comment_id": "c_110",
                "competitor_handle": "homelane_india",
                "post_url": "https://www.instagram.com/p/C8y44PqR9/",
                "post_caption": "Walk-in Wardrobe & Master Bedroom Luxury Finish",
                "commenter_username": "arjun_malhotra88",
                "commenter_full_name": "Arjun Malhotra",
                "comment_text": "Price pls for L-shaped modular kitchen + 3 wardrobes in Noida? Ready to finalize vendor this week.",
                "timestamp": now_iso,
            },
        ]
