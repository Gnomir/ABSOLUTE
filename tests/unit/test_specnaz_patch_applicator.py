"""
Tests for api/utils/specnaz_patch_applicator.py — the safe, bounded
auto-apply step that closes the Digital Specnaz self-healing loop for
threshold_tuning patches only (see module docstring for the scope decision).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any, Dict
from unittest.mock import AsyncMock, patch

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_ADAP = _ROOT / "holomisha" / "server" / "adapters"


def _load(mod_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


@pytest.fixture(scope="module")
def smith_mod():
    return _load("smith_adapter_pa", _ADAP / "smith_adapter.py")


@pytest.fixture(scope="module")
def exorcist_mod():
    return _load("exorcist_adapter_pa", _ADAP / "exorcist_adapter.py")


def _finding(**overrides) -> Dict[str, Any]:
    base = {
        "type": "repeated_attack_pattern",
        "severity": "HIGH",
        "threat_type": "SQL_INJECTION",
        "client_ip": "203.0.113.9",
        "occurrences": 3,
        "window_secs": 300,
        "current_threshold_key": "specnaz.threshold_guardian",
        "current_threshold_value": 0.5,
        "tighten_step": 0.05,
        "tighten_min": 0.2,
    }
    base.update(overrides)
    return base


def _bundle(smith_mod, exorcist_mod, finding):
    smith_result = smith_mod.SmithAdapter().generate_from_findings([finding], verdict="REVIEW_NEEDED", risk=0.75)
    exorcist_result = exorcist_mod.ExorcistAdapter().verify(smith_result)
    return smith_result, exorcist_result


@pytest.mark.asyncio
class TestApplyApprovedPatches:

    async def test_applies_approved_threshold_tuning(self, smith_mod, exorcist_mod, tmp_path, monkeypatch):
        from api.utils import specnaz_patch_applicator as pa
        monkeypatch.setattr(pa, "_AUDIT_LOG_PATH", tmp_path / "audit.json")

        smith_result, exorcist_result = _bundle(smith_mod, exorcist_mod, _finding())
        assert exorcist_result["safe_to_apply"] is True

        mock_set = AsyncMock()
        with patch("api.db.config_manager.config_manager.set", mock_set):
            applied = await pa.apply_approved_patches(smith_result, exorcist_result)

        assert len(applied) == 1
        assert applied[0]["status"] == "APPLIED"
        assert applied[0]["config_key"] == "specnaz.threshold_guardian"
        assert applied[0]["new_value"] == 0.45
        mock_set.assert_awaited_once_with("specnaz.threshold_guardian", 0.45)

    async def test_skips_rejected_patch(self, smith_mod, exorcist_mod, tmp_path, monkeypatch):
        from api.utils import specnaz_patch_applicator as pa
        monkeypatch.setattr(pa, "_AUDIT_LOG_PATH", tmp_path / "audit.json")

        # Non-specnaz key + oversized step -> Exorcist rejects
        bad_finding = _finding(current_threshold_key="api.jwt_secret", tighten_step=0.9)
        smith_result, exorcist_result = _bundle(smith_mod, exorcist_mod, bad_finding)
        assert exorcist_result["overall_verdict"] == "PATCHES_REJECTED"

        mock_set = AsyncMock()
        with patch("api.db.config_manager.config_manager.set", mock_set):
            applied = await pa.apply_approved_patches(smith_result, exorcist_result)

        assert applied == []
        mock_set.assert_not_awaited()

    async def test_skips_non_whitelisted_patch_type(self, smith_mod, exorcist_mod, tmp_path, monkeypatch):
        from api.utils import specnaz_patch_applicator as pa
        monkeypatch.setattr(pa, "_AUDIT_LOG_PATH", tmp_path / "audit.json")

        # A dependency_upgrade finding — Exorcist may approve it, but it's
        # not in SAFE_AUTO_APPLY_TYPES so it must never be applied.
        dep_finding = {"type": "dangerous_package", "package": "colourama", "severity": "HIGH"}
        smith_result, exorcist_result = _bundle(smith_mod, exorcist_mod, dep_finding)

        mock_set = AsyncMock()
        with patch("api.db.config_manager.config_manager.set", mock_set):
            applied = await pa.apply_approved_patches(smith_result, exorcist_result)

        assert applied == []
        mock_set.assert_not_awaited()

    async def test_records_failure_status_on_exception(self, smith_mod, exorcist_mod, tmp_path, monkeypatch):
        from api.utils import specnaz_patch_applicator as pa
        monkeypatch.setattr(pa, "_AUDIT_LOG_PATH", tmp_path / "audit.json")

        smith_result, exorcist_result = _bundle(smith_mod, exorcist_mod, _finding())

        mock_set = AsyncMock(side_effect=RuntimeError("db unreachable"))
        with patch("api.db.config_manager.config_manager.set", mock_set):
            applied = await pa.apply_approved_patches(smith_result, exorcist_result)

        assert len(applied) == 1
        assert applied[0]["status"] == "FAILED"
        assert "db unreachable" in applied[0]["error"]

    async def test_audit_log_written_and_bounded(self, smith_mod, exorcist_mod, tmp_path, monkeypatch):
        from api.utils import specnaz_patch_applicator as pa
        log_path = tmp_path / "audit.json"
        monkeypatch.setattr(pa, "_AUDIT_LOG_PATH", log_path)
        monkeypatch.setattr(pa, "_AUDIT_LOG_MAX_ENTRIES", 3)

        mock_set = AsyncMock()
        with patch("api.db.config_manager.config_manager.set", mock_set):
            for i in range(5):
                smith_result, exorcist_result = _bundle(
                    smith_mod, exorcist_mod, _finding(current_threshold_value=0.5 - i * 0.01)
                )
                await pa.apply_approved_patches(smith_result, exorcist_result)

        assert log_path.exists()
        entries = json.loads(log_path.read_text(encoding="utf-8"))
        assert len(entries) == 3  # capped, oldest dropped

    async def test_never_raises_when_audit_log_dir_missing_parent_is_creatable(
        self, smith_mod, exorcist_mod, tmp_path, monkeypatch
    ):
        from api.utils import specnaz_patch_applicator as pa
        nested = tmp_path / "nested" / "dir" / "audit.json"
        monkeypatch.setattr(pa, "_AUDIT_LOG_PATH", nested)

        smith_result, exorcist_result = _bundle(smith_mod, exorcist_mod, _finding())
        mock_set = AsyncMock()
        with patch("api.db.config_manager.config_manager.set", mock_set):
            applied = await pa.apply_approved_patches(smith_result, exorcist_result)

        assert applied[0]["status"] == "APPLIED"
        assert nested.exists()
