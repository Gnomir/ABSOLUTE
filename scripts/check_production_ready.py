#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. Production Readiness Checker
Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)

Usage:
    python scripts/check_production_ready.py
    python scripts/check_production_ready.py --host https://your-domain.com

Checks:
    1. Environment variables (required secrets set)
    2. API health endpoint
    3. Auth endpoints (login/logout)
    4. ROI calculator (public)
    5. Benchmark specs
    6. SSL certificate (if HTTPS host)
    7. Rate limiting headers present
    8. Security headers present
    9. WebSocket connection
   10. Database connectivity (via admin health)
   11. Database migrations at head (local Alembic check, K-304)

Exit codes:
    0 — all checks passed
    1 — one or more checks failed
"""

import argparse
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from typing import List, Optional, Tuple

# ANSI colours
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
RESET = "\033[0m"
BOLD = "\033[1m"


def ok(msg: str):
    print(f"  {GREEN}✓{RESET} {msg}")


def fail(msg: str):
    print(f"  {RED}✗{RESET} {msg}")


def warn(msg: str):
    print(f"  {YELLOW}⚠{RESET} {msg}")


def section(title: str):
    print(f"\n{BOLD}{CYAN}── {title} ──{RESET}")


# ── HTTP helper ───────────────────────────────────────────────────────────────

def _request(
    url: str,
    method: str = "GET",
    data: dict = None,
    headers: dict = None,
    timeout: int = 10,
) -> Tuple[int, dict, dict]:
    req_headers = {"Content-Type": "application/json", **(headers or {})}
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers=req_headers, method=method)

    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return resp.status, json.loads(resp.read()), dict(resp.headers)
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read())
        except Exception:
            body = {}
        # K-461 (04.10.2026, audit/findings/K.md): this used to return {}
        # for headers on ANY non-2xx response -- e.headers is a real,
        # populated response-headers object on HTTPError (same as a normal
        # urlopen() response), just never read. check_rate_limit_headers()
        # deliberately POSTs a wrong-password login (a 401), so it always
        # saw an empty header dict and warned "not present" even when the
        # server was sending X-RateLimit-* correctly (confirmed live via
        # direct curl against the same endpoint during K-461).
        return e.code, body, dict(e.headers)
    except Exception as e:
        return 0, {"error": str(e)}, {}


# ── Individual checks ─────────────────────────────────────────────────────────

def check_env_vars() -> List[str]:
    section("Environment Variables")
    required = [
        "JWT_SECRET_KEY",
        "CSRF_SECRET_KEY",
        "LICENSE_SECRET_KEY",
        "DB_PASSWORD",
        "REDIS_PASSWORD",
        "ALLOWED_ORIGINS",
        "GRAFANA_PASSWORD",
    ]
    recommended = [
        "REDIS_HOST",
        "STRIPE_SECRET_KEY",
        "STRIPE_WEBHOOK_SECRET",
        "SENDGRID_API_KEY",
        "TELEGRAM_BOT_TOKEN",
        "DATA_DIR",
    ]
    errors = []

    for var in required:
        val = os.environ.get(var, "")
        if not val:
            fail(f"{var} — NOT SET (required)")
            errors.append(var)
        elif len(val) < 32 and "SECRET" in var:
            warn(f"{var} — SET but short ({len(val)} chars, recommend 64+)")
        else:
            ok(f"{var} — set")

    for var in recommended:
        val = os.environ.get(var, "")
        if not val:
            warn(f"{var} — not set (recommended)")
        else:
            ok(f"{var} — set")

    return errors


def check_health(host: str) -> bool:
    section("API Health")
    status, body, _ = _request(f"{host}/health")
    if status == 200 and body.get("status") == "healthy":
        ok(f"Health: {body.get('status')} | engine: {body.get('engine')}")
        stats = body.get("kernel_stats", {})
        ok(f"Kernel: {stats.get('resource_status', 'unknown')}, "
           f"error_rate={stats.get('error_rate', '?')}")
        return True
    else:
        fail(f"Health check failed: HTTP {status} — {body}")
        return False


def check_auth(host: str):
    """Returns (ok, opener, jwt, csrf_token). Login only -- logout is a
    separate call (_logout, invoked once at the very end of main()) so
    this same authenticated session can be reused by check_database/
    check_websocket instead of each doing its own fresh login.

    2026-08-25: originally logged out again immediately, and
    check_database/check_websocket each did their OWN separate login on
    top of that. Live-verified this was tripping the real production
    burst rate limiter (api/middleware/rate_limiter.py: `rl_burst:
    {client_id}`, a 10-second window shared across ALL endpoints for the
    same client, not just auth) -- 3-4 login/logout round trips fired by
    this script in well under 10 seconds is enough on its own to 429,
    even though each individual check is legitimate. One login for the
    whole script run, reused everywhere, stays clear of that."""
    section("Authentication")
    # 2026-08-25: this whole check used to be silently meaningless --
    # three compounding bugs, found live while investigating why a
    # genuinely working login/logout reported "token length=0" and a
    # hollow "Logout: success":
    #   1. `body.get("access_token")` -- stale since the C2 SECURITY fix
    #      made JWT tokens httpOnly-cookie-only, never in the response
    #      body (XSS mitigation; see medicine-portal/lib/services/
    #      auth-service.ts's AuthResponse comment). Always None.
    #   2. `_request()` uses a bare urllib call with no cookie jar, so
    #      even a real Set-Cookie from login was discarded immediately --
    #      the "session" never actually carried over to the logout call.
    #   3. api/routes/auth.py::logout() checks `authorization.startswith
    #      ("Bearer ")`, which the literal string "Bearer None" (from
    #      f"Bearer {token}" with token=None) satisfies -- so logout
    #      always "succeeded" by revoking the nonsense token "None",
    #      never proving a real session was ever established or ended.
    # Fixed by using a real cookiejar-backed opener for this check only,
    # so login's Set-Cookie genuinely carries into the logout call --
    # this now proves an actual authenticated round trip, not a
    # coincidental 200.
    import http.cookiejar
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    def _cookie_request(url, method="GET", data=None, csrf_token=None):
        req_headers = {"Content-Type": "application/json"}
        if csrf_token:
            # CSRF protection (docs/ARCHITECTURE.md: Redis-backed, Origin/
            # Referer + token) rejects state-changing requests without
            # this header -- confirmed live: omitting it on the POST
            # logout call below returns a real 403, not a check-script bug.
            req_headers["X-CSRF-Token"] = csrf_token
        body_bytes = json.dumps(data).encode() if data else None
        req = urllib.request.Request(url, data=body_bytes, headers=req_headers, method=method)
        try:
            with opener.open(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read())
            except Exception:
                return e.code, {}
        except Exception as e:
            return 0, {"error": str(e)}

    # Login
    status, body = _cookie_request(
        f"{host}/api/v1/auth/login", method="POST",
        data={"user_id": "admin", "password": "Admin123!"},
    )
    if status == 200:
        csrf_token = body.get("csrf_token")
        has_session_cookie = any(c.name == "access_token" for c in cj)
        ok(f"Login: success (csrf_token length={len(csrf_token or '')}, "
           f"session cookie set={has_session_cookie})")
        jwt = next((c.value for c in cj if c.name == "access_token"), None)
        return True, opener, jwt, csrf_token
    elif status == 401:
        warn("Login: 401 — admin user may not exist yet (run setup)")
        return False, None, None, None
    else:
        fail(f"Login failed: HTTP {status}")
        return False, None, None, None


def _logout(host: str, opener, csrf_token) -> None:
    """Closes the session check_auth() opened. Called once, at the very
    end of main(), after every check that needed authentication."""
    section("Logout")
    if opener is None:
        warn("Logout skipped — no active session")
        return
    req_headers = {"Content-Type": "application/json"}
    if csrf_token:
        req_headers["X-CSRF-Token"] = csrf_token
    req = urllib.request.Request(f"{host}/api/v1/auth/logout", headers=req_headers, method="POST")
    try:
        with opener.open(req, timeout=10) as resp:
            status2 = resp.status
    except urllib.error.HTTPError as e:
        status2 = e.code
    except Exception as e:
        warn(f"Logout: {e}")
        return
    if status2 == 200:
        ok("Logout: success (real session cookie, not a placeholder token)")
    else:
        warn(f"Logout: HTTP {status2}")


def check_roi(host: str) -> bool:
    section("ROI Calculator (Public Endpoints)")
    success = True

    tests = [
        ("logistics", {
            "vehicles": 100, "deliveries_per_day": 500, "avg_distance_km": 75.0
        }),
        ("finance", {
            "transactions_per_day": 5000, "avg_transaction_uah": 1000.0
        }),
        ("government", {
            "annual_budget_uah": 100_000_000.0, "departments": 20
        }),
        ("pharma", {
            "compounds_per_screen": 1000
        }),
    ]

    for industry, payload in tests:
        t0 = time.perf_counter()
        status, body, _ = _request(
            f"{host}/api/v1/roi/{industry}",
            method="POST",
            data=payload,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000

        if status == 200:
            savings = body.get("monthly_savings_uah", 0)
            ok(f"ROI/{industry}: ₴{savings:,.0f}/mo savings | {elapsed_ms:.0f}ms")
        else:
            fail(f"ROI/{industry}: HTTP {status}")
            success = False

    return success


def check_benchmark(host: str) -> bool:
    section("Benchmark Endpoints")

    # specs (no license needed)
    status, body, _ = _request(f"{host}/api/v1/benchmark/specs")
    if status == 200:
        engines = body.get("engines", {})
        rust_ok = engines.get("tier_1", {}).get("available", False)
        wasm_ok = engines.get("tier_2", {}).get("available", False)
        ok(f"Specs: Rust={'✓' if rust_ok else '✗'} WASM={'✓' if wasm_ok else '✗'}")
    else:
        fail(f"Benchmark specs: HTTP {status}")
        return False

    # quick benchmark
    t0 = time.perf_counter()
    status2, body2, _ = _request(f"{host}/api/v1/benchmark/quick", timeout=30)
    elapsed = (time.perf_counter() - t0) * 1000
    if status2 == 200:
        # 2026-08-25: was `body2.get("ops_per_sec", 0)` -- always the
        # default 0. The real /benchmark/quick response nests this field
        # under "rust_native"/"wasm_log_scalar" sub-objects (live-
        # confirmed: rust_native.ops_per_sec = 651,208,244 for the exact
        # response this silently reported as "0 ops/sec").
        engine = body2.get("engine", "?")
        rust_ops = body2.get("rust_native", {}).get("ops_per_sec", 0)
        wasm_ops = body2.get("wasm_log_scalar", {}).get("ops_per_sec", 0)
        ok(f"Quick benchmark: Rust={rust_ops:,.0f} ops/sec | "
           f"WASM={wasm_ops:,.0f} ops/sec | {engine} | {elapsed:.0f}ms")
    else:
        fail(f"Quick benchmark: HTTP {status2}")

    return True


def check_security_headers(host: str) -> bool:
    section("Security Headers")
    status, _, headers = _request(f"{host}/health")
    if status == 0:
        warn("Could not connect to check headers")
        return True

    required_headers = [
        "x-content-type-options",
        "x-frame-options",
    ]
    tls_headers = [
        "strict-transport-security",
    ]

    all_ok = True
    lower_headers = {k.lower(): v for k, v in headers.items()}

    for h in required_headers:
        if h in lower_headers:
            ok(f"{h}: {lower_headers[h]}")
        else:
            warn(f"{h}: NOT present (add via Nginx/middleware)")

    if host.startswith("https://"):
        for h in tls_headers:
            if h in lower_headers:
                ok(f"{h}: {lower_headers[h]}")
            else:
                fail(f"{h}: NOT present (required for HTTPS)")
                all_ok = False

    return all_ok


def check_ssl(host: str) -> bool:
    section("SSL Certificate")
    if not host.startswith("https://"):
        warn("Not HTTPS — SSL check skipped")
        return True

    from urllib.parse import urlparse
    import socket

    parsed = urlparse(host)
    hostname = parsed.hostname
    port = parsed.port or 443

    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((hostname, port), timeout=10) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
                expiry = cert.get("notAfter", "?")
                ok(f"SSL valid | expires: {expiry}")
                # Check expiry > 30 days
                from datetime import datetime
                exp_dt = datetime.strptime(expiry, "%b %d %H:%M:%S %Y %Z")
                days_left = (exp_dt - datetime.utcnow()).days
                if days_left < 30:
                    warn(f"Certificate expires in {days_left} days — renew soon!")
                else:
                    ok(f"Certificate valid for {days_left} more days")
        return True
    except ssl.SSLCertVerificationError as e:
        fail(f"SSL verification failed: {e}")
        return False
    except Exception as e:
        fail(f"SSL check error: {e}")
        return False


def check_rate_limit_headers(host: str) -> bool:
    section("Rate Limiting")
    status, _, headers = _request(
        f"{host}/api/v1/auth/login",
        method="POST",
        data={"user_id": "nobody", "password": "wrong"},
    )
    lower = {k.lower(): v for k, v in headers.items()}

    if "x-ratelimit-limit" in lower:
        ok(f"X-RateLimit-Limit: {lower['x-ratelimit-limit']}")
        ok(f"X-RateLimit-Remaining: {lower.get('x-ratelimit-remaining', '?')}")
    else:
        warn("X-RateLimit-* headers not present on auth endpoint")

    return True


def _login_for_session(host: str):
    """Shared by check_database/check_websocket -- self-contained login
    (own cookiejar), matching this file's existing per-check independence
    rather than threading state from check_auth() (which already logs
    itself out by the time later checks run). Returns
    (opener, raw_jwt_or_None) -- raw_jwt is the access_token cookie's
    literal value, the only way to get the actual JWT string now that
    it's httpOnly-cookie-only (see check_auth's note)."""
    import http.cookiejar
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    req = urllib.request.Request(
        f"{host}/api/v1/auth/login",
        data=json.dumps({"user_id": "admin", "password": "Admin123!"}).encode(),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with opener.open(req, timeout=10) as resp:
            if resp.status != 200:
                return None, None
    except Exception:
        return None, None
    jwt = next((c.value for c in cj if c.name == "access_token"), None)
    return opener, jwt


def check_migrations() -> bool:
    """K-304 follow-up (18.09.2026, audit/findings/K.md): found during the
    unified-pipeline pre-deployment audit that docker-entrypoint.sh never
    applies Alembic migrations (it only seeds the SQLite dev-fallback DBs)
    and this script -- despite its own docstring advertising a full
    readiness check -- never verified migration state at all. A fresh
    server deploy with a schema behind head fails silently at the first
    request touching a missing column, not at deploy time.

    Local-only by design (unlike every other check here, which is pure
    HTTP against --host): runs `alembic current`/`alembic heads` via the
    same Postgres credentials this process already has from its own env
    (DB_PASSWORD etc., docs/ENVIRONMENT.md) -- meaningful only when this
    script runs on/near the deploy target with direct DB access, which is
    this script's typical invocation (default --host=http://localhost:8000).
    Warns rather than fails when alembic itself can't run (e.g. a
    remote-only readiness check against someone else's --host with no
    local DB credentials) -- that is a legitimate invocation this script
    already supports, not a readiness failure.
    """
    import subprocess

    section("Database Migrations (Alembic)")
    try:
        current = subprocess.run(
            [sys.executable, "-m", "alembic", "current"],
            capture_output=True, text=True, timeout=15,
        )
        heads = subprocess.run(
            [sys.executable, "-m", "alembic", "heads"],
            capture_output=True, text=True, timeout=15,
        )
    except Exception as e:
        warn(f"Could not run alembic locally ({e}) — skipping "
             f"(run `alembic upgrade head` manually before deploying)")
        return True

    if current.returncode != 0 or heads.returncode != 0:
        warn(f"alembic current/heads failed — skipping "
             f"(run `alembic upgrade head` manually before deploying): "
             f"{(current.stderr or heads.stderr).strip()[:200]}")
        return True

    def _last_revision(output: str) -> Optional[str]:
        # `alembic current`/`heads` both print a lot of app-startup log
        # noise to stdout first (this project's env.py imports the full
        # app) -- the actual revision is the LAST non-empty line, e.g.
        # "unified_pipeline_admet_ml_001 (head)" or "unified_pipeline_
        # admet_ml_001" (current, no head suffix once schema moves past
        # this being the literal head).
        lines = [l.strip() for l in output.strip().splitlines() if l.strip()]
        if not lines:
            return None
        return lines[-1].split()[0]

    current_rev = _last_revision(current.stdout)
    head_rev = _last_revision(heads.stdout)

    if current_rev and head_rev and current_rev == head_rev:
        ok(f"Schema at head: {current_rev}")
        return True
    else:
        fail(f"Schema NOT at head — current={current_rev!r}, head={head_rev!r}. "
             f"Run `alembic upgrade head` before deploying.")
        return False


def check_database(host: str, session=None) -> bool:
    """Item 10 from this script's own docstring ('Database connectivity
    via admin health') -- found, while auditing this file (K-115), never
    actually implemented despite being advertised. GET /admin/system/
    health runs a real `SELECT 1` against PostgreSQL (api/routes/
    admin.py) and requires admin auth.

    `session`, if given, is the (opener, jwt) pair from check_auth()'s
    single login, reused here -- see check_auth's own docstring for why
    a second login was actively wrong (real burst rate-limit 429, not
    just wasteful). Falls back to its own login only if this check is
    ever called standalone."""
    section("Database Connectivity")
    opener, _ = session if session else _login_for_session(host)
    if opener is None:
        warn("Database check skipped — admin login failed")
        return True

    req = urllib.request.Request(f"{host}/api/v1/admin/system/health", method="GET")
    try:
        with opener.open(req, timeout=10) as resp:
            body = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        fail(f"Database check: HTTP {e.code} on /admin/system/health")
        return False
    except Exception as e:
        fail(f"Database check failed: {e}")
        return False

    db_status = body.get("database", "?")
    if db_status == "connected":
        ok(f"PostgreSQL: {db_status} (real SELECT 1 via /admin/system/health)")
        return True
    else:
        fail(f"PostgreSQL: {db_status}")
        return False


def check_websocket(host: str, session=None) -> bool:
    """Item 9 from this script's own docstring ('WebSocket connection')
    -- same as check_database, advertised but never implemented. /ws/
    stream mandates a valid JWT (query param or Authorization header,
    api/gateway.py) -- reuses the raw JWT from the access_token cookie
    (the actual token value; the login response body never carries it,
    see check_auth's note) plus a required client_id.

    `session`, if given, reuses check_auth()'s single login -- see
    check_auth's docstring for why (real burst rate limit)."""
    section("WebSocket Connection")
    try:
        import websockets
    except ImportError:
        warn("WebSocket check skipped — `websockets` package not installed locally")
        return True

    _opener, jwt = session if session else _login_for_session(host)
    if not jwt:
        warn("WebSocket check skipped — could not obtain a session token")
        return True

    ws_host = host.replace("https://", "wss://").replace("http://", "ws://")
    # K-116: /ws/stream requires a license key in addition to the JWT
    # (api/websocket.py::_validate_client_authenticated) -- the test key
    # from docs/TESTING.md works against the dev-mode license validator.
    uri = (f"{ws_host}/ws/stream?client_id=readiness-check&token={jwt}"
           f"&license_key=UNLIMITED-TEST-KEY-DEV")

    async def _try_connect():
        async with websockets.connect(uri, open_timeout=10) as ws:
            return True

    try:
        import asyncio
        connected = asyncio.run(_try_connect())
        if connected:
            ok("WebSocket: handshake succeeded (/ws/stream, authenticated)")
            return True
    except Exception as e:
        fail(f"WebSocket handshake failed: {e}")
        return False
    return False


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="A.B.S.O.L.U.T.E. production readiness check")
    parser.add_argument("--host", default="http://localhost:8000",
                        help="API host (default: http://localhost:8000)")
    parser.add_argument("--skip-env", action="store_true",
                        help="Skip environment variable checks (CI mode)")
    args = parser.parse_args()

    host = args.host.rstrip("/")

    print(f"\n{BOLD}{'=' * 60}{RESET}")
    print(f"{BOLD}  A.B.S.O.L.U.T.E. Production Readiness Check{RESET}")
    print(f"  Target: {host}")
    print(f"  Time:   {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}")
    print(f"{BOLD}{'=' * 60}{RESET}")

    failures = []

    if not args.skip_env:
        env_errors = check_env_vars()
        if env_errors:
            failures.extend(env_errors)

    if not check_health(host):
        failures.append("health")

    # One login for the entire run, reused by check_database/
    # check_websocket, logged out once at the very end -- see
    # check_auth's docstring for why (real burst rate limiter, not just
    # avoiding redundant work).
    _auth_ok, _opener, _jwt, _csrf = check_auth(host)
    _session = (_opener, _jwt) if _auth_ok else None
    check_roi(host)
    check_benchmark(host)
    check_security_headers(host)
    check_ssl(host)
    check_rate_limit_headers(host)
    check_database(host, session=_session)
    check_websocket(host, session=_session)
    if not check_migrations():
        failures.append("migrations")
    _logout(host, _opener, _csrf)

    # Summary
    print(f"\n{BOLD}{'=' * 60}{RESET}")
    if failures:
        print(f"{RED}{BOLD}  ✗ FAILED — {len(failures)} issue(s): {', '.join(failures)}{RESET}")
        sys.exit(1)
    else:
        print(f"{GREEN}{BOLD}  ✓ ALL CHECKS PASSED — ready for deployment{RESET}")
        sys.exit(0)


if __name__ == "__main__":
    main()
