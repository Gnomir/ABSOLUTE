"""
AlphaFold DB Client — автоматичне підтягування структур білків.

AlphaFold DB (DeepMind + EMBL-EBI): 200M+ структур білків.
UniProt REST API: пошук білка за назвою → UniProt accession → AlphaFold структура.

Підтримує:
  - Назви:        "insulin", "hemoglobin", "p53"
  - UniProt ID:   "P01308" (інсулін людини)
  - Gene name:    "BRCA1", "TP53"
  - Organism:     "human", "E.coli" (фільтрація)

Повертає:
  - pLDDT score (впевненість моделі: 0–100, >90 = дуже висока)
  - PDB URL для завантаження структури
  - Amino acid sequence
  - Functional annotations з UniProt

Автор: Міронов Михайло Вікторович
"""
from __future__ import annotations

import hashlib
import logging
import asyncio
import re
from typing import Optional, List
from dataclasses import dataclass, field

import httpx

logger = logging.getLogger(__name__)

_UNIPROT_SEARCH = "https://rest.uniprot.org/uniprotkb/search"
_ALPHAFOLD_API  = "https://alphafold.ebi.ac.uk/api"
_TIMEOUT        = 20.0
_CACHE: dict[str, "ProteinInfo"] = {}
_CACHE_MAX      = 512

# K-208 (02.09.2026, audit/findings/K.md): a plain-name query with no
# `organism` filter ("EGFR") was live-verified to return whatever UniProt's
# unfiltered relevance ranking surfaces first -- confirmed returning the
# Apis mellifera (honeybee) EGFR ortholog instead of the human oncology
# target a medical-research user expects by default. `pharma_chem.py` now
# defaults organism to "human" when the caller doesn't specify one -- but
# that default must never fight an explicit UniProt accession ID (e.g. a
# real, deliberately non-human "P0CY46"), so `_search_uniprot` skips the
# organism filter whenever the query already looks like an accession.
_UNIPROT_ACCESSION_RE = re.compile(
    r"^([A-NR-Z][0-9][A-Z0-9]{3}[0-9]|[OPQ][0-9][A-Z0-9]{3}[0-9])"
    r"([A-Z][A-Z0-9]{2}[0-9])?$",
    re.IGNORECASE,
)


def _looks_like_uniprot_accession(query: str) -> bool:
    return bool(_UNIPROT_ACCESSION_RE.match((query or "").strip()))

try:
    from core.redis_cache import get_cache as _get_redis
    _redis_ok = True
except Exception:
    _redis_ok = False


@dataclass
class ProteinInfo:
    """Повна інформація про білок з UniProt + AlphaFold."""
    uniprot_id: Optional[str]
    gene_name: str
    protein_name: str
    organism: str
    sequence: str
    sequence_length: int
    plddt_score: Optional[float]          # 0–100, >90 дуже висока впевненість
    alphafold_url: Optional[str]          # URL до структури .pdb
    alphafold_cif_url: Optional[str]      # URL до .cif файлу
    function_annotation: str = ""
    go_terms: List[str] = field(default_factory=list)
    source: str = "alphafold"
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None and bool(self.uniprot_id)

    @property
    def has_structure(self) -> bool:
        return self.alphafold_url is not None

    @property
    def confidence_tier(self) -> str:
        if self.plddt_score is None:
            return "unknown"
        if self.plddt_score >= 90:
            return "very_high"
        if self.plddt_score >= 70:
            return "confident"
        if self.plddt_score >= 50:
            return "low"
        return "very_low"

    def to_dict(self) -> dict:
        return {
            "uniprot_id": self.uniprot_id,
            "gene_name": self.gene_name,
            "protein_name": self.protein_name,
            "organism": self.organism,
            "sequence_length": self.sequence_length,
            "plddt_score": self.plddt_score,
            "confidence_tier": self.confidence_tier,
            "has_structure": self.has_structure,
            "alphafold_url": self.alphafold_url,
            "function": self.function_annotation,
            "source": self.source,
        }


# ─── Cache helpers ────────────────────────────────────────────────────────────

def _cache_key(text: str) -> str:
    return "prot:" + hashlib.sha256(text.lower().strip().encode()).hexdigest()[:16]


async def _cache_get(key: str) -> Optional[ProteinInfo]:
    if _redis_ok:
        try:
            import json
            cache = _get_redis()
            raw = await cache.get(key)
            if raw:
                d = json.loads(raw)
                d.setdefault("go_terms", [])
                return ProteinInfo(**d)
        except Exception:
            pass
    return _CACHE.get(key)


async def _cache_set(key: str, info: ProteinInfo) -> None:
    if _redis_ok:
        try:
            import json
            cache = _get_redis()
            d = {f: getattr(info, f) for f in info.__dataclass_fields__}
            await cache.set(key, json.dumps(d), ttl=86400)
        except Exception:
            pass
    if len(_CACHE) >= _CACHE_MAX:
        try:
            _CACHE.pop(next(iter(_CACHE)))
        except StopIteration:
            pass
    _CACHE[key] = info


# ─── UniProt search ───────────────────────────────────────────────────────────

_UNIPROT_FIELDS = "accession,gene_names,protein_name,organism_name,sequence,go,cc_function"


async def _search_uniprot(query: str, organism: Optional[str],
                           http: httpx.AsyncClient) -> Optional[dict]:
    """Повертає найкращий запис UniProt для запиту."""
    if _looks_like_uniprot_accession(query):
        organism = None  # explicit accession IDs are already unambiguous — never filter them out
    q = f'({query})'
    if organism:
        q += f' AND (organism_name:"{organism}")'
    q += ' AND (reviewed:true)'  # тільки Swiss-Prot (перевірені записи)

    params = {
        "query": q,
        "fields": _UNIPROT_FIELDS,
        "format": "json",
        "size": "5",
    }
    r = await http.get(_UNIPROT_SEARCH, params=params)
    if r.status_code != 200:
        return None
    results = r.json().get("results", [])
    if not results:
        # Fallback: без фільтра reviewed:true
        params["query"] = f'({query})' + (f' AND (organism_name:"{organism}")' if organism else '')
        r2 = await http.get(_UNIPROT_SEARCH, params=params)
        if r2.status_code == 200:
            results = r2.json().get("results", [])
    return results[0] if results else None


def _extract_uniprot(entry: dict) -> tuple[str, str, str, str, str]:
    """Витягує (accession, gene, protein_name, organism, sequence) з UniProt entry."""
    accession = entry.get("primaryAccession", "")

    # Gene name
    genes = entry.get("genes", [])
    gene_name = ""
    if genes:
        gn = genes[0]
        gene_name = (
            gn.get("geneName", {}).get("value", "")
            or (gn.get("synonyms", [{}])[0].get("value", "") if gn.get("synonyms") else "")
        )

    # Protein name
    pn = entry.get("proteinDescription", {})
    rec = pn.get("recommendedName", {})
    protein_name = (
        rec.get("fullName", {}).get("value", "")
        or pn.get("submittedNames", [{}])[0].get("fullName", {}).get("value", "")
        or ""
    )

    # Organism
    organism = entry.get("organism", {}).get("scientificName", "")

    # Sequence
    seq_obj = entry.get("sequence", {})
    sequence = seq_obj.get("value", "")

    return accession, gene_name, protein_name, organism, sequence


def _extract_function(entry: dict) -> str:
    """Витягує функціональну анотацію з UniProt."""
    comments = entry.get("comments", [])
    for c in comments:
        if c.get("commentType") == "FUNCTION":
            texts = c.get("texts", [])
            if texts:
                return texts[0].get("value", "")[:500]
    return ""


def _extract_go_terms(entry: dict) -> List[str]:
    """Витягує GO терміни з UniProt."""
    go_refs = entry.get("uniProtKBCrossReferences", [])
    terms = []
    for ref in go_refs:
        if ref.get("database") == "GO":
            props = {p["key"]: p["value"] for p in ref.get("properties", [])}
            term = props.get("GoTerm", "")
            if term:
                terms.append(term)
    return terms[:10]


# ─── AlphaFold API ────────────────────────────────────────────────────────────

async def _fetch_alphafold(uniprot_id: str, http: httpx.AsyncClient) -> Optional[dict]:
    """Отримати метадані AlphaFold структури для UniProt ID."""
    r = await http.get(f"{_ALPHAFOLD_API}/prediction/{uniprot_id}")
    if r.status_code != 200:
        return None
    data = r.json()
    if isinstance(data, list) and data:
        return data[0]
    if isinstance(data, dict):
        return data
    return None


def _extract_alphafold(af: dict) -> tuple[Optional[float], Optional[str], Optional[str]]:
    """Повертає (plddt_score, pdb_url, cif_url)."""
    plddt = af.get("plddt") or af.get("globalMetricValue")
    if isinstance(plddt, list):
        plddt = sum(plddt) / len(plddt) if plddt else None

    pdb_url = af.get("pdbUrl") or af.get("cifUrl")
    cif_url = af.get("cifUrl")
    # Normalize to actual download URLs
    if pdb_url and not pdb_url.startswith("http"):
        pdb_url = f"https://alphafold.ebi.ac.uk{pdb_url}"
    if cif_url and not cif_url.startswith("http"):
        cif_url = f"https://alphafold.ebi.ac.uk{cif_url}"

    return plddt, pdb_url, cif_url


# ─── Main resolver ────────────────────────────────────────────────────────────

async def fetch_protein(query: str, organism: Optional[str] = None) -> ProteinInfo:
    """
    Знайти білок за назвою, геном або UniProt ID і повернути повний профіль.

    Приклади:
        await fetch_protein("insulin")
        await fetch_protein("p53", organism="human")
        await fetch_protein("P01308")          # UniProt ID напряму
        await fetch_protein("BRCA1")
    """
    key = _cache_key((query + (organism or "")).strip())
    cached = await _cache_get(key)
    if cached:
        return cached

    info = await _fetch_from_apis(query, organism)
    if info.ok:
        await _cache_set(key, info)
    return info


async def _fetch_from_apis(query: str, organism: Optional[str]) -> ProteinInfo:
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as http:
            # Крок 1: Знайти UniProt запис
            entry = await _search_uniprot(query, organism, http)
            if not entry:
                return ProteinInfo(
                    uniprot_id=None, gene_name=query, protein_name="",
                    organism="", sequence="", sequence_length=0,
                    plddt_score=None, alphafold_url=None, alphafold_cif_url=None,
                    error=f"Protein not found in UniProt: {query!r}",
                )

            accession, gene_name, protein_name, org, sequence = _extract_uniprot(entry)
            func_annot = _extract_function(entry)
            go_terms = _extract_go_terms(entry)

            # Крок 2: AlphaFold структура
            plddt, pdb_url, cif_url = None, None, None
            if accession:
                af = await _fetch_alphafold(accession, http)
                if af:
                    plddt, pdb_url, cif_url = _extract_alphafold(af)

            return ProteinInfo(
                uniprot_id=accession,
                gene_name=gene_name or query,
                protein_name=protein_name or query,
                organism=org,
                sequence=sequence,
                sequence_length=len(sequence),
                plddt_score=round(float(plddt), 2) if plddt is not None else None,
                alphafold_url=pdb_url,
                alphafold_cif_url=cif_url,
                function_annotation=func_annot,
                go_terms=go_terms,
                source="alphafold" if pdb_url else "uniprot",
            )

    except Exception as exc:
        logger.warning("alphafold_client error for %r: %s", query, exc)
        return ProteinInfo(
            uniprot_id=None, gene_name=query, protein_name="",
            organism="", sequence="", sequence_length=0,
            plddt_score=None, alphafold_url=None, alphafold_cif_url=None,
            error=str(exc),
        )


async def fetch_proteins_batch(queries: List[str], organism: Optional[str] = None,
                                concurrency: int = 3) -> List[ProteinInfo]:
    """Паралельно отримати список білків."""
    sem = asyncio.Semaphore(concurrency)

    async def _one(q: str) -> ProteinInfo:
        async with sem:
            return await fetch_protein(q, organism)

    return await asyncio.gather(*[_one(q) for q in queries])
