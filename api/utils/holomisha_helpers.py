import os
import sys
import logging
from typing import Dict, Any, Optional, Tuple
from fastapi import Request, HTTPException

logger = logging.getLogger(__name__)

_holomisha_available = False
_HOLOMISHA_ROOT = ""
_holomisha_judge = None
_holomisha_validator = None
_holomisha_exorcist = None
_holomisha_linear_math = None
_holomisha_load_attempted = False

def _try_load_holomisha():
    """Attempt direct import of holomisha agents. No-op if unavailable."""
    global _HOLOMISHA_ROOT, _holomisha_available
    global _holomisha_judge, _holomisha_validator, _holomisha_exorcist
    global _holomisha_linear_math

    holomisha_path = os.path.join(
        os.path.dirname(__file__), "..", "..", "..", "holomisha")
    holomisha_path = os.path.normpath(holomisha_path)
    if holomisha_path not in sys.path:
        sys.path.insert(0, holomisha_path)

    try:
        from server.core.digital_specnaz_agents import (
            JudgeAgent, ValidatorAgent, ExorcistAgent
        )
        from server.core.advanced_linear_math import AdvancedLinearMathematicsEngine

        _holomisha_judge = JudgeAgent()
        _holomisha_validator = ValidatorAgent()
        _holomisha_exorcist = ExorcistAgent()
        _holomisha_linear_math = AdvancedLinearMathematicsEngine()
        _HOLOMISHA_ROOT = holomisha_path
        _holomisha_available = True
        logger.info("holomisha_bridge: direct import OK — JudgeAgent ready")
    except Exception as exc:
        logger.warning(
            "holomisha_bridge: direct import failed (%s) — stub mode", exc)
        _holomisha_available = False

def _ensure_holomisha():
    global _holomisha_load_attempted
    if not _holomisha_load_attempted:
        _holomisha_load_attempted = True
        _try_load_holomisha()

def get_holomisha_state():
    return {
        "available": _holomisha_available,
        "judge": _holomisha_judge,
        "validator": _holomisha_validator,
        "exorcist": _holomisha_exorcist,
        "linear_math": _holomisha_linear_math
    }

async def _check_verify_credits(request: Request, license_key: str) -> None:
    """
    INT-04.2: Check and atomically consume one verify_credit before holomisha call.

    Raises HTTP 429 if credits exhausted.
    No-op in test mode or if license has unlimited credits.
    """
    test_mode = os.getenv("TEST_MODE", "").lower() == "true"
    if test_mode:
        return

    from api.utils.license_v2 import LicenseV2, check_and_consume_verify_credit

    license_info = getattr(request.state, "license", {}) or {}
    lic = LicenseV2.from_state(license_info)

    if lic.verify_credits == -1:
        return

    allowed, remaining = await check_and_consume_verify_credit(license_key, lic)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="VERIFY_CREDITS_EXHAUSTED: Please top up your HoloMisha limits via dashboard."
        )
