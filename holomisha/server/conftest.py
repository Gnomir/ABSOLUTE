"""
Pytest configuration for holomisha server tests.

Adds both holomisha/ and holomisha/server/ to sys.path so that:
  - `from core.*` imports resolve via holomisha/server/core/
  - `from server.core.*` imports resolve via holomisha/server/ being a
    package under holomisha/
"""
import os
import sys

_SERVER_DIR = os.path.dirname(os.path.abspath(__file__))
_HOLOMISHA_DIR = os.path.dirname(_SERVER_DIR)

for _p in (_SERVER_DIR, _HOLOMISHA_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)
