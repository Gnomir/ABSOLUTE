# -*- coding: utf-8 -*-
"""ISS-044: a measurement must never be reported from the wrong database.

A standalone script that imports the pipeline without loading `.env` gets
the development SQLite fallback and -- before this guard -- said nothing
about it, so a full validation report was produced against an empty dev
file while presenting the figures as the live pipeline's.

These tests pin the two halves of the fix: the dev fallback is detectable,
and asking for a real database on the fallback raises instead of returning.
The unit suite itself legitimately runs on that fallback, which is exactly
why `api.db.database` must keep the fallback and only the caller may refuse
it -- `test_database_module_does_not_load_dotenv` keeps that boundary.
"""
from pathlib import Path

import pytest

from api.db import env_bootstrap


def test_dev_sqlite_fallback_is_detected(monkeypatch):
    monkeypatch.setattr(env_bootstrap, "current_database_label",
                        lambda: "sqlite+aiosqlite:///data/realityforge.db")
    assert env_bootstrap.is_dev_sqlite_fallback() is True


def test_real_postgres_is_not_flagged(monkeypatch):
    monkeypatch.setattr(env_bootstrap, "current_database_label",
                        lambda: "postgresql+asyncpg://absolute:***@pgbouncer:6432/absolute")
    assert env_bootstrap.is_dev_sqlite_fallback() is False


def test_assert_real_database_raises_on_fallback(monkeypatch):
    monkeypatch.setattr(env_bootstrap, "current_database_label",
                        lambda: "sqlite+aiosqlite:///data/realityforge.db")
    with pytest.raises(RuntimeError) as exc:
        env_bootstrap.assert_real_database("the throughput benchmark")
    message = str(exc.value)
    assert "the throughput benchmark" in message
    assert "realityforge.db" in message, "must name the wrong database it refused"


def test_assert_real_database_returns_masked_label(monkeypatch):
    monkeypatch.setattr(env_bootstrap, "current_database_label",
                        lambda: "postgresql+asyncpg://absolute:***@127.0.0.1:5432/absolute")
    label = env_bootstrap.assert_real_database()
    assert label.startswith("postgresql+asyncpg://")
    assert "***" in label, "a report must never carry the real password"


def test_load_project_env_is_non_destructive(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("ISS044_PROBE=from_file\n", encoding="utf-8")
    monkeypatch.setenv("ISS044_PROBE", "already_set")
    assert env_bootstrap.load_project_env(env_file) is True
    import os
    assert os.environ["ISS044_PROBE"] == "already_set", (
        "an explicit environment variable must win over .env")


def test_load_project_env_reports_missing_file(tmp_path):
    assert env_bootstrap.load_project_env(tmp_path / "nope.env") is False


def test_database_module_does_not_load_dotenv():
    """The unit suite runs on the SQLite fallback on purpose.

    If `api/db/database.py` ever starts loading `.env` itself, every test
    here silently repoints at Postgres -- so that boundary is pinned.
    """
    source = (Path(__file__).resolve().parents[2] / "api" / "db" / "database.py").read_text(
        encoding="utf-8", errors="replace")
    assert "load_dotenv" not in source, (
        "api/db/database.py must not load .env -- the caller decides (ISS-044)")


def test_standalone_measurement_scripts_bootstrap_the_env():
    """Every script that measures the real pipeline must load .env first."""
    repo = Path(__file__).resolve().parents[2]
    must_bootstrap = [
        repo / "precognition_professional_validation_suite.py",
    ]
    for path in must_bootstrap:
        text = path.read_text(encoding="utf-8", errors="replace")
        assert "load_project_env()" in text, f"{path.name} must call load_project_env()"
        assert "assert_real_database" in text, f"{path.name} must refuse the dev fallback"
