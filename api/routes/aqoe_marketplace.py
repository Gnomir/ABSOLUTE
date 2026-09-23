"""
AQOE Marketplace — Phase B: Partner Solution Listings

Third-party developers submit solutions built on AQOE SDKs.
Platform tracks installs/purchases and distributes revenue:
  70% → partner  |  30% → AQOE Platform

Endpoints (public):
  GET  /aqoe-marketplace/solutions              — approved solution catalog
  GET  /aqoe-marketplace/solutions/{sol_id}     — single solution detail
  GET  /aqoe-marketplace/categories             — category list + counts
  GET  /aqoe-marketplace/featured               — up to 5 featured solutions
  GET  /aqoe-marketplace/stats                  — global marketplace metrics

Endpoints (JWT auth — solution owner):
  POST /aqoe-marketplace/solutions              — submit new listing (auto-approve if score ≥80)
  POST /aqoe-marketplace/solutions/score        — preview quality score without submitting
  PUT  /aqoe-marketplace/solutions/{sol_id}     — update own listing
  DELETE /aqoe-marketplace/solutions/{sol_id}   — withdraw own listing

Endpoints (JWT auth — any partner):
  POST /aqoe-marketplace/solutions/{sol_id}/install  — record install/purchase event
  GET  /aqoe-marketplace/partners/dashboard          — partner revenue summary
  GET  /aqoe-marketplace/partners/analytics          — per-solution analytics
  POST /aqoe-marketplace/partners/payout             — request payout (min $50)

Endpoints (admin role):
  GET  /aqoe-marketplace/admin/pending          — solutions awaiting review
  POST /aqoe-marketplace/admin/review/{sol_id}  — approve / reject / feature

Author: Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import hashlib
import logging
import time
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from api.middleware.jwt_auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter()

# ── Constants ─────────────────────────────────────────────────────────────────

_PARTNER_SHARE_PCT: float = 70.0
_PLATFORM_SHARE_PCT: float = 30.0
_PAYOUT_THRESHOLD_USD: float = 50.0
_SOLUTIONS_MAX = 10_000
_INSTALL_EVENTS_MAX = 100_000
_PAYOUT_REQUESTS_MAX = 5_000

_VALID_CATEGORIES = frozenset({
    "pharma", "logistics", "finance", "defense", "energy",
    "government", "research", "education", "other",
})

_VALID_SDK_LANGS = frozenset({
    "python", "javascript", "typescript", "go", "java", "kotlin",
    "rust", "r", "julia", "cpp", "csharp", "swift", "dart",
    "scala", "php", "ruby", "matlab", "bash", "lua", "other",
})

_VALID_PRICING_MODELS = frozenset({"free", "one_time", "subscription", "usage_based"})

_VALID_STATUSES = frozenset({"draft", "pending_review", "approved", "featured", "rejected"})

_AUTO_APPROVE_THRESHOLD = 80   # quality score ≥ 80 → instant approval, no admin review

# ── In-memory stores (FIFO-bounded, air-gap safe, no external deps) ───────────

_solutions: OrderedDict[str, dict] = OrderedDict()
_install_events: OrderedDict[str, dict] = OrderedDict()
_payout_requests: OrderedDict[str, dict] = OrderedDict()


def _fifo_set(store: OrderedDict, max_size: int, key: str, val: dict) -> None:
    if key in store:
        del store[key]
    if len(store) >= max_size:
        store.popitem(last=False)
    store[key] = val


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _solution_public_view(sol: dict) -> dict:
    """Strip private fields from a solution record."""
    return {k: v for k, v in sol.items() if k not in ("_installs_raw",)}


# ── Pydantic models ───────────────────────────────────────────────────────────

class SolutionSubmitRequest(BaseModel):
    name: str = Field(..., min_length=3, max_length=80)
    tagline: str = Field(..., min_length=10, max_length=120)
    description: str = Field(..., min_length=30, max_length=2000)
    category: str = Field(...)
    sdk_languages: List[str] = Field(..., min_length=1, max_length=5)
    pricing_model: str = Field(...)
    price_usd: float = Field(0.0, ge=0.0, le=9_999.0)
    demo_url: Optional[str] = Field(None, max_length=256)
    repo_url: Optional[str] = Field(None, max_length=256)
    tags: List[str] = Field(default_factory=list, max_length=10)

    @field_validator("category")
    @classmethod
    def _val_category(cls, v: str) -> str:
        if v not in _VALID_CATEGORIES:
            raise ValueError(f"category має бути одним з: {sorted(_VALID_CATEGORIES)}")
        return v

    @field_validator("sdk_languages", mode="before")
    @classmethod
    def _val_langs(cls, v: list) -> list:
        bad = [l for l in v if l not in _VALID_SDK_LANGS]
        if bad:
            raise ValueError(f"Невідомі sdk_languages: {bad}")
        return v

    @field_validator("pricing_model")
    @classmethod
    def _val_pricing(cls, v: str) -> str:
        if v not in _VALID_PRICING_MODELS:
            raise ValueError(f"pricing_model має бути одним з: {sorted(_VALID_PRICING_MODELS)}")
        return v

    @field_validator("price_usd")
    @classmethod
    def _val_price(cls, v: float, info: Any) -> float:
        return v


class SolutionUpdateRequest(BaseModel):
    tagline: Optional[str] = Field(None, min_length=10, max_length=120)
    description: Optional[str] = Field(None, min_length=30, max_length=2000)
    pricing_model: Optional[str] = None
    price_usd: Optional[float] = Field(None, ge=0.0, le=9_999.0)
    demo_url: Optional[str] = Field(None, max_length=256)
    repo_url: Optional[str] = Field(None, max_length=256)
    tags: Optional[List[str]] = None


class InstallRequest(BaseModel):
    amount_usd: float = Field(0.0, ge=0.0, le=9_999.0)
    buyer_note: Optional[str] = Field(None, max_length=256)


class PayoutRequest(BaseModel):
    requested_usd: Optional[float] = Field(None, gt=0.0)
    payout_method: str = Field("stripe", description="stripe | bank | crypto")


class AdminReviewRequest(BaseModel):
    decision: str = Field(...)
    reason: Optional[str] = Field(None, max_length=500)

    @field_validator("decision")
    @classmethod
    def _val_decision(cls, v: str) -> str:
        if v not in ("approve", "reject", "feature"):
            raise ValueError("decision має бути 'approve', 'reject' або 'feature'")
        return v


# ── Helpers ───────────────────────────────────────────────────────────────────

def _partner_stats(partner_id: str) -> dict:
    """Aggregate revenue/install stats for a partner across all their solutions."""
    partner_solutions = [s for s in _solutions.values() if s["partner_id"] == partner_id]
    sol_ids = {s["solution_id"] for s in partner_solutions}
    events = [e for e in _install_events.values() if e["solution_id"] in sol_ids]
    total_installs = len(events)
    total_revenue = sum(e["amount_usd"] for e in events)
    partner_earned = total_revenue * (_PARTNER_SHARE_PCT / 100.0)

    paid_out = sum(
        p["requested_usd"]
        for p in _payout_requests.values()
        if p["partner_id"] == partner_id and p["status"] == "paid"
    )
    pending_payout = max(0.0, round(partner_earned - paid_out, 2))
    pending_requests = [
        p for p in _payout_requests.values()
        if p["partner_id"] == partner_id and p["status"] == "pending"
    ]
    return {
        "partner_id": partner_id,
        "total_solutions": len(partner_solutions),
        "approved_solutions": sum(
            1 for s in partner_solutions if s["status"] in ("approved", "featured")
        ),
        "total_installs": total_installs,
        "total_revenue_usd": round(total_revenue, 2),
        "partner_earned_usd": round(partner_earned, 2),
        "platform_earned_usd": round(total_revenue - partner_earned, 2),
        "paid_out_usd": round(paid_out, 2),
        "pending_payout_usd": pending_payout,
        "pending_payout_requests": len(pending_requests),
        "revenue_share_pct": _PARTNER_SHARE_PCT,
        "payout_threshold_usd": _PAYOUT_THRESHOLD_USD,
        "can_request_payout": pending_payout >= _PAYOUT_THRESHOLD_USD,
    }


def _quality_tier(score: int) -> str:
    if score >= 80: return "excellent"
    if score >= 60: return "good"
    if score >= 40: return "fair"
    return "needs_improvement"


def _quality_score(data: dict) -> dict:
    """Score a solution submission 0–100. Used at submit time and by the preview endpoint."""
    score = 0
    breakdown: Dict[str, int] = {}
    suggestions: List[str] = []

    # name — max 8: word richness
    name_words = len((data.get("name") or "").split())
    if name_words >= 3:
        pts = 8
    elif name_words >= 2:
        pts = 5
    elif name_words >= 1:
        pts = 2
    else:
        pts = 0
        suggestions.append("Add a descriptive multi-word name (3+ words = full marks).")
    breakdown["name"] = pts
    score += pts

    # tagline — max 15: length signals effort
    tagline_len = len((data.get("tagline") or "").strip())
    if tagline_len >= 40:
        pts = 15
    elif tagline_len >= 20:
        pts = 10
    elif tagline_len >= 10:
        pts = 5
    else:
        pts = 0
        suggestions.append("Write a tagline of at least 40 characters for full marks.")
    breakdown["tagline"] = pts
    score += pts

    # description — max 20: depth
    desc_len = len((data.get("description") or "").strip())
    if desc_len >= 500:
        pts = 20
    elif desc_len >= 300:
        pts = 15
    elif desc_len >= 100:
        pts = 10
    elif desc_len >= 50:
        pts = 5
    else:
        pts = 0
        suggestions.append("Expand description to 500+ characters for full marks.")
    breakdown["description"] = pts
    score += pts

    # tags — max 15: discoverability
    n_tags = len(data.get("tags") or [])
    if n_tags >= 5:
        pts = 15
    elif n_tags >= 3:
        pts = 10
    elif n_tags >= 1:
        pts = 5
    else:
        pts = 0
        suggestions.append("Add at least 5 tags to maximize discoverability.")
    breakdown["tags"] = pts
    score += pts

    # sdk_languages — max 15: ecosystem breadth
    n_langs = len(data.get("sdk_languages") or [])
    if n_langs >= 3:
        pts = 15
    elif n_langs >= 2:
        pts = 10
    elif n_langs >= 1:
        pts = 5
    else:
        pts = 0
        suggestions.append("Support 3+ SDK languages for full marks.")
    breakdown["sdk_languages"] = pts
    score += pts

    # category — max 5: specificity
    cat = data.get("category") or ""
    if cat and cat != "other":
        pts = 5
    elif cat == "other":
        pts = 2
        suggestions.append("Choose a specific category instead of 'other' for full marks.")
    else:
        pts = 0
    breakdown["category"] = pts
    score += pts

    # pricing — max 7: clarity
    pm = data.get("pricing_model") or ""
    price = float(data.get("price_usd") or 0)
    if pm in ("free", "usage_based"):
        pts = 7
    elif pm in ("subscription", "one_time") and price > 0:
        pts = 7
    elif pm in ("subscription", "one_time"):
        pts = 3
        suggestions.append("Set a price_usd > 0 for paid pricing models.")
    else:
        pts = 0
    breakdown["pricing"] = pts
    score += pts

    # demo_url — max 10: proof of concept
    demo = (data.get("demo_url") or "").strip()
    if demo.startswith("http"):
        pts = 10
    else:
        pts = 0
        suggestions.append("Provide a demo_url starting with 'http' for +10 points.")
    breakdown["demo_url"] = pts
    score += pts

    # repo_url — max 5: transparency
    repo = (data.get("repo_url") or "").strip()
    if repo.startswith("http"):
        pts = 5
    else:
        pts = 0
        suggestions.append("Provide a repo_url starting with 'http' for +5 points.")
    breakdown["repo_url"] = pts
    score += pts

    total = min(100, score)
    return {
        "total_score": total,
        "breakdown": breakdown,
        "suggestions": suggestions[:5],
        "quality_tier": _quality_tier(total),
        "auto_approved": total >= _AUTO_APPROVE_THRESHOLD,
        "auto_approve_threshold": _AUTO_APPROVE_THRESHOLD,
    }


# ── Public endpoints ──────────────────────────────────────────────────────────

@router.get("/aqoe-marketplace/solutions")
def list_solutions(
    category: Optional[str] = None,
    sdk_language: Optional[str] = None,
    pricing_model: Optional[str] = None,
    name_search: Optional[str] = None,
    sort_by: str = "install_count",
    limit: int = 20,
    offset: int = 0,
):
    """Public catalog — approved + featured solutions only."""
    visible = [
        s for s in _solutions.values()
        if s["status"] in ("approved", "featured")
    ]
    if category:
        visible = [s for s in visible if s["category"] == category]
    if sdk_language:
        visible = [s for s in visible if sdk_language in s["sdk_languages"]]
    if pricing_model:
        visible = [s for s in visible if s["pricing_model"] == pricing_model]
    if name_search:
        q = name_search.lower()
        visible = [s for s in visible if q in s["name"].lower() or q in s["tagline"].lower()]

    reverse = True
    if sort_by == "name":
        visible.sort(key=lambda s: s["name"], reverse=False)
        reverse = False
    elif sort_by == "price_asc":
        visible.sort(key=lambda s: s["price_usd"], reverse=False)
        reverse = False
    elif sort_by == "newest":
        visible.sort(key=lambda s: s["created_at"], reverse=True)
    else:
        visible.sort(key=lambda s: (s["status"] == "featured", s["install_count"]), reverse=True)

    total = len(visible)
    page = visible[offset: offset + limit]
    return {
        "solutions": [_solution_public_view(s) for s in page],
        "total": total,
        "offset": offset,
        "limit": limit,
        "has_more": offset + limit < total,
    }


@router.get("/aqoe-marketplace/solutions/{solution_id}")
def get_solution(solution_id: str):
    sol = _solutions.get(solution_id)
    if not sol or sol["status"] not in ("approved", "featured"):
        raise HTTPException(status_code=404, detail={"error": "SOLUTION_NOT_FOUND"})
    return _solution_public_view(sol)


@router.get("/aqoe-marketplace/categories")
def list_categories():
    counts: Dict[str, int] = {c: 0 for c in sorted(_VALID_CATEGORIES)}
    for s in _solutions.values():
        if s["status"] in ("approved", "featured"):
            counts[s["category"]] = counts.get(s["category"], 0) + 1
    return {
        "categories": [
            {"category": cat, "solution_count": cnt}
            for cat, cnt in counts.items()
        ]
    }


@router.get("/aqoe-marketplace/featured")
def get_featured():
    featured = [
        _solution_public_view(s) for s in _solutions.values()
        if s["status"] == "featured"
    ]
    featured.sort(key=lambda s: s["install_count"], reverse=True)
    return {"featured": featured[:5], "count": len(featured[:5])}


@router.get("/aqoe-marketplace/stats")
def marketplace_stats():
    all_sol = list(_solutions.values())
    approved = [s for s in all_sol if s["status"] in ("approved", "featured")]
    featured = [s for s in all_sol if s["status"] == "featured"]
    all_events = list(_install_events.values())
    total_revenue = sum(e["amount_usd"] for e in all_events)
    partner_earned = round(total_revenue * _PARTNER_SHARE_PCT / 100.0, 2)
    pending_payouts = sum(
        1 for p in _payout_requests.values() if p["status"] == "pending"
    )
    return {
        "approved_solutions": len(approved),
        "featured_solutions": len(featured),
        "total_installs": len(all_events),
        "total_revenue_usd": round(total_revenue, 2),
        "partner_earned_usd": partner_earned,
        "platform_earned_usd": round(total_revenue - partner_earned, 2),
        "payout_requests_pending": pending_payouts,
        "categories_active": len({s["category"] for s in approved}),
        "sdk_languages_covered": len({lang for s in approved for lang in s["sdk_languages"]}),
        "revenue_share_model": f"{_PARTNER_SHARE_PCT:.0f}% partner / {_PLATFORM_SHARE_PCT:.0f}% platform",
        "payout_threshold_usd": _PAYOUT_THRESHOLD_USD,
    }


# ── Partner endpoints (JWT auth) ──────────────────────────────────────────────

@router.post("/aqoe-marketplace/solutions", status_code=201)
def submit_solution(
    body: SolutionSubmitRequest,
    current_user: dict = Depends(get_current_user),
):
    """Submit a new solution listing. Quality score ≥80 triggers instant auto-approval."""
    partner_id = (current_user.get("user_id") or current_user["sub"])
    solution_id = f"sol_{uuid.uuid4().hex[:16]}"
    now = _now_iso()

    quality = _quality_score(body.model_dump())
    status = "approved" if quality["auto_approved"] else "pending_review"

    sol = {
        "solution_id": solution_id,
        "partner_id": partner_id,
        "name": body.name,
        "tagline": body.tagline,
        "description": body.description,
        "category": body.category,
        "sdk_languages": body.sdk_languages,
        "pricing_model": body.pricing_model,
        "price_usd": body.price_usd,
        "demo_url": body.demo_url,
        "repo_url": body.repo_url,
        "tags": body.tags[:10],
        "status": status,
        "quality_score": quality["total_score"],
        "quality_tier": quality["quality_tier"],
        "install_count": 0,
        "rating": 0.0,
        "revenue_generated_usd": 0.0,
        "created_at": now,
        "updated_at": now,
    }
    _fifo_set(_solutions, _SOLUTIONS_MAX, solution_id, sol)

    if quality["auto_approved"]:
        message = (
            f"Solution auto-approved (quality score {quality['total_score']}/100). "
            "Live in marketplace immediately."
        )
    else:
        message = (
            f"Solution submitted for review (quality score {quality['total_score']}/100). "
            "Approval typically takes 1–3 business days."
        )

    return {
        "solution_id": solution_id,
        "status": status,
        "quality_score": quality["total_score"],
        "quality_tier": quality["quality_tier"],
        "auto_approved": quality["auto_approved"],
        "suggestions": quality["suggestions"],
        "message": message,
        "created_at": now,
    }


@router.put("/aqoe-marketplace/solutions/{solution_id}")
def update_solution(
    solution_id: str,
    body: SolutionUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    sol = _solutions.get(solution_id)
    if not sol:
        raise HTTPException(status_code=404, detail={"error": "SOLUTION_NOT_FOUND"})
    if sol["partner_id"] != (current_user.get("user_id") or current_user["sub"]):
        raise HTTPException(status_code=403, detail={"error": "NOT_YOUR_SOLUTION"})
    if sol["status"] == "rejected":
        raise HTTPException(
            status_code=409,
            detail={"error": "SOLUTION_REJECTED", "message": "Подайте повторно як новий лістинг."},
        )

    updates = body.model_dump(exclude_none=True)
    for field, val in updates.items():
        if field == "tags" and val is not None:
            sol["tags"] = val[:10]
        elif field in sol:
            sol[field] = val

    sol["updated_at"] = _now_iso()
    if sol["status"] == "approved" and updates:
        sol["status"] = "pending_review"

    return {"solution_id": solution_id, "status": sol["status"], "updated_at": sol["updated_at"]}


@router.delete("/aqoe-marketplace/solutions/{solution_id}", status_code=200)
def withdraw_solution(
    solution_id: str,
    current_user: dict = Depends(get_current_user),
):
    sol = _solutions.get(solution_id)
    if not sol:
        raise HTTPException(status_code=404, detail={"error": "SOLUTION_NOT_FOUND"})
    if sol["partner_id"] != (current_user.get("user_id") or current_user["sub"]):
        raise HTTPException(status_code=403, detail={"error": "NOT_YOUR_SOLUTION"})
    if sol["status"] == "featured":
        raise HTTPException(
            status_code=409,
            detail={
                "error": "FEATURED_SOLUTION_LOCKED",
                "message": "Рекомендовані рішення не можна відкликати напряму. "
                           "Спершу зверніться до адміністратора, щоб зняти позначку 'рекомендоване'.",
            },
        )
    del _solutions[solution_id]
    return {"solution_id": solution_id, "withdrawn": True}


@router.post("/aqoe-marketplace/solutions/{solution_id}/install")
def record_install(
    solution_id: str,
    body: InstallRequest,
    current_user: dict = Depends(get_current_user),
):
    """Record an install/purchase event. Automatically credited to partner revenue."""
    sol = _solutions.get(solution_id)
    if not sol or sol["status"] not in ("approved", "featured"):
        raise HTTPException(status_code=404, detail={"error": "SOLUTION_NOT_AVAILABLE"})
    if sol["partner_id"] == (current_user.get("user_id") or current_user["sub"]):
        raise HTTPException(
            status_code=403,
            detail={"error": "SELF_INSTALL_FORBIDDEN",
                    "message": "Власники рішень не можуть реєструвати встановлення у власних лістингах."},
        )

    event_id = f"evt_{uuid.uuid4().hex[:16]}"
    partner_share = round(body.amount_usd * _PARTNER_SHARE_PCT / 100.0, 4)
    platform_share = round(body.amount_usd - partner_share, 4)
    now = _now_iso()

    event = {
        "event_id": event_id,
        "solution_id": solution_id,
        "partner_id": sol["partner_id"],
        "buyer_id": (current_user.get("user_id") or current_user["sub"]),
        "amount_usd": body.amount_usd,
        "partner_share_usd": partner_share,
        "platform_share_usd": platform_share,
        "buyer_note": body.buyer_note,
        "recorded_at": now,
        "integrity_hash": hashlib.sha256(
            f"{event_id}:{solution_id}:{body.amount_usd}:{now}".encode()
        ).hexdigest()[:16],
    }
    _fifo_set(_install_events, _INSTALL_EVENTS_MAX, event_id, event)

    sol["install_count"] += 1
    sol["revenue_generated_usd"] = round(
        sol["revenue_generated_usd"] + body.amount_usd, 4
    )

    return {
        "event_id": event_id,
        "solution_id": solution_id,
        "amount_usd": body.amount_usd,
        "partner_share_usd": partner_share,
        "platform_share_usd": platform_share,
        "install_number": sol["install_count"],
        "recorded_at": now,
    }


@router.get("/aqoe-marketplace/partners/dashboard")
def partner_dashboard(current_user: dict = Depends(get_current_user)):
    """Revenue summary for the authenticated partner."""
    stats = _partner_stats((current_user.get("user_id") or current_user["sub"]))
    my_solutions = [
        _solution_public_view(s)
        for s in _solutions.values()
        if s["partner_id"] == (current_user.get("user_id") or current_user["sub"])
    ]
    return {**stats, "solutions": my_solutions}


@router.get("/aqoe-marketplace/partners/analytics")
def partner_analytics(current_user: dict = Depends(get_current_user)):
    """Per-solution install and revenue breakdown."""
    partner_id = (current_user.get("user_id") or current_user["sub"])
    sol_ids = {
        s["solution_id"]: s["name"]
        for s in _solutions.values()
        if s["partner_id"] == partner_id
    }
    breakdown = []
    for sol_id, sol_name in sol_ids.items():
        events = [e for e in _install_events.values() if e["solution_id"] == sol_id]
        total_rev = sum(e["amount_usd"] for e in events)
        breakdown.append({
            "solution_id": sol_id,
            "solution_name": sol_name,
            "install_count": len(events),
            "total_revenue_usd": round(total_rev, 2),
            "partner_share_usd": round(total_rev * _PARTNER_SHARE_PCT / 100.0, 2),
        })
    breakdown.sort(key=lambda x: x["install_count"], reverse=True)
    return {"analytics": breakdown, "solutions_count": len(breakdown)}


@router.get("/aqoe-marketplace/partners/solutions")
def partner_solutions(current_user: dict = Depends(get_current_user)):
    """Full solution objects for the authenticated partner — all statuses."""
    partner_id = (current_user.get("user_id") or current_user["sub"])
    sols = [s for s in _solutions.values() if s["partner_id"] == partner_id]
    sols.sort(key=lambda s: s["created_at"], reverse=True)
    return {"solutions": sols, "count": len(sols)}


@router.post("/aqoe-marketplace/partners/payout", status_code=201)
def request_payout(
    body: PayoutRequest,
    current_user: dict = Depends(get_current_user),
):
    partner_id = (current_user.get("user_id") or current_user["sub"])
    stats = _partner_stats(partner_id)
    available = stats["pending_payout_usd"]

    if available < _PAYOUT_THRESHOLD_USD:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "BELOW_PAYOUT_THRESHOLD",
                "available_usd": available,
                "threshold_usd": _PAYOUT_THRESHOLD_USD,
                "message": f"Мінімальна виплата — ${_PAYOUT_THRESHOLD_USD:.0f}. "
                           f"У вас доступно ${available:.2f}.",
            },
        )

    requested = min(body.requested_usd or available, available)
    payout_id = f"pay_{uuid.uuid4().hex[:16]}"
    now = _now_iso()

    payout = {
        "payout_id": payout_id,
        "partner_id": partner_id,
        "requested_usd": round(requested, 2),
        "payout_method": body.payout_method,
        "status": "pending",
        "requested_at": now,
        "processed_at": None,
        "integrity_hash": hashlib.sha256(
            f"{payout_id}:{partner_id}:{requested}:{now}".encode()
        ).hexdigest()[:16],
    }
    _fifo_set(_payout_requests, _PAYOUT_REQUESTS_MAX, payout_id, payout)

    return {
        "payout_id": payout_id,
        "requested_usd": round(requested, 2),
        "payout_method": body.payout_method,
        "status": "pending",
        "message": "Payout request submitted. Processing takes 3–5 business days.",
        "requested_at": now,
    }


@router.post("/aqoe-marketplace/solutions/score")
def preview_quality_score(
    body: SolutionSubmitRequest,
    current_user: dict = Depends(get_current_user),
):
    """Preview quality score without submitting. Shows what would happen on real submit."""
    quality = _quality_score(body.model_dump())
    return {
        "quality_score": quality["total_score"],
        "quality_tier": quality["quality_tier"],
        "breakdown": quality["breakdown"],
        "suggestions": quality["suggestions"],
        "auto_approved": quality["auto_approved"],
        "auto_approve_threshold": _AUTO_APPROVE_THRESHOLD,
        "note": "This is a preview — no listing was created.",
    }


# ── Admin endpoints ───────────────────────────────────────────────────────────

@router.get("/aqoe-marketplace/admin/pending")
def admin_pending(current_user: dict = Depends(get_current_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail={"error": "ADMIN_REQUIRED"})
    pending = [s for s in _solutions.values() if s["status"] == "pending_review"]
    pending.sort(key=lambda s: s.get("quality_score", 0), reverse=True)
    return {
        "solutions": pending,
        "count": len(pending),
        "auto_approve_threshold": _AUTO_APPROVE_THRESHOLD,
    }


@router.post("/aqoe-marketplace/admin/review/{solution_id}")
def admin_review(
    solution_id: str,
    body: AdminReviewRequest,
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail={"error": "ADMIN_REQUIRED"})
    sol = _solutions.get(solution_id)
    if not sol:
        raise HTTPException(status_code=404, detail={"error": "SOLUTION_NOT_FOUND"})

    status_map = {"approve": "approved", "reject": "rejected", "feature": "featured"}
    sol["status"] = status_map[body.decision]
    sol["updated_at"] = _now_iso()
    if body.reason:
        sol["review_reason"] = body.reason

    return {
        "solution_id": solution_id,
        "new_status": sol["status"],
        "reviewed_by": (current_user.get("user_id") or current_user["sub"]),
        "reason": body.reason,
        "updated_at": sol["updated_at"],
    }
