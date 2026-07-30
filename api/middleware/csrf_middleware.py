# -*- coding: utf-8 -*-
"""
CSRF Protection Middleware - DEPRECATED

This file is KEPT FOR REFERENCE ONLY.
The actual CSRF protection is implemented in:
- api/gateway.py: csrf_protection_middleware (Origin/Referer validation)
- api/routes/auth.py: _csrf_store + X-CSRF-Token header validation

DO NOT USE this middleware - it is not registered and contains bugs.

Original Author: Chief Architect AI
Date: April 23, 2026
Status: DEPRECATED - Use auth.py CSRF implementation instead
"""

# This middleware is NOT used - see docstring above
# Keeping file for reference only
