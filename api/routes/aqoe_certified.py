"""
AQOE Certified Developer Exam System — Phase B completion.
25-question pool, 20 per exam, ≥80% to pass.
Certificate levels: Associate (80-89%) / Professional (90-94%) / Expert (95-100%).
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import List, Optional
from collections import OrderedDict
import hashlib
import random
from datetime import datetime, timedelta

from api.middleware.jwt_auth import get_current_user

router = APIRouter(tags=["AQOE Certified"])

# ── Constants ──────────────────────────────────────────────────────────────────

_PASSING_SCORE    = 0.80
_QUESTIONS_SHOWN  = 20
_CERT_VALIDITY_YEARS = 2
_MAX_SESSIONS     = 10_000
_MAX_CERTS        = 50_000

# ── In-memory stores ───────────────────────────────────────────────────────────

_exam_sessions: OrderedDict = OrderedDict()   # session_id → session dict
_certificates:  OrderedDict = OrderedDict()   # cert_id    → cert dict
_exam_attempts: dict        = {}              # partner_id → {remaining, total_taken, best_score}

# ── Question bank (25 questions) ───────────────────────────────────────────────

_QUESTIONS = [
    {
        "id": "q01", "topic": "core",
        "text": "What is the computational complexity of the A.B.S.O.L.U.T.E. core formula?",
        "options": ["O(N)", "O(1)", "O(√N)", "O(log N)"],
        "correct": 1,
    },
    {
        "id": "q02", "topic": "core",
        "text": "Which formula is at the heart of A.B.S.O.L.U.T.E.?",
        "options": ["P = sin²(θ)", "P = cos²(2εθ)", "P = tan(θ)", "P = e^(−θ²)"],
        "correct": 1,
    },
    {
        "id": "q03", "topic": "marketplace",
        "text": "What is the revenue split for AQOE Marketplace partners?",
        "options": [
            "50/50 partner/platform", "60/40 partner/platform",
            "70/30 partner/platform", "80/20 partner/platform",
        ],
        "correct": 2,
    },
    {
        "id": "q04", "topic": "marketplace",
        "text": "What is the minimum payout threshold for marketplace partners?",
        "options": ["$10", "$25", "$50", "$100"],
        "correct": 2,
    },
    {
        "id": "q05", "topic": "api",
        "text": "Which HTTP method is used to submit a new solution to the AQOE Marketplace?",
        "options": ["GET", "PUT", "POST", "PATCH"],
        "correct": 2,
    },
    {
        "id": "q06", "topic": "engines",
        "text": "What engine does A.B.S.O.L.U.T.E. use for qubit ranges ≤ 1023?",
        "options": ["WASM SIMD128", "Python fallback", "Rust Native", "GPU CUDA"],
        "correct": 2,
    },
    {
        "id": "q07", "topic": "api",
        "text": "What authentication method does the AQOE API use for partner requests?",
        "options": [
            "API key only", "Basic auth (username/password)",
            "JWT Bearer token", "OAuth 2.0 only",
        ],
        "correct": 2,
    },
    {
        "id": "q08", "topic": "holomisha",
        "text": "What is the computational complexity of holomisha Ψ verification?",
        "options": ["O(1)", "O(N)", "O(√N)", "O(N²)"],
        "correct": 2,
    },
    {
        "id": "q09", "topic": "api",
        "text": "What prefix do AQOE live production API keys use?",
        "options": ["aqoe_key_*", "api_live_*", "key_prod_*", "aqoe_live_*"],
        "correct": 3,
    },
    {
        "id": "q10", "topic": "platform",
        "text": "What percentage of A.B.S.O.L.U.T.E. revenue goes to 'Come Back Alive' Foundation?",
        "options": ["30%", "40%", "50%", "60%"],
        "correct": 3,
    },
    {
        "id": "q11", "topic": "engines",
        "text": "What is the maximum qubit range for the WASM Unlimited Sovereign engine?",
        "options": ["1,023", "5,000,000", "1,000,000,000", "5,000,000,000"],
        "correct": 3,
    },
    {
        "id": "q12", "topic": "marketplace",
        "text": "What HTTP status code does the API return when a partner tries to install their own solution?",
        "options": ["400 Bad Request", "404 Not Found", "403 Forbidden", "409 Conflict"],
        "correct": 2,
    },
    {
        "id": "q13", "topic": "platform",
        "text": "Which Pydantic version does A.B.S.O.L.U.T.E. use for request/response models?",
        "options": ["V1", "V2", "V3", "V4"],
        "correct": 1,
    },
    {
        "id": "q14", "topic": "marketplace",
        "text": "What happens to an approved marketplace listing when a partner updates it?",
        "options": [
            "It stays approved immediately",
            "It gets deleted permanently",
            "It returns to pending_review status",
            "It gets suspended for 24 hours",
        ],
        "correct": 2,
    },
    {
        "id": "q15", "topic": "marketplace",
        "text": "What is the error code when trying to withdraw a featured marketplace solution?",
        "options": [
            "WITHDRAW_BLOCKED", "SOLUTION_LOCKED",
            "FEATURED_SOLUTION_LOCKED", "ADMIN_REQUIRED",
        ],
        "correct": 2,
    },
    {
        "id": "q16", "topic": "holomisha",
        "text": "What approach does A.B.S.O.L.U.T.E. use for inter-service authentication with holomisha?",
        "options": [
            "JWT tokens", "API key",
            "HMAC service token (TTL 30s)", "mTLS certificates",
        ],
        "correct": 2,
    },
    {
        "id": "q17", "topic": "core",
        "text": "Which function is used to correctly compute the dominant amplitude component?",
        "options": ["x only", "y only", "x + y (sum)", "max(abs(x), abs(y))"],
        "correct": 3,
    },
    {
        "id": "q18", "topic": "engines",
        "text": "What is the recommended batch size for peak WASM engine throughput?",
        "options": ["100 targets", "1,000 targets", "10,000 targets", "100,000 targets"],
        "correct": 2,
    },
    {
        "id": "q19", "topic": "marketplace",
        "text": "Which AQOE endpoint records a solution install event and triggers revenue tracking?",
        "options": [
            "POST /aqoe-marketplace/install",
            "POST /aqoe-marketplace/solutions/{id}/install",
            "PUT /aqoe-marketplace/solutions/{id}/install",
            "POST /aqoe-marketplace/partners/install",
        ],
        "correct": 1,
    },
    {
        "id": "q20", "topic": "platform",
        "text": "What is the minimum password length required for AQOE platform registration?",
        "options": ["8 characters", "10 characters", "12 characters", "16 characters"],
        "correct": 2,
    },
    {
        "id": "q21", "topic": "marketplace",
        "text": "How is the AQOE Marketplace catalog sorted by default?",
        "options": [
            "By name (A-Z)", "By price (low to high)",
            "By install_count descending", "By date created",
        ],
        "correct": 2,
    },
    {
        "id": "q22", "topic": "platform",
        "text": "What technology stores marketplace data in-memory (FIFO bounded, air-gap safe)?",
        "options": ["Redis", "PostgreSQL", "SQLite", "Python OrderedDict"],
        "correct": 3,
    },
    {
        "id": "q23", "topic": "certified",
        "text": "What is the minimum passing score for the AQOE Certified exam?",
        "options": ["70%", "75%", "80%", "85%"],
        "correct": 2,
    },
    {
        "id": "q24", "topic": "certified",
        "text": "How long is an AQOE Certified certificate valid after being issued?",
        "options": ["6 months", "1 year", "2 years", "Lifetime"],
        "correct": 2,
    },
    {
        "id": "q25", "topic": "certified",
        "text": "Which certificate level is awarded for a score of 95% or above?",
        "options": ["AQOE Associate", "AQOE Professional", "AQOE Expert", "AQOE Master"],
        "correct": 2,
    },
]

assert len(_QUESTIONS) == 25, "Question bank must contain exactly 25 questions"

# ── Helpers ────────────────────────────────────────────────────────────────────

def _cert_level(score: float) -> Optional[str]:
    if score >= 0.95:
        return "AQOE Expert"
    if score >= 0.90:
        return "AQOE Professional"
    if score >= _PASSING_SCORE:
        return "AQOE Associate"
    return None


def _issue_certificate(partner_id: str, partner_name: str, score: float, n_correct: int, n_total: int) -> dict:
    now = datetime.utcnow()
    expires = now + timedelta(days=365 * _CERT_VALIDITY_YEARS)
    level = _cert_level(score)
    raw = f"{partner_id}:{score:.6f}:{now.isoformat()}"
    cert_id = "AQOE-" + hashlib.sha256(raw.encode()).hexdigest()[:16].upper()
    cert = {
        "cert_id": cert_id,
        "partner_id": partner_id,
        "partner_name": partner_name,
        "score_pct": round(score * 100, 1),
        "correct_answers": n_correct,
        "total_questions": n_total,
        "level": level,
        "issued_at": now.isoformat(),
        "expires_at": expires.isoformat(),
        "valid": True,
        "integrity_hash": hashlib.sha256(
            f"{cert_id}:{partner_id}:{level}:{now.isoformat()}".encode()
        ).hexdigest(),
    }
    if len(_certificates) >= _MAX_CERTS:
        _certificates.popitem(last=False)
    _certificates[cert_id] = cert
    return cert


def _get_attempts(partner_id: str) -> dict:
    return _exam_attempts.setdefault(partner_id, {"remaining": 0, "total_taken": 0, "best_score": None})

# ── Request / Response models ──────────────────────────────────────────────────

class ExamAnswer(BaseModel):
    question_id: str = Field(..., min_length=1, max_length=10)
    selected_option: int = Field(..., ge=0, le=3)

class ExamSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str = Field(..., min_length=1, max_length=128)
    answers: List[ExamAnswer] = Field(..., min_length=1, max_length=25)

class GrantAttemptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    partner_id: str = Field(..., min_length=1, max_length=128)
    attempts: int = Field(default=1, ge=1, le=5)
    reason: str = Field(default="", max_length=500)

# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.get("/aqoe-certified/info")
def exam_info():
    return {
        "exam_format": {
            "questions_shown": _QUESTIONS_SHOWN,
            "total_pool": len(_QUESTIONS),
            "time_limit_minutes": 45,
            "attempts_allowed": "unlimited (each requires admin grant or purchase)",
        },
        "passing_score_pct": int(_PASSING_SCORE * 100),
        "certificate_validity_years": _CERT_VALIDITY_YEARS,
        "price_usd": 199,
        "levels": [
            {"level": "AQOE Expert",       "min_pct": 95, "max_pct": 100},
            {"level": "AQOE Professional", "min_pct": 90, "max_pct": 94},
            {"level": "AQOE Associate",    "min_pct": 80, "max_pct": 89},
        ],
        "topics": ["core", "engines", "api", "marketplace", "holomisha", "platform", "certified"],
    }


@router.post("/aqoe-certified/start")
def start_exam(current_user: dict = Depends(get_current_user)):
    partner_id = (current_user.get("user_id") or current_user["sub"])
    attempts = _get_attempts(partner_id)
    if attempts["remaining"] < 1:
        raise HTTPException(status_code=402, detail={
            "code": "NO_EXAM_ATTEMPTS",
            "message": "Спроби складання іспиту вичерпано. Зверніться до адміністратора або придбайте спробу.",
        })

    # Deduct attempt and create session
    attempts["remaining"] -= 1
    session_id = "ses-" + hashlib.sha256(f"{partner_id}:{datetime.utcnow().isoformat()}".encode()).hexdigest()[:20]
    selected = random.sample(_QUESTIONS, _QUESTIONS_SHOWN)
    questions_clean = [
        {"id": q["id"], "text": q["text"], "options": q["options"], "topic": q["topic"]}
        for q in selected
    ]
    session = {
        "session_id": session_id,
        "partner_id": partner_id,
        "question_ids": [q["id"] for q in selected],
        "started_at": datetime.utcnow().isoformat(),
        "submitted": False,
    }
    if len(_exam_sessions) >= _MAX_SESSIONS:
        _exam_sessions.popitem(last=False)
    _exam_sessions[session_id] = session

    return {
        "session_id": session_id,
        "questions": questions_clean,
        "total_questions": _QUESTIONS_SHOWN,
        "passing_score_pct": int(_PASSING_SCORE * 100),
        "started_at": session["started_at"],
        "attempts_remaining": attempts["remaining"],
    }


@router.post("/aqoe-certified/submit")
def submit_exam(body: ExamSubmitRequest, current_user: dict = Depends(get_current_user)):
    partner_id = (current_user.get("user_id") or current_user["sub"])
    session = _exam_sessions.get(body.session_id)
    if not session:
        raise HTTPException(status_code=404, detail={"code": "SESSION_NOT_FOUND"})
    if session["partner_id"] != partner_id:
        raise HTTPException(status_code=403, detail={"code": "SESSION_NOT_YOURS"})
    if session["submitted"]:
        raise HTTPException(status_code=409, detail={"code": "ALREADY_SUBMITTED"})

    # Build answer lookup
    answer_map = {a.question_id: a.selected_option for a in body.answers}
    q_lookup = {q["id"]: q for q in _QUESTIONS}

    n_correct = 0
    for qid in session["question_ids"]:
        q = q_lookup.get(qid)
        if q and answer_map.get(qid) == q["correct"]:
            n_correct += 1

    session["submitted"] = True
    score = n_correct / _QUESTIONS_SHOWN
    passed = score >= _PASSING_SCORE
    level = _cert_level(score)

    attempts = _get_attempts(partner_id)
    attempts["total_taken"] += 1
    if attempts["best_score"] is None or score > attempts["best_score"]:
        attempts["best_score"] = score

    cert = None
    if passed:
        partner_name = current_user.get("username") or current_user.get("name") or partner_id
        cert = _issue_certificate(partner_id, partner_name, score, n_correct, _QUESTIONS_SHOWN)

    return {
        "passed": passed,
        "score_pct": round(score * 100, 1),
        "correct_answers": n_correct,
        "total_questions": _QUESTIONS_SHOWN,
        "level": level,
        "certificate": cert,
        "message": (
            f"Congratulations! You are now {level} certified."
            if passed else
            f"Score {round(score*100,1)}% — below passing threshold {int(_PASSING_SCORE*100)}%. Try again."
        ),
    }


@router.get("/aqoe-certified/certificate/{cert_id}")
def get_certificate(cert_id: str):
    cert = _certificates.get(cert_id)
    if not cert:
        raise HTTPException(status_code=404, detail={"code": "CERTIFICATE_NOT_FOUND"})
    now = datetime.utcnow()
    expires = datetime.fromisoformat(cert["expires_at"])
    valid = now < expires
    return {**cert, "valid": valid}


@router.get("/aqoe-certified/directory")
def certified_directory(offset: int = 0, limit: int = 20):
    limit = min(limit, 100)
    certs = sorted(_certificates.values(), key=lambda c: c["issued_at"], reverse=True)
    # Filter to valid only (not expired)
    now = datetime.utcnow()
    valid_certs = [c for c in certs if datetime.fromisoformat(c["expires_at"]) > now]
    page = valid_certs[offset: offset + limit]
    return {
        "certified_partners": [
            {
                "cert_id": c["cert_id"],
                "partner_name": c["partner_name"],
                "level": c["level"],
                "score_pct": c["score_pct"],
                "issued_at": c["issued_at"],
                "expires_at": c["expires_at"],
            }
            for c in page
        ],
        "total": len(valid_certs),
        "offset": offset,
        "limit": limit,
    }


@router.get("/aqoe-certified/my-status")
def my_status(current_user: dict = Depends(get_current_user)):
    partner_id = (current_user.get("user_id") or current_user["sub"])
    attempts = _get_attempts(partner_id)
    # Find newest valid cert for this partner
    now = datetime.utcnow()
    my_certs = sorted(
        [c for c in _certificates.values()
         if c["partner_id"] == partner_id and datetime.fromisoformat(c["expires_at"]) > now],
        key=lambda c: c["issued_at"],
        reverse=True,
    )
    latest = my_certs[0] if my_certs else None
    return {
        "partner_id": partner_id,
        "certified": latest is not None,
        "current_level": latest["level"] if latest else None,
        "current_cert_id": latest["cert_id"] if latest else None,
        "cert_expires_at": latest["expires_at"] if latest else None,
        "best_score_pct": round(attempts["best_score"] * 100, 1) if attempts["best_score"] is not None else None,
        "total_attempts_taken": attempts["total_taken"],
        "attempts_remaining": attempts["remaining"],
        "all_certs": [
            {"cert_id": c["cert_id"], "level": c["level"], "score_pct": c["score_pct"], "issued_at": c["issued_at"]}
            for c in my_certs
        ],
    }


@router.post("/aqoe-certified/admin/grant-attempt")
def admin_grant_attempt(body: GrantAttemptRequest, current_user: dict = Depends(get_current_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail={"code": "ADMIN_REQUIRED"})
    attempts = _get_attempts(body.partner_id)
    attempts["remaining"] += body.attempts
    return {
        "partner_id": body.partner_id,
        "granted": body.attempts,
        "remaining_after": attempts["remaining"],
        "reason": body.reason,
        "granted_by": (current_user.get("user_id") or current_user["sub"]),
    }


@router.get("/aqoe-certified/admin/stats")
def admin_stats(current_user: dict = Depends(get_current_user)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail={"code": "ADMIN_REQUIRED"})
    now = datetime.utcnow()
    certs = list(_certificates.values())
    valid_certs = [c for c in certs if datetime.fromisoformat(c["expires_at"]) > now]
    by_level = {}
    for c in valid_certs:
        by_level[c["level"]] = by_level.get(c["level"], 0) + 1
    total_attempts = sum(a["total_taken"] for a in _exam_attempts.values())
    passed = len(certs)
    failed = total_attempts - passed
    return {
        "total_certificates_issued": len(certs),
        "valid_certificates": len(valid_certs),
        "by_level": by_level,
        "total_exam_attempts": total_attempts,
        "pass_rate_pct": round(passed / total_attempts * 100, 1) if total_attempts > 0 else 0.0,
        "failed_attempts": failed,
        "active_sessions": sum(1 for s in _exam_sessions.values() if not s["submitted"]),
    }
