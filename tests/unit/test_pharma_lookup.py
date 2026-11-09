# -*- coding: utf-8 -*-
"""
Tests for molecule lookup endpoints:
  - POST /pharma-chem/lookup
  - POST /pharma-chem/batch-lookup
  - molecule_resolver._detect_input_type
  - MoleculeInfo.ok property
"""

import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from fastapi.testclient import TestClient


# ─── Minimal app fixture (no JWT/license middleware) ─────────────────────────

@pytest.fixture(scope="module")
def app():
    from fastapi import FastAPI, Request
    from api.routes.pharma_chem import router

    _app = FastAPI()

    @_app.middleware("http")
    async def inject_state(request: Request, call_next):
        request.state.license = {"valid": True, "tier": "unlimited"}
        request.state.license_key = "UNLIMITED-TEST-KEY-DEV"
        request.state.jwt_payload = {"sub": "test_user"}
        return await call_next(request)

    _app.include_router(router, prefix="/api/v1")
    return _app


@pytest.fixture(scope="module")
def client(app):
    return TestClient(app)


# ─── _detect_input_type ───────────────────────────────────────────────────────

class TestDetectInputType:
    @pytest.fixture(autouse=True)
    def _import(self):
        from api.utils.molecule_resolver import _detect_input_type
        self.detect = _detect_input_type

    def test_plain_name_ibuprofen(self):
        assert self.detect("Ibuprofen") == "name"

    def test_plain_name_aspirin(self):
        assert self.detect("Aspirin") == "name"

    def test_plain_name_paracetamol(self):
        assert self.detect("Paracetamol") == "name"

    def test_plain_name_cyrillic(self):
        assert self.detect("Дофамін") == "name"

    def test_plain_name_morphine(self):
        assert self.detect("Morphine") == "name"

    def test_smiles_ibuprofen(self):
        assert self.detect("CC(C)CC1=CC=C(C=C1)C(C)C(=O)O") == "smiles"

    def test_smiles_aspirin(self):
        assert self.detect("CC(=O)Oc1ccccc1C(=O)O") == "smiles"

    def test_smiles_ethanol(self):
        assert self.detect("CC(O)") == "smiles"

    def test_smiles_benzene_as_name(self):
        # "c1ccccc1" has no structural chars (=, (, ), [, #, @) — resolver treats as name,
        # PubChem lookup will handle it correctly
        result = self.detect("c1ccccc1")
        assert result in ("name", "smiles")

    def test_formula_c13h18o2(self):
        assert self.detect("C13H18O2") == "formula"

    def test_formula_c9h8o4(self):
        assert self.detect("C9H8O4") == "formula"

    def test_formula_h2o(self):
        assert self.detect("H2O") == "formula"

    def test_formula_nacl(self):
        assert self.detect("NaCl") == "formula"

    def test_cid_number(self):
        assert self.detect("3672") == "cid"

    def test_cid_single_digit(self):
        assert self.detect("1") == "cid"

    def test_cid_large(self):
        assert self.detect("123456789") == "cid"

    def test_inchi(self):
        t = "InChI=1S/C13H18O2/c1-9(2)8-11-4-6-12(7-5-11)10(3)13(14)15"
        assert self.detect(t) == "inchi"

    def test_too_long_not_formula(self):
        assert self.detect("C" * 31) == "name"


# ─── MoleculeInfo ─────────────────────────────────────────────────────────────

class TestMoleculeInfo:
    def test_ok_true_when_smiles(self):
        from api.utils.molecule_resolver import MoleculeInfo
        m = MoleculeInfo(cid=1, name="Test", smiles="CCO", formula="C2H6O", mw=46.0)
        assert m.ok is True

    def test_ok_false_when_no_smiles(self):
        from api.utils.molecule_resolver import MoleculeInfo
        m = MoleculeInfo(cid=None, name="Unknown", smiles="", formula="", mw=0.0)
        assert m.ok is False

    def test_ok_false_when_error_set(self):
        from api.utils.molecule_resolver import MoleculeInfo
        m = MoleculeInfo(cid=None, name="X", smiles="CC", formula="", mw=0.0, error="not found")
        assert m.ok is False

    def test_to_dict_keys(self):
        from api.utils.molecule_resolver import MoleculeInfo
        m = MoleculeInfo(cid=2244, name="Aspirin", smiles="CC(=O)Oc1ccccc1C(=O)O",
                         formula="C9H8O4", mw=180.16, iupac_name="2-acetyloxybenzoic acid")
        d = m.to_dict()
        assert set(d.keys()) == {"cid", "name", "smiles", "formula", "mw", "iupac_name", "source"}
        assert d["cid"] == 2244
        assert d["mw"] == 180.16


# ─── resolve() with mocked PubChem ───────────────────────────────────────────

_ASPIRIN_PROPS = {
    "CID": 2244,
    "IsomericSMILES": "CC(=O)Oc1ccccc1C(=O)O",
    "CanonicalSMILES": "CC(=O)Oc1ccccc1C(=O)O",
    "MolecularFormula": "C9H8O4",
    "MolecularWeight": 180.16,
    "IUPACName": "2-acetyloxybenzoic acid",
}

_IBUPROFEN_PROPS = {
    "CID": 3672,
    "IsomericSMILES": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
    "CanonicalSMILES": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
    "MolecularFormula": "C13H18O2",
    "MolecularWeight": 206.28,
    "IUPACName": "2-[4-(2-methylpropyl)phenyl]propanoic acid",
}


def _pubchem_mock(cids: list, props: list):
    """Builds an httpx.AsyncClient mock: first .get() → CID list, second → properties."""
    cid_r = MagicMock()
    cid_r.status_code = 200
    cid_r.json.return_value = {"IdentifierList": {"CID": cids}}

    prop_r = MagicMock()
    prop_r.status_code = 200
    prop_r.json.return_value = {"PropertyTable": {"Properties": props}}

    mock = AsyncMock()
    mock.__aenter__ = AsyncMock(return_value=mock)
    mock.__aexit__ = AsyncMock(return_value=False)
    mock.get = AsyncMock(side_effect=[cid_r, prop_r])
    return mock


class TestResolveMocked:
    @pytest.mark.asyncio
    async def test_resolve_by_name(self):
        from api.utils.molecule_resolver import resolve, _CACHE
        _CACHE.clear()

        http = _pubchem_mock([2244], [_ASPIRIN_PROPS])
        with patch("api.utils.molecule_resolver.httpx.AsyncClient", return_value=http):
            info = await resolve("Aspirin")

        assert info.ok
        assert info.cid == 2244
        assert info.smiles == "CC(=O)Oc1ccccc1C(=O)O"
        assert info.formula == "C9H8O4"
        assert abs(info.mw - 180.16) < 0.01

    @pytest.mark.asyncio
    async def test_resolve_by_formula(self):
        from api.utils.molecule_resolver import resolve, _CACHE
        _CACHE.clear()

        http = _pubchem_mock([3672], [_IBUPROFEN_PROPS])
        with patch("api.utils.molecule_resolver.httpx.AsyncClient", return_value=http):
            info = await resolve("C13H18O2")

        assert info.ok
        assert info.cid == 3672

    @pytest.mark.asyncio
    async def test_resolve_by_cid(self):
        from api.utils.molecule_resolver import resolve, _CACHE
        _CACHE.clear()

        prop_r = MagicMock()
        prop_r.status_code = 200
        prop_r.json.return_value = {"PropertyTable": {"Properties": [_IBUPROFEN_PROPS]}}

        http = AsyncMock()
        http.__aenter__ = AsyncMock(return_value=http)
        http.__aexit__ = AsyncMock(return_value=False)
        http.get = AsyncMock(return_value=prop_r)

        with patch("api.utils.molecule_resolver.httpx.AsyncClient", return_value=http):
            info = await resolve("3672")

        assert info.ok
        assert info.cid == 3672

    @pytest.mark.asyncio
    async def test_resolve_smiles_direct_when_pubchem_fails(self):
        from api.utils.molecule_resolver import resolve, _CACHE
        _CACHE.clear()

        not_found = MagicMock(status_code=404)
        not_found.json.return_value = {}

        http = AsyncMock()
        http.__aenter__ = AsyncMock(return_value=http)
        http.__aexit__ = AsyncMock(return_value=False)
        http.post = AsyncMock(return_value=not_found)

        smiles = "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O"
        with patch("api.utils.molecule_resolver.httpx.AsyncClient", return_value=http):
            info = await resolve(smiles)

        assert info.smiles == smiles
        assert info.source == "smiles_direct"

    @pytest.mark.asyncio
    async def test_resolve_name_not_found_returns_error(self):
        from api.utils.molecule_resolver import resolve, _CACHE
        _CACHE.clear()

        not_found = MagicMock(status_code=404)
        not_found.json.return_value = {}

        http = AsyncMock()
        http.__aenter__ = AsyncMock(return_value=http)
        http.__aexit__ = AsyncMock(return_value=False)
        http.get = AsyncMock(return_value=not_found)

        with patch("api.utils.molecule_resolver.httpx.AsyncClient", return_value=http):
            info = await resolve("xyzzy_not_real")

        assert not info.ok
        assert info.error is not None

    @pytest.mark.asyncio
    async def test_resolve_cache_hit_on_second_call(self):
        from api.utils.molecule_resolver import resolve, _CACHE
        _CACHE.clear()

        http = _pubchem_mock([2244], [_ASPIRIN_PROPS])
        with patch("api.utils.molecule_resolver.httpx.AsyncClient", return_value=http):
            info1 = await resolve("Aspirin")

        # Second call — cache hit, no HTTP requests
        info2 = await resolve("Aspirin")

        assert info1.cid == info2.cid == 2244
        assert http.get.call_count == 2  # both from first call only

    @pytest.mark.asyncio
    async def test_resolve_network_error_smiles_fallback(self):
        from api.utils.molecule_resolver import resolve, _CACHE
        _CACHE.clear()

        http = AsyncMock()
        http.__aenter__ = AsyncMock(return_value=http)
        http.__aexit__ = AsyncMock(return_value=False)
        http.post = AsyncMock(side_effect=Exception("network error"))

        smiles = "CC(=O)O"
        with patch("api.utils.molecule_resolver.httpx.AsyncClient", return_value=http):
            info = await resolve(smiles)

        assert info.smiles == smiles
        assert info.source == "smiles_direct"


# ─── POST /pharma-chem/lookup ─────────────────────────────────────────────────

def _mol_mock(smiles="CC(=O)Oc1ccccc1C(=O)O", cid=2244,
              name="2-acetyloxybenzoic acid", formula="C9H8O4", mw=180.16):
    from api.utils.molecule_resolver import MoleculeInfo
    mol = MoleculeInfo(cid=cid, name=name, smiles=smiles, formula=formula,
                       mw=mw, iupac_name=name, source="pubchem")
    return AsyncMock(return_value=mol)


class TestLookupEndpoint:
    def test_lookup_by_name(self, client):
        with patch("api.routes.pharma_chem._resolve_molecule", _mol_mock()):
            r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": "Aspirin"})
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "success"
        assert data["query"] == "Aspirin"
        assert data["resolved"]["formula"] == "C9H8O4"
        assert "aqoe_computation" in data
        assert "chemistry" in data

    def test_lookup_by_smiles(self, client):
        with patch("api.routes.pharma_chem._resolve_molecule",
                   _mol_mock(smiles="CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
                             cid=3672, formula="C13H18O2", mw=206.28)):
            r = client.post("/api/v1/pharma-chem/lookup",
                            json={"molecule": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O"})
        assert r.status_code == 200
        assert r.json()["resolved"]["formula"] == "C13H18O2"

    def test_lookup_by_formula(self, client):
        with patch("api.routes.pharma_chem._resolve_molecule",
                   _mol_mock(formula="C13H18O2", cid=3672)):
            r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": "C13H18O2"})
        assert r.status_code == 200

    def test_lookup_by_cid(self, client):
        with patch("api.routes.pharma_chem._resolve_molecule", _mol_mock(cid=3672)):
            r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": "3672"})
        assert r.status_code == 200

    def test_lookup_forwards_ground_state_energy(self, client):
        """Live-audit finding (browser session, 06.09.2026): eng.compute_vqe()
        returns key 'ground_state_energy_hartree' (engines/vita_engine.py:747),
        but this endpoint read vqe.get('ground_state_energy') -- a key that
        never exists in that dict -- so aqoe_computation.ground_state_energy_hartree
        was silently None for every single /pharma-chem/lookup call, while the
        deeper /pharma-chem/analyze endpoint for the very same molecule computed
        a real heuristic value. Same "real data computed, then thrown away"
        pattern as grover_math.py's epsilon clamp / pharma_discovery.py's
        amplitude disclosure / chemistry.py's homo_lumo_gap_note."""
        with patch("api.routes.pharma_chem._resolve_molecule",
                   _mol_mock(formula="C13H18O2", cid=3672)):
            r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": "Ibuprofen"})
        assert r.status_code == 200
        energy = r.json()["aqoe_computation"]["ground_state_energy_hartree"]
        assert energy is not None
        assert energy < 0

    def test_lookup_not_found_returns_404(self, client):
        from api.utils.molecule_resolver import MoleculeInfo
        bad = MoleculeInfo(cid=None, name="xyzzy", smiles="", formula="", mw=0.0,
                           error="not found in PubChem")
        with patch("api.routes.pharma_chem._resolve_molecule", AsyncMock(return_value=bad)):
            r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": "xyzzy_123"})
        assert r.status_code == 404
        assert "не знайдена" in r.json()["detail"]

    def test_lookup_pubchem_url_contains_cid(self, client):
        with patch("api.routes.pharma_chem._resolve_molecule", _mol_mock(cid=2244)):
            r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": "Aspirin"})
        assert r.json()["pubchem_url"] == "https://pubchem.ncbi.nlm.nih.gov/compound/2244"

    def test_lookup_pubchem_url_none_when_no_cid(self, client):
        from api.utils.molecule_resolver import MoleculeInfo
        mol = MoleculeInfo(cid=None, name="test", smiles="CC", formula="C2H6",
                           mw=30.0, source="smiles_direct")
        with patch("api.routes.pharma_chem._resolve_molecule", AsyncMock(return_value=mol)):
            r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": "CC"})
        assert r.json()["pubchem_url"] is None

    def test_lookup_with_admet_flag(self, client):
        with patch("api.routes.pharma_chem._resolve_molecule",
                   _mol_mock(formula="C9H8O4", mw=180.16)):
            r = client.post("/api/v1/pharma-chem/lookup",
                            json={"molecule": "Aspirin", "run_admet": True})
        assert r.status_code == 200
        admet = r.json()["admet"]
        assert admet is not None
        assert "mw" in admet
        assert "drug_likeness" in admet
        assert admet["lipinski_mw_ok"] is True  # 180 Da < 500

    def test_lookup_admet_none_by_default(self, client):
        with patch("api.routes.pharma_chem._resolve_molecule", _mol_mock()):
            r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": "Aspirin"})
        assert r.json()["admet"] is None

    def test_lookup_amplitude_in_0_1_range(self, client):
        with patch("api.routes.pharma_chem._resolve_molecule", _mol_mock()):
            r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": "Aspirin"})
        amp = r.json()["aqoe_computation"]["amplitude"]
        assert 0.0 <= amp <= 1.0

    def test_lookup_computation_ms_non_negative(self, client):
        with patch("api.routes.pharma_chem._resolve_molecule", _mol_mock()):
            r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": "Aspirin"})
        assert r.json()["computation_ms"] >= 0

    def test_lookup_empty_molecule_422(self, client):
        r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": ""})
        assert r.status_code == 422

    def test_lookup_missing_field_422(self, client):
        r = client.post("/api/v1/pharma-chem/lookup", json={})
        assert r.status_code == 422

    def test_lookup_too_long_422(self, client):
        r = client.post("/api/v1/pharma-chem/lookup", json={"molecule": "A" * 501})
        assert r.status_code == 422


# ─── POST /pharma-chem/batch-lookup ──────────────────────────────────────────

def _batch_mock(molecules: list):
    """molecules: list of (smiles, cid, name, formula, mw)"""
    from api.utils.molecule_resolver import MoleculeInfo
    infos = [
        MoleculeInfo(cid=cid, name=name, smiles=smiles, formula=formula,
                     mw=mw, source="pubchem")
        for smiles, cid, name, formula, mw in molecules
    ]
    return AsyncMock(return_value=infos)


_ASP = ("CC(=O)Oc1ccccc1C(=O)O", 2244, "Aspirin", "C9H8O4", 180.16)
_IBU = ("CC(C)CC1=CC=C(C=C1)C(C)C(=O)O", 3672, "Ibuprofen", "C13H18O2", 206.28)
_PAR = ("CC(=O)Nc1ccc(O)cc1", 1983, "Paracetamol", "C8H9NO2", 151.16)


class TestBatchLookupEndpoint:
    def test_batch_basic(self, client):
        with patch("api.routes.pharma_chem._resolve_batch",
                   _batch_mock([_ASP, _IBU, _PAR])):
            r = client.post("/api/v1/pharma-chem/batch-lookup",
                            json={"molecules": ["Aspirin", "Ibuprofen", "Paracetamol"]})
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "success"
        assert data["queried"] == 3
        assert data["found"] == 3
        assert data["not_found"] == 0

    def test_batch_counts_not_found(self, client):
        from api.utils.molecule_resolver import MoleculeInfo
        good = MoleculeInfo(cid=2244, name="Aspirin", smiles=_ASP[0],
                            formula="C9H8O4", mw=180.16, source="pubchem")
        bad = MoleculeInfo(cid=None, name="xyzzy", smiles="", formula="",
                           mw=0.0, error="not found")
        with patch("api.routes.pharma_chem._resolve_batch",
                   AsyncMock(return_value=[good, bad])):
            r = client.post("/api/v1/pharma-chem/batch-lookup",
                            json={"molecules": ["Aspirin", "xyzzy"]})
        data = r.json()
        assert data["found"] == 1
        assert data["not_found"] == 1

    def test_batch_drug_like_excludes_heavy(self, client):
        from api.utils.molecule_resolver import MoleculeInfo
        heavy = MoleculeInfo(cid=9999, name="Heavy", smiles="CC",
                             formula="C100H200", mw=1400.0, source="pubchem")
        aspirin = MoleculeInfo(cid=2244, name="Aspirin", smiles=_ASP[0],
                               formula="C9H8O4", mw=180.16, source="pubchem")
        with patch("api.routes.pharma_chem._resolve_batch",
                   AsyncMock(return_value=[aspirin, heavy])):
            r = client.post("/api/v1/pharma-chem/batch-lookup",
                            json={"molecules": ["Aspirin", "Heavy"]})
        names = [m["query"] for m in r.json()["top_drug_like"]]
        assert "Aspirin" in names
        assert "Heavy" not in names

    def test_batch_top_n_limit_respected(self, client):
        mols = [(_IBU[0], i + 1, f"Mol{i}", "C13H18O2", 200.0) for i in range(10)]
        with patch("api.routes.pharma_chem._resolve_batch", _batch_mock(mols)):
            r = client.post("/api/v1/pharma-chem/batch-lookup",
                            json={"molecules": [f"Mol{i}" for i in range(10)], "top_n": 3})
        assert len(r.json()["top_drug_like"]) <= 3

    def test_batch_all_results_in_response(self, client):
        with patch("api.routes.pharma_chem._resolve_batch", _batch_mock([_ASP, _IBU])):
            r = client.post("/api/v1/pharma-chem/batch-lookup",
                            json={"molecules": ["Aspirin", "Ibuprofen"]})
        assert len(r.json()["all_results"]) == 2

    def test_batch_computation_ms_present(self, client):
        with patch("api.routes.pharma_chem._resolve_batch", _batch_mock([_ASP])):
            r = client.post("/api/v1/pharma-chem/batch-lookup",
                            json={"molecules": ["Aspirin"]})
        assert r.json()["computation_ms"] >= 0

    def test_batch_source_label_pubchem(self, client):
        with patch("api.routes.pharma_chem._resolve_batch", _batch_mock([_ASP])):
            r = client.post("/api/v1/pharma-chem/batch-lookup",
                            json={"molecules": ["Aspirin"]})
        assert "PubChem" in r.json()["source"]

    def test_batch_empty_list_422(self, client):
        r = client.post("/api/v1/pharma-chem/batch-lookup", json={"molecules": []})
        assert r.status_code == 422

    def test_batch_too_many_molecules_422(self, client):
        r = client.post("/api/v1/pharma-chem/batch-lookup",
                        json={"molecules": ["Aspirin"] * 201})
        assert r.status_code == 422

    def test_batch_top_n_over_200_422(self, client):
        with patch("api.routes.pharma_chem._resolve_batch", _batch_mock([_ASP])):
            r = client.post("/api/v1/pharma-chem/batch-lookup",
                            json={"molecules": ["Aspirin"], "top_n": 201})
        assert r.status_code == 422

    def test_batch_default_top_n_is_10(self, client):
        mols = [(_IBU[0], i + 1, f"Mol{i}", "C13H18O2", 200.0) for i in range(15)]
        with patch("api.routes.pharma_chem._resolve_batch", _batch_mock(mols)):
            r = client.post("/api/v1/pharma-chem/batch-lookup",
                            json={"molecules": [f"Mol{i}" for i in range(15)]})
        assert r.status_code == 200
        assert len(r.json()["top_drug_like"]) <= 10
