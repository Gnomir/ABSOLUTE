# -*- coding: utf-8 -*-
"""
Tests for AlphaFold client + /pharma-chem/protein endpoints.

Covers:
  - ProteinInfo dataclass properties
  - _extract_uniprot, _extract_alphafold helpers
  - fetch_protein() with mocked HTTP
  - POST /pharma-chem/protein
  - POST /pharma-chem/protein-batch
"""

import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from fastapi.testclient import TestClient


# ─── Minimal app fixture ──────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    from fastapi import FastAPI, Request
    from api.routes.pharma_chem import router

    app = FastAPI()

    @app.middleware("http")
    async def inject_state(request: Request, call_next):
        request.state.license = {"valid": True, "tier": "unlimited"}
        request.state.license_key = "UNLIMITED-TEST-KEY-DEV"
        request.state.jwt_payload = {"sub": "test_user"}
        return await call_next(request)

    app.include_router(router, prefix="/api/v1")
    return TestClient(app)


# ─── ProteinInfo unit tests ───────────────────────────────────────────────────

class TestProteinInfo:
    @pytest.fixture(autouse=True)
    def _build(self):
        from api.utils.alphafold_client import ProteinInfo
        self.ProteinInfo = ProteinInfo
        self.insulin = ProteinInfo(
            uniprot_id="P01308",
            gene_name="INS",
            protein_name="Insulin",
            organism="Homo sapiens",
            sequence="MALWMRLLPLLALLALWGPDPAAAFVNQHLCGSHLVEALYLVCGERGFFYTPKTRREAEDLQVGQVELGGGPGAGSLQPLALEGSLQKRGIVEQCCTSICSLYQLENYCN",
            sequence_length=110,
            plddt_score=92.5,
            alphafold_url="https://alphafold.ebi.ac.uk/files/AF-P01308-F1-model_v4.pdb",
            alphafold_cif_url="https://alphafold.ebi.ac.uk/files/AF-P01308-F1-model_v4.cif",
        )

    def test_ok_true_with_uniprot_id(self):
        assert self.insulin.ok is True

    def test_ok_false_without_uniprot_id(self):
        p = self.ProteinInfo(
            uniprot_id=None, gene_name="X", protein_name="", organism="",
            sequence="", sequence_length=0, plddt_score=None,
            alphafold_url=None, alphafold_cif_url=None,
        )
        assert p.ok is False

    def test_ok_false_with_error(self):
        p = self.ProteinInfo(
            uniprot_id="P01308", gene_name="INS", protein_name="Insulin",
            organism="Homo sapiens", sequence="AAA", sequence_length=3,
            plddt_score=90.0, alphafold_url="url", alphafold_cif_url=None,
            error="some error",
        )
        assert p.ok is False

    def test_has_structure_true(self):
        assert self.insulin.has_structure is True

    def test_has_structure_false_when_no_url(self):
        p = self.ProteinInfo(
            uniprot_id="P01308", gene_name="INS", protein_name="",
            organism="", sequence="", sequence_length=0,
            plddt_score=None, alphafold_url=None, alphafold_cif_url=None,
        )
        assert p.has_structure is False

    def test_confidence_tier_very_high(self):
        assert self.insulin.confidence_tier == "very_high"  # 92.5 >= 90

    def test_confidence_tier_confident(self):
        p = self.ProteinInfo(
            uniprot_id="X", gene_name="X", protein_name="", organism="",
            sequence="", sequence_length=0, plddt_score=75.0,
            alphafold_url=None, alphafold_cif_url=None,
        )
        assert p.confidence_tier == "confident"

    def test_confidence_tier_low(self):
        p = self.ProteinInfo(
            uniprot_id="X", gene_name="X", protein_name="", organism="",
            sequence="", sequence_length=0, plddt_score=55.0,
            alphafold_url=None, alphafold_cif_url=None,
        )
        assert p.confidence_tier == "low"

    def test_confidence_tier_very_low(self):
        p = self.ProteinInfo(
            uniprot_id="X", gene_name="X", protein_name="", organism="",
            sequence="", sequence_length=0, plddt_score=30.0,
            alphafold_url=None, alphafold_cif_url=None,
        )
        assert p.confidence_tier == "very_low"

    def test_confidence_tier_unknown(self):
        p = self.ProteinInfo(
            uniprot_id="X", gene_name="X", protein_name="", organism="",
            sequence="", sequence_length=0, plddt_score=None,
            alphafold_url=None, alphafold_cif_url=None,
        )
        assert p.confidence_tier == "unknown"

    def test_to_dict_keys(self):
        d = self.insulin.to_dict()
        required = {"uniprot_id", "gene_name", "protein_name", "organism",
                    "sequence_length", "plddt_score", "confidence_tier",
                    "has_structure", "alphafold_url", "function", "source"}
        assert required.issubset(set(d.keys()))

    def test_to_dict_values(self):
        d = self.insulin.to_dict()
        assert d["uniprot_id"] == "P01308"
        assert d["plddt_score"] == 92.5
        assert d["has_structure"] is True
        assert d["confidence_tier"] == "very_high"


# ─── _extract_uniprot / _extract_alphafold ────────────────────────────────────

_UNIPROT_ENTRY = {
    "primaryAccession": "P01308",
    "genes": [{"geneName": {"value": "INS"}}],
    "proteinDescription": {
        "recommendedName": {"fullName": {"value": "Insulin"}}
    },
    "organism": {"scientificName": "Homo sapiens"},
    "sequence": {"value": "MALWMRLLPLL"},
    "comments": [
        {
            "commentType": "FUNCTION",
            "texts": [{"value": "Insulin decreases blood glucose concentration."}],
        }
    ],
    "uniProtKBCrossReferences": [
        {"database": "GO", "properties": [{"key": "GoTerm", "value": "F:insulin receptor binding"}]},
        {"database": "GO", "properties": [{"key": "GoTerm", "value": "P:regulation of blood glucose levels"}]},
        {"database": "PDB", "properties": []},  # non-GO ref, should be ignored
    ],
}

_ALPHAFOLD_RESPONSE = [
    {
        "plddt": 91.3,
        "pdbUrl": "/files/AF-P01308-F1-model_v4.pdb",
        "cifUrl": "/files/AF-P01308-F1-model_v4.cif",
    }
]


class TestExtractors:
    def test_extract_uniprot_accession(self):
        from api.utils.alphafold_client import _extract_uniprot
        acc, gene, name, org, seq = _extract_uniprot(_UNIPROT_ENTRY)
        assert acc == "P01308"

    def test_extract_uniprot_gene(self):
        from api.utils.alphafold_client import _extract_uniprot
        _, gene, _, _, _ = _extract_uniprot(_UNIPROT_ENTRY)
        assert gene == "INS"

    def test_extract_uniprot_protein_name(self):
        from api.utils.alphafold_client import _extract_uniprot
        _, _, name, _, _ = _extract_uniprot(_UNIPROT_ENTRY)
        assert name == "Insulin"

    def test_extract_uniprot_organism(self):
        from api.utils.alphafold_client import _extract_uniprot
        _, _, _, org, _ = _extract_uniprot(_UNIPROT_ENTRY)
        assert org == "Homo sapiens"

    def test_extract_uniprot_sequence(self):
        from api.utils.alphafold_client import _extract_uniprot
        _, _, _, _, seq = _extract_uniprot(_UNIPROT_ENTRY)
        assert seq == "MALWMRLLPLL"

    def test_extract_function(self):
        from api.utils.alphafold_client import _extract_function
        func = _extract_function(_UNIPROT_ENTRY)
        assert "insulin" in func.lower()

    def test_extract_go_terms(self):
        from api.utils.alphafold_client import _extract_go_terms
        terms = _extract_go_terms(_UNIPROT_ENTRY)
        assert len(terms) == 2
        assert any("insulin" in t.lower() for t in terms)

    def test_extract_alphafold_plddt(self):
        from api.utils.alphafold_client import _extract_alphafold
        plddt, pdb, cif = _extract_alphafold(_ALPHAFOLD_RESPONSE[0])
        assert abs(plddt - 91.3) < 0.01

    def test_extract_alphafold_pdb_url_absolute(self):
        from api.utils.alphafold_client import _extract_alphafold
        _, pdb, _ = _extract_alphafold(_ALPHAFOLD_RESPONSE[0])
        assert pdb.startswith("https://")

    def test_extract_alphafold_cif_url_absolute(self):
        from api.utils.alphafold_client import _extract_alphafold
        _, _, cif = _extract_alphafold(_ALPHAFOLD_RESPONSE[0])
        assert cif.startswith("https://")

    def test_extract_alphafold_plddt_list(self):
        from api.utils.alphafold_client import _extract_alphafold
        af = {"plddt": [90.0, 92.0, 88.0], "pdbUrl": "/files/test.pdb"}
        plddt, _, _ = _extract_alphafold(af)
        assert abs(plddt - 90.0) < 0.01


# ─── fetch_protein() with mocked HTTP ────────────────────────────────────────

def _make_uniprot_http(entry: dict, af_data: list):
    """Build mock that returns UniProt entry then AlphaFold data."""
    uniprot_r = MagicMock()
    uniprot_r.status_code = 200
    uniprot_r.json.return_value = {"results": [entry]}

    af_r = MagicMock()
    af_r.status_code = 200
    af_r.json.return_value = af_data

    http = AsyncMock()
    http.__aenter__ = AsyncMock(return_value=http)
    http.__aexit__ = AsyncMock(return_value=False)
    http.get = AsyncMock(side_effect=[uniprot_r, af_r])
    return http


class TestFetchProtein:
    @pytest.mark.asyncio
    async def test_fetch_protein_insulin(self):
        from api.utils.alphafold_client import fetch_protein, _CACHE
        _CACHE.clear()

        http = _make_uniprot_http(_UNIPROT_ENTRY, _ALPHAFOLD_RESPONSE)
        with patch("api.utils.alphafold_client.httpx.AsyncClient", return_value=http):
            info = await fetch_protein("insulin", "human")

        assert info.ok
        assert info.uniprot_id == "P01308"
        assert info.gene_name == "INS"
        assert info.plddt_score is not None
        assert info.has_structure

    @pytest.mark.asyncio
    async def test_fetch_protein_not_found(self):
        from api.utils.alphafold_client import fetch_protein, _CACHE
        _CACHE.clear()

        not_found = MagicMock(status_code=200)
        not_found.json.return_value = {"results": []}

        http = AsyncMock()
        http.__aenter__ = AsyncMock(return_value=http)
        http.__aexit__ = AsyncMock(return_value=False)
        http.get = AsyncMock(return_value=not_found)

        with patch("api.utils.alphafold_client.httpx.AsyncClient", return_value=http):
            info = await fetch_protein("xyzzy_fake_protein_99")

        assert not info.ok
        assert info.error is not None

    @pytest.mark.asyncio
    async def test_fetch_protein_cache_hit(self):
        from api.utils.alphafold_client import fetch_protein, _CACHE
        _CACHE.clear()

        http = _make_uniprot_http(_UNIPROT_ENTRY, _ALPHAFOLD_RESPONSE)
        with patch("api.utils.alphafold_client.httpx.AsyncClient", return_value=http):
            info1 = await fetch_protein("insulin_cache_test")

        # Second call — cache hit
        info2 = await fetch_protein("insulin_cache_test")
        assert info1.uniprot_id == info2.uniprot_id
        assert http.get.call_count == 2  # only from first call

    @pytest.mark.asyncio
    async def test_fetch_protein_no_alphafold_structure(self):
        from api.utils.alphafold_client import fetch_protein, _CACHE
        _CACHE.clear()

        af_not_found = MagicMock(status_code=404)
        af_not_found.json.return_value = {}

        uniprot_r = MagicMock(status_code=200)
        uniprot_r.json.return_value = {"results": [_UNIPROT_ENTRY]}

        http = AsyncMock()
        http.__aenter__ = AsyncMock(return_value=http)
        http.__aexit__ = AsyncMock(return_value=False)
        http.get = AsyncMock(side_effect=[uniprot_r, af_not_found])

        with patch("api.utils.alphafold_client.httpx.AsyncClient", return_value=http):
            info = await fetch_protein("insulin_no_af")

        assert info.ok  # found in UniProt
        assert not info.has_structure
        assert info.source == "uniprot"

    @pytest.mark.asyncio
    async def test_fetch_protein_network_error(self):
        from api.utils.alphafold_client import fetch_protein, _CACHE
        _CACHE.clear()

        http = AsyncMock()
        http.__aenter__ = AsyncMock(return_value=http)
        http.__aexit__ = AsyncMock(return_value=False)
        http.get = AsyncMock(side_effect=Exception("network error"))

        with patch("api.utils.alphafold_client.httpx.AsyncClient", return_value=http):
            info = await fetch_protein("insulin_net_err")

        assert not info.ok
        assert "network error" in info.error


# ─── POST /pharma-chem/protein ────────────────────────────────────────────────

def _protein_mock(uniprot_id="P01308", gene_name="INS", protein_name="Insulin",
                  plddt=92.5, has_structure=True):
    from api.utils.alphafold_client import ProteinInfo
    p = ProteinInfo(
        uniprot_id=uniprot_id,
        gene_name=gene_name,
        protein_name=protein_name,
        organism="Homo sapiens",
        sequence="MALWMRLLPLL",
        sequence_length=11,
        plddt_score=plddt,
        alphafold_url="https://alphafold.ebi.ac.uk/files/AF-P01308-F1-model_v4.pdb" if has_structure else None,
        alphafold_cif_url=None,
        function_annotation="Insulin decreases blood glucose concentration.",
        go_terms=["F:insulin receptor binding"],
        source="alphafold" if has_structure else "uniprot",
    )
    return AsyncMock(return_value=p)


class TestProteinEndpoint:
    def test_protein_lookup_basic(self, client):
        with patch("api.routes.pharma_chem._fetch_protein", _protein_mock()):
            r = client.post("/api/v1/pharma-chem/protein", json={"protein": "insulin"})
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "success"
        assert data["query"] == "insulin"
        assert "protein" in data
        assert data["protein"]["uniprot_id"] == "P01308"

    def test_protein_lookup_with_organism(self, client):
        with patch("api.routes.pharma_chem._fetch_protein", _protein_mock()):
            r = client.post("/api/v1/pharma-chem/protein",
                            json={"protein": "BRCA1", "organism": "human"})
        assert r.status_code == 200

    def test_protein_lookup_has_uniprot_url(self, client):
        with patch("api.routes.pharma_chem._fetch_protein", _protein_mock()):
            r = client.post("/api/v1/pharma-chem/protein", json={"protein": "insulin"})
        data = r.json()
        assert data["uniprot_url"] == "https://www.uniprot.org/uniprot/P01308"

    def test_protein_lookup_has_sequence_preview(self, client):
        with patch("api.routes.pharma_chem._fetch_protein", _protein_mock()):
            r = client.post("/api/v1/pharma-chem/protein", json={"protein": "insulin"})
        assert "sequence_preview" in r.json()

    def test_protein_lookup_has_go_terms(self, client):
        with patch("api.routes.pharma_chem._fetch_protein", _protein_mock()):
            r = client.post("/api/v1/pharma-chem/protein", json={"protein": "insulin"})
        data = r.json()
        assert "go_terms" in data
        assert isinstance(data["go_terms"], list)

    def test_protein_lookup_computation_ms(self, client):
        with patch("api.routes.pharma_chem._fetch_protein", _protein_mock()):
            r = client.post("/api/v1/pharma-chem/protein", json={"protein": "insulin"})
        assert r.json()["computation_ms"] >= 0

    def test_protein_not_found_404(self, client):
        from api.utils.alphafold_client import ProteinInfo
        bad = ProteinInfo(
            uniprot_id=None, gene_name="xyzzy", protein_name="", organism="",
            sequence="", sequence_length=0, plddt_score=None,
            alphafold_url=None, alphafold_cif_url=None,
            error="not found in UniProt",
        )
        with patch("api.routes.pharma_chem._fetch_protein", AsyncMock(return_value=bad)):
            r = client.post("/api/v1/pharma-chem/protein", json={"protein": "xyzzy_fake"})
        assert r.status_code == 404
        assert "не знайдено" in r.json()["detail"]

    def test_protein_empty_name_422(self, client):
        r = client.post("/api/v1/pharma-chem/protein", json={"protein": ""})
        assert r.status_code == 422

    def test_protein_missing_field_422(self, client):
        r = client.post("/api/v1/pharma-chem/protein", json={})
        assert r.status_code == 422

    def test_protein_too_long_422(self, client):
        r = client.post("/api/v1/pharma-chem/protein", json={"protein": "A" * 201})
        assert r.status_code == 422

    def test_protein_confidence_tier_in_response(self, client):
        with patch("api.routes.pharma_chem._fetch_protein", _protein_mock(plddt=92.5)):
            r = client.post("/api/v1/pharma-chem/protein", json={"protein": "insulin"})
        assert r.json()["protein"]["confidence_tier"] == "very_high"

    def test_protein_no_structure_ok(self, client):
        with patch("api.routes.pharma_chem._fetch_protein",
                   _protein_mock(has_structure=False)):
            r = client.post("/api/v1/pharma-chem/protein", json={"protein": "obscure_protein"})
        assert r.status_code == 200
        assert r.json()["protein"]["has_structure"] is False


# ─── POST /pharma-chem/protein-batch ─────────────────────────────────────────

def _protein_batch_mock(proteins: list):
    """proteins: list of (uniprot_id, gene_name, plddt, has_structure)"""
    from api.utils.alphafold_client import ProteinInfo
    infos = [
        ProteinInfo(
            uniprot_id=uid, gene_name=gene, protein_name=gene,
            organism="Homo sapiens", sequence="AA", sequence_length=2,
            plddt_score=plddt,
            alphafold_url="https://af.url/file.pdb" if has_struct else None,
            alphafold_cif_url=None,
            source="alphafold" if has_struct else "uniprot",
        )
        for uid, gene, plddt, has_struct in proteins
    ]
    return AsyncMock(return_value=infos)


class TestProteinBatchEndpoint:
    _INSULIN = ("P01308", "INS", 92.5, True)
    _P53 = ("P04637", "TP53", 85.0, True)
    _BRCA1 = ("P38398", "BRCA1", 70.0, True)

    def test_batch_basic(self, client):
        with patch("api.routes.pharma_chem._fetch_proteins_batch",
                   _protein_batch_mock([self._INSULIN, self._P53])):
            r = client.post("/api/v1/pharma-chem/protein-batch",
                            json={"proteins": ["insulin", "p53"]})
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "success"
        assert data["queried"] == 2
        assert data["found"] == 2

    def test_batch_with_structure_count(self, client):
        with patch("api.routes.pharma_chem._fetch_proteins_batch",
                   _protein_batch_mock([self._INSULIN, self._P53, self._BRCA1])):
            r = client.post("/api/v1/pharma-chem/protein-batch",
                            json={"proteins": ["insulin", "p53", "BRCA1"]})
        data = r.json()
        assert data["with_alphafold_structure"] == 3

    def test_batch_not_found_counted(self, client):
        from api.utils.alphafold_client import ProteinInfo
        bad = ProteinInfo(uniprot_id=None, gene_name="xyzzy", protein_name="",
                          organism="", sequence="", sequence_length=0,
                          plddt_score=None, alphafold_url=None, alphafold_cif_url=None,
                          error="not found")
        good = ProteinInfo(uniprot_id="P01308", gene_name="INS", protein_name="Insulin",
                           organism="Homo sapiens", sequence="AA", sequence_length=2,
                           plddt_score=92.5, alphafold_url="https://af.url",
                           alphafold_cif_url=None, source="alphafold")
        with patch("api.routes.pharma_chem._fetch_proteins_batch",
                   AsyncMock(return_value=[good, bad])):
            r = client.post("/api/v1/pharma-chem/protein-batch",
                            json={"proteins": ["insulin", "xyzzy"]})
        data = r.json()
        assert data["found"] == 1
        assert data["not_found"] == 1

    def test_batch_source_label(self, client):
        with patch("api.routes.pharma_chem._fetch_proteins_batch",
                   _protein_batch_mock([self._INSULIN])):
            r = client.post("/api/v1/pharma-chem/protein-batch",
                            json={"proteins": ["insulin"]})
        assert "AlphaFold" in r.json()["source"]

    def test_batch_computation_ms(self, client):
        with patch("api.routes.pharma_chem._fetch_proteins_batch",
                   _protein_batch_mock([self._INSULIN])):
            r = client.post("/api/v1/pharma-chem/protein-batch",
                            json={"proteins": ["insulin"]})
        assert r.json()["computation_ms"] >= 0

    def test_batch_empty_list_422(self, client):
        r = client.post("/api/v1/pharma-chem/protein-batch", json={"proteins": []})
        assert r.status_code == 422

    def test_batch_too_many_422(self, client):
        r = client.post("/api/v1/pharma-chem/protein-batch",
                        json={"proteins": ["insulin"] * 51})
        assert r.status_code == 422

    def test_batch_with_organism_filter(self, client):
        with patch("api.routes.pharma_chem._fetch_proteins_batch",
                   _protein_batch_mock([self._INSULIN])):
            r = client.post("/api/v1/pharma-chem/protein-batch",
                            json={"proteins": ["insulin"], "organism": "human"})
        assert r.status_code == 200
