"""
Team / Organization Accounts — API Routes

Shared credits and shared compound library for teams (e.g. university labs).
See api/utils/org_manager.py for the account-resolution model.

Endpoints:
  POST   /api/v1/org                        — create organization (caller becomes owner)
  GET    /api/v1/org/mine                   — list organizations the caller belongs to
  GET    /api/v1/org/{org_id}                — info + members + caller's role
  POST   /api/v1/org/{org_id}/members        — add member by email (owner only)
  DELETE /api/v1/org/{org_id}/members/{email} — remove member (owner only)
  GET    /api/v1/org/{org_id}/credits        — shared credit balance (members only)

Author: Inventor Mironov Mykhailo Viktorovych
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from api.utils import org_manager

logger = logging.getLogger(__name__)
router = APIRouter()


async def _current_user_id(request: Request) -> str:
    from api.middleware.jwt_auth import get_current_user_from_request as get_current_user

    user = await get_current_user(request)
    return user.get("user_id", user.get("sub", ""))


class CreateOrgRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)


class AddMemberRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)


@router.post("/org")
async def create_organization(payload: CreateOrgRequest, request: Request):
    user_id = await _current_user_id(request)
    org = await org_manager.create_organization(user_id, payload.name)
    return {"status": "ok", **org}


@router.get("/org/mine")
async def list_my_organizations(request: Request):
    user_id = await _current_user_id(request)
    orgs = await org_manager.list_my_orgs(user_id)
    return {"status": "ok", "organizations": orgs}


@router.get("/org/{org_id}")
async def get_organization(org_id: str, request: Request):
    user_id = await _current_user_id(request)
    role = await org_manager.get_role(org_id, user_id)
    if role is None:
        raise HTTPException(403, "You are not a member of this organization")

    org = await org_manager.get_organization(org_id)
    if org is None:
        raise HTTPException(404, "Organization not found")

    members = await org_manager.list_members(org_id)
    return {"status": "ok", **org, "your_role": role, "members": members}


@router.post("/org/{org_id}/members")
async def add_organization_member(org_id: str, payload: AddMemberRequest, request: Request):
    actor_id = await _current_user_id(request)
    member = await org_manager.add_member(org_id, actor_id, payload.email)
    return {"status": "ok", **member}


@router.delete("/org/{org_id}/members/{email}")
async def remove_organization_member(org_id: str, email: str, request: Request):
    actor_id = await _current_user_id(request)
    await org_manager.remove_member(org_id, actor_id, email)
    return {"status": "ok", "removed": email}


@router.get("/org/{org_id}/credits")
async def get_organization_credits(org_id: str, request: Request):
    from api.utils.credit_manager import get_balance

    user_id = await _current_user_id(request)
    role = await org_manager.get_role(org_id, user_id)
    if role is None:
        raise HTTPException(403, "You are not a member of this organization")

    balance = await get_balance(org_manager.org_account_id(org_id))
    return {"status": "ok", "org_id": org_id, "balance": balance}
