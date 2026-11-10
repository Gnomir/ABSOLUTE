# -*- coding: utf-8 -*-
"""Class-level guards for license_server (ISS-057..063, 10.11.2026).

`tests/unit/test_license_security.py` asserts individual behaviours: that
`_run_cmd` passes `shell=False`, that `max_blind_seeds` is capped, that
`ChallengeValidationRequest` exists. Every one of those assertions was
already there, and every one of them was red for months, because each
tested ONE spot while the mechanism that produced the problem stayed in
place:

* `fingerprint.py` got a safe runner for its Windows primary path while
  nine `shell=True` calls survived in the fallbacks (ISS-057);
* `watermarking.py` was documented as having a DoS cap that was never
  wired to the loop (ISS-058);
* `/validate-with-challenge` kept an untyped `body: Dict` (ISS-060);
* `main.py` was documented as having CSRF/headers/request-id middleware
  that did not exist, and could not even be imported to check, because a
  missing env secret raised inside a class body three imports away
  (ISS-062/063).

These tests assert the *invariants* instead, so the next instance of each
class fails here rather than being found by hand a second time.
"""
import ast
import inspect
import os
import re
from pathlib import Path

import pytest

_LS = Path(__file__).resolve().parents[2] / "license_server"


def _py_files():
    return sorted(
        p for p in _LS.rglob("*.py")
        if "__pycache__" not in p.parts
    )


# ── ISS-057: no shell invocation anywhere in the package ─────────────────────

class TestNoShellInvocation:
    """A shell= argument must not reappear in any license_server module."""

    def test_no_shell_kwarg_in_any_call(self):
        """`shell=True` must not reappear. An explicit `shell=False` is fine
        and is what SEC-001 asserts, so only a truthy value is an offence.
        """
        offenders = []
        for path in _py_files():
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                for kw in node.keywords:
                    if kw.arg != "shell":
                        continue
                    value = kw.value
                    truthy = not (
                        isinstance(value, ast.Constant) and value.value is False
                    )
                    if truthy:
                        offenders.append(f"{path.name}:{node.lineno}")
        assert not offenders, (
            "shell=True passed to a subprocess call (ISS-057 regression): "
            f"{offenders}"
        )

    def test_every_subprocess_call_is_bounded(self):
        """No subprocess call without an explicit timeout.

        An unbounded external command is the other half of ISS-057: the nine
        removed calls had no timeout either, so a hung `powershell` or
        `lspci` would hang the request thread indefinitely.
        """
        offenders = []
        for path in _py_files():
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                name = getattr(func, "attr", None) or getattr(func, "id", None)
                if name not in ("run", "check_output", "check_call", "Popen"):
                    continue
                mod = getattr(getattr(func, "value", None), "id", None)
                if mod != "subprocess":
                    continue
                if not any(kw.arg == "timeout" for kw in node.keywords):
                    offenders.append(f"{path.name}:{node.lineno}")
        assert not offenders, (
            f"subprocess call with no timeout (ISS-057): {offenders}"
        )

    def test_single_subprocess_entry_point(self):
        """fingerprint.py must keep exactly one runner.

        Two runners is how the unsafe one survived the CRIT-04 fix.
        """
        src = (_LS / "fingerprint.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        runners = [
            node.lineno for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and getattr(getattr(node.func, "value", None), "id", None) == "subprocess"
        ]
        assert len(runners) == 1, (
            f"fingerprint.py must funnel every command through one runner, "
            f"found {len(runners)} at lines {runners}"
        )


# ── ISS-058: blind-detection sweep stays bounded by config ───────────────────

class TestBlindDetectionBounded:
    def test_loop_bound_comes_from_config(self):
        # the blind sweep lives in the spread-spectrum detector, which
        # `detect_watermark` dispatches to
        from license_server.watermarking import DigitalWatermarker
        src = inspect.getsource(DigitalWatermarker._detect_spread_spectrum)
        assert "max_blind_seeds" in src, (
            "blind detection no longer reads the configured cap (ISS-058)"
        )
        big = re.findall(r"range\((\d{5,})\)", src)
        assert not big, (
            f"hardcoded large seed sweep is back (ISS-058): range({big})"
        )

    def test_cap_does_not_change_the_verdict(self):
        """The cap is cost-only, and that is asserted, not assumed.

        The loop's correlation is computed from the data alone and never
        reads the seed, so every sweep length must produce the same
        confidence. If someone later makes the correlation seed-dependent,
        this test fails and the cap stops being free -- which is exactly
        when a human needs to look at it (ISS-059).
        """
        from license_server.watermarking import WatermarkConfig, DigitalWatermarker

        data = [0.1 * i for i in range(200)]
        results = [
            DigitalWatermarker(
                WatermarkConfig(max_blind_seeds=n)
            ).detect_watermark(data)
            for n in (1, 10, 500)
        ]
        confidences = {round(r["confidence"], 12) for r in results}
        seeds = {r["estimated_seed"] for r in results}
        assert len(confidences) == 1, (
            f"sweep length changed the confidence: {confidences} -- the cap "
            f"is no longer cost-free, see ISS-059"
        )
        assert len(seeds) == 1, f"sweep length changed the seed: {seeds}"
        assert results[0]["estimated_seed_is_identifying"] is False

    def test_default_cap_within_documented_bound(self):
        from license_server.watermarking import WatermarkConfig
        assert WatermarkConfig().max_blind_seeds <= 10_000


# ── ISS-060: no untyped request bodies on routes ─────────────────────────────

class TestRoutesHaveTypedBodies:
    def test_no_route_takes_a_bare_dict_body(self):
        """A route annotated `Dict` accepts any shape and any size.

        `/validate-with-challenge` is reachable before a license is
        validated, so it was the worst place in the service to have no
        length bound.
        """
        offenders = []
        for path in sorted((_LS / "routes").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                decorated = any(
                    isinstance(d, ast.Call)
                    and getattr(getattr(d.func, "value", None), "id", None) == "router"
                    for d in node.decorator_list
                )
                if not decorated:
                    continue
                # pair each arg with its default (defaults align to the tail)
                args = node.args.args
                defaults = node.args.defaults
                pad = [None] * (len(args) - len(defaults))
                for arg, default in zip(args, pad + list(defaults)):
                    ann = arg.annotation
                    bare = (
                        isinstance(ann, ast.Name) and ann.id in ("Dict", "dict")
                    ) or (
                        isinstance(ann, ast.Subscript)
                        and getattr(ann.value, "id", None) in ("Dict", "dict")
                    )
                    if not bare:
                        continue
                    # A dict produced by Depends() is not a request body --
                    # it is whatever the dependency returned (e.g. the
                    # authenticated admin claims in routes/admin.py).
                    injected = (
                        isinstance(default, ast.Call)
                        and getattr(default.func, "id", None) == "Depends"
                    )
                    if injected:
                        continue
                    offenders.append(
                        f"{path.name}:{node.lineno} {node.name}({arg.arg})"
                    )
        assert not offenders, (
            f"route takes an untyped dict body (ISS-060): {offenders}"
        )

    def test_challenge_model_bounds(self):
        from pydantic import ValidationError
        from license_server.routes.validation import ChallengeValidationRequest

        ok = ChallengeValidationRequest(
            license_key="ABS-ENT-2026-TEST001",
            hardware_fingerprint="abc123",
            challenge_code="5678",
        )
        assert ok.license_key == "ABS-ENT-2026-TEST001"
        for field, value in (
            ("license_key", "x" * 101),
            ("hardware_fingerprint", "x" * 129),
            ("challenge_code", "12"),
            ("challenge_code", "1" * 11),
        ):
            payload = {
                "license_key": "T",
                "hardware_fingerprint": "abc",
                "challenge_code": "1234",
            }
            payload[field] = value
            with pytest.raises(ValidationError):
                ChallengeValidationRequest(**payload)


# ── ISS-060: one IP trust model for the whole repository ─────────────────────

class TestSingleIPTrustModel:
    def test_license_server_delegates_ip_extraction(self):
        from license_server.routes import validation
        src = inspect.getsource(validation._get_client_ip)
        assert "get_real_client_ip" in src, (
            "license_server re-implemented client-IP extraction again "
            "(ISS-060): it must delegate to utils.validators"
        )

    def test_forwarded_header_is_not_trusted_by_default(self):
        from unittest.mock import MagicMock
        from license_server.routes.validation import _get_client_ip

        old = os.environ.pop("TRUSTED_PROXY_HOST", None)
        try:
            request = MagicMock()
            request.client.host = "192.168.1.100"
            request.headers = {"X-Forwarded-For": "1.2.3.4"}
            assert _get_client_ip(request) == "192.168.1.100"
        finally:
            if old is not None:
                os.environ["TRUSTED_PROXY_HOST"] = old


# ── ISS-062: the middleware is registered, not merely defined ────────────────

class TestSecurityMiddlewareWired:
    def test_all_three_are_on_the_app(self):
        """Defining a middleware class protects nothing by itself.

        The four red tests only ever asked whether the classes could be
        imported -- so a class defined and never registered would have
        turned them green while every response stayed unprotected.
        """
        os.environ.setdefault("LICENSE_SECRET_KEY", "test_secret_for_guard_32b!")
        from license_server.main import app

        registered = {m.cls.__name__ for m in app.user_middleware}
        for name in (
            "RequestIDMiddleware",
            "SecurityHeadersMiddleware",
            "CSRFProtectionMiddleware",
        ):
            assert name in registered, (
                f"{name} is defined but not registered on the app (ISS-062). "
                f"Registered: {sorted(registered)}"
            )

    def test_headers_and_csrf_on_a_real_response(self):
        os.environ.setdefault("LICENSE_SECRET_KEY", "test_secret_for_guard_32b!")
        from fastapi.testclient import TestClient
        from license_server.main import app

        client = TestClient(app)
        healthy = client.get("/health")
        assert healthy.headers.get("X-Content-Type-Options") == "nosniff"
        assert healthy.headers.get("X-Frame-Options") == "DENY"
        assert healthy.headers.get("Content-Security-Policy")
        assert healthy.headers.get("X-Request-ID")

        blocked = client.post("/api/v1/validate", json={})
        assert blocked.status_code == 403
        assert blocked.json()["error_code"] == "CSRF_TOKEN_MISSING"
        # the rejection itself must still be correlatable
        assert blocked.headers.get("X-Request-ID")

        hostile = client.post(
            "/api/v1/validate",
            json={},
            headers={"X-Request-ID": "abc", "Origin": "https://evil.example"},
        )
        assert hostile.status_code == 403
        assert hostile.json()["error_code"] == "CSRF_ORIGIN_REJECTED"

    def test_health_stays_exempt(self):
        from license_server.main import _CSRF_EXEMPT_PATHS
        assert {"/health", "/docs"} <= set(_CSRF_EXEMPT_PATHS)


# ── ISS-063: no secret check at import time ──────────────────────────────────

class TestSecretCheckedAtUseNotImport:
    def test_module_imports_without_the_secret(self):
        """Run in a child process: the secret must not gate the import.

        A subprocess is the only honest check here -- by the time this test
        runs, the module is already imported and cached, so an in-process
        assertion would pass no matter what the class body does.
        """
        import subprocess
        import sys

        env = {k: v for k, v in os.environ.items() if k != "LICENSE_SECRET_KEY"}
        env["PYTHONIOENCODING"] = "utf-8"
        root = str(Path(__file__).resolve().parents[2])
        env["PYTHONPATH"] = root
        code = (
            "from license_server.security.input_validator import InputValidator\n"
            "print('IMPORT_OK')\n"
            "try:\n"
            "    InputValidator.generate_license_key({'tier': 'starter'})\n"
            "    print('SIGNED_WITHOUT_SECRET')\n"
            "except RuntimeError:\n"
            "    print('REFUSED_TO_SIGN')\n"
        )
        out = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True, text=True, env=env, cwd=root,
            timeout=120, shell=False,
        )
        assert "IMPORT_OK" in out.stdout, (
            "importing input_validator still requires LICENSE_SECRET_KEY "
            f"(ISS-063). stderr: {out.stderr[-400:]}"
        )
        assert "REFUSED_TO_SIGN" in out.stdout, (
            "the guarantee weakened: a license key was signed with no "
            f"configured secret. stdout: {out.stdout}"
        )
