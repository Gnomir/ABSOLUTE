"""
Ukrainian NL parser for mission profile extraction.
Offline — regex + keyword matching only, no API calls.
Extracts: mission_type, sector, fhss_band_mhz, swarm_size, drone_plan, arm_permit_strict.
"""
from __future__ import annotations

import re
from .profile import MissionType

# ── Keyword tables ─────────────────────────────────────────────────────────────

_MISSION_KW: dict[MissionType, list[str]] = {
    MissionType.STRIKE:    [
        "ударн", "strike", "fpv", "камікадз", "kamikaze",
        "атак", "ударних", "ударного", "штурм",
    ],
    MissionType.RECON:     [
        "розвідк", "recon", "спостереж", "бпла-спостер",
        "розвід", "розвідувальн", "surveillance",
    ],
    MissionType.RELAY:     [
        "ретрансл", "relay", "репітер", "repeater",
        "ретр", "mesh", "ретрансляція",
    ],
    MissionType.ARTY:      [
        "артилер", "arty", "коригув", "корегув",
        "гарматн", "коректувальн", "артилерійськ",
    ],
    MissionType.LOGISTICS: [
        "логістик", "logistics", "постач", "вантаж",
        "доставк", "cargo",
    ],
}

_PLAN_KW: dict[str, list[str]] = {
    "PLAN_FPV_KIT":        ["fpv", "ударн", "strike", "kamikaze", "камікадз"],
    "PLAN_MAVIC_TYPE":     [
        "mavic", "мавік", "розвідк", "recon",
        "ретрансл", "relay", "логістик",
    ],
    "PLAN_BAYRAKTAR_TYPE": [
        "байрактар", "bayraktar", "barraktar",
        "великий", "важкий", "середній", "артилер",
    ],
}

# Cyrillic → Latin transliteration for sector letters
_CY_MAP: dict[str, str] = {
    "А": "A", "Б": "B", "В": "V", "Г": "G", "Д": "D",
    "Е": "E", "Є": "E", "Ж": "ZH", "З": "Z", "И": "Y",
    "І": "I", "Ї": "YI", "К": "K", "Л": "L", "М": "M",
    "Н": "N", "О": "O", "П": "P", "Р": "R", "С": "S",
    "Т": "T", "У": "U", "Ф": "F", "Х": "H", "Ц": "TS",
    "Ч": "CH", "Ш": "SH", "Щ": "SCH", "Ю": "YU", "Я": "YA",
}


def _transliterate(s: str) -> str:
    result = ""
    for ch in s.upper():
        result += _CY_MAP.get(ch, ch)
    return result


def parse_request(text: str) -> dict:
    """
    Parse free-form Ukrainian/English mission description.

    Returns a partial dict with recognized fields.
    Missing fields must be filled interactively by the chat UI.

    >>> parse_request("FPV ударна група сектор Б7 430 МГц")
    {'mission_type': <MissionType.STRIKE: 'strike'>, 'sector': 'B7', 'fhss_band_mhz': 430.0, 'drone_plan': 'PLAN_FPV_KIT'}
    """
    t = text.lower()
    result: dict = {}

    # Mission type — first match wins
    for mtype, kws in _MISSION_KW.items():
        if any(k in t for k in kws):
            result["mission_type"] = mtype
            break

    # Sector — "сектор Б7", "sector A3", or standalone "Б7"
    m = re.search(
        r'(?:сектор|sector|sect\.?)?\s*'
        r'([A-ZА-ЯҐЄІЇa-zа-яґєії]{1,2})[_\-\s]?(\d{1,3})\b',
        text,
        re.IGNORECASE,
    )
    if m:
        letters = _transliterate(m.group(1).strip())
        digits = m.group(2).strip()
        result["sector"] = f"{letters}{digits}".upper()

    # FHSS frequency — "430 МГц", "868mhz"
    m = re.search(r'(\d{3,4})\s*(?:мгц|mhz)', t)
    if m:
        result["fhss_band_mhz"] = float(m.group(1))

    # Swarm size — "8 дронів", "3 машини"
    m = re.search(r'(\d{1,2})\s*(?:дрон|drone|машин|апарат|бпла)', t)
    if m:
        result["swarm_size"] = int(m.group(1))

    # Drone plan override (only if explicitly mentioned)
    for plan, kws in _PLAN_KW.items():
        if any(k in t for k in kws):
            result["drone_plan"] = plan
            break

    # ARM_PERMIT strictness
    if any(k in t for k in ["строгий", "strict", "бойов"]):
        result["arm_permit_strict"] = True
    elif any(k in t for k in ["тест", "test", "навчальн", "трену"]):
        result["arm_permit_strict"] = False

    return result
