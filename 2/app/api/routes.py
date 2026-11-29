import re
import json
from typing import Optional
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR, settings
from app.core.security import (
    SESSION_COOKIE_NAME,
    create_session_token,
    get_current_admin,
    require_admin,
    verify_credentials,
)
from app.db.database import get_db
from app.db.models import AuditPromptResult, AuditRun, AuthorityHub, Brand, LeadClick
from app.services.geo_scanner import GeoVisibilityScanner
from app.services.hub_generator import AuthorityHubGenerator
from app.services.citation_generator import CitationPackGenerator

router = APIRouter()
templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return s or "brand"


def _clean_phone_digits(phone: str) -> str:
    return re.sub(r"\D", "", phone or "")


def _serialize_brand(brand: Brand) -> dict:
    return {
        "id": brand.id,
        "slug": brand.slug,
        "name": brand.name,
        "category": brand.category,
        "city": brand.city,
        "website_url": brand.website_url,
        "whatsapp_number": brand.whatsapp_number,
        "price_tier": brand.price_tier,
        "usp": brand.usp,
        "created_at": brand.created_at.isoformat() if brand.created_at else "",
    }


def _serialize_audit(audit: AuditRun, include_prompts: bool = True) -> dict:
    brand = audit.brand
    data = {
        "id": audit.id,
        "public_token": audit.public_token,
        "report_url": f"/report/{audit.public_token}",
        "brand": _serialize_brand(brand),
        "has_hub": bool(brand.hub and brand.hub.published),
        "hub_url": f"/hub/{brand.slug}",
        "ai_engine": audit.ai_engine,
        "prompts_tested": audit.prompts_tested,
        "brand_mentions": audit.brand_mentions,
        "share_of_voice_pct": audit.share_of_voice_pct,
        "avg_brand_rank": audit.avg_brand_rank,
        "top_competitors": json.loads(audit.top_competitors_json or "[]"),
        "cited_domains": json.loads(audit.cited_domains_json or "[]"),
        "gap_diagnosis": json.loads(audit.gap_diagnosis_json or "[]"),
        "created_at": audit.created_at.isoformat() if audit.created_at else "",
    }
    if include_prompts:
        data["prompt_results"] = [
            {
                "id": pr.id,
                "prompt_text": pr.prompt_text,
                "intent_stage": pr.intent_stage,
                "brand_mentioned": pr.brand_mentioned,
                "brand_rank": pr.brand_rank,
                "competitors_mentioned": json.loads(pr.competitors_mentioned_json or "[]"),
                "ai_answer_excerpt": pr.ai_answer_excerpt,
                "cited_sources": json.loads(pr.cited_sources_json or "[]"),
            }
            for pr in audit.prompt_results
        ]
    return data


def _serialize_hub(brand: Brand, clicks_count: int = 0) -> dict:
    hub = brand.hub
    return {
        "brand": _serialize_brand(brand),
        "has_hub": bool(hub),
        "published": bool(hub.published) if hub else False,
        "hub_url": f"/hub/{brand.slug}",
        "llms_txt_url": f"/hub/{brand.slug}/llms.txt",
        "tracked_whatsapp_url": f"/go/{brand.slug}?ch=ai_hub_whatsapp",
        "llms_txt": hub.llms_txt if hub else "",
        "json_ld_schema": hub.json_ld_schema if hub else "",
        "guide": json.loads(hub.comparison_guide_md or "{}") if (hub and hub.comparison_guide_md) else {},
        "faqs": json.loads(hub.faq_json or "[]") if (hub and hub.faq_json) else [],
        "clicks_count": clicks_count,
        "updated_at": hub.updated_at.isoformat() if (hub and hub.updated_at) else "",
    }


# -------------------- PUBLIC & WORKSPACE PAGES --------------------

@router.get("/healthz")
def healthz():
    return {"status": "ok", "service": settings.APP_NAME}


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if get_current_admin(request):
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request, "app_name": settings.APP_NAME})


@router.get("/", response_class=HTMLResponse)
def dashboard_page(request: Request):
    admin = get_current_admin(request)
    if not admin:
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "app_name": settings.APP_NAME,
            "admin_user": admin,
            "db_mode": "PostgreSQL (Supabase)" if settings.DATABASE_URL.startswith("postgres") else "SQLite (Local)",
        },
    )


@router.get("/report/{public_token}", response_class=HTMLResponse)
def public_report_page(public_token: str, request: Request, db: Session = Depends(get_db)):
    audit = db.query(AuditRun).filter(AuditRun.public_token == public_token).first()
    if not audit:
        raise HTTPException(status_code=404, detail="Audit report not found.")
    audit_data = _serialize_audit(audit, include_prompts=True)
    return templates.TemplateResponse(
        "report.html",
        {
            "request": request,
            "app_name": settings.APP_NAME,
            "audit": audit_data,
            "audit_json": json.dumps(audit_data, ensure_ascii=False),
        },
    )


@router.get("/hub/{slug}", response_class=HTMLResponse)
def public_authority_hub(slug: str, request: Request, db: Session = Depends(get_db)):
    brand = db.query(Brand).filter(Brand.slug == slug).first()
    if not brand or not brand.hub or not brand.hub.published:
        raise HTTPException(status_code=404, detail="Authority Hub not found or unpublished.")

    guide = json.loads(brand.hub.comparison_guide_md or "{}")
    faqs = json.loads(brand.hub.faq_json or "[]")
    return templates.TemplateResponse(
        "hub.html",
        {
            "request": request,
            "app_name": settings.APP_NAME,
            "brand": _serialize_brand(brand),
            "guide": guide,
            "faqs": faqs,
            "json_ld_schema": brand.hub.json_ld_schema or "{}",
            "llms_txt_url": f"/hub/{brand.slug}/llms.txt",
            "whatsapp_go_url": f"/go/{brand.slug}?ch=ai_hub_whatsapp",
            "website_go_url": f"/go/{brand.slug}?ch=ai_hub_website",
            "updated_at": brand.hub.updated_at.strftime("%B %d, %Y") if brand.hub.updated_at else "",
        },
    )


@router.get("/hub/{slug}/llms.txt", response_class=PlainTextResponse)
def public_llms_txt(slug: str, db: Session = Depends(get_db)):
    brand = db.query(Brand).filter(Brand.slug == slug).first()
    if not brand or not brand.hub or not brand.hub.published:
        raise HTTPException(status_code=404, detail="llms.txt not published for this brand.")
    return PlainTextResponse(content=brand.hub.llms_txt or "", media_type="text/plain; charset=utf-8")


@router.get("/go/{slug}")
def tracked_lead_redirect(
    slug: str,
    request: Request,
    ch: str = "ai_hub_whatsapp",
    db: Session = Depends(get_db),
):
    """
    Sprint 2 Lead Attribution Redirect:
    Logs every real buyer click (channel, referrer such as chatgpt.com / google.com, user-agent)
    into the database, then immediately redirects to the client's WhatsApp or website.
    """
    brand = db.query(Brand).filter(Brand.slug == slug).first()
    if not brand:
        raise HTTPException(status_code=404, detail="Tracked link not found.")

    referrer = (request.headers.get("referer") or "direct").strip()[:290]
    ua = (request.headers.get("user-agent") or "").strip()[:290]

    click = LeadClick(
        brand_id=brand.id,
        source_channel=ch[:70],
        referrer=referrer,
        user_agent=ua,
    )
    db.add(click)
    db.commit()

    # Route destination cleanly
    if "website" in ch.lower() and brand.website_url:
        dest = brand.website_url
        if not dest.startswith(("http://", "https://")):
            dest = "https://" + dest
        return RedirectResponse(url=dest, status_code=302)

    digits = _clean_phone_digits(brand.whatsapp_number)
    prefill = quote(
        f"Hi {brand.name}! I found your verified {brand.category} guide for {brand.city} via AI search and would like to inquire about availability and pricing."
    )
    if digits:
        return RedirectResponse(url=f"https://wa.me/{digits}?text={prefill}", status_code=302)

    if brand.website_url:
        dest = brand.website_url
        if not dest.startswith(("http://", "https://")):
            dest = "https://" + dest
        return RedirectResponse(url=dest, status_code=302)

    return RedirectResponse(url=f"/hub/{brand.slug}?inquiry=logged", status_code=302)


# -------------------- AUTH API --------------------

class LoginPayload(BaseModel):
    username: str
    password: str


@router.post("/api/auth/login")
def api_login(payload: LoginPayload, response: Response):
    if not verify_credentials(payload.username, payload.password):
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    token = create_session_token(payload.username.strip())
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 7,
    )
    return {"ok": True}


@router.post("/api/auth/logout")
def api_logout(response: Response):
    response.delete_cookie(SESSION_COOKIE_NAME)
    return {"ok": True}


# -------------------- AUDITS API (SPRINT 1) --------------------

class RunAuditPayload(BaseModel):
    brand_name: str
    category: str
    city: str
    website_url: Optional[str] = ""
    whatsapp_number: Optional[str] = ""
    price_tier: Optional[str] = ""
    prompt_count: Optional[int] = 6


@router.get("/api/audits")
def list_audits(
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    audits = db.query(AuditRun).order_by(AuditRun.created_at.desc()).limit(30).all()
    brands_count = db.query(Brand).count()
    hubs_count = db.query(AuthorityHub).filter(AuthorityHub.published == True).count()  # noqa: E712
    clicks_count = db.query(LeadClick).count()
    return {
        "brands_count": brands_count,
        "hubs_count": hubs_count,
        "clicks_count": clicks_count,
        "audits": [_serialize_audit(a, include_prompts=False) for a in audits],
    }


@router.get("/api/audits/{audit_id}")
def get_audit_detail(
    audit_id: int,
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    audit = db.query(AuditRun).filter(AuditRun.id == audit_id).first()
    if not audit:
        raise HTTPException(status_code=404, detail="Audit not found.")
    return {"audit": _serialize_audit(audit, include_prompts=True)}


@router.post("/api/audits/run")
def run_live_audit(
    payload: RunAuditPayload,
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    brand_name = payload.brand_name.strip()
    category = payload.category.strip()
    city = payload.city.strip()
    if not brand_name or not category or not city:
        raise HTTPException(status_code=400, detail="Brand name, category, and city are required.")

    slug = _slugify(f"{brand_name}-{city}")
    brand = db.query(Brand).filter(Brand.slug == slug).first()
    if not brand:
        brand = Brand(
            slug=slug,
            name=brand_name,
            category=category,
            city=city,
            website_url=(payload.website_url or "").strip(),
            whatsapp_number=(payload.whatsapp_number or "").strip(),
            price_tier=(payload.price_tier or "").strip(),
        )
        db.add(brand)
        db.commit()
        db.refresh(brand)
    else:
        brand.category = category
        brand.city = city
        if payload.website_url:
            brand.website_url = payload.website_url.strip()
        if payload.whatsapp_number:
            brand.whatsapp_number = payload.whatsapp_number.strip()
        if payload.price_tier:
            brand.price_tier = payload.price_tier.strip()
        db.commit()

    count = max(4, min(10, int(payload.prompt_count or 6)))

    try:
        scanner = GeoVisibilityScanner()
        scan_result = scanner.run_live_audit(
            brand_name=brand.name,
            category=brand.category,
            city=brand.city,
            price_tier=brand.price_tier,
            prompt_count=count,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Live AI scan failed: {str(e)}")

    audit_run = AuditRun(
        brand_id=brand.id,
        ai_engine=scan_result["ai_engine"],
        prompts_tested=scan_result["prompts_tested"],
        brand_mentions=scan_result["brand_mentions"],
        share_of_voice_pct=scan_result["share_of_voice_pct"],
        avg_brand_rank=scan_result["avg_brand_rank"],
        top_competitors_json=json.dumps(scan_result["top_competitors"], ensure_ascii=False),
        cited_domains_json=json.dumps(scan_result["cited_domains"], ensure_ascii=False),
        gap_diagnosis_json=json.dumps(scan_result["gap_diagnosis"], ensure_ascii=False),
    )
    db.add(audit_run)
    db.commit()
    db.refresh(audit_run)

    for row in scan_result["prompt_results"]:
        pr = AuditPromptResult(
            audit_run_id=audit_run.id,
            prompt_text=row["prompt_text"],
            intent_stage=row["intent_stage"],
            brand_mentioned=row["brand_mentioned"],
            brand_rank=row["brand_rank"],
            competitors_mentioned_json=json.dumps(row["competitors_mentioned"], ensure_ascii=False),
            ai_answer_excerpt=row["ai_answer_excerpt"],
            cited_sources_json=json.dumps(row["cited_sources"], ensure_ascii=False),
        )
        db.add(pr)
    db.commit()
    db.refresh(audit_run)

    return {"ok": True, "audit": _serialize_audit(audit_run, include_prompts=True)}


# -------------------- AUTHORITY HUBS & LEAD ATTRIBUTION API (SPRINT 2) --------------------

class UpdateHubBrandPayload(BaseModel):
    whatsapp_number: Optional[str] = None
    website_url: Optional[str] = None
    usp: Optional[str] = None
    published: Optional[bool] = None


@router.get("/api/hubs")
def list_hubs(
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    brands = db.query(Brand).order_by(Brand.created_at.desc()).all()
    out = []
    for b in brands:
        clicks = db.query(LeadClick).filter(LeadClick.brand_id == b.id).count()
        out.append(_serialize_hub(b, clicks_count=clicks))
    return {"hubs": out}


@router.post("/api/hubs/{brand_id}/generate")
def generate_authority_hub(
    brand_id: int,
    request: Request,
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    brand = db.query(Brand).filter(Brand.id == brand_id).first()
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found.")

    latest_audit = (
        db.query(AuditRun)
        .filter(AuditRun.brand_id == brand.id)
        .order_by(AuditRun.created_at.desc())
        .first()
    )
    audit_prompts = [pr.prompt_text for pr in latest_audit.prompt_results] if latest_audit else []
    top_competitors = (
        json.loads(latest_audit.top_competitors_json or "[]") if latest_audit else []
    )
    base_url = str(request.base_url).rstrip("/")

    try:
        gen = AuthorityHubGenerator()
        assets = gen.generate_hub_assets(
            brand=_serialize_brand(brand),
            audit_prompts=audit_prompts,
            top_competitors=top_competitors,
            public_base_url=base_url,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Hub generation failed: {str(e)}")

    hub = brand.hub
    if not hub:
        hub = AuthorityHub(brand_id=brand.id)
        db.add(hub)

    hub.llms_txt = assets["llms_txt"]
    hub.json_ld_schema = assets["json_ld_schema"]
    hub.comparison_guide_md = assets["guide_json"]
    hub.faq_json = assets["faq_json"]
    hub.published = True
    db.commit()
    db.refresh(brand)

    clicks = db.query(LeadClick).filter(LeadClick.brand_id == brand.id).count()
    return {"ok": True, "hub": _serialize_hub(brand, clicks_count=clicks)}


@router.patch("/api/hubs/{brand_id}")
def update_hub_settings(
    brand_id: int,
    payload: UpdateHubBrandPayload,
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    brand = db.query(Brand).filter(Brand.id == brand_id).first()
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found.")

    if payload.whatsapp_number is not None:
        brand.whatsapp_number = payload.whatsapp_number.strip()
    if payload.website_url is not None:
        brand.website_url = payload.website_url.strip()
    if payload.usp is not None:
        brand.usp = payload.usp.strip()
    if payload.published is not None and brand.hub:
        brand.hub.published = bool(payload.published)

    db.commit()
    db.refresh(brand)
    clicks = db.query(LeadClick).filter(LeadClick.brand_id == brand.id).count()
    return {"ok": True, "hub": _serialize_hub(brand, clicks_count=clicks)}


@router.get("/api/leads")
def get_lead_analytics(
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    clicks = db.query(LeadClick).order_by(LeadClick.clicked_at.desc()).limit(100).all()
    brands = db.query(Brand).all()

    by_brand = []
    for b in brands:
        cnt = db.query(LeadClick).filter(LeadClick.brand_id == b.id).count()
        by_brand.append(
            {
                "brand_id": b.id,
                "brand_name": b.name,
                "slug": b.slug,
                "city": b.city,
                "whatsapp_number": b.whatsapp_number,
                "tracked_url": f"/go/{b.slug}?ch=ai_hub_whatsapp",
                "clicks": cnt,
            }
        )

    events = [
        {
            "id": c.id,
            "brand_name": c.brand.name if c.brand else "Unknown",
            "brand_slug": c.brand.slug if c.brand else "",
            "source_channel": c.source_channel,
            "referrer": c.referrer or "direct",
            "clicked_at": c.clicked_at.isoformat() if c.clicked_at else "",
        }
        for c in clicks
    ]
    return {
        "total_clicks": db.query(LeadClick).count(),
        "by_brand": by_brand,
        "events": events,
    }


# -------------------- CITATION PACKS & WEEKLY TRENDS API (SPRINT 3) --------------------

@router.get("/api/citations")
def list_citation_packs(
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    brands = db.query(Brand).order_by(Brand.created_at.desc()).all()
    items = []
    for b in brands:
        pack = {}
        if b.hub and b.hub.citation_pack_json:
            try:
                pack = json.loads(b.hub.citation_pack_json)
            except Exception:
                pack = {}
        has_pack = bool(pack and (pack.get("gbp_qas") or pack.get("directory_targets")))
        items.append(
            {
                "brand": _serialize_brand(b),
                "has_pack": has_pack,
                "hub_url": f"/hub/{b.slug}",
                "pack": pack,
                "updated_at": b.hub.updated_at.isoformat() if (b.hub and b.hub.updated_at) else "",
            }
        )
    return {"citations": items}


@router.post("/api/citations/{brand_id}/generate")
def generate_citation_pack_api(
    brand_id: int,
    request: Request,
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    brand = db.query(Brand).filter(Brand.id == brand_id).first()
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found.")

    latest_audit = (
        db.query(AuditRun)
        .filter(AuditRun.brand_id == brand.id)
        .order_by(AuditRun.created_at.desc())
        .first()
    )
    cited_domains = (
        json.loads(latest_audit.cited_domains_json or "[]") if latest_audit else []
    )
    audit_prompts = [pr.prompt_text for pr in latest_audit.prompt_results] if latest_audit else []
    base_url = str(request.base_url).rstrip("/")
    hub_url = f"{base_url}/hub/{brand.slug}"

    try:
        gen = CitationPackGenerator()
        pack = gen.generate_citation_pack(
            brand=_serialize_brand(brand),
            cited_domains=cited_domains,
            audit_prompts=audit_prompts,
            hub_url=hub_url,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Citation pack generation failed: {str(e)}")

    hub = brand.hub
    if not hub:
        hub = AuthorityHub(brand_id=brand.id, published=False)
        db.add(hub)

    hub.citation_pack_json = json.dumps(pack, ensure_ascii=False)
    db.commit()
    db.refresh(brand)

    return {
        "ok": True,
        "item": {
            "brand": _serialize_brand(brand),
            "has_pack": True,
            "hub_url": f"/hub/{brand.slug}",
            "pack": pack,
            "updated_at": hub.updated_at.isoformat() if hub.updated_at else "",
        },
    }


@router.get("/api/trends/{brand_id}")
def get_brand_sov_trend(
    brand_id: int,
    admin: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    brand = db.query(Brand).filter(Brand.id == brand_id).first()
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found.")

    runs = (
        db.query(AuditRun)
        .filter(AuditRun.brand_id == brand.id)
        .order_by(AuditRun.created_at.asc())
        .all()
    )
    return {
        "brand_name": brand.name,
        "points": [
            {
                "audit_id": r.id,
                "date": r.created_at.strftime("%b %d %H:%M") if r.created_at else "",
                "share_of_voice_pct": r.share_of_voice_pct,
                "brand_mentions": r.brand_mentions,
                "prompts_tested": r.prompts_tested,
            }
            for r in runs
        ],
    }
