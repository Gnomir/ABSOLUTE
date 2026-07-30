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
async def start_session(body: StartSessionRequest):
    """
    Створити нову сесію LabAssistant.

    Поверне session_id для подальших запитів.
    Режими:
      - manual:    чекає явних запитів, мовчить в очікуванні
      - semi_auto: моніторить помилки, автоматично пояснює та виправляє
      - auto:      повністю автономний pipeline від мети до результату
    """
    session = create_session(body.mode, body.user_level)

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
    """
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Сесія не знайдена: {session_id!r}")

    result = await agent_respond(session, body.message)
    return result


@router.get("/lab/session/{session_id}")
async def get_session_info(session_id: str):
    """Отримати стан сесії та повну历史 повідомлень."""
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Сесія не знайдена: {session_id!r}")

    info = session.to_dict()
    info["history"] = session.history
    return info


@router.put("/lab/session/{session_id}/mode")
async def change_mode(session_id: str, body: ChangeModeRequest):
    """
    Змінити режим агента без перезапуску сесії.

    Наприклад: почати в SEMI_AUTO, переключитись на AUTO для автономного запуску.
    Контекст (历史 розмови) зберігається.
    """
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Сесія не знайдена: {session_id!r}")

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
async def close_session(session_id: str):
    """Закрити та видалити сесію."""
    from api.utils.lab_agent import _SESSIONS
    session = _SESSIONS.pop(session_id, None)
    if not session:
        raise HTTPException(status_code=404, detail=f"Сесія не знайдена: {session_id!r}")

    return {
        "session_id": session_id,
        "closed": True,
        "total_turns": session.total_turns,
        "errors_detected": session.error_count,
    }


@router.post("/lab/auto/run")
async def auto_run(body: AutoRunRequest):
    """
    Повністю автономний pipeline без створення сесії.

    Отримує ціль дослідження → виконує всі кроки → повертає готовий звіт.
    Підходить для: batch processing, API інтеграцій, автоматизованих workflow.

    Приклад: {"goal": "Знайди Ibuprofen та оціни його як drug candidate"}
    """
    result = await auto_pipeline(body.goal, body.user_level)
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
        "user_levels": {
            "professional": "Повний технічний контроль, JSON-first, без спрощень",
            "beginner": "Природна мова, покрокові пояснення, підказки",
        },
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
