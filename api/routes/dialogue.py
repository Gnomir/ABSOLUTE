# -*- coding: utf-8 -*-
"""
AQUADialogueAgent API Router
Exposes the Infinite Context Dialogue Agent via REST endpoints.
Classification: ULTRA-SECRET
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List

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

# Global singleton agent
_agent = None

def get_agent():
    global _agent
    if not _TORCH_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Dialogue agent requires PyTorch. Install with: pip install torch"
        )
    if _agent is None:
        # Initialize a default NanoAQUAModel for the agent
        vocab_size = 50257  # Standard GPT-2 vocab size for realism, though it's a stub
        model = NanoAQUAModel(vocab_size=vocab_size, d_model=16, num_layers=1, num_heads=1)
        
        # Initialize the Dialogue Agent with 1M tokens capacity limit logically (here 8192 for POC)
        _agent = AQUADialogueAgent(model, max_tokens=8192, page_size=16)
    return _agent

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
async def add_message(request: MessageRequest):
    """
    Ingests new tokens into the dialogue agent's memory.
    Calculates Grover amplitude and triggers O(1) eviction of low-amplitude (irrelevant) tokens.
    """
    if not request.tokens:
        raise HTTPException(status_code=400, detail="Tokens list cannot be empty.")
    
    agent = get_agent()
    try:
        evicted = agent.add_message(request.tokens)
        active = agent.cache.active_token_count
        return MessageResponse(
            status="success",
            evicted_blocks=evicted,
            active_tokens=active,
            message=f"Ingested {len(request.tokens)} tokens. Evicted {evicted} blocks."
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/dialogue/reply", response_model=ReplyResponse, tags=["dialogue"])
async def generate_reply(request: ReplyRequest):
    """
    Generates a reply using the high-amplitude tokens currently surviving in the PagedGroverCache.
    """
    agent = get_agent()
    try:
        reply = agent.generate_reply(max_new_tokens=request.max_new_tokens)
        return ReplyResponse(
            reply_tokens=reply,
            status="success"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
