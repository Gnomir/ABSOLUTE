"""Developer key management — create, list, revoke, inspect usage, sandbox."""

from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aqoe._http import HttpTransport


class DeveloperKeysModule:
    """Manage AQOE developer API keys and sandbox.

    Access via ``client.developer``:

        client = aqoe.Client(api_key="aqoe_live_...")
        key = client.developer.create_key("my-app", tier="free")
        print(key["full_key"])   # shown once

        keys = client.developer.list_keys()
        usage = client.developer.key_usage(key["key_id"])
        client.developer.revoke_key(key["key_id"])

        result = client.developer.sandbox_compute(64)
        print(result["P"], result["nines"])
    """

    def __init__(self, http: "HttpTransport") -> None:
        self._http = http

    # ------------------------------------------------------------------
    # Key lifecycle
    # ------------------------------------------------------------------

    def create_key(
        self,
        name: str,
        *,
        tier: str = "free",
        environment: str = "test",
    ) -> dict:
        """Create a new developer API key.

        Args:
            name:        Human-readable label for this key.
            tier:        Tier: "free" | "developer" | "startup" | "scale" | "enterprise"
            environment: "test" (aqoe_test_...) or "live" (aqoe_live_...)

        Returns:
            dict with keys:
                key_id, name, tier, environment, created_at,
                full_key (shown once — store it securely)
        """
        if not name or not name.strip():
            from aqoe.exceptions import InvalidInputError
            raise InvalidInputError("name must be a non-empty string")
        valid_tiers = {"free", "developer", "startup", "scale", "enterprise"}
        if tier not in valid_tiers:
            from aqoe.exceptions import InvalidInputError
            raise InvalidInputError(f"tier must be one of {sorted(valid_tiers)}, got '{tier}'")
        if environment not in ("test", "live"):
            from aqoe.exceptions import InvalidInputError
            raise InvalidInputError("environment must be 'test' or 'live'")

        return self._http.post("/developer/keys", {
            "name": name.strip(),
            "tier": tier,
            "environment": environment,
        })

    def list_keys(self) -> list[dict]:
        """List all developer API keys for the authenticated account.

        Returns:
            List of key dicts (key_id, name, tier, environment,
            calls_today, calls_total, daily_call_limit, created_at, is_active)
        """
        result = self._http.get("/developer/keys")
        # Backend returns array directly
        if isinstance(result, list):
            return result
        # Defensive: if wrapped in a dict
        return result.get("keys", result.get("data", []))

    def revoke_key(self, key_id: str) -> dict:
        """Permanently revoke a developer API key.

        Args:
            key_id: The key_id returned by create_key() or list_keys()

        Returns:
            dict with status and message
        """
        if not key_id or not str(key_id).strip():
            from aqoe.exceptions import InvalidInputError
            raise InvalidInputError("key_id must be a non-empty string")
        return self._http.delete(f"/developer/keys/{key_id}")

    def key_usage(self, key_id: str) -> dict:
        """Get usage statistics for a specific API key.

        Args:
            key_id: The key_id to query

        Returns:
            dict with calls_today, calls_total, daily_call_limit,
            last_used_at, top_endpoints
        """
        if not key_id or not str(key_id).strip():
            from aqoe.exceptions import InvalidInputError
            raise InvalidInputError("key_id must be a non-empty string")
        return self._http.get(f"/developer/keys/{key_id}/usage")

    # ------------------------------------------------------------------
    # Tiers
    # ------------------------------------------------------------------

    def tiers(self) -> list[dict]:
        """Get available developer tiers and their limits.

        Returns:
            List of tier dicts (name, daily_call_limit, description, price_usd_month)
        """
        result = self._http.get("/developer/tiers")
        if isinstance(result, list):
            return result
        # Backend returns {"tiers": [...]}
        return result.get("tiers", [])

    # ------------------------------------------------------------------
    # Sandbox
    # ------------------------------------------------------------------

    def sandbox_compute(self, N: int) -> dict:
        """Compute AQPU O(1) amplitude for N in the sandbox (no billing).

        The sandbox runs the same cos²(2εθ) formula as the production engine
        but does not consume quota.

        Args:
            N: Search space size (1 ≤ N ≤ 5_000_000_000)

        Returns:
            dict with P, regime, theta, epsilon, nines, computation_time_ms
        """
        if not isinstance(N, int) or N < 1:
            from aqoe.exceptions import InvalidInputError
            raise InvalidInputError("N must be a positive integer")
        return self._http.post("/developer/sandbox/compute", {"N": N})
