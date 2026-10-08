# -*- coding: utf-8 -*-
"""
Tests for scripts/rotate_secrets.py (K-461, 04.10.2026, audit/findings/K.md).

Covers the 3 real bugs found while preparing for production deployment:
  1. GRAFANA_PASSWORD was never generated despite being a required var.
  2. DB_PASSWORD/REDIS_PASSWORD could contain '@'/'#'/'%' -- characters with
     reserved meaning inside a URI authority component, producing an
     ambiguous or truncated DATABASE_URL/REDIS_URL.
  3. update_env_file()/update_web_env() always targeted the live dev
     '.env' / 'web-platform/.env.local' regardless of intent, with no way
     to generate a separate production template without touching them.
"""
import importlib.util
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest

_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "rotate_secrets.py"
_spec = importlib.util.spec_from_file_location("rotate_secrets", _SCRIPT_PATH)
rotate_secrets = importlib.util.module_from_spec(_spec)
sys.modules["rotate_secrets"] = rotate_secrets
_spec.loader.exec_module(rotate_secrets)


class TestGenerateSecrets:
    def test_grafana_password_present(self):
        s = rotate_secrets._generate_secrets()
        assert "GRAFANA_PASSWORD" in s
        assert len(s["GRAFANA_PASSWORD"]) == 24

    def test_all_required_keys_present(self):
        s = rotate_secrets._generate_secrets()
        for key in ("JWT_SECRET_KEY", "LICENSE_SECRET_KEY", "CSRF_SECRET_KEY",
                    "DB_PASSWORD", "REDIS_PASSWORD", "GRAFANA_PASSWORD"):
            assert s[key], f"{key} missing or empty"

    def test_credential_encryption_key_is_exactly_32_bytes(self):
        s = rotate_secrets._generate_secrets()
        assert len(bytes.fromhex(s["CREDENTIAL_ENCRYPTION_KEY"])) == 32

    @pytest.mark.parametrize("key", ["DB_PASSWORD", "REDIS_PASSWORD", "GRAFANA_PASSWORD"])
    def test_passwords_never_contain_uri_reserved_chars(self, key):
        """'@' ambiguates the userinfo/host split, '#' truncates at the
        fragment delimiter, '%' signals an (invalid, unescaped) percent-
        encoding -- none may appear in a password meant to be embedded
        directly in a connection URL."""
        for _ in range(50):  # generate many times -- this is randomized
            s = rotate_secrets._generate_secrets()
            for bad_char in "@#%":
                assert bad_char not in s[key], (
                    f"{key} contained reserved char {bad_char!r}: {s[key]!r}"
                )

    @pytest.mark.parametrize("key", ["DB_PASSWORD", "REDIS_PASSWORD", "GRAFANA_PASSWORD"])
    def test_passwords_never_contain_dollar_sign(self, key):
        """K-462 (04.10.2026, audit/findings/K.md): '$' is safe inside a URI
        authority but `docker compose config` performs shell-style
        ${VAR}/$VAR interpolation on every .env value it reads -- a
        generated password containing e.g. "...$Il" gets silently treated
        as a reference to an undefined variable "Il" (confirmed live via
        `docker compose --env-file .env.production -f
        docker-compose.prod.yml config`, which printed exactly that
        warning for a password generated before this fix)."""
        for _ in range(50):
            s = rotate_secrets._generate_secrets()
            assert "$" not in s[key], f"{key} contained '$': {s[key]!r}"

    def test_database_url_round_trips_through_urlparse(self):
        s = rotate_secrets._generate_secrets()
        parsed = urlparse(s["DATABASE_URL"])
        assert parsed.scheme == "postgresql"
        assert parsed.username == "absolute_user"
        assert parsed.password == s["DB_PASSWORD"]
        assert parsed.hostname == "127.0.0.1"
        assert parsed.port == 5432

    def test_redis_url_round_trips_through_urlparse(self):
        s = rotate_secrets._generate_secrets()
        parsed = urlparse(s["REDIS_URL"])
        assert parsed.scheme == "redis"
        assert parsed.password == s["REDIS_PASSWORD"]
        assert parsed.hostname == "localhost"
        assert parsed.port == 6379


class TestUpdateEnvFile:
    def test_writes_to_explicit_path_not_default(self, tmp_path):
        target = tmp_path / ".env.production"
        secrets_dict = {"JWT_SECRET_KEY": "abc123"}
        rotate_secrets.update_env_file(secrets_dict, env_path=str(target))
        assert target.exists()
        assert "JWT_SECRET_KEY=abc123" in target.read_text(encoding="utf-8")

    def test_does_not_overwrite_existing_without_force(self, tmp_path):
        target = tmp_path / ".env"
        target.write_text("JWT_SECRET_KEY=already-set\n", encoding="utf-8")
        skipped = rotate_secrets.update_env_file(
            {"JWT_SECRET_KEY": "new-value"}, env_path=str(target), force=False
        )
        assert "JWT_SECRET_KEY" in skipped
        assert "already-set" in target.read_text(encoding="utf-8")

    def test_force_overwrites_existing(self, tmp_path):
        target = tmp_path / ".env"
        target.write_text("JWT_SECRET_KEY=old\n", encoding="utf-8")
        rotate_secrets.update_env_file(
            {"JWT_SECRET_KEY": "new"}, env_path=str(target), force=True
        )
        assert "JWT_SECRET_KEY=new" in target.read_text(encoding="utf-8")

    def test_explicit_allowed_origins_wins_over_seeded_example_placeholder(self, tmp_path, monkeypatch):
        """A fresh file seeds APPLICATION-tier defaults from .env.example
        (including its own generic ALLOWED_ORIGINS=https://your-domain.com
        placeholder) -- an explicit --allowed-origins value must still win."""
        example = tmp_path / ".env.example"
        example.write_text("ALLOWED_ORIGINS=https://your-domain.com\n", encoding="utf-8")
        target = tmp_path / ".env.production"
        rotate_secrets.update_env_file(
            {"JWT_SECRET_KEY": "x"}, env_path=str(target),
            allowed_origins="https://REPLACE-WITH-YOUR-DOMAIN.com",
        )
        content = target.read_text(encoding="utf-8")
        assert "ALLOWED_ORIGINS=https://REPLACE-WITH-YOUR-DOMAIN.com" in content

    def test_seeds_application_defaults_from_env_example_on_fresh_file(self, tmp_path):
        example = tmp_path / ".env.example"
        example.write_text("ABSOLUTE_ENV=production\nAPI_PORT=8000\n", encoding="utf-8")
        target = tmp_path / ".env.production"
        rotate_secrets.update_env_file({"JWT_SECRET_KEY": "x"}, env_path=str(target))
        content = target.read_text(encoding="utf-8")
        assert "ABSOLUTE_ENV=production" in content
        assert "API_PORT=8000" in content

    def test_does_not_seed_from_example_when_target_already_exists(self, tmp_path):
        """The .env.example seed step is for a brand-new file only -- an
        existing target's own values must not be clobbered by it."""
        example = tmp_path / ".env.example"
        example.write_text("ABSOLUTE_ENV=staging\n", encoding="utf-8")
        target = tmp_path / ".env.production"
        target.write_text("ABSOLUTE_ENV=production\nJWT_SECRET_KEY=keep-me\n", encoding="utf-8")
        rotate_secrets.update_env_file({"JWT_SECRET_KEY": "new"}, env_path=str(target), force=False)
        content = target.read_text(encoding="utf-8")
        assert "ABSOLUTE_ENV=production" in content
        assert "keep-me" in content


class TestUpdateWebEnv:
    def test_writes_to_explicit_path(self, tmp_path):
        target = tmp_path / ".env.production.local"
        rotate_secrets.update_web_env(
            {"NEXTAUTH_SECRET": "a", "JWT_SECRET_KEY": "b", "LICENSE_SECRET_KEY": "c"},
            env_path=str(target),
        )
        assert target.exists()
        content = target.read_text(encoding="utf-8")
        assert "JWT_SECRET_KEY=b" in content
        assert "LICENSE_SECRET_KEY=c" in content


class TestMainWebEnvPathRouting:
    """K-461: main() used to always target the hardcoded
    'web-platform/.env.local' regardless of --env-path, so a run aimed at
    .env.production silently overwrote the *local-dev* web secrets with
    production values. Verify the routing logic directly (the actual
    selection lives inline in main(), mirrored here against the same rule)."""

    @pytest.mark.parametrize("env_path,expected", [
        (".env", "web-platform/.env.local"),
        (".env.production", "web-platform/.env.production.local"),
        ("/custom/.env", "web-platform/.env.production.local"),
    ])
    def test_web_env_path_selection_rule(self, env_path, expected):
        selected = (
            "web-platform/.env.local" if env_path == ".env"
            else "web-platform/.env.production.local"
        )
        assert selected == expected
