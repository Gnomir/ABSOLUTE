"""Прямий доступ до PubChem REST API — 115M молекул, безкоштовно."""
import httpx
from urllib.parse import quote

_BASE = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
_PROPS = "IsomericSMILES,CanonicalSMILES,MolecularFormula,MolecularWeight,IUPACName"
_TIMEOUT = 20.0


def _rows_to_list(rows: list[dict], fallback_name: str = "") -> list[dict]:
    return [
        {
            "cid": row.get("CID"),
            "name": row.get("IUPACName") or fallback_name,
            "smiles": row.get("IsomericSMILES") or row.get("SMILES") or row.get("CanonicalSMILES", ""),
            "formula": row.get("MolecularFormula", ""),
            "mw": row.get("MolecularWeight", 0),
        }
        for row in rows
    ]


async def search_by_name(name: str, limit: int = 10) -> list[dict]:
    """Знайти сполуки за назвою. Повертає [{cid, name, smiles, formula, mw}]."""
    async with httpx.AsyncClient(timeout=_TIMEOUT) as http:
        r = await http.get(f"{_BASE}/compound/name/{quote(name)}/cids/JSON")
        if r.status_code == 404:
            return []
        r.raise_for_status()
        cids = r.json().get("IdentifierList", {}).get("CID", [])[:limit]
        if not cids:
            return []

        cid_str = ",".join(str(x) for x in cids)
        r2 = await http.get(f"{_BASE}/compound/cid/{cid_str}/property/{_PROPS}/JSON")
        r2.raise_for_status()
        rows = r2.json().get("PropertyTable", {}).get("Properties", [])
        return _rows_to_list(rows, fallback_name=name)


async def search_by_smiles(smiles: str) -> dict | None:
    """Отримати дані молекули за SMILES (POST щоб уникнути URL-encoding проблем)."""
    async with httpx.AsyncClient(timeout=_TIMEOUT) as http:
        r = await http.post(
            f"{_BASE}/compound/smiles/property/{_PROPS}/JSON",
            data={"smiles": smiles},
        )
        if r.status_code != 200:
            return None
        rows = r.json().get("PropertyTable", {}).get("Properties", [])
        if not rows:
            return None
        return _rows_to_list(rows)[0]


async def search_by_inchikey(inchikey: str) -> dict | None:
    """Retrieve compound data by InChIKey (exact 27-char identifier)."""
    async with httpx.AsyncClient(timeout=_TIMEOUT) as http:
        r = await http.get(
            f"{_BASE}/compound/inchikey/{inchikey}/property/{_PROPS}/JSON"
        )
        if r.status_code != 200:
            return None
        rows = r.json().get("PropertyTable", {}).get("Properties", [])
        if not rows:
            return None
        return _rows_to_list(rows)[0]


async def substructure_search(
    smiles: str,
    search_type: str = "substructure",
    limit: int = 20,
) -> list[dict]:
    """
    PubChem structural search: substructure, superstructure, or identity.

    search_type: "substructure" | "superstructure" | "identity"
    Returns [{cid, name, smiles, formula, mw}]
    """
    valid_types = {"substructure", "superstructure", "identity"}
    if search_type not in valid_types:
        search_type = "substructure"

    endpoint_map = {
        "substructure": "fastsubstructure",
        "superstructure": "fastsuperstructure",
        "identity": "fastidentity",
    }
    endpoint = endpoint_map[search_type]

    async with httpx.AsyncClient(timeout=_TIMEOUT) as http:
        r = await http.post(
            f"{_BASE}/compound/{endpoint}/smiles/cids/JSON",
            data={"smiles": smiles},
            params={"MaxRecords": min(limit, 100)},
        )
        if r.status_code != 200:
            return []
        cids = r.json().get("IdentifierList", {}).get("CID", [])[:limit]
        if not cids:
            return []

        cid_str = ",".join(str(x) for x in cids)
        r2 = await http.get(f"{_BASE}/compound/cid/{cid_str}/property/{_PROPS}/JSON")
        if r2.status_code != 200:
            return []
        rows = r2.json().get("PropertyTable", {}).get("Properties", [])
        return _rows_to_list(rows)


async def get_similar(smiles: str, threshold: int = 85, limit: int = 20) -> list[str]:
    """Знайти структурно схожі молекули. POST щоб SMILES коректно передати."""
    async with httpx.AsyncClient(timeout=_TIMEOUT) as http:
        # Крок 1: отримати CID схожих сполук через POST
        r = await http.post(
            f"{_BASE}/compound/fastsimilarity_2d/smiles/cids/JSON",
            data={"smiles": smiles},
            params={"Threshold": threshold, "MaxRecords": limit},
        )
        if r.status_code != 200:
            return []
        cids = r.json().get("IdentifierList", {}).get("CID", [])
        if not cids:
            return []

        # Крок 2: отримати SMILES для знайдених CID
        cid_str = ",".join(str(x) for x in cids[:limit])
        r2 = await http.get(f"{_BASE}/compound/cid/{cid_str}/property/IsomericSMILES,CanonicalSMILES/JSON")
        r2.raise_for_status()
        rows = r2.json().get("PropertyTable", {}).get("Properties", [])
        return [
            row.get("IsomericSMILES") or row.get("SMILES") or row.get("CanonicalSMILES", "")
            for row in rows
            if row.get("IsomericSMILES") or row.get("SMILES") or row.get("CanonicalSMILES")
        ]
