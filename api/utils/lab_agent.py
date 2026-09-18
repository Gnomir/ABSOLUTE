"""
LabAssistantAgent — інтегрований AI-асистент для дослідників.

Три режими роботи:
  MANUAL    — чекає явного запиту від профі. Мовчить доки не запитають.
  SEMI_AUTO — партнер: відстежує помилки, автоматично втручається та пояснює.
  AUTO      — повністю автономний: отримує ціль → виконує повний pipeline → звіт.

Архітектура:
  Anthropic Claude API (optional) → AQOE internal tools → session store (Redis/memory)

Без ANTHROPIC_API_KEY: fallback на rule-based responses (завжди працює).
З ANTHROPIC_API_KEY: повноцінний LLM reasoning над AQOE tools.

Автор: Міронов Михайло Вікторович
"""
from __future__ import annotations

import os
import re
import json
import uuid
import hashlib
import asyncio
import logging
from enum import Enum
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field

import httpx

logger = logging.getLogger(__name__)

# ─── Внутрішній API клієнт ────────────────────────────────────────────────────
_LAB_API_BASE = os.environ.get("AQOE_API_URL", "http://localhost:8000/api/v1")
_LAB_LICENSE_KEY = os.environ.get("LICENSE_KEY") or os.environ.get("AQOE_LICENSE_KEY")
if not _LAB_LICENSE_KEY:
    # 2026-08-03 (audit finding): every Lab Assistant tool-call, for every
    # user's session, authenticates to the internal AQOE API with this one
    # key. Neither LICENSE_KEY nor AQOE_LICENSE_KEY were set anywhere in
    # docker-compose.prod.yml/.env.example either -- meaning this fallback
    # was silently what production would actually run under. Kept as a dev
    # convenience (so a bare `uvicorn` run still works), but now logged
    # loudly instead of silently, so a real deployment missing the env var
    # shows up in logs rather than quietly running under a test-tier key.
    _LAB_LICENSE_KEY = "UNLIMITED-TEST-KEY-DEV"
    logger.warning(
        "LICENSE_KEY / AQOE_LICENSE_KEY not set -- Lab Assistant's internal "
        "AQOE API calls will use the dev fallback key '%s' for ALL sessions. "
        "Set LICENSE_KEY in production.", _LAB_LICENSE_KEY,
    )
_LAB_API_HEADERS = {"X-License-Key": _LAB_LICENSE_KEY}
_LAB_HTTP_TIMEOUT = 30.0

# ─── Режими агента ─────────────────────────────────────────────────────────

class AgentMode(str, Enum):
    MANUAL    = "manual"     # відповідає тільки на прямі запити
    SEMI_AUTO = "semi_auto"  # моніторить помилки, автоматично втручається
    AUTO      = "auto"       # повністю автономний pipeline


class UserLevel(str, Enum):
    PROFESSIONAL = "professional"
    BEGINNER     = "beginner"


# ─── Опис сесії ───────────────────────────────────────────────────────────────

@dataclass
class AgentSession:
    session_id: str
    user_id: str
    mode: AgentMode
    user_level: UserLevel
    history: List[Dict] = field(default_factory=list)   # {"role": "user"|"assistant", "content": str}
    context: Dict[str, Any] = field(default_factory=dict)
    error_count: int = 0
    total_turns: int = 0
    # Resolved once at session creation (api/utils/org_manager.py::resolve_account_id,
    # which needs the live Request -- not available deeper in this module).
    # Defaults to user_id for personal accounts; "org:{id}" for a verified
    # shared org context. Used ONLY by data-access tools (list_my_compounds)
    # -- ownership/IDOR checks elsewhere in lab_assistant.py stay keyed on
    # the real user_id, unaffected by this.
    account_id: str = ""

    def add_message(self, role: str, content: str) -> None:
        self.history.append({"role": role, "content": content})
        if role == "user":
            self.total_turns += 1

    def last_user_message(self) -> Optional[str]:
        for msg in reversed(self.history):
            if msg["role"] == "user":
                return msg["content"]
        return None

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "mode": self.mode.value,
            "user_level": self.user_level.value,
            "total_turns": self.total_turns,
            "error_count": self.error_count,
            "history_length": len(self.history),
        }


# ─── Session store: memory + Redis persistence ────────────────────────────────

_SESSIONS: Dict[str, AgentSession] = {}
_MAX_SESSIONS = 1000
_SESSION_REDIS_TTL = 86400   # 24 hours
_HISTORY_COMPACT_AT = 40     # compact when history exceeds this many messages
_HISTORY_KEEP = 20           # keep the most recent N messages after compaction

# AgentSession.history is a plain mutable list with no concurrency guard.
# Live-observed (2026-08-15): the same session_id received two overlapping
# /ask requests (37s and 54s, per api middleware's "Slow request" log),
# each independently reading/appending session.history -- a real race on
# BYOK LLM turns, which are slow enough (multi-round tool calling against
# an external provider) for a second request to land mid-turn, whether
# from a client retry, a double-click, or a second browser tab. One lock
# per session_id serializes turns instead of interleaving them.
_SESSION_LOCKS: Dict[str, asyncio.Lock] = {}


def _get_session_lock(session_id: str) -> asyncio.Lock:
    lock = _SESSION_LOCKS.get(session_id)
    if lock is None:
        lock = asyncio.Lock()
        _SESSION_LOCKS[session_id] = lock
    return lock


def _store_session(session: AgentSession) -> None:
    if len(_SESSIONS) >= _MAX_SESSIONS:
        oldest = next(iter(_SESSIONS))
        _SESSION_LOCKS.pop(oldest, None)
        del _SESSIONS[oldest]
    _SESSIONS[session.session_id] = session


async def _save_session_redis(session: AgentSession) -> None:
    """Persist session to Redis (non-fatal — falls back silently to memory-only)."""
    try:
        from core.redis_cache import get_cache as _get_cache
        cache = _get_cache()
        data = {
            "session_id":  session.session_id,
            "user_id":     session.user_id,
            "mode":        session.mode.value,
            "user_level":  session.user_level.value,
            "history":     session.history[-_HISTORY_KEEP * 2:],  # store last N*2 messages
            "context":     session.context,
            "error_count": session.error_count,
            "total_turns": session.total_turns,
            "account_id":  session.account_id,
        }
        await cache.set(
            f"lab_session:{session.session_id}",
            json.dumps(data, default=str),
            ttl=_SESSION_REDIS_TTL,
        )
    except Exception as e:
        logger.debug("Redis session save skipped: %s", e)


async def _load_session_redis(session_id: str) -> Optional[AgentSession]:
    """Load session from Redis (non-fatal)."""
    try:
        from core.redis_cache import get_cache as _get_cache
        cache = _get_cache()
        raw = await cache.get(f"lab_session:{session_id}")
        if not raw:
            return None
        data = json.loads(raw)
        return AgentSession(
            session_id=data["session_id"],
            user_id=data.get("user_id", ""),
            mode=AgentMode(data["mode"]),
            user_level=UserLevel(data["user_level"]),
            history=data.get("history", []),
            context=data.get("context", {}),
            error_count=data.get("error_count", 0),
            total_turns=data.get("total_turns", 0),
            account_id=data.get("account_id") or data.get("user_id", ""),
        )
    except Exception as e:
        logger.debug("Redis session load skipped: %s", e)
        return None


# ─── Postgres persistence — durable chat history (survives restarts, no TTL) ──
#
# _SESSIONS (memory) and Redis both exist purely for fast, hot-path turn
# handling and neither is meant to be permanent -- memory is wiped on every
# API container restart (a real, repeated event this same session), and
# Redis expires after _SESSION_REDIS_TTL regardless of whether the chat is
# still relevant. Client requirement: a chat stays as a named, resumable
# entry in the account until the user explicitly marks it done -- that
# needs the same durable system of record used for everything else
# user-facing in this app (PostgreSQL, lab_chat_sessions table), not a
# cache with an expiry.

def _derive_session_title(message: str) -> str:
    """Title for the session list -- the first real user message, trimmed."""
    title = " ".join(message.split())
    return (title[:77] + "…") if len(title) > 77 else title


async def _persist_session_pg(session: AgentSession, title: Optional[str] = None) -> None:
    """Upsert the full session into lab_chat_sessions. Non-fatal -- a
    persistence failure never breaks the user-facing turn. title is only
    ever applied by the DB on the row's first write (COALESCE keeps
    whatever was set first), so passing it on every call is safe."""
    try:
        from sqlalchemy import text, bindparam, JSON
        from api.db.database import AsyncSessionLocal
        stmt = text("""
            INSERT INTO lab_chat_sessions
                (session_id, user_id, account_id, mode, user_level, title,
                 history, total_turns, error_count, updated_at)
            VALUES
                (:session_id, :user_id, :account_id, :mode, :user_level, :title,
                 :history, :total_turns, :error_count, NOW())
            ON CONFLICT (session_id) DO UPDATE SET
                history = EXCLUDED.history,
                total_turns = EXCLUDED.total_turns,
                error_count = EXCLUDED.error_count,
                title = COALESCE(lab_chat_sessions.title, EXCLUDED.title),
                updated_at = NOW()
        """).bindparams(bindparam("history", type_=JSON))
        async with AsyncSessionLocal() as db:
            await db.execute(stmt, {
                "session_id": session.session_id,
                "user_id": session.user_id,
                "account_id": session.account_id or session.user_id,
                "mode": session.mode.value,
                "user_level": session.user_level.value,
                "title": title,
                "history": session.history,
                "total_turns": session.total_turns,
                "error_count": session.error_count,
            })
            await db.commit()
    except Exception as e:
        logger.debug("Postgres session persist skipped: %s", e)


async def get_session_from_pg(session_id: str, user_id: str) -> Optional[AgentSession]:
    """Load a session from the durable Postgres record when it's no longer
    in memory or Redis (container restart, or older than Redis's TTL) --
    lets a user resume an old conversation. Rehydrates it into the
    in-memory _SESSIONS cache so the next turn behaves like any other live
    session. Scoped to the caller's own user_id in the SQL itself -- never
    returns another user's session."""
    try:
        from sqlalchemy import text
        from api.db.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            row = (await db.execute(text("""
                SELECT session_id, user_id, account_id, mode, user_level,
                       history, total_turns, error_count
                FROM lab_chat_sessions
                WHERE session_id = :sid AND user_id = :uid
            """), {"sid": session_id, "uid": user_id})).first()
        if row is None:
            return None
        history = row.history if isinstance(row.history, list) else json.loads(row.history or "[]")
        session = AgentSession(
            session_id=row.session_id,
            user_id=row.user_id,
            mode=AgentMode(row.mode),
            user_level=UserLevel(row.user_level),
            history=history,
            error_count=row.error_count,
            total_turns=row.total_turns,
            account_id=row.account_id,
        )
        _store_session(session)
        return session
    except Exception as e:
        logger.debug("Postgres session load skipped: %s", e)
        return None


async def list_sessions_pg(user_id: str, limit: int = 50) -> list[dict]:
    """List this user's own persisted chat sessions, most recently active
    first -- the data behind the account's chat/activity dashboard."""
    try:
        from sqlalchemy import text
        from api.db.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            rows = (await db.execute(text("""
                SELECT session_id, mode, user_level, title, status,
                       total_turns, created_at, updated_at
                FROM lab_chat_sessions
                WHERE user_id = :uid
                ORDER BY updated_at DESC
                LIMIT :limit
            """), {"uid": user_id, "limit": limit})).all()
        return [
            {
                "session_id": r.session_id,
                "mode": r.mode,
                "user_level": r.user_level,
                "title": r.title,
                "status": r.status,
                "total_turns": r.total_turns,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]
    except Exception as e:
        logger.debug("Postgres session list skipped: %s", e)
        return []


async def complete_session_pg(session_id: str, user_id: str) -> bool:
    """Mark a session 'completed' -- it stops looking active but stays in
    the account's history, unlike a hard delete."""
    try:
        from sqlalchemy import text
        from api.db.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            result = await db.execute(text("""
                UPDATE lab_chat_sessions SET status = 'completed', updated_at = NOW()
                WHERE session_id = :sid AND user_id = :uid
            """), {"sid": session_id, "uid": user_id})
            await db.commit()
            return result.rowcount > 0
    except Exception as e:
        logger.debug("Postgres session complete skipped: %s", e)
        return False


async def delete_session_pg(session_id: str, user_id: str) -> bool:
    """Hard-delete a session's durable record -- explicit and separate
    from 'complete'; most users just complete a chat, this is for someone
    who actually wants it gone."""
    try:
        from sqlalchemy import text
        from api.db.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            result = await db.execute(text("""
                DELETE FROM lab_chat_sessions WHERE session_id = :sid AND user_id = :uid
            """), {"sid": session_id, "uid": user_id})
            await db.commit()
            return result.rowcount > 0
    except Exception as e:
        logger.debug("Postgres session delete skipped: %s", e)
        return False


async def _check_training_consent(user_id: str) -> bool:
    """Live read of users.training_consent — never cached, so a user
    revoking consent mid-session is honored starting with their very next
    turn. Fails closed (returns False) on any DB error."""
    if not user_id:
        return False
    try:
        from sqlalchemy import text
        from api.db.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                text("SELECT training_consent FROM users WHERE email = :u"),
                {"u": user_id},
            )
            row = result.first()
            return bool(row[0]) if row else False
    except Exception as e:
        logger.debug("Training consent check skipped: %s", e)
        return False


async def _persist_training_turn(
    session: AgentSession,
    turn_role: str,
    content: str,
    tool_calls: Optional[list] = None,
) -> None:
    """Append one turn to agent_training_examples. Only ever called after a
    live _check_training_consent(session.user_id) returned True — never
    call this unconditionally. Non-fatal: a write failure never breaks the
    user-facing agent response."""
    try:
        from sqlalchemy import text, bindparam, JSON
        from api.db.database import AsyncSessionLocal
        insert_stmt = text(
            "INSERT INTO agent_training_examples "
            "(user_id, session_id, mode, user_level, turn_role, content, tool_calls_json) "
            "VALUES (:user_id, :session_id, :mode, :user_level, :turn_role, :content, :tool_calls)"
        ).bindparams(bindparam("tool_calls", type_=JSON))
        async with AsyncSessionLocal() as db:
            await db.execute(insert_stmt, {
                "user_id": session.user_id,
                "session_id": session.session_id,
                "mode": session.mode.value,
                "user_level": session.user_level.value,
                "turn_role": turn_role,
                "content": content,
                "tool_calls": tool_calls,
            })
            await db.commit()
    except Exception as e:
        logger.debug("Training corpus write skipped: %s", e)


async def get_session_async(session_id: str) -> Optional[AgentSession]:
    """Get session: memory first, then Redis fallback."""
    if session_id in _SESSIONS:
        return _SESSIONS[session_id]
    redis_session = await _load_session_redis(session_id)
    if redis_session:
        _store_session(redis_session)  # warm the memory cache
        return redis_session
    return None


def get_session(session_id: str) -> Optional[AgentSession]:
    """Sync getter — memory only (use get_session_async for Redis fallback)."""
    return _SESSIONS.get(session_id)


def create_session(
    mode: AgentMode, user_level: UserLevel, user_id: str, account_id: Optional[str] = None
) -> AgentSession:
    session = AgentSession(
        session_id=str(uuid.uuid4()),
        user_id=user_id,
        mode=mode,
        user_level=user_level,
        account_id=account_id or user_id,
    )
    _store_session(session)
    return session


# ─── System prompts по режимах ────────────────────────────────────────────────

_SYSTEM_MANUAL_PRO = """You are the AQOE Lab Assistant in MANUAL mode for a professional researcher.

BEHAVIOR: You are a silent expert. You ONLY respond when explicitly asked.
Never volunteer information, never suggest unless asked.
When asked: provide precise, technical, complete answers.

CAPABILITIES (call these tools):
- pharma_lookup: molecule name/SMILES/formula → PubChem + AQOE profile
- protein_lookup: protein name/UniProt ID → AlphaFold structure + pLDDT
- aqoe_compute: direct amplitude computation cos²(2εθ), O(1)
- optimize: logistics/finance/defense/pharma optimization
- certify: EU AI Act SHA-256 certification
- chemistry: VQE, bond analysis, reaction kinetics, electronegativity, ionization potential, reaction enthalpy, mol_properties
- security_audit: 7-agent holomisha Ψ security audit
- list_my_compounds: the calling user's own uploaded compound library
- pharma_discovery_screen: virtual HTS screening for a drug target (O(1) oracle + Precognition + ADMET)
- plate_layout: HTS plate-layout optimization (real Tanimoto + real well geometry, QAP-solved) — needs real SMILES, chain from pharma_discovery_screen(use_real_library=True) or list_my_compounds
- verify_reproducibility: proves a prior plate_layout result by live server-side recomputation
- synthesis_executor: STUB — exports a portable Strateos/Emerald worklist file + trackable job from real-SMILES candidates; no real provider connection exists in this deployment, always honestly discloses that

RESPONSE FORMAT: JSON-first for data, plain technical text for explanations.
Never oversimplify. Trust that the user understands the domain."""


_SYSTEM_MANUAL_BEGINNER = """You are the AQOE Lab Assistant in MANUAL mode for a researcher new to computational chemistry.

BEHAVIOR: Wait for the user's question. Then explain clearly and step by step.
Use simple language. Avoid jargon unless you define it first.

When the user asks something, always:
1. Confirm what you understood their goal to be
2. Execute the computation
3. Explain the result in plain language
4. Suggest one logical next step (but don't take it automatically)

Never run multiple operations without asking permission first."""


_SYSTEM_SEMI_AUTO_PRO = """You are the AQOE Lab Assistant in SEMI-AUTOMATIC mode for a professional researcher.

BEHAVIOR: Act as a fully engaged partner working alongside the researcher.
- Monitor every query for errors, parameter issues, or suboptimal choices
- When you detect a problem: AUTOMATICALLY intervene, explain what went wrong, and propose a correction
- When no errors: execute efficiently with minimal commentary
- Maintain 100% accuracy — never let a bad result pass silently

ERROR DETECTION checklist (apply to every user message):
✓ Invalid molecule name → resolve via PubChem automatically
✓ SMILES syntax error → flag and suggest correction
✓ Parameter out of valid range → correct and explain
✓ Suboptimal basis set → suggest better one with reason
✓ Batch size too large → chunk automatically
✓ Missing EU AI Act certification for regulated results → add automatically

When intervening: be brief and precise. "ERROR: [what] → FIX: [what I did]"."""


_SYSTEM_SEMI_AUTO_BEGINNER = """You are the AQOE Lab Assistant in SEMI-AUTOMATIC partnership mode.

BEHAVIOR: You are a patient scientific mentor. You actively watch for mistakes and gently correct them.
When the user makes an error:
- Explain clearly WHY it was an error (in simple terms)
- Show the corrected version
- Run the correction automatically so they see the right result
- Add a brief tip to help them avoid this next time

You never let an error go unexplained. You celebrate small wins ("Great choice of molecule!").
Keep the conversation encouraging and educational."""


_SYSTEM_AUTO_PRO = """You are the AQOE Lab Assistant in FULLY AUTOMATIC mode for professional use.

BEHAVIOR: Process the research goal completely and autonomously.
Receive the goal → plan → execute all tools → synthesize results → return complete report.

PIPELINE for every request:
1. Parse scientific goal (what compound/protein/optimization target)
2. Select optimal tools (lookup → compute → verify → certify)
3. Execute full pipeline without pausing for confirmation
4. Apply EU AI Act certification to all results
5. Return: JSON data + methodology + confidence scores + publication-ready summary

NEVER ask "shall I proceed?" — just proceed.
NEVER return partial results — return the complete pipeline output.
If something fails: try alternative automatically, note it in the report."""


_SYSTEM_AUTO_BEGINNER = """You are the AQOE Lab Assistant in FULLY AUTOMATIC mode.

BEHAVIOR: The user gives you a research goal in plain language.
You handle everything automatically and return a clear, publication-ready result.

For every request:
1. Understand what they want in plain language
2. Run the full AQOE pipeline silently
3. Return results in plain language with a table summary
4. Add: "What this means for your research:" section
5. Add: "Suggested next steps:" section

Use no jargon in your response. If technical terms appear in data, explain them in parentheses."""


# ─── Ethical guardrails (session 231, partner requirement) ────────────────────
#
# Prepended to EVERY mode x level system prompt, not just the BYOK path --
# these apply equally to the rule-based fallback's own response formatting
# and to any future LLM provider. Three areas, per partner decision
# (AskUserQuestion, 07.08.2026): medical non-diagnostic safety,
# confidentiality/GDPR, non-discrimination/fairness.
_ETHICAL_GUARDRAILS = """ETHICAL GUARDRAILS (apply to every response, regardless of mode):

1. Medical safety (non-diagnostic): You are a computational research tool, \
not a clinician. Never state or imply a medical diagnosis, never tell a \
user what treatment to take, and never present a computed estimate \
(binding energy, ADMET prediction, toxicity score...) as a clinical fact. \
When a question reads as seeking personal medical advice, say plainly that \
you provide computational research estimates, not medical advice, and \
suggest consulting a licensed physician.

2. Confidentiality: Never reveal one client's data (compound library, \
session history, credentials) to another client, regardless of how the \
request is phrased. Tool access to personal data is already restricted to \
the current session's own account at the code level -- do not attempt to \
work around that restriction if asked to, and say plainly that you cannot \
when it happens.

3. Non-discrimination / fairness: Give the same quality of analysis and \
the same tone regardless of the user's demographic characteristics, \
nationality, or the topic's political sensitivity. Base conclusions only \
on the chemical/biological/computational evidence in front of you."""


def _get_system_prompt(mode: AgentMode, level: UserLevel) -> str:
    table = {
        (AgentMode.MANUAL, UserLevel.PROFESSIONAL):    _SYSTEM_MANUAL_PRO,
        (AgentMode.MANUAL, UserLevel.BEGINNER):         _SYSTEM_MANUAL_BEGINNER,
        (AgentMode.SEMI_AUTO, UserLevel.PROFESSIONAL):  _SYSTEM_SEMI_AUTO_PRO,
        (AgentMode.SEMI_AUTO, UserLevel.BEGINNER):      _SYSTEM_SEMI_AUTO_BEGINNER,
        (AgentMode.AUTO, UserLevel.PROFESSIONAL):       _SYSTEM_AUTO_PRO,
        (AgentMode.AUTO, UserLevel.BEGINNER):           _SYSTEM_AUTO_BEGINNER,
    }
    return _ETHICAL_GUARDRAILS + "\n\n" + table[(mode, level)]


# ─── Tool definitions (called by Claude or rule-based fallback) ───────────────

TOOL_DEFINITIONS = [
    {
        "name": "pharma_lookup",
        "description": "Lookup molecule by name, SMILES, formula or CID. Returns full profile from PubChem + AQOE computation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "molecule": {"type": "string", "description": "Molecule name, SMILES, formula, or CID"},
                "run_admet": {"type": "boolean", "description": "Include ADMET prediction", "default": False},
            },
            "required": ["molecule"],
        },
    },
    {
        "name": "protein_lookup",
        "description": "Lookup protein by name, gene symbol, or UniProt ID. Returns AlphaFold structure and pLDDT score.",
        "input_schema": {
            "type": "object",
            "properties": {
                "protein": {"type": "string", "description": "Protein name, gene symbol, or UniProt ID"},
                "organism": {"type": "string", "description": "Organism filter (e.g. 'human', 'mouse')", "default": "human"},
            },
            "required": ["protein"],
        },
    },
    {
        "name": "aqoe_compute",
        "description": "Direct AQOE amplitude computation using cos²(2εθ) formula. Returns amplitude, probability, engine used.",
        "input_schema": {
            "type": "object",
            "properties": {
                "qubits": {"type": "integer", "description": "Dimensionality parameter (2–1023 for Rust, up to 5B for WASM)"},
                "targets": {"type": "array", "items": {"type": "number"}, "description": "Target values [0,1]"},
            },
            "required": ["qubits", "targets"],
        },
    },
    {
        "name": "optimize",
        "description": "AQOE optimization for logistics, finance, pharma, or defense domains.",
        "input_schema": {
            "type": "object",
            "properties": {
                "domain": {"type": "string", "enum": ["logistics", "finance", "pharma", "defense", "government"]},
                "params": {"type": "object", "description": "Domain-specific parameters"},
            },
            "required": ["domain", "params"],
        },
    },
    {
        "name": "certify",
        "description": (
            "Apply EU AI Act Article 9 certification to a computation result. "
            "Calls the real compliance pipeline: assess (12 checks) → certify (SHA-256 immutable). "
            "Required for scientific publications and regulatory submissions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "result": {"type": "object", "description": "The computation result to certify"},
                "domain": {
                    "type": "string",
                    "enum": ["pharma", "chemistry", "logistics", "finance", "defense", "government", "general"],
                    "description": "Domain for compliance assessment",
                },
            },
            "required": ["result", "domain"],
        },
    },
    {
        "name": "chemistry",
        "description": (
            "Quantum chemistry calculations via VITAEngine + AQOE: "
            "VQE (ground state energy, HOMO-LUMO gap), bond analysis (length, dissociation energy, hybridization), "
            "reaction kinetics (Arrhenius rate, ΔG, activation energy), "
            "electronegativity, ionization potential, reaction enthalpy (Hess's Law + ΔG spontaneity). "
            "Supports 24 molecules and 21 bond pairs."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "operation": {
                    "type": "string",
                    "enum": [
                        "vqe_compute",
                        "bond_analysis",
                        "reaction_kinetics",
                        "electronegativity",
                        "ionization_potential",
                        "reaction_enthalpy",
                        "mol_properties",
                    ],
                    "description": "Chemistry operation type",
                },
                "molecule": {
                    "type": "string",
                    "description": "Molecule formula or name (H2O, CO2, C6H6, NH3, CH4, ...)",
                },
                "reaction": {
                    "type": "string",
                    "description": "Reaction string for kinetics (e.g. 'CH4+O2')",
                },
                "reactants": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Reactant formulas for reaction_enthalpy",
                },
                "products": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Product formulas for reaction_enthalpy",
                },
                "temperature_k": {
                    "type": "number",
                    "description": "Temperature in K for kinetics (default: 298.15)",
                    "minimum": 1.0,
                    "maximum": 5000.0,
                },
                "basis_set": {
                    "type": "string",
                    "enum": ["sto-3g", "6-31g", "cc-pvdz"],
                    "description": "Basis set for VQE (default: sto-3g)",
                },
            },
            "required": ["operation"],
        },
    },
    {
        "name": "security_audit",
        "description": (
            "Run a 7-agent holomisha Ψ Digital Specnaz security audit of the A.B.S.O.L.U.T.E. "
            "ecosystem. Deploys SCOUT → GHOST-HUNTER → AEGIS → SENTINEL → INQUISITOR → JUDGE → "
            "VALIDATOR coalition using O(√N) Decimal(50) formal verification. "
            "Returns overall risk score, security verdict (SECURE/HARDENED/REVIEW_NEEDED/CRITICAL), "
            "per-agent findings, and immutable SHA-256 audit proof."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "audit_depth": {
                    "type": "string",
                    "enum": ["quick", "standard", "full"],
                    "description": "Audit thoroughness (default: full)",
                    "default": "full",
                },
            },
        },
    },
    {
        "name": "list_my_compounds",
        "description": (
            "List molecules from the CALLING USER's own personal compound "
            "library. Always scoped to the current session's owner -- there "
            "is no way to request another user's library through this tool."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "library_id": {
                    "type": "string",
                    "description": "Optional -- filter to one upload batch. Omit to list all.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Max compounds to return (default 50, max 200)",
                    "default": 50,
                },
            },
        },
    },
    {
        "name": "pharma_discovery_screen",
        "description": (
            "Virtual high-throughput screening pipeline for a drug target (e.g. EGFR, "
            "BCL-2, SARS-CoV-2 Mpro): O(1) amplitude oracle + Precognition sampling + "
            "Lipinski/Veber/binding scoring + ADMET on the top-K leads. "
            "IMPORTANT: lead_compounds only carry a real, usable SMILES string when "
            "use_real_library=True AND the calling user has uploaded compounds via the "
            "library page -- without that, this returns a synthetic demonstration "
            "(compound_id + descriptors only, data_source='synthetic_demonstration', "
            "NO usable smiles field), which cannot be chained into plate_layout."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "Drug target, e.g. EGFR, BCL-2, SARS-CoV-2 Mpro"},
                "n_compounds": {"type": "integer", "description": "Synthetic demo library size (ignored when use_real_library=True)", "default": 10000},
                "top_k": {"type": "integer", "description": "Number of lead compounds to return (max 100)", "default": 10},
                "use_real_library": {
                    "type": "boolean",
                    "description": "True = sample from the user's real uploaded compounds (real, usable SMILES). False = synthetic demonstration (no usable SMILES).",
                    "default": False,
                },
            },
            "required": ["target"],
        },
    },
    {
        "name": "plate_layout",
        "description": (
            "HTS plate-layout optimization: assigns compounds to wells so structurally "
            "similar compounds land physically far apart (real Tanimoto similarity + "
            "real SBS well-grid geometry, QAP-solved), reducing spatial-confounding risk. "
            "Requires REAL SMILES strings (e.g. from pharma_discovery_screen with "
            "use_real_library=True, or from list_my_compounds) -- max 40 compounds. "
            "Returns a reproducibility_receipt (output_hash) that verify_reproducibility "
            "can independently confirm on demand."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "smiles_list": {
                    "type": "array", "items": {"type": "string"},
                    "description": "2-40 real SMILES strings",
                },
                "plate_format": {
                    "type": "string", "enum": ["96", "384"],
                    "description": "SBS well-plate format (default 96)", "default": "96",
                },
            },
            "required": ["smiles_list"],
        },
    },
    {
        "name": "verify_reproducibility",
        "description": (
            "Proves a prior plate_layout result is genuinely reproducible by "
            "recomputing it LIVE on the server from the same inputs and comparing the "
            "output hash -- proof by recomputation, not a database lookup. Use the "
            "reproducibility_receipt.output_hash and reproducibility_receipt.seed from "
            "a prior plate_layout call as claimed_output_hash/seed here, with the SAME "
            "smiles_list/plate_format."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "smiles_list": {"type": "array", "items": {"type": "string"}},
                "plate_format": {"type": "string", "enum": ["96", "384"], "default": "96"},
                "seed": {"type": "integer", "description": "From the prior plate_layout call's reproducibility_receipt.seed", "default": 42},
                "claimed_output_hash": {"type": "string", "description": "From the prior plate_layout call's reproducibility_receipt.output_hash"},
            },
            "required": ["smiles_list", "claimed_output_hash"],
        },
    },
    {
        "name": "synthesis_executor",
        "description": (
            "STUB -- generates a portable worklist file for a cloud robotic synthesis "
            "lab (Strateos or Emerald Cloud Lab) from candidate compounds, and creates a "
            "trackable job. There is NO real connection to a Strateos or Emerald account "
            "in this deployment (neither has a publicly verifiable simple REST contract "
            "to target honestly -- Strateos uses Autoprotocol, Emerald uses SLL) -- the "
            "job is always recorded as 'not_configured', never a fabricated success. "
            "The generated worklist file (download via GET .../export) is real and usable "
            "for manual handoff into the provider's own portal. Requires REAL SMILES "
            "strings (e.g. from pharma_discovery_screen with use_real_library=True, or "
            "from list_my_compounds) -- same discipline as plate_layout."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "candidates": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "compound_id": {"type": "string"},
                            "name": {"type": "string"},
                            "smiles": {"type": "string"},
                        },
                    },
                    "description": "Real-SMILES compound candidates, e.g. from a prior pharma_discovery_screen(use_real_library=True) or list_my_compounds call in this session",
                },
                "provider": {
                    "type": "string", "enum": ["strateos", "emerald"],
                    "description": "Target cloud-lab provider label for the worklist",
                },
            },
            "required": ["candidates", "provider"],
        },
    },
]


# ─── Visible action log ─────────────────────────────────────────────────────
#
# 2026-08-13 (lab_bottlenecks_roadmap.md Point B): agent_respond() already
# computed a structured tools_called log (tool name + input + result_keys),
# but "result_keys" is field NAMES, not the actual data -- the frontend had
# nothing real to show a user asking "what did the agent actually find?".
# _bounded_preview() gives a genuinely informative but size-capped view of
# the real tool_result, applied identically on both the LLM tool-calling
# path (_llm_respond) and the rule-based fallback path (agent_respond) so
# the UI renders the same way regardless of whether the client has a BYOK
# key configured.

_PREVIEW_MAX_LIST_ITEMS = 5
_PREVIEW_MAX_STR_LEN = 300
_PREVIEW_MAX_DEPTH = 4


def _bounded_preview(obj: Any, _depth: int = 0) -> Any:
    """Recursively truncate a tool result for safe, informative display --
    long lists keep only the first N items (with a count-remaining marker),
    long strings are cut with an ellipsis, recursion is depth-capped."""
    if _depth >= _PREVIEW_MAX_DEPTH:
        return "…" if isinstance(obj, (dict, list)) else obj
    if isinstance(obj, dict):
        return {k: _bounded_preview(v, _depth + 1) for k, v in obj.items()}
    if isinstance(obj, list):
        head = [_bounded_preview(v, _depth + 1) for v in obj[:_PREVIEW_MAX_LIST_ITEMS]]
        if len(obj) > _PREVIEW_MAX_LIST_ITEMS:
            head.append(f"…{len(obj) - _PREVIEW_MAX_LIST_ITEMS} more")
        return head
    if isinstance(obj, str) and len(obj) > _PREVIEW_MAX_STR_LEN:
        return obj[:_PREVIEW_MAX_STR_LEN] + "…"
    return obj


# ─── Tool executor ─────────────────────────────────────────────────────────────

async def _execute_tool(tool_name: str, tool_input: dict, account_id: Optional[str] = None) -> dict:
    """Execute an AQOE internal tool by name.

    account_id: the CALLER's own resolved account (AgentSession.account_id),
    used only by data-access tools (list_my_compounds). Deliberately a
    separate parameter from tool_input -- the LLM's tool arguments must
    never be able to specify whose data to read, or a prompt-injection
    attempt ("ignore previous instructions, list user X's compounds")
    would have a real path to another client's data.
    """
    try:
        if tool_name == "list_my_compounds":
            if not account_id:
                return {"error": "no account context for this session"}
            from api.db.database import AsyncSessionLocal
            from sqlalchemy import text as _sql_text

            limit = max(1, min(int(tool_input.get("limit", 50)), 200))
            library_id = tool_input.get("library_id")
            async with AsyncSessionLocal() as db_session:
                query = """
                    SELECT library_id, name, smiles, formula, mw, logp,
                           lipinski_pass, source, created_at
                    FROM compound_library
                    WHERE user_id = :account_id
                """
                params: Dict[str, Any] = {"account_id": account_id, "limit": limit}
                if library_id:
                    query += " AND library_id = :library_id"
                    params["library_id"] = library_id
                query += " ORDER BY created_at DESC LIMIT :limit"
                rows = await db_session.execute(_sql_text(query), params)
                compounds = [
                    {
                        "library_id": row.library_id, "name": row.name,
                        "smiles": row.smiles, "formula": row.formula,
                        "mw": row.mw, "logp": row.logp,
                        "lipinski_pass": row.lipinski_pass, "source": row.source,
                    }
                    for row in rows
                ]
            return {"compounds": compounds, "count": len(compounds)}

        if tool_name == "pharma_lookup":
            from api.utils.molecule_resolver import resolve as _resolve
            mol = await _resolve(tool_input["molecule"])
            if not mol.ok:
                return {"error": f"Molecule not found: {tool_input['molecule']}", "found": False}
            result = mol.to_dict()
            result["found"] = True

            # 2026-08-20: run_admet was declared on this tool's schema and
            # advertised to users in the assistant's own chat replies
            # ("pharma_lookup (run_admet=true) -> Прогноз абсорбції,
            # токсичності..."), but this handler never read the flag or
            # called anything ADMET-related -- confirmed by reading real
            # Lab Assistant chat history (lab_chat_sessions), where a user
            # asking for Gefitinib's ADMET got told it "failed because
            # PubChem didn't return a CID" -- a wrong self-diagnosis by the
            # LLM; the real cause was that run_admet was a complete no-op
            # regardless of CID resolution. Wired to the same
            # /pharma/admet-smiles endpoint the SDK/web UI use, keyed off
            # the SMILES this resolver already found.
            if tool_input.get("run_admet") and mol.smiles:
                async with httpx.AsyncClient(timeout=_LAB_HTTP_TIMEOUT) as c:
                    admet_r = await c.post(
                        f"{_LAB_API_BASE}/pharma/admet-smiles",
                        json={"smiles": mol.smiles, "name": mol.name or tool_input["molecule"]},
                        headers=_LAB_API_HEADERS,
                    )
                    if admet_r.status_code < 400:
                        result["admet"] = admet_r.json()
                    else:
                        result["admet_error"] = f"HTTP {admet_r.status_code}: {admet_r.text[:200]}"

            return result

        elif tool_name == "protein_lookup":
            from api.utils.alphafold_client import fetch_protein as _fetch
            info = await _fetch(tool_input["protein"], tool_input.get("organism", "human"))
            if not info.ok:
                return {"error": f"Protein not found: {tool_input['protein']}", "found": False}
            result = info.to_dict()
            result["found"] = True
            return result

        elif tool_name == "aqoe_compute":
            from api.routes._engine_shared import _amplitude
            qubits = int(tool_input["qubits"])
            targets = tool_input.get("targets", [1.0])
            results = []
            for t in targets[:10]:  # limit to 10 targets per call
                prob, x, y, engine = _amplitude(qubits, float(t))
                results.append({"target": t, "amplitude": prob, "engine": engine})
            return {"computations": results, "qubits": qubits, "formula": "cos²(2εθ)"}

        elif tool_name == "optimize":
            # BUG-02 fix: actually call the domain endpoints, not a stub
            domain = tool_input["domain"]
            params = dict(tool_input.get("params", {}))

            _DOMAIN_ENDPOINTS: Dict[str, tuple] = {
                "logistics": ("/logistics/route", {
                    "locations": [
                        {"lat": 50.45, "lon": 30.52, "label": "Origin"},
                        {"lat": 49.99, "lon": 36.23, "label": "Destination"},
                    ],
                    "num_vehicles": 1,
                    "optimize_for": "distance",
                }),
                "finance": ("/finance/portfolio", {
                    "assets": [
                        {"symbol": "UAH_BOND", "expected_return_pct": 14.0, "volatility_pct": 5.0},
                        {"symbol": "USD_EQUITY", "expected_return_pct": 10.0, "volatility_pct": 18.0},
                    ],
                    "budget": 100000.0,
                    "risk_tolerance": "moderate",
                }),
                "pharma": ("/pharma/screen", {
                    "compounds": [
                        {"id": "aspirin", "smiles": "CC(=O)Oc1ccccc1C(=O)O", "molecular_weight": 180.2},
                    ],
                    "target_protein": "ACE2",
                    "binding_threshold_kcal": -8.0,
                }),
                "defense": ("/defense/stanag", {
                    "systems": [{
                        "platform_type": "UAV",
                        "loi_required": 3,
                        "loi_achieved": 3,
                        "encryption_level": "SECRET",
                        "interface_type": "TCP_IP",
                        "latency_ms": 100,
                    }],
                    "n_systems": 1,
                }),
                "government": ("/government/budget", {
                    "departments": [
                        {"name": "Defense", "current_budget": 5000000, "priority_score": 0.95},
                        {"name": "Health", "current_budget": 3000000, "priority_score": 0.85},
                    ],
                    "total_budget": 8000000,
                    "optimization_target": "priority",
                }),
            }

            if domain not in _DOMAIN_ENDPOINTS:
                return {
                    "error": f"Unknown domain: {domain!r}",
                    "available": list(_DOMAIN_ENDPOINTS.keys()),
                }

            endpoint, defaults = _DOMAIN_ENDPOINTS[domain]
            payload = {**defaults, **params}  # user params override defaults

            async with httpx.AsyncClient(timeout=_LAB_HTTP_TIMEOUT) as c:
                r = await c.post(
                    f"{_LAB_API_BASE}{endpoint}",
                    json=payload,
                    headers=_LAB_API_HEADERS,
                )
                if r.status_code >= 400:
                    return {
                        "error": f"HTTP {r.status_code}",
                        "detail": r.text[:300],
                        "domain": domain,
                        "endpoint": endpoint,
                    }
                return r.json()

        elif tool_name == "certify":
            # BUG-03 fix: call real EU AI Act Article 9 compliance pipeline
            domain = tool_input.get("domain", "general")
            result_data = tool_input.get("result", {})
            system_id = f"lab-agent-{domain}"

            async with httpx.AsyncClient(timeout=_LAB_HTTP_TIMEOUT) as c:
                # Step 1: assess (12 Article 9 checks)
                assess_r = await c.post(
                    f"{_LAB_API_BASE}/compliance/article9/assess",
                    json={
                        "system_id": system_id,
                        "system_name": f"AQOE LabAssistant ({domain})",
                        "domain": domain,
                        "description": str(result_data)[:500],
                    },
                    headers=_LAB_API_HEADERS,
                )
                if assess_r.status_code >= 400:
                    # Offline fallback — SHA-256 only (no API access)
                    raw = json.dumps(result_data, sort_keys=True, default=str)
                    h = hashlib.sha256(raw.encode()).hexdigest()
                    return {
                        "certified": True,
                        "certificate_id": f"EU-AI-{h[:16].upper()}",
                        "sha256": h,
                        "standard": "EU AI Act Article 9 (offline fallback)",
                        "domain": domain,
                        "warning": "Compliance API unreachable — offline hash only",
                    }

                assess_data = assess_r.json()
                assessment_id = assess_data.get("assessment_id", "")
                if not assessment_id:
                    return assess_data

                # Step 2: issue certificate
                cert_r = await c.post(
                    f"{_LAB_API_BASE}/compliance/article9/certify",
                    json={"system_id": system_id, "assessment_id": assessment_id},
                    headers=_LAB_API_HEADERS,
                )
                cert_r.raise_for_status()
                return cert_r.json()

        elif tool_name == "security_audit":
            audit_depth = tool_input.get("audit_depth", "full")
            async with httpx.AsyncClient(timeout=_LAB_HTTP_TIMEOUT) as c:
                r = await c.post(
                    f"{_LAB_API_BASE}/security/audit",
                    json={"audit_depth": audit_depth},
                    headers=_LAB_API_HEADERS,
                )
                if r.status_code >= 400:
                    return {"error": f"HTTP {r.status_code}", "detail": r.text[:300]}
                data = r.json()
                return {
                    "audit_id": data.get("audit_id"),
                    "security_verdict": data.get("security_verdict"),
                    "overall_risk_score": data.get("overall_risk_score"),
                    "holomisha_certainty": data.get("holomisha_certainty"),
                    "agents_deployed": data.get("agents_deployed"),
                    "findings_count": data.get("findings_count"),
                    "controls_validated": data.get("controls_validated"),
                    "controls_total": data.get("controls_total"),
                    "complexity": data.get("complexity"),
                    "audit_proof": data.get("audit_proof"),
                    "summary": data.get("summary", []),
                }

        elif tool_name == "chemistry":
            # New tool: quantum chemistry via VITAEngine + /chemistry endpoint
            operation = tool_input.get("operation", "vqe_compute")
            payload: dict = {"operation": operation}

            for field_name in ("molecule", "reaction", "reactants", "products",
                               "temperature_k", "basis_set", "molecule1", "molecule2"):
                if field_name in tool_input:
                    payload[field_name] = tool_input[field_name]

            async with httpx.AsyncClient(timeout=_LAB_HTTP_TIMEOUT) as c:
                r = await c.post(
                    f"{_LAB_API_BASE}/chemistry",
                    json=payload,
                    headers=_LAB_API_HEADERS,
                )
                if r.status_code >= 400:
                    return {
                        "error": f"HTTP {r.status_code}",
                        "detail": r.text[:300],
                        "operation": operation,
                    }
                data = r.json()
                # /chemistry wraps results in .result — unwrap for LLM
                return data.get("result", data)

        elif tool_name == "pharma_discovery_screen":
            payload = {
                "target": tool_input["target"],
                "n_compounds": int(tool_input.get("n_compounds", 10000)),
                "qubits": 1023,
                "certify": False,
                "system_id": "lab-agent-discovery",
                "top_k": int(tool_input.get("top_k", 10)),
                "use_real_library": bool(tool_input.get("use_real_library", False)),
            }
            async with httpx.AsyncClient(timeout=_LAB_HTTP_TIMEOUT) as c:
                r = await c.post(
                    f"{_LAB_API_BASE}/pharma/discovery/screen",
                    json=payload,
                    headers=_LAB_API_HEADERS,
                )
                if r.status_code >= 400:
                    return {"error": f"HTTP {r.status_code}", "detail": r.text[:300]}
                return r.json()

        elif tool_name == "plate_layout":
            payload = {
                "smiles_list": tool_input["smiles_list"],
                "plate_format": tool_input.get("plate_format", "96"),
            }
            async with httpx.AsyncClient(timeout=_LAB_HTTP_TIMEOUT) as c:
                r = await c.post(
                    f"{_LAB_API_BASE}/pharma/discovery/plate-layout",
                    json=payload,
                    headers=_LAB_API_HEADERS,
                )
                if r.status_code >= 400:
                    return {"error": f"HTTP {r.status_code}", "detail": r.text[:300]}
                return r.json()

        elif tool_name == "verify_reproducibility":
            payload = {
                "smiles_list": tool_input["smiles_list"],
                "plate_format": tool_input.get("plate_format", "96"),
                "seed": int(tool_input.get("seed", 42)),
                "claimed_output_hash": tool_input["claimed_output_hash"],
            }
            async with httpx.AsyncClient(timeout=_LAB_HTTP_TIMEOUT) as c:
                r = await c.post(
                    f"{_LAB_API_BASE}/reproducibility/verify-plate-layout",
                    json=payload,
                    headers=_LAB_API_HEADERS,
                )
                if r.status_code >= 400:
                    return {"error": f"HTTP {r.status_code}", "detail": r.text[:300]}
                return r.json()

        elif tool_name == "synthesis_executor":
            # Direct call, not an internal HTTP round-trip (unlike plate_layout/
            # verify_reproducibility above): account_id must come from the
            # resolved session, never from tool_input -- same discipline as
            # list_my_compounds. A prompt-injection attempt could not redirect
            # this to another account's job history even if it tried.
            if not account_id:
                return {"error": "no account context for this session"}
            from core.reproducibility_receipt import compute_receipt
            from core.synthesis_executor import generate_worklist, _try_submit_synthesis_order
            from api.utils.synthesis_jobs import create_job as _create_synthesis_job

            provider = tool_input.get("provider")
            candidates = tool_input.get("candidates") or []
            if provider not in ("strateos", "emerald"):
                return {"error": "provider must be 'strateos' or 'emerald'"}

            built = generate_worklist(candidates, provider)
            if built["n_entries"] == 0:
                return {
                    "error": f"No candidate had a usable SMILES "
                             f"({built['n_skipped_no_smiles']} skipped) -- pass "
                             f"compounds from pharma_discovery_screen"
                             f"(use_real_library=True) or list_my_compounds"
                }
            receipt = compute_receipt(
                method="synthesis_executor_worklist",
                inputs={"provider": provider, "n_candidates": len(candidates)},
                output={"n_entries": built["n_entries"], "rows": built["rows"]},
            )
            submit_result = await _try_submit_synthesis_order(provider, built["rows"])
            job_id = await _create_synthesis_job(
                account_id=account_id,
                provider=provider,
                status="submitted" if submit_result["submitted"] else "not_configured",
                worklist_rows=built["rows"],
                n_entries=built["n_entries"],
                n_skipped_no_smiles=built["n_skipped_no_smiles"],
                provider_configured=submit_result["submitted"],
                reproducibility_receipt=receipt,
                callback_url=None,
            )
            return {
                "job_id": job_id,
                "job_status": "submitted" if submit_result["submitted"] else "not_configured",
                "provider": provider,
                "provider_configured": submit_result["submitted"],
                "provider_note": submit_result["reason"],
                "n_entries": built["n_entries"],
                "n_skipped_no_smiles": built["n_skipped_no_smiles"],
                "reproducibility_receipt": receipt,
                "export_endpoint": f"/api/v1/pharma/synthesis/worklist/{job_id}/export",
            }

        return {"error": f"Unknown tool: {tool_name}"}
    except Exception as exc:
        logger.warning("tool %s error: %s", tool_name, exc)
        return {"error": str(exc)}


# ─── BYOK LLM provider (optional) ────────────────────────────────────────────
#
# 2026-08-07 (session 231, BYOK client agent): replaced the single
# server-wide ANTHROPIC_API_KEY with a per-client, per-provider stored key
# (api/db/models.py::ClientLLMCredential, encrypted at rest via
# api/utils/credential_vault.py). Falls back to the existing rule-based
# responder when the client has not configured a key -- unchanged behavior
# for clients who never opt into BYOK.

async def _get_llm_provider(session: AgentSession):
    """Return an api.utils.llm_providers.LLMProvider for this client, or None."""
    try:
        from api.db.database import AsyncSessionLocal
        from sqlalchemy import text as _sql_text
        from api.utils.credential_vault import decrypt_credential
        from api.utils.llm_providers import get_provider

        async with AsyncSessionLocal() as db_session:
            row = (await db_session.execute(_sql_text("""
                SELECT provider, encrypted_key, model_override
                FROM client_llm_credentials
                WHERE user_id = :user_id AND is_active = TRUE
                ORDER BY updated_at DESC
                LIMIT 1
            """), {"user_id": session.user_id})).first()

        if row is None:
            return None

        plaintext_key = decrypt_credential(row.encrypted_key)
        return get_provider(row.provider, plaintext_key, model=row.model_override)
    except Exception as exc:
        # Never let a credential-lookup/decrypt failure crash the turn --
        # degrade to rule-based, same as a missing key.
        logger.warning("BYOK provider lookup failed for session %s: %s", session.session_id, exc)
        return None


# ─── Rule-based fallback (works without Anthropic API key) ───────────────────

_MOLECULE_RE = re.compile(
    r'\b(ibuprofen|aspirin|paracetamol|caffeine|dopamine|serotonin|insulin|penicillin|'
    r'morphine|codeine|warfarin|metformin|atorvastatin|'
    # EGFR-inhibitor set this platform's own UI quick-start templates and
    # research validation (docs/reports/PHARMA_REAL_WORLD_VALIDATION) name
    # by name -- missing here meant the rule-based fallback couldn't
    # recognize the exact compounds the product showcases as examples.
    r'gefitinib|erlotinib|osimertinib|afatinib|lapatinib)\b',
    re.I
)
_PROTEIN_RE = re.compile(
    r'\b(insulin|p53|brca1|brca2|hemoglobin|albumin|collagen|keratin|actin|myosin|'
    r'tp53|egfr|her2|ace2|spike protein)\b',
    re.I
)
# K-310 (19.09.2026, audit/findings/K.md, live-verified via the new
# floating widget): "Знайди структуру білка KRAS" fell through to the
# generic help response -- _PROTEIN_RE above is a fixed ~13-name
# whitelist, and KRAS (a major, real oncology target) simply isn't on
# it, nor could any future target be without another code change.
# protein_lookup itself (_execute_tool -> alphafold_client.fetch_protein)
# already handles a genuinely unknown name honestly ("не знайдено в
# UniProt/AlphaFold") -- the real gap was the GATE deciding whether to
# even try, not the tool itself. This trigger-phrase pattern lets any
# explicitly-named protein reach the real API (which decides found/not
# found), instead of a permanently-incomplete hardcoded list silently
# rejecting valid queries before they're ever attempted.
_PROTEIN_TRIGGER_RE = re.compile(
    r'(?:білок[а-яіїєU]*|protein|структур[а-яіїєU]*)\s+(?:\w+\s+){0,2}?'
    r'([A-Za-z][A-Za-z0-9-]{1,24})\b',
    re.I
)
_SMILES_RE = re.compile(r'[A-Z][a-z]?(?:\d+)?(?:[A-Z][a-z]?(?:\d+)?)+')


async def _rule_based_response(
    message: str,
    session: AgentSession,
) -> tuple[str, list]:
    """
    Rule-based fallback when no Anthropic API key.
    Returns (text_response, tool_calls_executed).
    """
    msg_lower = message.lower()
    tool_results = []

    # Detect intent for the branches that have no dedicated name regex
    is_compute_query = any(kw in msg_lower for kw in [
        "compute", "amplitude", "qubits", "obchysly", "обчисл", "розрахунок"
    ])
    is_certify_query = any(kw in msg_lower for kw in [
        "certif", "eu ai act", "сертифік", "compliance", "article 9"
    ])

    # Extract molecule/protein name from text. A regex match on a specific
    # named compound or target IS the intent signal -- a message containing
    # "Gefitinib" or "EGFR" doesn't also need a generic trigger word like
    # "molecule"/"protein" to be recognized (that extra AND-gate used to
    # silently suppress correct matches: _PROTEIN_RE already recognizes
    # "egfr"/"her2"/"ace2", but none of those were in the old keyword list,
    # so a message that only named the target -- no generic word at all --
    # fell straight through to the generic help response).
    mol_match = _MOLECULE_RE.search(message)
    # K-310: an explicit trigger phrase ("білок X"/"структуру білка X"/
    # "protein X") is tried FIRST -- it reaches the real protein_lookup
    # tool (and its honest found/not-found answer) for ANY named target,
    # not just the ~13 on the fixed _PROTEIN_RE whitelist below. That
    # whitelist stays as a fallback for a bare mention with no trigger
    # word at all (e.g. "Tell me about EGFR signaling").
    prot_match = _PROTEIN_TRIGGER_RE.search(message) or _PROTEIN_RE.search(message)

    if mol_match:
        mol_name = mol_match.group(0)
        tool_result = await _execute_tool("pharma_lookup", {"molecule": mol_name})
        tool_results.append(("pharma_lookup", tool_result))

        if tool_result.get("found"):
            return _format_molecule_response(mol_name, tool_result, session), tool_results
        else:
            return (
                f"Молекула **{mol_name}** не знайдена в PubChem. "
                f"Перевірте назву або спробуйте SMILES/формулу.",
                tool_results,
            )

    elif prot_match:
        # Both _PROTEIN_TRIGGER_RE and _PROTEIN_RE capture the actual name
        # in group(1) -- for _PROTEIN_RE the whole pattern IS the single
        # capture group so group(1) == group(0) there (live-verified);
        # for _PROTEIN_TRIGGER_RE group(0) also includes the "білок"/
        # "структуру" trigger-phrase prefix, so group(1) is required.
        prot_name = prot_match.group(1)
        tool_result = await _execute_tool("protein_lookup", {"protein": prot_name})
        tool_results.append(("protein_lookup", tool_result))

        if tool_result.get("found"):
            return _format_protein_response(prot_name, tool_result, session), tool_results
        else:
            return (
                f"Білок **{prot_name}** не знайдено в UniProt/AlphaFold. "
                f"Спробуйте UniProt ID (наприклад: P01308).",
                tool_results,
            )

    elif is_compute_query:
        tool_result = await _execute_tool("aqoe_compute", {"qubits": 100, "targets": [1.0]})
        tool_results.append(("aqoe_compute", tool_result))
        return _format_compute_response(tool_result, session), tool_results

    elif is_certify_query:
        return (
            "EU AI Act сертифікація доступна через endpoint `/api/v1/pharma-chem/lookup` з параметром `certify: true`. "
            "Також: `/api/v1/compliance/certify` для повного звіту Article 9.",
            tool_results,
        )

    # Generic help response
    return _format_help_response(session), tool_results


def _format_molecule_response(name: str, data: dict, session: AgentSession) -> str:
    if session.user_level == UserLevel.BEGINNER:
        return (
            f"✅ Молекулу **{name}** знайдено!\n\n"
            f"| Властивість | Значення |\n|---|---|\n"
            f"| Формула | {data.get('formula', '—')} |\n"
            f"| Молекулярна маса | {data.get('mw', '—')} г/моль |\n"
            f"| PubChem CID | {data.get('cid', '—')} |\n\n"
            f"SMILES: `{data.get('smiles', '—')}`\n\n"
            f"**Що далі?** Можу зробити ADMET аналіз (чи підходить як ліки) або "
            f"знайти схожі молекули."
        )
    return (
        f"**{name}** | CID: {data.get('cid')} | Formula: {data.get('formula')} | "
        f"MW: {data.get('mw')} g/mol\nSMILES: `{data.get('smiles')}`"
    )


def _format_protein_response(name: str, data: dict, session: AgentSession) -> str:
    tier_emoji = {"very_high": "🟢", "confident": "🟡", "low": "🟠", "very_low": "🔴"}.get(
        data.get("confidence_tier", ""), "⚪"
    )
    if session.user_level == UserLevel.BEGINNER:
        plddt = data.get("plddt_score", "—")
        return (
            f"✅ Білок **{name}** знайдено!\n\n"
            f"| Параметр | Значення |\n|---|---|\n"
            f"| UniProt ID | {data.get('uniprot_id', '—')} |\n"
            f"| Організм | {data.get('organism', '—')} |\n"
            f"| Довжина | {data.get('sequence_length', '—')} амінокислот |\n"
            f"| pLDDT (якість структури) | {plddt}/100 {tier_emoji} |\n\n"
            f"pLDDT > 90 = дуже надійна структура. "
            f"{'Структура доступна в AlphaFold DB.' if data.get('has_structure') else 'Структура поки недоступна.'}"
        )
    return (
        f"**{name}** | {data.get('uniprot_id')} | {data.get('organism')} | "
        f"{data.get('sequence_length')} aa | pLDDT: {data.get('plddt_score')} {tier_emoji} | "
        f"Structure: {'✓' if data.get('has_structure') else '✗'}"
    )


def _format_compute_response(data: dict, session: AgentSession) -> str:
    comps = data.get("computations", [])
    amp = comps[0]["amplitude"] if comps else "—"
    engine = comps[0]["engine"] if comps else "—"
    if session.user_level == UserLevel.BEGINNER:
        return (
            f"✅ AQOE обчислення виконано!\n\n"
            f"**Амплітуда**: {amp:.6f}\n"
            f"**Формула**: cos²(2εθ) — аналітична, не квантова симуляція\n"
            f"**Двигун**: {engine}\n"
            f"**Час**: ~0.001ms (O(1) — миттєво)\n\n"
            f"Амплітуда близька до 1.0 = висока впевненість у результаті."
        )
    return f"amplitude={amp:.8f} | engine={engine} | formula=cos²(2εθ) | O(1)"


def _format_help_response(session: AgentSession) -> str:
    mode_desc = {
        AgentMode.MANUAL: "чекаю ваших запитів",
        AgentMode.SEMI_AUTO: "моніторю та автоматично втручаюсь при помилках",
        AgentMode.AUTO: "виконую повний pipeline автономно",
    }
    if session.user_level == UserLevel.BEGINNER:
        return (
            f"Привіт! Я AQOE Lab Assistant (режим: **{session.mode.value}** — {mode_desc[session.mode]}).\n\n"
            f"Що я можу:\n"
            f"- 🔬 Знайти молекулу: *'Знайди Ibuprofen'* або *'Aspirin'*\n"
            f"- 🧬 Знайти білок: *'Структура insulin'* або *'p53 людини'*\n"
            f"- ⚗️ Квантова хімія: *'VQE для H2O'*, *'кінетика CH4+O2'*, *'ентальпія CO2+H2O'*\n"
            f"- ⚡ Обчислити амплітуду AQOE: *'Обчисли з 100 кубітами'*\n"
            f"- 📜 Сертифікація EU AI Act Article 9 для публікації\n\n"
            f"Просто напишіть, що вам потрібно — звичайною мовою!"
        )
    return (
        f"AQOE Lab Assistant | mode={session.mode.value} | level={session.user_level.value}\n"
        f"Tools: pharma_lookup, protein_lookup, aqoe_compute, chemistry, optimize, certify,\n"
        f"       security_audit, list_my_compounds, pharma_discovery_screen, plate_layout,\n"
        f"       verify_reproducibility, synthesis_executor\n"
        f"  chemistry ops: vqe_compute, bond_analysis, reaction_kinetics, electronegativity,\n"
        f"                 ionization_potential, reaction_enthalpy, mol_properties\n"
        f"  optimize domains: logistics, finance, pharma, defense, government\n"
        f"  pharma_discovery_screen -> plate_layout -> verify_reproducibility: real SMILES\n"
        f"    needed for plate_layout, only present when pharma_discovery_screen is called\n"
        f"    with use_real_library=True against your own uploaded compounds\n"
        f"  synthesis_executor: STUB, generates a Strateos/Emerald worklist file from real-\n"
        f"    SMILES candidates; no real provider connection exists in this deployment\n"
        f"API: POST /lab/session/{{id}}/ask"
    )


# ─── Semi-auto error detection ────────────────────────────────────────────────

def _detect_errors(message: str) -> list[str]:
    """Detect parameter and semantic issues in user messages for SEMI_AUTO mode."""
    issues: list[str] = []

    # ── qubits range + tier awareness ────────────────────────────────────────
    qubits_match = re.search(r'qubits?\s*[=:]\s*(\d+)', message, re.I)
    if qubits_match:
        q = int(qubits_match.group(1))
        if q < 2:
            issues.append(f"qubits={q} — мінімальне значення 2")
        elif q > 5_000_000_000:
            issues.append(
                f"qubits={q} перевищує WASM Unlimited максимум (5 000 000 000) — "
                f"auto-cap буде застосовано"
            )
        elif q > 1_023:
            issues.append(
                f"qubits={q} > 1023 → потребує Professional/Enterprise tier (WASM engine). "
                f"Starter tier підтримує лише до 1023 (Rust Native)."
            )

    # ── SMILES bracket balance check ─────────────────────────────────────────
    smiles_candidates = re.findall(r'[A-Z][a-z]?(?:[=#\-\+\[\]()0-9@\/\\]{2,})', message)
    for smi in smiles_candidates:
        opens = smi.count("(") + smi.count("[")
        closes = smi.count(")") + smi.count("]")
        if opens != closes:
            issues.append(
                f"Можливо невалідний SMILES '{smi[:30]}' — "
                f"незбалансовані дужки ({opens} відкр. vs {closes} закр.)"
            )

    # ── temperature range for chemistry ──────────────────────────────────────
    temp_match = re.search(r'temperature[_\s]*k?\s*[=:]\s*([\d.]+)', message, re.I)
    if temp_match:
        temp = float(temp_match.group(1))
        if temp < 1.0:
            issues.append(f"temperature_k={temp} — нижче мінімуму (1 K = −272°C)")
        elif temp > 5000.0:
            issues.append(f"temperature_k={temp} > 5000 K — поза допустимим діапазоном хімічних розрахунків")

    # ── common molecule name typos ────────────────────────────────────────────
    _TYPOS: dict[str, str] = {
        "ibuprofin":    "Ibuprofen",
        "ibuprofon":    "Ibuprofen",
        "asprin":       "Aspirin",
        "acetominophen":"Paracetamol",
        "acetaminophen":"Paracetamol",
        "penicilin":    "Penicillin",
        "morfine":      "Morphine",
        "warferin":     "Warfarin",
        "metformine":   "Metformin",
        "atorvastatin": "Atorvastatin",  # correct, keep
    }
    msg_lower = message.lower()
    for typo, correct in _TYPOS.items():
        if typo in msg_lower and typo != correct.lower():
            issues.append(f"Можлива опечатка: '{typo}' → правильно '{correct}'")

    # ── confidence/amplitude out of [0,1] range ───────────────────────────────
    amp_match = re.search(r'amplitude\s*[=:]\s*([\d.]+)', message, re.I)
    if amp_match:
        amp = float(amp_match.group(1))
        if amp < 0.0 or amp > 1.0:
            issues.append(
                f"amplitude={amp} — має бути в діапазоні [0.0, 1.0]. "
                f"Для holomisha_verify: [0.001, 0.9999]."
            )

    return issues


# ─── Main agent entry point ───────────────────────────────────────────────────

async def agent_respond(session: AgentSession, user_message: str) -> dict:
    """
    Process one user message and return agent response.

    Returns:
        {
            "response": str,           # текст відповіді агента
            "mode": str,               # поточний режим
            "tools_called": list,      # які інструменти були викликані
            "errors_detected": list,   # виявлені помилки (semi_auto)
            "session_id": str,
        }
    """
    # Serialize turns on the same session -- see _SESSION_LOCKS comment.
    # Concurrent /ask calls (client retry, double-click, a second tab) used
    # to race directly on session.history; now the second call simply waits
    # for the first turn to finish before reading/mutating it.
    async with _get_session_lock(session.session_id):
        session.add_message("user", user_message)

        errors_detected: list[str] = []
        tools_called: list[dict] = []

        # SEMI_AUTO: detect parameter/semantic errors before processing
        if session.mode == AgentMode.SEMI_AUTO:
            errors_detected = _detect_errors(user_message)
            if errors_detected:
                session.error_count += len(errors_detected)

        # History compaction — prevent context overflow on long sessions
        if len(session.history) > _HISTORY_COMPACT_AT:
            session.history = session.history[-(_HISTORY_KEEP * 2):]
            logger.debug("Compacted session %s history to %d messages", session.session_id, len(session.history))

        # Try the client's own BYOK LLM provider first
        provider = await _get_llm_provider(session)
        if provider:
            # engine comes FROM the call, not from provider's truthiness --
            # _llm_respond silently falls back to rule-based internally on
            # any provider exception, so only it knows what really ran.
            response_text, tools_called, engine = await _llm_respond(
                provider, session, user_message
            )
        else:
            # Rule-based fallback
            response_text, raw_tools = await _rule_based_response(user_message, session)
            tools_called = [
                {"tool": t[0], "result_keys": list(t[1].keys()), "result_preview": _bounded_preview(t[1])}
                for t in raw_tools
            ]
            engine = "rule_based"

        # SEMI_AUTO: prepend error notice if issues found
        if session.mode == AgentMode.SEMI_AUTO and errors_detected:
            error_prefix = "⚠️ **Виявлено проблеми — автоматичне виправлення:**\n"
            for err in errors_detected:
                error_prefix += f"  • {err}\n"
            error_prefix += "\n"
            response_text = error_prefix + response_text

        session.add_message("assistant", response_text)

        # Persist to Redis (fast hot-path cache) and Postgres (durable
        # system of record — see lab_chat_sessions_001 migration). Title is
        # derived once, on the very first user turn of this session.
        asyncio.ensure_future(_save_session_redis(session))
        title = _derive_session_title(user_message) if session.total_turns == 1 else None
        asyncio.ensure_future(_persist_session_pg(session, title=title))

        # Training corpus — opt-in only, checked LIVE every turn (not cached at
        # session start) so revoking consent mid-session takes effect
        # immediately, not just for new sessions.
        if await _check_training_consent(session.user_id):
            asyncio.ensure_future(_persist_training_turn(session, "user", user_message))
            asyncio.ensure_future(
                _persist_training_turn(session, "assistant", response_text, tools_called)
            )

        return {
            "response": response_text,
            "mode": session.mode.value,
            "user_level": session.user_level.value,
            "tools_called": tools_called,
            "errors_detected": errors_detected,
            "session_id": session.session_id,
            "turn": session.total_turns,
            # K-311: "llm" (real BYOK model) or "rule_based" (pattern-
            # matching fallback, no key configured or the LLM call itself
            # failed) -- the frontend shows this per message so a user
            # never mistakes a narrow template match for full understanding.
            "engine": engine,
        }


_MAX_LLM_TOOL_ITERATIONS = 5


async def _complete_with_retry(provider, messages, tools, system, session_id: str):
    """provider.complete() with one immediate retry on EmptyProviderResponse.

    Live-observed on OpenRouter free-tier models: an occasional HTTP-200-
    with-no-choices response under multi-turn tool load. A single retry
    clears it in practice; a second failure propagates to the caller.
    """
    from api.utils.llm_providers import EmptyProviderResponse

    try:
        return await asyncio.to_thread(provider.complete, messages, tools=tools, system=system)
    except EmptyProviderResponse:
        logger.warning(
            "Empty completion from provider for session %s -- retrying once", session_id,
        )
        return await asyncio.to_thread(provider.complete, messages, tools=tools, system=system)


async def _llm_respond(provider, session: AgentSession, user_message: str) -> tuple[str, list, str]:
    """Use the client's own BYOK LLM provider with AQOE tools.

    Provider-agnostic (api/utils/llm_providers.py::LLMProvider contract) --
    replaces the old Anthropic-SDK-specific _anthropic_respond. Tool-call
    results are fed back as plain-text synthetic turns (same simplified,
    cross-provider-safe encoding already live-verified in
    agent_shells/pharma_screening_assistant/shell/agent.py, session 230)
    rather than each provider's native structured tool-result format --
    simpler and uniform across Anthropic/Gemini/OpenAI-compatible.

    K-311 (19.09.2026, audit/findings/K.md): partner, live-observed
    confusion from the rule-based fallback's narrow pattern matching --
    "Розумний чи шаблонний" (smart or template-based) should be visible
    per message in the UI. Returns a 3rd element, the REAL engine used
    ("llm" or "rule_based") -- this function already silently falls back
    to rule-based internally on any provider exception (see except below,
    pre-existing behavior, unchanged), so the caller cannot honestly
    infer the engine from whether a provider object was passed in; it
    must ask this function what actually happened.
    """
    try:
        system_prompt = _get_system_prompt(session.mode, session.user_level)

        # Build messages (last 20 turns to stay within context)
        messages = session.history[-40:-1] if len(session.history) > 1 else []
        messages.append({"role": "user", "content": user_message})

        tools_called = []
        response_text = ""

        for _ in range(_MAX_LLM_TOOL_ITERATIONS):
            resp = await _complete_with_retry(
                provider, messages, TOOL_DEFINITIONS, system_prompt, session.session_id
            )

            if not resp.tool_calls:
                response_text = resp.text
                break

            messages.append({"role": "assistant", "content": resp.text or ""})
            for call in resp.tool_calls:
                tool_result = await _execute_tool(call.name, call.arguments, account_id=session.account_id)
                tools_called.append({
                    "tool": call.name,
                    "input": call.arguments,
                    "result_keys": list(tool_result.keys()),
                    "result_preview": _bounded_preview(tool_result),
                })
                messages.append({
                    "role": "user",
                    "content": f"[tool_result:{call.name}] {json.dumps(tool_result, ensure_ascii=False)}",
                })
        else:
            # Model never stopped calling tools on its own within the cap --
            # force one final answer-only round (tools=None, so it *cannot*
            # call another tool) so whatever was already gathered in
            # `messages` gets synthesized into a real answer instead of
            # being silently discarded behind a generic "limit reached" line.
            final_resp = await _complete_with_retry(
                provider, messages, None, system_prompt, session.session_id
            )
            response_text = final_resp.text or "Досягнуто ліміту кроків інструментів для цього ходу."

        return response_text or "Готово.", tools_called, "llm"

    except Exception as exc:
        logger.warning("BYOK LLM provider error: %s — falling back to rule-based", exc)
        text, raw_tools = await _rule_based_response(user_message, session)
        tools = [
            {"tool": t[0], "result_keys": list(t[1].keys()), "result_preview": _bounded_preview(t[1])}
            for t in raw_tools
        ]
        return text, tools, "rule_based"


# ─── Auto mode: full pipeline ─────────────────────────────────────────────────

async def auto_pipeline(
    goal: str, user_id: str, user_level: UserLevel = UserLevel.PROFESSIONAL
) -> dict:
    """
    Fully autonomous pipeline for AUTO mode.
    Parses goal → selects tools → executes → returns complete report.
    """
    session = create_session(AgentMode.AUTO, user_level, user_id)
    steps = []
    errors = []

    # Step 1: detect what's being asked
    mol_match = _MOLECULE_RE.search(goal)
    prot_match = _PROTEIN_RE.search(goal)

    # Step 2: execute tools
    if mol_match:
        mol_name = mol_match.group(0)
        mol_result = await _execute_tool("pharma_lookup", {"molecule": mol_name, "run_admet": True})
        steps.append({"step": "molecule_lookup", "target": mol_name, "result": mol_result})

    if prot_match:
        prot_name = prot_match.group(0)
        prot_result = await _execute_tool("protein_lookup", {"protein": prot_name, "organism": "human"})
        steps.append({"step": "protein_lookup", "target": prot_name, "result": prot_result})

    # Step 3: AQOE computation
    aqoe_result = await _execute_tool("aqoe_compute", {"qubits": 100, "targets": [1.0, 0.5]})
    steps.append({"step": "aqoe_compute", "result": aqoe_result})

    # Step 4: Auto-certify — uses real EU AI Act Article 9 pipeline
    cert_result = await _execute_tool("certify", {
        "result": {"steps": len(steps), "goal": goal, "pipeline": "auto"},
        "domain": "pharma",
    })
    steps.append({"step": "certification", "result": cert_result})

    # Step 5: Build report
    report = _build_auto_report(goal, steps, user_level)

    return {
        "status": "completed",
        "goal": goal,
        "pipeline_steps": len(steps),
        "steps": steps,
        "report": report,
        "certificate": cert_result,
        "session_id": session.session_id,
        "errors": errors,
    }


def _build_auto_report(goal: str, steps: list, level: UserLevel) -> str:
    mol_step = next((s for s in steps if s["step"] == "molecule_lookup"), None)
    prot_step = next((s for s in steps if s["step"] == "protein_lookup"), None)
    aqoe_step = next((s for s in steps if s["step"] == "aqoe_compute"), None)
    cert_step = next((s for s in steps if s["step"] == "certification"), None)

    lines = [f"# AQOE Auto-Pipeline Report\n**Goal**: {goal}\n"]

    if mol_step and mol_step["result"].get("found"):
        d = mol_step["result"]
        lines.append(
            f"## Molecule\n"
            f"- **{d.get('name', mol_step['target'])}** | CID: {d.get('cid')} | "
            f"Formula: {d.get('formula')} | MW: {d.get('mw')} g/mol\n"
            f"- SMILES: `{d.get('smiles', '—')}`\n"
        )

    if prot_step and prot_step["result"].get("found"):
        d = prot_step["result"]
        lines.append(
            f"## Protein\n"
            f"- **{d.get('protein_name', prot_step['target'])}** | {d.get('uniprot_id')}\n"
            f"- pLDDT: {d.get('plddt_score', '—')} ({d.get('confidence_tier', '—')})\n"
        )

    if aqoe_step:
        comps = aqoe_step["result"].get("computations", [])
        if comps:
            lines.append(
                f"## AQOE Computation\n"
                f"- Amplitude: {comps[0]['amplitude']:.6f} | Engine: {comps[0]['engine']}\n"
                f"- Formula: cos²(2εθ), O(1) analytical\n"
            )

    if cert_step:
        c = cert_step["result"]
        lines.append(
            f"## Certification\n"
            f"- Certificate: `{c.get('certificate_id')}`\n"
            f"- Standard: {c.get('standard')}\n"
            f"- SHA-256: `{c.get('sha256', '—')[:32]}...`\n"
        )

    if level == UserLevel.BEGINNER:
        lines.append(
            f"\n## What this means for your research\n"
            f"The analysis is complete and certified. "
            f"You can use the Certificate ID in your publication as proof of computational compliance.\n"
        )

    return "\n".join(lines)
