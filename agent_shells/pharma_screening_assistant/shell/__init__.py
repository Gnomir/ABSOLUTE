"""Pharma Screening Assistant -- a BYOK agent shell.

This package never imports A.B.S.O.L.U.T.E.'s proprietary core, API route
handlers, or holomisha code (enforced by tests/test_no_core_imports.py).
It talks to two places only: the LLM provider the caller configures (their
own API key, their own account) and A.B.S.O.L.U.T.E.'s PUBLIC REST API,
over plain HTTPS, exactly like any other external customer.
"""
