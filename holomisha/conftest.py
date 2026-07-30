"""
Root pytest configuration for holomisha.

Adds holomisha/server/ to sys.path so that `from core.*` resolves
to holomisha/server/core/ in tests that use that import style,
and holomisha/ so `from server.core.*` also works.
"""
import os
import sys

_HOLOMISHA_DIR = os.path.dirname(os.path.abspath(__file__))
_SERVER_DIR = os.path.join(_HOLOMISHA_DIR, "server")

if _SERVER_DIR not in sys.path:
    sys.path.insert(0, _SERVER_DIR)
if _HOLOMISHA_DIR not in sys.path:
    sys.path.insert(1, _HOLOMISHA_DIR)
