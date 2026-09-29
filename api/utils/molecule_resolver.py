"""
Molecule Resolver — автоматично вирішує назву або SMILES молекули.

Проблема: лаборанти знають назви ("Ibuprofen", "Aspirin"), але не SMILES.
Рішення:  детектуємо чи вхід є SMILES чи назвою → PubChem → Redis кеш.

Підтримує:
  - Назви: "Ibuprofen", "Aspirin", "Paracetamol", "Дофамін"
  - Формули: "C13H18O2", "C9H8O4"
  - SMILES:  "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O"
  - InChI:   "InChI=1S/C13H18O2/..."
  - CID:     "3672" (PubChem compound ID)

Автор: Міронов Михайло Вікторович
"""
from __future__ import annotations

import re
import hashlib
import logging
import asyncio
from typing import Optional
from dataclasses import dataclass, field

import httpx

logger = logging.getLogger(__name__)

_PUBCHEM = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
_TIMEOUT = 15.0
_CACHE: dict[str, "MoleculeInfo"] = {}   # in-memory fallback
_CACHE_MAX = 2048

# Спробуємо підключити Redis для кешу між воркерами
try:
    from core.redis_cache import get_cache as _get_redis
    _redis_ok = True
except Exception:
    _redis_ok = False


@dataclass
class MoleculeInfo:
    """Повна інформація про молекулу, отримана з PubChem."""
    cid: Optional[int]
    name: str                           # IUPAC або найкраща назва
    smiles: str                         # Isomeric або Canonical SMILES
    formula: str                        # молекулярна формула
    mw: float                           # молекулярна маса (g/mol)
    iupac_name: str = ""
    inchi: str = ""
    source: str = "pubchem"
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None and bool(self.smiles)

    def to_dict(self) -> dict:
        return {
            "cid": self.cid,
            "name": self.name,
            "smiles": self.smiles,
            "formula": self.formula,
            "mw": self.mw,
            "iupac_name": self.iupac_name,
            "source": self.source,
        }


# ─── SMILES detector ──────────────────────────────────────────────────────────

# Структурні SMILES символи — їх немає у назвах молекул.
# Навмисно НЕ включаємо [cnops] — ці літери є у звичайних назвах (Ibuprofen, Aspirin).
_SMILES_STRUCTURAL = re.compile(r"[=\(\)\[\]#@\+\\\/\%]")
_FORMULA_PATTERN = re.compile(r"^[A-Z][a-z]?\d*([A-Z][a-z]?\d*)*$")
_CID_PATTERN = re.compile(r"^\d{1,9}$")


def _detect_input_type(text: str) -> str:
    """Визначити тип вхідного рядка: 'smiles', 'formula', 'cid', 'name'."""
    t = text.strip()
    if _CID_PATTERN.match(t):
        return "cid"
    if t.startswith("InChI="):
        return "inchi"
    structural = len(_SMILES_STRUCTURAL.findall(t))
    if structural >= 2 or (structural >= 1 and len(t) > 5):
        return "smiles"
    if _FORMULA_PATTERN.match(t) and len(t) <= 30:
        return "formula"
    return "name"


# ─── Cache helpers ────────────────────────────────────────────────────────────

def _cache_key(text: str) -> str:
    return "mol:" + hashlib.sha256(text.lower().strip().encode()).hexdigest()[:16]


async def _cache_get(key: str) -> Optional[MoleculeInfo]:
    if _redis_ok:
        try:
            cache = _get_redis()
            raw = await cache.get(key)
            if raw:
                import json
                d = json.loads(raw)
                return MoleculeInfo(**d)
        except Exception:
            pass
    return _CACHE.get(key)


async def _cache_set(key: str, info: MoleculeInfo) -> None:
    if _redis_ok:
        try:
            import json
            cache = _get_redis()
            d = {f: getattr(info, f) for f in info.__dataclass_fields__}
            await cache.set(key, json.dumps(d), ttl=86400)  # 24 год
        except Exception:
            pass
    # Завжди зберігаємо in-memory
    if len(_CACHE) >= _CACHE_MAX:
        try:
            _CACHE.pop(next(iter(_CACHE)))
        except StopIteration:
            pass
    _CACHE[key] = info


# ─── PubChem fetchers ─────────────────────────────────────────────────────────

_PROPS = "IsomericSMILES,CanonicalSMILES,MolecularFormula,MolecularWeight,IUPACName"

# 2026-08-20: found reading real Lab Assistant chat history
# (lab_chat_sessions) that a live PubChem lookup for a genuinely real,
# well-known drug (Gefitinib) failed with "HTTP/1.1 503 PUGREST.ServerBusy"
# -- NCBI's own documented rate-limit signal (not "this molecule doesn't
# exist"), and every call site here treated any non-200 as a dead end with
# zero retry. A transient upstream busy response was indistinguishable from
# a real "not found" to the end user. 2 retries with a short backoff is
# NCBI's own recommended handling for 503/PUGREST.ServerBusy.
_RETRY_STATUSES = frozenset({503})
_MAX_RETRIES = 2
_RETRY_BACKOFF_S = 0.5


async def _get_with_retry(http: httpx.AsyncClient, url: str) -> httpx.Response:
    r = await http.get(url)
    for attempt in range(_MAX_RETRIES):
        if r.status_code not in _RETRY_STATUSES:
            return r
        await asyncio.sleep(_RETRY_BACKOFF_S * (attempt + 1))
        r = await http.get(url)
    return r


async def _post_with_retry(http: httpx.AsyncClient, url: str, **kwargs) -> httpx.Response:
    r = await http.post(url, **kwargs)
    for attempt in range(_MAX_RETRIES):
        if r.status_code not in _RETRY_STATUSES:
            return r
        await asyncio.sleep(_RETRY_BACKOFF_S * (attempt + 1))
        r = await http.post(url, **kwargs)
    return r


def _is_valid_smiles(smiles: str) -> bool:
    """K-427 (30.09.2026): real-adversarial-input audit found that
    _resolve_from_pubchem's "direct SMILES, no PubChem CID" fallback (below)
    accepted ANY string _detect_input_type classified as SMILES-shaped,
    never checking it actually parses as a molecule. Live-reproduced:
    querying "CC(C)(C)(C)(C)(C)(C)" (a carbon with 7 substituents --
    RDKit: "Explicit valence for atom # 1 C, 7, is greater than permitted",
    MolFromSmiles returns None) through POST /pharma-chem/batch-lookup came
    back {"found": true, "cid": null, "formula": "", "mw": 0.0, "smiles":
    "CC(C)(C)(C)(C)(C)(C)"} -- MoleculeInfo.ok only checks bool(smiles), so
    this echoed-back garbage string satisfied it. Downstream, /pharma/
    screen-smiles then scored this non-molecule and returned plausible-
    looking binding_energy/IC50/QED numbers with no warning that the input
    was never a real structure -- silently undermining this platform's own
    "chesne rozkryttya" (honest disclosure) principle everywhere else.
    Used to gate the direct_smiles fallback so it only fires for a SMILES
    that is genuinely valid but merely absent from PubChem's 115M compounds
    (the fallback's actual, intended purpose), not for unparseable input
    that happens to contain SMILES-like punctuation."""
    try:
        from rdkit import Chem
        return Chem.MolFromSmiles(smiles) is not None
    except Exception:
        # RDKit itself unavailable/erroring -- fail closed (reject), not open.
        return False


def _extract_smiles(row: dict) -> str:
    return (
        row.get("IsomericSMILES")
        or row.get("SMILES")
        or row.get("CanonicalSMILES")
        or ""
    )


async def _fetch_by_cid(cid: int, http: httpx.AsyncClient) -> Optional[dict]:
    r = await _get_with_retry(http, f"{_PUBCHEM}/compound/cid/{cid}/property/{_PROPS}/JSON")
    if r.status_code != 200:
        return None
    rows = r.json().get("PropertyTable", {}).get("Properties", [])
    return rows[0] if rows else None


async def _cid_from_name(name: str, http: httpx.AsyncClient) -> Optional[int]:
    r = await _get_with_retry(
        http, f"{_PUBCHEM}/compound/name/{httpx.URL(name).path}/cids/JSON"
    )
    if r.status_code != 200:
        return None
    cids = r.json().get("IdentifierList", {}).get("CID", [])
    return cids[0] if cids else None


async def _cid_from_smiles(smiles: str, http: httpx.AsyncClient) -> Optional[int]:
    r = await _post_with_retry(
        http, f"{_PUBCHEM}/compound/smiles/cids/JSON",
        data={"smiles": smiles},
    )
    if r.status_code != 200:
        return None
    cids = r.json().get("IdentifierList", {}).get("CID", [])
    return cids[0] if cids else None


# ─── Main resolver ────────────────────────────────────────────────────────────

async def resolve(text: str) -> MoleculeInfo:
    """
    Перетворює будь-який ввід (назва / SMILES / формула / CID) у MoleculeInfo.

    Приклади:
        await resolve("Ibuprofen")
        await resolve("CC(C)CC1=CC=C(C=C1)C(C)C(=O)O")
        await resolve("C13H18O2")
        await resolve("3672")
    """
    key = _cache_key(text)
    cached = await _cache_get(key)
    if cached:
        return cached

    input_type = _detect_input_type(text)
    info = await _resolve_from_pubchem(text, input_type)
    if info.ok:
        await _cache_set(key, info)
    return info


async def _resolve_from_pubchem(text: str, input_type: str) -> MoleculeInfo:
    """Робить реальні запити до PubChem."""
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as http:
            # Крок 1: отримати CID
            cid: Optional[int] = None
            direct_smiles: Optional[str] = None

            if input_type == "cid":
                cid = int(text)
            elif input_type == "smiles":
                direct_smiles = text.strip()
                cid = await _cid_from_smiles(direct_smiles, http)
            elif input_type in ("name", "formula"):
                cid = await _cid_from_name(text.strip(), http)
            elif input_type == "inchi":
                r = await _post_with_retry(
                    http, f"{_PUBCHEM}/compound/inchi/cids/JSON",
                    data={"inchi": text},
                )
                if r.status_code == 200:
                    cids = r.json().get("IdentifierList", {}).get("CID", [])
                    cid = cids[0] if cids else None

            # Крок 2: отримати властивості за CID
            if cid:
                row = await _fetch_by_cid(cid, http)
                if row:
                    smiles = _extract_smiles(row)
                    return MoleculeInfo(
                        cid=cid,
                        name=row.get("IUPACName") or text,
                        smiles=smiles or direct_smiles or "",
                        formula=row.get("MolecularFormula", ""),
                        mw=float(row.get("MolecularWeight", 0) or 0),
                        iupac_name=row.get("IUPACName", ""),
                        source="pubchem",
                    )

            # Якщо CID не знайдено, але є прямий SMILES, що РЕАЛЬНО парситься
            # RDKit'ом — повертаємо як є (законний кейс: власна/нова сполука,
            # якої просто ще немає в PubChem). К-427: без _is_valid_smiles
            # тут проходив і будь-який непарситься "SMILES-подібний" сміттєвий
            # ввід.
            if direct_smiles and _is_valid_smiles(direct_smiles):
                return MoleculeInfo(
                    cid=None,
                    name=text,
                    smiles=direct_smiles,
                    formula="",
                    mw=0.0,
                    source="smiles_direct",
                )

            if direct_smiles:
                return MoleculeInfo(
                    cid=None, name=text, smiles="", formula="",
                    mw=0.0, source="pubchem",
                    error=f"Invalid SMILES (not a real molecule, RDKit rejected it): {text!r}",
                )

            return MoleculeInfo(
                cid=None, name=text, smiles="", formula="",
                mw=0.0, source="pubchem",
                error=f"Molecule not found in PubChem: {text!r}",
            )

    except Exception as exc:
        logger.warning("molecule_resolver error for %r: %s", text, exc)
        # Якщо SMILES і він реально валідний — повертаємо без PubChem
        # (мережа впала/PubChem недоступний, але структура сама по собі коректна)
        if input_type == "smiles" and _is_valid_smiles(text.strip()):
            return MoleculeInfo(
                cid=None, name=text, smiles=text.strip(),
                formula="", mw=0.0, source="smiles_direct",
            )
        if input_type == "smiles":
            return MoleculeInfo(
                cid=None, name=text, smiles="", formula="",
                mw=0.0, source="pubchem",
                error=f"Invalid SMILES (not a real molecule, RDKit rejected it): {text!r}",
            )
        return MoleculeInfo(
            cid=None, name=text, smiles="", formula="",
            mw=0.0, source="pubchem",
            error=str(exc),
        )


async def resolve_batch(names: list[str], concurrency: int = 5) -> list[MoleculeInfo]:
    """Паралельно вирішити список молекул (max concurrency запитів одночасно)."""
    sem = asyncio.Semaphore(concurrency)

    async def _one(n: str) -> MoleculeInfo:
        async with sem:
            return await resolve(n)

    return await asyncio.gather(*[_one(n) for n in names])
