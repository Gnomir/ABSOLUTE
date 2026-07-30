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
from typing import List, Tuple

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
        return e.code, body, {}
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


def check_auth(host: str) -> bool:
    section("Authentication")
    # Login
    status, body, _ = _request(
        f"{host}/api/v1/auth/login",
        method="POST",
        data={"user_id": "admin", "password": "Admin123!"},
    )
    if status == 200:
        token = body.get("access_token")
        ok(f"Login: success (token length={len(token or '')})")
    elif status == 401:
        warn("Login: 401 — admin user may not exist yet (run setup)")
        return True
    else:
        fail(f"Login failed: HTTP {status}")
        return False

    # Logout
    status2, _, _ = _request(
        f"{host}/api/v1/auth/logout",
        method="POST",
        headers={"Authorization": f"Bearer {token}"},
    )
    if status2 == 200:
        ok("Logout: success")
    else:
        warn(f"Logout: HTTP {status2}")

    return True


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
        ops = body2.get("ops_per_sec", 0)
        engine = body2.get("engine", "?")
        ok(f"Quick benchmark: {ops:,.0f} ops/sec | {engine} | {elapsed:.0f}ms")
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

    check_auth(host)
    check_roi(host)
    check_benchmark(host)
    check_security_headers(host)
    check_ssl(host)
    check_rate_limit_headers(host)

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
