# -*- coding: utf-8 -*-
"""
Shared fixtures for all integration tests.

CRITICAL: Rate limiting is disabled at module load time to prevent
429 errors during test execution.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: 21 квітня 2026
"""

import os

# Disable rate limiting BEFORE any test code imports the rate_limiter
os.environ["TEST_MODE"] = "true"

# Disable license validation for tests
os.environ["ENABLE_LICENSE_VALIDATION"] = "false"
os.environ.pop("ABSOLUTE_ENV", None)
os.environ.pop("JWT_SECRET_KEY", None)

# CRITICAL: Set ALLOWED_ORIGINS for WebSocket CSRF validation
# Without this, WebSocket connections will be rejected
if "ALLOWED_ORIGINS" not in os.environ:
    os.environ["ALLOWED_ORIGINS"] = "http://localhost:3000"

# Monkey-patch rate limiter at import time
try:
    from api.middleware import rate_limiter as rl_module

    # CRITICAL: Force re-initialization of the singleton with TEST_MODE
    # The singleton was already created with production limits, so we
    # need to re-create it with test limits
    if hasattr(rl_module, 'rate_limiter'):
        # Update the existing singleton's tier_limits directly
        rl_module.rate_limiter.tier_limits = {
            "starter": 1000000,
            "professional": 1000000,
            "enterprise": 1000000,
            "unlimited": 1000000
        }
        # Clear any accumulated state
        rl_module.rate_limiter.request_log.clear()
        print("[TEST MODE] Rate limiter patched: unlimited tier limits set")
    else:
        print("[TEST MODE] Rate limiter singleton not found, will use TEST_MODE env var")
except Exception as e:
    print(f"Warning: Could not patch rate limiter: {e}")

# CRITICAL: Also clear auth endpoint rate limiter
# This is a SEPARATE rate limiter in api/routes/auth.py that limits
# login attempts to 10 per minute. Without this, tests fail with 429.
try:
    from api.routes import auth as auth_module

    if hasattr(auth_module, '_auth_rate_limit'):
        auth_module._auth_rate_limit.clear()
        print("[TEST MODE] Auth rate limiter cleared")
    else:
        print("[TEST MODE] Auth rate limiter not found")
except Exception as e:
    print(f"Warning: Could not patch auth rate limiter: {e}")

# CRITICAL: Also clear WebSocket connection rate limiter
# This is a THIRD rate limiter in api/websocket.py that limits
# connection attempts to 10 per minute per IP.
try:
    from api.websocket import ws_manager

    ws_manager.connection_attempts.clear()
    print("[TEST MODE] WebSocket connection rate limiter cleared")
except Exception as e:
    print(f"Warning: Could not patch WS rate limiter: {e}")
