import asyncio
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse, parse_qs, unquote

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,12}")
PHONE_REGEX = re.compile(r"(?:\+?\d{1,3}[\s.\-]?)?(?:\(?\d{2,4}\)?[\s.\-]?)\d{3,4}[\s.\-]?\d{3,4}")

BLOCKED_EMAIL_DOMAINS = {
    "example.com",
    "domain.com",
    "email.com",
    "sentry.io",
    "sentry.wixpress.com",
    "wixpress.com",
    "wix.com",
    "squarespace.com",
    "wordpress.org",
    "wordpress.com",
    "w3.org",
    "schema.org",
    "googleapis.com",
    "googleusercontent.com",
    "gstatic.com",
    "facebook.com",
    "twitter.com",
    "instagram.com",
    "linkedin.com",
    "apple.com",
    "cloudflare.com",
    "godaddy.com",
    "mysite.com",
    "yoursite.com",
    "test.com",
    "lat.com",
    "png.com",
    "jpg.com",
}

BLOCKED_EMAIL_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js", ".woff", ".woff2")

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def _clean_email(candidate: str) -> Optional[str]:
    email = candidate.strip().lower().strip(".,;:()<>[]{}\"'")
    if "@" not in email or len(email) > 120:
        return None
    if email.endswith(BLOCKED_EMAIL_EXTENSIONS):
        return None
    local, _, domain = email.partition("@")
    if not local or not domain or "." not in domain:
        return None
    if domain in BLOCKED_EMAIL_DOMAINS or any(domain.endswith("." + d) for d in BLOCKED_EMAIL_DOMAINS):
        return None
    if any(bad in local for bad in ("noreply", "no-reply", "donotreply", "mailer-daemon", "u003e")):
        return None
    return email


def _rank_emails(emails: List[str], website: str) -> str:
    if not emails:
        return ""
    site_domain = ""
    if website:
        host = urlparse(website if website.startswith("http") else f"https://{website}").netloc.lower()
        site_domain = host.removeprefix("www.")

    unique = list(dict.fromkeys(emails))

    def score(em: str) -> Tuple[int, int]:
        local, _, domain = em.partition("@")
        same_domain = 0 if (site_domain and (domain == site_domain or domain.endswith("." + site_domain))) else 1
        priority_prefixes = ("info", "hello", "contact", "sales", "office", "admin", "support", "book", "team")
        is_personal_or_priority = 0 if not any(local.startswith(p) for p in ("privacy", "legal", "abuse", "dmca")) else 2
        if local in priority_prefixes:
            is_personal_or_priority = 1
        return (same_domain, is_personal_or_priority)

    unique.sort(key=score)
    return unique[0]


def _extract_emails_from_html(html: str) -> List[str]:
    found: List[str] = []
    soup = BeautifulSoup(html, "html.parser")
    for a in soup.find_all("a", href=True):
        href = str(a["href"])
        if href.lower().startswith("mailto:"):
            raw = unquote(href[7:].split("?")[0])
            cleaned = _clean_email(raw)
            if cleaned:
                found.append(cleaned)
    for match in EMAIL_REGEX.findall(html):
        cleaned = _clean_email(match)
        if cleaned:
            found.append(cleaned)
    return list(dict.fromkeys(found))


async def enrich_website_contact(website: str) -> Dict[str, str]:
    """Asynchronously crawl a business homepage + contact page for real email, phone & summary."""
    result = {"email": "", "phone": "", "website_summary": ""}
    if not website:
        return result

    url = website.strip()
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"

    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"}
    emails: List[str] = []

    try:
        async with httpx.AsyncClient(
            timeout=10.0,
            follow_redirects=True,
            headers=headers,
            verify=False,
        ) as client:
            resp = await client.get(url)
            if resp.status_code >= 400 or "text/html" not in resp.headers.get("content-type", "").lower():
                return result

            html = resp.text[:250_000]
            emails.extend(_extract_emails_from_html(html))

            soup = BeautifulSoup(html, "html.parser")
            title = soup.title.string.strip() if soup.title and soup.title.string else ""
            meta_desc_tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
            meta_desc = (meta_desc_tag.get("content") or "").strip() if meta_desc_tag else ""

            # Extract tel: phone if present
            for a in soup.find_all("a", href=True):
                href = str(a["href"])
                if href.lower().startswith("tel:"):
                    tel_val = unquote(href[4:]).strip()
                    if len(re.sub(r"\D", "", tel_val)) >= 7:
                        result["phone"] = tel_val
                        break

            # Build concise real text snippet for Gemini personalization
            for tag in soup(["script", "style", "noscript", "svg", "header", "footer"]):
                tag.decompose()
            body_text = " ".join(soup.get_text(separator=" ", strip=True).split())[:360]
            summary_parts = [p for p in [title, meta_desc, body_text] if p]
            result["website_summary"] = " — ".join(summary_parts)[:600]

            # If no email on homepage, check a likely contact/about page
            if not emails:
                contact_hrefs: List[str] = []
                full_soup = BeautifulSoup(html, "html.parser")
                for a in full_soup.find_all("a", href=True):
                    href = str(a["href"]).strip()
                    text = a.get_text(" ", strip=True).lower()
                    if any(k in href.lower() or k in text for k in ("contact", "about", "get-in-touch", "reach")):
                        abs_url = urljoin(str(resp.url), href)
                        if urlparse(abs_url).netloc == urlparse(str(resp.url)).netloc:
                            contact_hrefs.append(abs_url)
                for c_url in list(dict.fromkeys(contact_hrefs))[:2]:
                    try:
                        c_resp = await client.get(c_url)
                        if c_resp.status_code < 400:
                            emails.extend(_extract_emails_from_html(c_resp.text[:180_000]))
                            if emails:
                                break
                    except Exception:
                        continue
    except Exception:
        pass

    result["email"] = _rank_emails(emails, url)
    return result


async def _scrape_via_apify(niche: str, location: str, limit: int, api_token: str) -> List[Dict[str, Any]]:
    """Run Apify Google Maps Crawler actor for high-accuracy business listings."""
    actor_url = (
        "https://api.apify.com/v2/acts/compass~crawler-google-places/run-sync-get-dataset-items"
        f"?token={api_token}&timeout=90&memory=512"
    )
    payload = {
        "searchStringsArray": [f"{niche} in {location}"],
        "maxCrawledPlacesPerSearch": min(max(limit, 5), 50),
        "language": "en",
        "deeperCityScrape": False,
        "scrapeContacts": True,
        "skipClosedPlaces": True,
    }
    async with httpx.AsyncClient(timeout=105.0) as client:
        resp = await client.post(actor_url, json=payload)
        resp.raise_for_status()
        items = resp.json()
        if not isinstance(items, list):
            return []

    leads: List[Dict[str, Any]] = []
    for item in items:
        name = (item.get("title") or item.get("name") or "").strip()
        if not name:
            continue
        raw_emails = item.get("emails") or []
        best_email = ""
        if isinstance(raw_emails, list):
            cleaned = [c for e in raw_emails if (c := _clean_email(str(e)))]
            best_email = _rank_emails(cleaned, item.get("website") or "")
        elif isinstance(raw_emails, str):
            best_email = _clean_email(raw_emails) or ""

        leads.append({
            "business_name": name,
            "email": best_email,
            "phone": (item.get("phone") or item.get("phoneUnformatted") or "").strip(),
            "website": (item.get("website") or "").strip(),
            "address": (item.get("address") or item.get("street") or "").strip(),
            "city": (item.get("city") or location).strip(),
            "category": (item.get("categoryName") or niche).strip(),
            "rating": float(item["totalScore"]) if item.get("totalScore") is not None else None,
            "review_count": int(item["reviewsCount"]) if item.get("reviewsCount") is not None else None,
            "source": "apify_gmaps",
        })
    return leads


async def _scrape_via_duckduckgo(niche: str, location: str, limit: int) -> List[Dict[str, Any]]:
    """Zero-cost real web discovery via DuckDuckGo HTML search."""
    query = f"{niche} {location} contact website"
    url = "https://html.duckduckgo.com/html/"
    headers = {"User-Agent": USER_AGENT}
    leads: List[Dict[str, Any]] = []
    seen_domains = set()

    skip_domains = (
        "yelp.com", "facebook.com", "instagram.com", "linkedin.com", "yellowpages.com",
        "angi.com", "homeadvisor.com", "thumbtack.com", "bbb.org", "mapquest.com",
        "tripadvisor.com", "reddit.com", "wikipedia.org", "youtube.com", "tiktok.com",
        "nextdoor.com", "trustpilot.com", "glassdoor.com", "indeed.com", "houzz.com",
        "justdial.com", "sulekha.com", "indiamart.com", "clutch.co", "bark.com",
        "google.com", "apple.com", "duckduckgo.com", "bing.com", "yahoo.com",
        "checkatrade.com", "yell.com", "cylex", "foursquare.com", "chamberofcommerce.com",
    )

    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True, headers=headers) as client:
            resp = await client.post(url, data={"q": query, "kl": "us-en"})
            if resp.status_code != 200:
                return []
            soup = BeautifulSoup(resp.text, "html.parser")
            results = soup.select(".result")
            for res in results:
                a = res.select_one("a.result__a")
                if not a:
                    continue
                raw_href = str(a.get("href") or "")
                target_url = raw_href
                if "uddg=" in raw_href:
                    qs = parse_qs(urlparse(raw_href).query)
                    if qs.get("uddg"):
                        target_url = unquote(qs["uddg"][0])
                if not target_url.startswith("http"):
                    continue

                parsed = urlparse(target_url)
                domain = parsed.netloc.lower().removeprefix("www.")
                if not domain or domain in seen_domains:
                    continue
                if any(sd in domain for sd in skip_domains):
                    continue
                seen_domains.add(domain)

                title_text = a.get_text(" ", strip=True)
                snippet_el = res.select_one(".result__snippet")
                snippet = snippet_el.get_text(" ", strip=True) if snippet_el else ""
                business_name = re.split(r"\s*[\|\-–—:]\s*", title_text)[0].strip() or domain

                leads.append({
                    "business_name": business_name[:180],
                    "email": "",
                    "phone": "",
                    "website": f"{parsed.scheme}://{parsed.netloc}",
                    "address": "",
                    "city": location,
                    "category": niche,
                    "rating": None,
                    "review_count": None,
                    "website_summary": snippet[:400],
                    "source": "web_crawler",
                })
                if len(leads) >= limit:
                    break
    except Exception:
        pass
    return leads


async def _scrape_via_osm(niche: str, location: str, limit: int) -> List[Dict[str, Any]]:
    """Zero-cost real local business discovery via OpenStreetMap Nominatim."""
    url = "https://nominatim.openstreetmap.org/search"
    headers = {"User-Agent": "RelayLeadEngine/1.0 (contact@relayops.local)"}
    params = {
        "q": f"{niche} {location}",
        "format": "json",
        "addressdetails": 1,
        "extratags": 1,
        "limit": min(max(limit, 5), 35),
    }
    leads: List[Dict[str, Any]] = []
    try:
        async with httpx.AsyncClient(timeout=18.0, headers=headers) as client:
            resp = await client.get(url, params=params)
            if resp.status_code != 200:
                return []
            data = resp.json()
            for item in data:
                name = (item.get("name") or "").strip()
                if not name:
                    continue
                extra = item.get("extratags") or {}
                website = (extra.get("website") or extra.get("contact:website") or extra.get("url") or "").strip()
                phone = (extra.get("phone") or extra.get("contact:phone") or "").strip()
                email = _clean_email(extra.get("email") or extra.get("contact:email") or "") or ""
                leads.append({
                    "business_name": name[:180],
                    "email": email,
                    "phone": phone,
                    "website": website,
                    "address": (item.get("display_name") or "")[:300],
                    "city": location,
                    "category": niche,
                    "rating": None,
                    "review_count": None,
                    "source": "osm_crawler",
                })
                if len(leads) >= limit:
                    break
    except Exception:
        pass
    return leads


async def discover_and_enrich_leads(
    niche: str,
    location: str,
    limit: int = 15,
    apify_token_override: str = "",
) -> Dict[str, Any]:
    """
    Real multi-source lead extraction + concurrent website email crawling.
    Uses Apify Google Maps first when token is active; falls back smoothly to
    zero-cost web & OpenStreetMap crawlers so it always yields real businesses.
    """
    token = (apify_token_override or settings.APIFY_API_TOKEN or "").strip()
    raw_leads: List[Dict[str, Any]] = []
    provider_used = ""
    warnings: List[str] = []

    if token:
        try:
            raw_leads = await _scrape_via_apify(niche, location, limit, token)
            if raw_leads:
                provider_used = "Apify Google Maps"
        except Exception as exc:
            warnings.append(f"Apify unavailable ({str(exc)[:100]}); switched to free web crawler.")

    if not raw_leads:
        ddg_leads, osm_leads = await asyncio.gather(
            _scrape_via_duckduckgo(niche, location, limit),
            _scrape_via_osm(niche, location, max(5, limit // 2)),
        )
        seen_names = set()
        for item in ddg_leads + osm_leads:
            key = item["business_name"].lower().strip()
            if key and key not in seen_names:
                seen_names.add(key)
                raw_leads.append(item)
        raw_leads = raw_leads[:limit]
        provider_used = "Free Web + OSM Crawler"

    # Concurrently enrich websites for real emails & page context
    sem = asyncio.Semaphore(6)

    async def _enrich_one(lead: Dict[str, Any]) -> Dict[str, Any]:
        if not lead.get("website"):
            return lead
        async with sem:
            enriched = await enrich_website_contact(lead["website"])
            if not lead.get("email") and enriched.get("email"):
                lead["email"] = enriched["email"]
            if not lead.get("phone") and enriched.get("phone"):
                lead["phone"] = enriched["phone"]
            if enriched.get("website_summary"):
                lead["website_summary"] = enriched["website_summary"]
        return lead

    enriched_leads = await asyncio.gather(*[_enrich_one(l) for l in raw_leads])
    return {
        "leads": enriched_leads,
        "provider": provider_used or "Free Web Crawler",
        "warnings": warnings,
    }
