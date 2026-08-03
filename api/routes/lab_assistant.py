"""
Lab Assistant API — інтерфейс для LabAssistantAgent.

Endpoints:
  POST /lab/session/start             — створити сесію (режим + рівень)
  POST /lab/session/{id}/ask          — надіслати повідомлення агенту
  GET  /lab/session/{id}              — стан сесії +历史 повідомлень
  PUT  /lab/session/{id}/mode         — змінити режим без перезапуску
  DELETE /lab/session/{id}            — закрити сесію
  POST /lab/auto/run                  — повністю автономний pipeline
  GET  /lab/capabilities              — опис агента та режимів

Auth + tier gating (2026-08-03): every session is now bound to the real
authenticated caller (get_current_user_from_request) — previously
AgentSession carried no user_id at all, so anyone who knew a session_id
(a bare UUID) could read or post into someone else's session. Which
AgentMode a caller may request is also now gated by their license tier
(request.state.license["tier"], populated by
api/middleware/license_checker.py — /api/v1/lab is already in its
quantum_paths allowlist) via _TIER_AGENT_MODES below — deliberately a
separate, independent mapping, NOT touching any of the 4 existing
(and already inconsistent) pricing tables.

Free tier (2026-08-03): a caller with NO X-License-Key at all is not
rejected — api/middleware/license_checker.py treats /api/v1/lab as an
"optional license" path. request.state.license is then None, which means:
manual mode only, and ask() spends one credit per turn from the ordinary
credits ledger (api/utils/credit_manager.py) instead of a license tier.
Free credits are granted once per verified phone number at
POST /auth/verify-phone (anti-abuse: dedup by phone, not by account —
see alembic/versions/free_trial_001_...), plus a one-time bonus for
opting into training_consent (PUT /auth/training-consent).

Author: Inventor Mironov Mykhailo Viktorovych
Classification: ULTRA-SECRET
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Optional

from api.utils.lab_agent import (
    AgentMode,
    UserLevel,
    AgentSession,
    create_session,
    get_session,
    agent_respond,
    auto_pipeline,
)

router = APIRouter()


# ─── Tier → allowed agent modes (independent of pricing tables) ───────────────

_TIER_AGENT_MODES: dict[str, set[AgentMode]] = {
    "starter":      {AgentMode.MANUAL},
    "professional": {AgentMode.MANUAL, AgentMode.SEMI_AUTO},
    "enterprise":   {AgentMode.MANUAL, AgentMode.SEMI_AUTO, AgentMode.AUTO},
    "unlimited":    {AgentMode.MANUAL, AgentMode.SEMI_AUTO, AgentMode.AUTO},
}
_DEFAULT_TIER_MODES = {AgentMode.MANUAL}


def _check_mode_allowed(request: Request, mode: AgentMode) -> None:
    """
    Raise 403 if the caller's license tier doesn't unlock this AgentMode.

    request.state.license is None for callers with no X-License-Key at all
    (2026-08-03: api/middleware/license_checker.py treats /api/v1/lab as an
    optional-license path) — that's the free tier, gated on credits instead
    of a license (see ask() below), manual mode only.
    """
    info = getattr(request.state, "license", None)
    if info is None:
        if mode not in _DEFAULT_TIER_MODES:
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Режим '{mode.value}' недоступний на безкоштовному тірі "
                    f"(без X-License-Key). Доступний лише 'manual'. "
                    f"Придбайте підписку для semi_auto/auto."
                ),
            )
        return

    tier = info.get("tier", "starter")
    allowed = _TIER_AGENT_MODES.get(tier, _DEFAULT_TIER_MODES)
    if mode not in allowed:
        allowed_names = ", ".join(sorted(m.value for m in allowed))
        raise HTTPException(
            status_code=403,
            detail=(
                f"Режим '{mode.value}' недоступний на тірі '{tier}'. "
                f"Доступні режими: {allowed_names}."
            ),
        )


def _check_owner(session: AgentSession, user_id: str) -> None:
    """Raise 403 if the caller doesn't own this session (IDOR guard)."""
    if session.user_id != user_id:
        raise HTTPException(
            status_code=403,
            detail="Ця сесія належить іншому користувачу.",
        )


# ─── Pydantic models ──────────────────────────────────────────────────────────

class StartSessionRequest(BaseModel):
    mode: AgentMode = Field(
        AgentMode.SEMI_AUTO,
        description="Режим агента: manual / semi_auto / auto",
    )
    user_level: UserLevel = Field(
        UserLevel.PROFESSIONAL,
        description="Рівень користувача: professional / beginner",
    )


class AskRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000,
                         description="Повідомлення для агента")


class ChangeModeRequest(BaseModel):
    mode: AgentMode = Field(..., description="Новий режим агента")


class AutoRunRequest(BaseModel):
    goal: str = Field(..., min_length=5, max_length=2000,
                      description="Ціль дослідження природною мовою")
    user_level: UserLevel = Field(UserLevel.PROFESSIONAL)


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.post("/lab/session/start")
async def start_session(body: StartSessionRequest, request: Request):
    """
    Створити нову сесію LabAssistant.

    Поверне session_id для подальших запитів.
    Режими:
      - manual:    чекає явних запитів, мовчить в очікуванні
      - semi_auto: моніторить помилки, автоматично пояснює та виправляє
      - auto:      повністю автономний pipeline від мети до результату

    Доступний режим залежить від тіру ліцензії (403, якщо запитаний режим
    не входить у тір), і кожна сесія прив'язується до автентифікованого
    користувача.
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    _check_mode_allowed(request, body.mode)

    session = create_session(body.mode, body.user_level, user_id)

    # Greeting for beginners in manual mode
    greeting = None
    if body.user_level == UserLevel.BEGINNER:
        from api.utils.lab_agent import _format_help_response
        greeting = _format_help_response(session)
        session.add_message("assistant", greeting)

    return {
        "session_id": session.session_id,
        "mode": session.mode.value,
        "user_level": session.user_level.value,
        "greeting": greeting,
        "status": "ready",
        "instructions": {
            AgentMode.MANUAL:    "Задайте пряме запитання або команду.",
            AgentMode.SEMI_AUTO: "Спілкуйтесь вільно — агент виправляє помилки автоматично.",
            AgentMode.AUTO:      "Опишіть ціль дослідження — агент виконає повний pipeline.",
        }[body.mode],
    }


@router.post("/lab/session/{session_id}/ask")
async def ask(session_id: str, body: AskRequest, request: Request):
    """
    Надіслати повідомлення агенту та отримати відповідь.

    Поведінка залежить від поточного режиму сесії:
    - manual:    відповідає тільки на те, що запитали
    - semi_auto: може автоматично виявити і виправити помилки у запиті
    - auto:      запускає повний pipeline і повертає готовий звіт

    Безкоштовний тір (немає X-License-Key на цьому запиті): лише manual,
    1 кредит за хід (api/utils/credit_manager.py::deduct_credit) —
    вичерпання балансу → 402. Платні тіри кредитів не витрачають.
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Сесія не знайдена: {session_id!r}")
    _check_owner(session, user_id)
    _check_mode_allowed(request, session.mode)

    if getattr(request.state, "license", None) is None:
        from api.utils.credit_manager import deduct_credit
        ok, _balance = await deduct_credit(user_id, endpoint="/lab/session/ask")
        if not ok:
            raise HTTPException(
                status_code=402,
                detail=(
                    "Безкоштовні кредити вичерпано. Придбайте пакет кредитів "
                    "або підписку, щоб продовжити."
                ),
            )

    result = await agent_respond(session, body.message)
    return result


@router.get("/lab/session/{session_id}")
async def get_session_info(session_id: str, request: Request):
    """Отримати стан сесії та повну历史 повідомлень."""
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Сесія не знайдена: {session_id!r}")
    _check_owner(session, user_id)

    info = session.to_dict()
    info["history"] = session.history
    return info


@router.put("/lab/session/{session_id}/mode")
async def change_mode(session_id: str, body: ChangeModeRequest, request: Request):
    """
    Змінити режим агента без перезапуску сесії.

    Наприклад: почати в SEMI_AUTO, переключитись на AUTO для автономного запуску.
    Контекст (历史 розмови) зберігається. Новий режим так само проходить
    тір-гейтинг, як і при створенні сесії.
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Сесія не знайдена: {session_id!r}")
    _check_owner(session, user_id)
    _check_mode_allowed(request, body.mode)

    old_mode = session.mode
    session.mode = body.mode

    return {
        "session_id": session_id,
        "mode_changed": True,
        "from": old_mode.value,
        "to": body.mode.value,
        "history_preserved": True,
        "turns": session.total_turns,
    }


@router.delete("/lab/session/{session_id}")
async def close_session(session_id: str, request: Request):
    """Закрити та видалити сесію."""
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user
    from api.utils.lab_agent import _SESSIONS

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    session = _SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Сесія не знайдена: {session_id!r}")
    _check_owner(session, user_id)
    del _SESSIONS[session_id]

    return {
        "session_id": session_id,
        "closed": True,
        "total_turns": session.total_turns,
        "errors_detected": session.error_count,
    }


@router.post("/lab/auto/run")
async def auto_run(body: AutoRunRequest, request: Request):
    """
    Повністю автономний pipeline без створення сесії.

    Отримує ціль дослідження → виконує всі кроки → повертає готовий звіт.
    Підходить для: batch processing, API інтеграцій, автоматизованих workflow.

    Приклад: {"goal": "Знайди Ibuprofen та оціни його як drug candidate"}

    Вимагає тір, що дозволяє AUTO-режим (enterprise/unlimited).
    """
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user

    user = await get_current_user(request)
    user_id = user.get("user_id", user.get("sub", ""))

    _check_mode_allowed(request, AgentMode.AUTO)

    result = await auto_pipeline(body.goal, user_id, body.user_level)
    return result


@router.get("/lab/capabilities")
async def capabilities():
    """Опис Lab Assistant — режими, інструменти, інтеграції."""
    return {
        "module": "lab_assistant",
        "version": "1.0.0",
        "description": "AI-асистент для дослідників — three-mode intelligent interface over AQOE",
        "modes": {
            "manual": {
                "description": "Чекає явних запитів. Для профі: точні відповіді без зайвого.",
                "use_case": "Досвідчений дослідник, який точно знає що хоче",
                "behavior": "Silent expert — responds only when asked",
            },
            "semi_auto": {
                "description": "Партнер: відстежує помилки, автоматично пояснює та виправляє.",
                "use_case": "Спільна розробка, peer-review pipeline",
                "behavior": "Active monitor — intervenes on errors, explains, suggests",
            },
            "auto": {
                "description": "Автономний: від мети до повного звіту без участі людини.",
                "use_case": "Batch processing, automated lab workflows, Publication Pack",
                "behavior": "Full pipeline — parse goal → execute → certify → report",
            },
        },
        "tier_access": {
            tier: sorted(m.value for m in modes)
            for tier, modes in _TIER_AGENT_MODES.items()
        },
        "free_tier": (
            "No X-License-Key required — manual mode only, 1 credit per "
            "ask() turn (api/utils/credit_manager.py). Credits are granted "
            "once per verified phone number via POST /auth/verify-phone, "
            "plus a one-time bonus for PUT /auth/training-consent "
            "{enabled: true}."
        ),
        "user_levels": {
            "professional": "Повний технічний контроль, JSON-first, без спрощень",
            "beginner": "Природна мова, покрокові пояснення, підказки",
        },
        "training_consent": (
            "Кожен агент-хід зберігається у навчальному корпусі лише якщо "
            "users.training_consent=TRUE для цього користувача "
            "(GET/PUT /auth/training-consent). За замовчуванням вимкнено."
        ),
        "tools": [
            {"name": "pharma_lookup",   "source": "PubChem 115M compounds"},
            {"name": "protein_lookup",  "source": "AlphaFold DB 200M structures + UniProt"},
            {"name": "aqoe_compute",    "source": "A.B.S.O.L.U.T.E. cos²(2εθ) O(1)"},
            {"name": "optimize",        "source": "UIT industrial optimizer"},
            {"name": "certify",         "source": "EU AI Act Article 9 SHA-256"},
        ],
        "llm_backend": "Anthropic Claude (optional — works without API key via rule-based fallback)",
        "endpoints": [
            {"path": "/lab/session/start",      "method": "POST"},
            {"path": "/lab/session/{id}/ask",   "method": "POST"},
            {"path": "/lab/session/{id}",       "method": "GET"},
            {"path": "/lab/session/{id}/mode",  "method": "PUT"},
            {"path": "/lab/session/{id}",       "method": "DELETE"},
            {"path": "/lab/auto/run",           "method": "POST"},
            {"path": "/lab/capabilities",       "method": "GET"},
        ],
    }
