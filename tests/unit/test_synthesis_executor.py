# -*- coding: utf-8 -*-
"""
Tests for core/synthesis_executor.py — worklist generation + honest
not-configured provider submission stub.

Covers:
  - generate_worklist: real-SMILES rows built correctly, candidates without
    a usable SMILES excluded and counted (never silently dropped), unknown
    provider rejected
  - _try_submit_synthesis_order: always submitted=False in this deployment
    (no env var set), still False even if the env var IS set (no real
    client exists to use it with), unknown provider rejected, never raises
"""
import os
import pytest

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from core.synthesis_executor import generate_worklist, _try_submit_synthesis_order


class TestGenerateWorklist:
    def test_builds_rows_for_real_smiles_candidates(self):
        candidates = [
            {"compound_id": "c0", "name": "Aspirin", "smiles": "CC(=O)Oc1ccccc1C(=O)O"},
            {"compound_id": "c1", "name": "Caffeine", "smiles": "Cn1cnc2c1c(=O)n(C)c(=O)n2C"},
        ]
        result = generate_worklist(candidates, "strateos")
        assert result["provider"] == "strateos"
        assert result["n_entries"] == 2
        assert result["n_skipped_no_smiles"] == 0
        assert result["rows"][0]["sample_id"] == "w0"
        assert result["rows"][0]["smiles"] == "CC(=O)Oc1ccccc1C(=O)O"
        assert result["rows"][0]["name"] == "Aspirin"
        assert result["rows"][0]["priority"] == "normal"

    def test_excludes_and_counts_candidates_without_smiles(self):
        candidates = [
            {"compound_id": "c0", "name": "Real", "smiles": "CCO"},
            {"compound_id": "c1", "name": "NoSmiles", "smiles": None},
            {"compound_id": "c2", "name": "Blank", "smiles": "   "},
        ]
        result = generate_worklist(candidates, "emerald")
        assert result["n_entries"] == 1
        assert result["n_skipped_no_smiles"] == 2
        assert result["rows"][0]["compound_id"] == "c0"

    def test_excludes_and_counts_chemically_invalid_smiles(self):
        """K-432 (30.09.2026): a non-empty but chemically impossible SMILES
        (a carbon with 7 substituents -- RDKit MolFromSmiles rejects it)
        must be excluded and counted under n_skipped_no_smiles exactly like
        an empty one, not accepted into a worklist meant for a real physical
        synthesis lab handoff."""
        candidates = [
            {"compound_id": "c0", "name": "Real", "smiles": "CCO"},
            {"compound_id": "c1", "name": "Impossible", "smiles": "CC(C)(C)(C)(C)(C)(C)"},
        ]
        result = generate_worklist(candidates, "strateos")
        assert result["n_entries"] == 1
        assert result["n_skipped_no_smiles"] == 1
        assert result["rows"][0]["compound_id"] == "c0"

    def test_all_candidates_missing_smiles_yields_empty_worklist(self):
        candidates = [{"compound_id": "c0", "name": "Synthetic", "smiles": None}]
        result = generate_worklist(candidates, "strateos")
        assert result["n_entries"] == 0
        assert result["n_skipped_no_smiles"] == 1
        assert result["rows"] == []

    def test_unknown_provider_raises(self):
        with pytest.raises(ValueError):
            generate_worklist([{"smiles": "CCO"}], "not_a_real_provider")

    def test_optional_fields_carried_through(self):
        candidates = [{
            "compound_id": "c0", "name": "X", "smiles": "CCO",
            "quantity_mg": 5.0, "priority": "high", "protocol_reference": "PROTO-1",
        }]
        row = generate_worklist(candidates, "strateos")["rows"][0]
        assert row["quantity_mg"] == 5.0
        assert row["priority"] == "high"
        assert row["protocol_reference"] == "PROTO-1"


class TestTrySubmitSynthesisOrder:
    @pytest.mark.asyncio
    async def test_not_configured_when_env_var_absent(self, monkeypatch):
        monkeypatch.delenv("STRATEOS_API_KEY", raising=False)
        result = await _try_submit_synthesis_order("strateos", [{"smiles": "CCO"}])
        assert result["submitted"] is False
        assert "not configured" in result["reason"]

    @pytest.mark.asyncio
    async def test_still_not_submitted_even_if_env_var_present(self, monkeypatch):
        # Honest by design: presence of a key alone must never fabricate a
        # real submission -- no HTTP client exists yet to use it with (see
        # core/synthesis_executor.py module docstring).
        monkeypatch.setenv("EMERALD_API_KEY", "fake_key_for_test")
        result = await _try_submit_synthesis_order("emerald", [{"smiles": "CCO"}])
        assert result["submitted"] is False
        assert "no real" in result["reason"]

    @pytest.mark.asyncio
    async def test_unknown_provider_returns_false_not_raise(self):
        result = await _try_submit_synthesis_order("unknown_provider", [])
        assert result["submitted"] is False
        assert "unknown provider" in result["reason"]

    @pytest.mark.asyncio
    async def test_both_valid_providers_never_raise(self, monkeypatch):
        monkeypatch.delenv("STRATEOS_API_KEY", raising=False)
        monkeypatch.delenv("EMERALD_API_KEY", raising=False)
        for provider in ("strateos", "emerald"):
            result = await _try_submit_synthesis_order(provider, [{"smiles": "CCO"}])
            assert result["submitted"] is False
            assert isinstance(result["reason"], str) and result["reason"]


class TestByokCredentialSource:
    """K-197 (01.09.2026, audit/findings/K.md): each account can now
    register its own Strateos/Emerald key (api/utils/synthesis_credentials.py)
    -- these tests cover the credential_source disclosure this function
    gained to reflect that, and confirm the honest-stub contract
    (submitted always False) holds regardless of which key is used."""

    @pytest.mark.asyncio
    async def test_no_credential_source_none_when_nothing_configured(self, monkeypatch):
        monkeypatch.delenv("STRATEOS_API_KEY", raising=False)
        result = await _try_submit_synthesis_order("strateos", [{"smiles": "CCO"}])
        assert result["submitted"] is False
        assert result["credential_source"] is None

    @pytest.mark.asyncio
    async def test_platform_default_source_when_only_env_var_set(self, monkeypatch):
        monkeypatch.setenv("STRATEOS_API_KEY", "platform_key_for_test")
        result = await _try_submit_synthesis_order("strateos", [{"smiles": "CCO"}])
        assert result["submitted"] is False
        assert result["credential_source"] == "platform_default"

    @pytest.mark.asyncio
    async def test_byok_source_takes_precedence_over_platform_default(self, monkeypatch):
        # Even with the platform env var ALSO set, an account's own key wins.
        monkeypatch.setenv("STRATEOS_API_KEY", "platform_key_for_test")
        result = await _try_submit_synthesis_order(
            "strateos", [{"smiles": "CCO"}], byok_key="sk-account-own-key",
        )
        assert result["submitted"] is False
        assert result["credential_source"] == "byok"
        assert "byok" in result["reason"] or "byok" in result["reason"].replace("_", " ")

    @pytest.mark.asyncio
    async def test_byok_source_used_even_without_platform_default(self, monkeypatch):
        monkeypatch.delenv("EMERALD_API_KEY", raising=False)
        result = await _try_submit_synthesis_order(
            "emerald", [{"smiles": "CCO"}], byok_key="sk-account-own-key",
        )
        assert result["submitted"] is False
        assert result["credential_source"] == "byok"

    @pytest.mark.asyncio
    async def test_unknown_provider_reports_no_credential_source(self):
        result = await _try_submit_synthesis_order("unknown_provider", [], byok_key="x")
        assert result["credential_source"] is None
