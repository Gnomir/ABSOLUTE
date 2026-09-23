# -*- coding: utf-8 -*-
"""
AQUADialogueAgent API Router
Exposes the Infinite Context Dialogue Agent via REST endpoints.
Classification: ULTRA-SECRET
"""
import asyncio
from typing import Dict, List

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

try:
    import torch
    from core.nano_aqua_model import NanoAQUAModel
    from core.aqua_dialogue_agent import AQUADialogueAgent
    _TORCH_AVAILABLE = True
except Exception:
    # ISS-001 FIX: Catch Exception (not just ImportError) to handle:
    # - ImportError: torch not installed
    # - OSError: torch installed but DLL init fails (WinError 1114 on low-RAM hardware)
    # - RuntimeError: other torch initialization errors
    _TORCH_AVAILABLE = False
    NanoAQUAModel = None
    AQUADialogueAgent = None

router = APIRouter()

# 2026-08-25 (K-123/K-125): this used to be one module-global `_agent`
# shared by every caller -- every request from every license key wrote
# into and read from the exact same history_tokens/PagedGroverCache,
# no isolation at all. Keyed per license_key instead (the caller's
# identity for this endpoint -- see api/middleware/license_checker.py's
# new "/api/v1/dialogue" quantum_paths entry, which is what makes
# request.state.license_key reliably available here). Same bounded-
# dict + oldest-eviction technique already proven in
# api/utils/lab_agent.py::_store_session/_SESSIONS.
_agents: Dict[str, "AQUADialogueAgent"] = {}
_agent_locks: Dict[str, asyncio.Lock] = {}
_MAX_AGENTS = 1000

def _get_agent_lock(key: str) -> asyncio.Lock:
    # Same per-key asyncio.Lock pattern already proven in
    # api/utils/lab_agent.py::_get_session_lock -- found and fixed a
    # live race there (two overlapping requests for the same session
    # both mutating history concurrently); the same race is possible
    # here for the same reason (mutable list + cache, no guard).
    lock = _agent_locks.get(key)
    if lock is None:
        lock = asyncio.Lock()
        _agent_locks[key] = lock
    return lock

def get_agent(key: str):
    if not _TORCH_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Діалоговий агент потребує PyTorch. Встановіть через: pip install torch"
        )
    if key not in _agents:
        if len(_agents) >= _MAX_AGENTS:
            oldest = next(iter(_agents))
            _agent_locks.pop(oldest, None)
            del _agents[oldest]
        # Initialize a default NanoAQUAModel for the agent
        vocab_size = 50257  # Standard GPT-2 vocab size for realism, though it's a stub
        model = NanoAQUAModel(vocab_size=vocab_size, d_model=16, num_layers=1, num_heads=1)

        # Initialize the Dialogue Agent with 1M tokens capacity limit logically (here 8192 for POC)
        _agents[key] = AQUADialogueAgent(model, max_tokens=8192, page_size=16)
    return _agents[key]

def _require_license_key(request: Request) -> str:
    # Defensive second gate: after the license_checker middleware fix
    # above, a request without a real X-License-Key never reaches this
    # far (middleware itself 401s it). Kept explicit so this handler
    # stays correct even if that middleware entry is ever reverted --
    # this is the second rail, not the only one.
    key = getattr(request.state, "license_key", None)
    if not key:
        raise HTTPException(status_code=401, detail="Для /dialogue/* потрібен X-License-Key")
    return key

# --- Request / Response Models ---

class MessageRequest(BaseModel):
    tokens: List[int] = Field(..., description="List of token IDs to ingest into the agent's memory.")

class MessageResponse(BaseModel):
    status: str
    evicted_blocks: int
    active_tokens: int
    message: str

class ReplyRequest(BaseModel):
    max_new_tokens: int = Field(50, ge=1, le=2048, description="Maximum number of tokens to generate.")

class ReplyResponse(BaseModel):
    reply_tokens: List[int]
    status: str

# --- Endpoints ---

@router.post("/dialogue/message", response_model=MessageResponse, tags=["dialogue"])
async def add_message(body: MessageRequest, request: Request):
    """
    Ingests new tokens into the dialogue agent's memory.
    Calculates Grover amplitude and triggers O(1) eviction of low-amplitude (irrelevant) tokens.
    """
    if not body.tokens:
        raise HTTPException(status_code=400, detail="Список токенів не може бути порожнім.")

    key = _require_license_key(request)
    agent = get_agent(key)
    try:
        async with _get_agent_lock(key):
            evicted = agent.add_message(body.tokens)
            active = agent.cache.active_token_count
        return MessageResponse(
            status="success",
            evicted_blocks=evicted,
            active_tokens=active,
            message=f"Ingested {len(body.tokens)} tokens. Evicted {evicted} blocks."
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/dialogue/reply", response_model=ReplyResponse, tags=["dialogue"])
async def generate_reply(body: ReplyRequest, request: Request):
    """
    Generates a reply using the high-amplitude tokens currently surviving in the PagedGroverCache.
    """
    key = _require_license_key(request)
    agent = get_agent(key)
    try:
        async with _get_agent_lock(key):
            reply = agent.generate_reply(max_new_tokens=body.max_new_tokens)
        return ReplyResponse(
            reply_tokens=reply,
            status="success"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
