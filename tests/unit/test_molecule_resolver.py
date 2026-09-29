# -*- coding: utf-8 -*-
"""
Tests for api/utils/molecule_resolver.py's PubChem 503 retry logic.

2026-08-20: found reading real Lab Assistant chat history that a PubChem
lookup for a genuinely real drug (Gefitinib) failed with
"HTTP/1.1 503 PUGREST.ServerBusy" -- a transient upstream rate-limit signal
that every call site treated as a dead end with zero retry, indistinguishable
to the end user from "this molecule doesn't exist". Covers only the new
_get_with_retry/_post_with_retry helpers -- previously untested module.
"""
import os
import pytest
from unittest.mock import AsyncMock, MagicMock

os.environ.setdefault("TEST_MODE", "true")


def _resp(status_code: int, json_data: dict | None = None):
    r = MagicMock(status_code=status_code)
    r.json.return_value = json_data or {}
    return r


class TestGetWithRetry:
    @pytest.mark.asyncio
    async def test_succeeds_immediately_on_200(self):
        from api.utils.molecule_resolver import _get_with_retry
        http = AsyncMock()
        http.get = AsyncMock(return_value=_resp(200, {"ok": True}))
        r = await _get_with_retry(http, "https://x/y")
        assert r.status_code == 200
        assert http.get.await_count == 1

    @pytest.mark.asyncio
    async def test_retries_on_503_then_succeeds(self):
        from api.utils.molecule_resolver import _get_with_retry
        http = AsyncMock()
        http.get = AsyncMock(side_effect=[_resp(503), _resp(200, {"ok": True})])
        r = await _get_with_retry(http, "https://x/y")
        assert r.status_code == 200
        assert http.get.await_count == 2

    @pytest.mark.asyncio
    async def test_exhausts_retries_and_returns_last_failure(self):
        from api.utils.molecule_resolver import _get_with_retry, _MAX_RETRIES
        http = AsyncMock()
        http.get = AsyncMock(return_value=_resp(503))
        r = await _get_with_retry(http, "https://x/y")
        assert r.status_code == 503
        assert http.get.await_count == 1 + _MAX_RETRIES

    @pytest.mark.asyncio
    async def test_does_not_retry_non_503_errors(self):
        from api.utils.molecule_resolver import _get_with_retry
        http = AsyncMock()
        http.get = AsyncMock(return_value=_resp(404))
        r = await _get_with_retry(http, "https://x/y")
        assert r.status_code == 404
        assert http.get.await_count == 1


class TestPostWithRetry:
    @pytest.mark.asyncio
    async def test_retries_on_503_then_succeeds(self):
        from api.utils.molecule_resolver import _post_with_retry
        http = AsyncMock()
        http.post = AsyncMock(side_effect=[_resp(503), _resp(200, {"ok": True})])
        r = await _post_with_retry(http, "https://x/y", data={"a": 1})
        assert r.status_code == 200
        assert http.post.await_count == 2
        http.post.assert_awaited_with("https://x/y", data={"a": 1})


class TestResolveIntegratesRetry:
    @pytest.mark.asyncio
    async def test_cid_from_name_recovers_from_one_503(self):
        """Regression for the exact Gefitinib failure mode: name lookup hit
        503 once, must succeed on retry rather than falling through to
        'Molecule not found'."""
        from api.utils.molecule_resolver import _cid_from_name
        http = AsyncMock()
        http.get = AsyncMock(side_effect=[
            _resp(503),
            _resp(200, {"IdentifierList": {"CID": [123631]}}),
        ])
        cid = await _cid_from_name("Gefitinib", http)
        assert cid == 123631


class TestDirectSmilesFallbackValidatesRDKit:
    """K-427 (30.09.2026): adversarial-input audit found that a SMILES-shaped
    string RDKit cannot parse (e.g. an over-valent carbon) was accepted by
    the "no CID but direct SMILES" fallback as a genuine resolved molecule
    -- MoleculeInfo.ok only checked bool(smiles), not chemical validity.
    Live-reproduced via POST /pharma-chem/batch-lookup returning
    {"found": true, "cid": null, "mw": 0.0} for "CC(C)(C)(C)(C)(C)(C)"."""

    @pytest.mark.asyncio
    async def test_invalid_smiles_with_no_cid_is_rejected(self):
        from api.utils.molecule_resolver import _resolve_from_pubchem
        http_get_404 = _resp(404)
        with __import__("unittest.mock", fromlist=["patch"]).patch(
            "api.utils.molecule_resolver._get_with_retry", AsyncMock(return_value=http_get_404)
        ), __import__("unittest.mock", fromlist=["patch"]).patch(
            "api.utils.molecule_resolver._post_with_retry", AsyncMock(return_value=http_get_404)
        ):
            # A carbon with 7 substituents -- RDKit rejects (valence > 4).
            info = await _resolve_from_pubchem("CC(C)(C)(C)(C)(C)(C)", "smiles")
        assert info.ok is False
        assert info.error is not None
        assert "invalid smiles" in info.error.lower()

    @pytest.mark.asyncio
    async def test_valid_smiles_with_no_cid_still_accepted(self):
        """The fallback's actual intended purpose -- a real, valid SMILES
        for a novel/proprietary compound simply not in PubChem's 115M --
        must keep working exactly as before this fix."""
        from api.utils.molecule_resolver import _resolve_from_pubchem
        http_get_404 = _resp(404)
        with __import__("unittest.mock", fromlist=["patch"]).patch(
            "api.utils.molecule_resolver._get_with_retry", AsyncMock(return_value=http_get_404)
        ), __import__("unittest.mock", fromlist=["patch"]).patch(
            "api.utils.molecule_resolver._post_with_retry", AsyncMock(return_value=http_get_404)
        ):
            # Ethanol -- chemically valid, trivially real, just simulating
            # "not found by CID" via the 404 mock above.
            info = await _resolve_from_pubchem("CCO", "smiles")
        assert info.ok is True
        assert info.smiles == "CCO"
        assert info.source == "smiles_direct"
