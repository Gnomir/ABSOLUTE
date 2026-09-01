"""
BYOK credential storage for Synthesis Executor providers (Strateos/Emerald).

K-197 (01.09.2026, audit/findings/K.md): before this module, core/
synthesis_executor.py's _try_submit_synthesis_order() only ever checked a
single global, server-wide STRATEOS_API_KEY/EMERALD_API_KEY env var -- no
way for an individual lab/scientist account (the actual "API provider" in
this domain, per partner's own framing: "API постачальника - це і є
лабораторії в яких працюють науковці") to use their own credential. This
follows api/utils/credential_vault.py + api/routes/lab_assistant.py's
POST/GET/DELETE /lab/credentials pattern exactly (same encryption
primitive, same never-return-plaintext discipline, same upsert-by-
(account, provider) shape) -- see that module for the security rationale.

Same raw-SQL-via-AsyncSessionLocal convention as api/utils/synthesis_jobs.py
(this file's sibling), not an ORM model.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import text

from api.db.database import AsyncSessionLocal
from api.utils.credential_vault import encrypt_credential, decrypt_credential, last4


def _isoformat(dt) -> Optional[str]:
    return dt.isoformat() if dt else None


async def save_credential(
    account_id: str, provider: str, api_key: str,
) -> dict:
    """Encrypt and upsert (account_id, provider). Never returns the plaintext key."""
    encrypted = encrypt_credential(api_key)
    tail = last4(api_key)

    async with AsyncSessionLocal() as session:
        await session.execute(text("""
            INSERT INTO synthesis_provider_credentials
                (account_id, provider, encrypted_key, key_last4, is_active, updated_at)
            VALUES
                (:account_id, :provider, :encrypted_key, :key_last4, TRUE, NOW())
            ON CONFLICT (account_id, provider) DO UPDATE SET
                encrypted_key = EXCLUDED.encrypted_key,
                key_last4 = EXCLUDED.key_last4,
                is_active = TRUE,
                updated_at = NOW()
        """), {
            "account_id": account_id,
            "provider": provider,
            "encrypted_key": encrypted,
            "key_last4": tail,
        })
        await session.commit()

    return {"provider": provider, "key_last4": tail, "saved": True}


async def list_credentials(account_id: str) -> list[dict]:
    """Configured providers for this account -- NEVER the key itself."""
    async with AsyncSessionLocal() as session:
        rows = await session.execute(text("""
            SELECT provider, key_last4, is_active, updated_at
            FROM synthesis_provider_credentials
            WHERE account_id = :account_id
            ORDER BY provider
        """), {"account_id": account_id})
        return [
            {
                "provider": r.provider,
                "key_last4": r.key_last4,
                "is_active": r.is_active,
                "updated_at": _isoformat(r.updated_at),
            }
            for r in rows
        ]


async def delete_credential(account_id: str, provider: str) -> bool:
    """Returns True if a row was actually deleted."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(text("""
            DELETE FROM synthesis_provider_credentials
            WHERE account_id = :account_id AND provider = :provider
        """), {"account_id": account_id, "provider": provider})
        await session.commit()
    return result.rowcount > 0


async def get_decrypted_key(account_id: str, provider: str) -> Optional[str]:
    """Look up and decrypt this account's own BYOK key for `provider`, if any
    active one is stored. Returns None if not configured (caller falls back
    to the platform-wide env var -- "Якщо не має то апі наше", partner
    01.09.2026) or is_active=False."""
    async with AsyncSessionLocal() as session:
        row = await session.execute(text("""
            SELECT encrypted_key FROM synthesis_provider_credentials
            WHERE account_id = :account_id AND provider = :provider AND is_active = TRUE
        """), {"account_id": account_id, "provider": provider})
        rec = row.fetchone()
    if not rec:
        return None
    return decrypt_credential(rec._mapping["encrypted_key"])
