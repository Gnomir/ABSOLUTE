"""
Unit tests for Personal Compound Library API endpoints.

Tests cover: CSV parsing, Lipinski filter, CRUD endpoints,
screen logic, stats, export.
"""

import io
import csv
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from fastapi import FastAPI

# ── App fixture ───────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def app():
    from api.routes.pharma_library import router
    _app = FastAPI()
    _app.include_router(router, prefix="/api/v1")
    return _app


@pytest.fixture(scope="module")
def client(app):
    return TestClient(app, raise_server_exceptions=False)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_csv(rows: list[dict], sep=",") -> bytes:
    """Build in-memory CSV bytes from list of dicts."""
    buf = io.StringIO()
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()), delimiter=sep)
        writer.writeheader()
        writer.writerows(rows)
    return buf.getvalue().encode()


_SAMPLE_ROWS = [
    {"name": "Ibuprofen",  "smiles": "CC(C)Cc1ccc(cc1)C(C)C(O)=O",  "mw": "206.28", "logp": "3.97", "hbd": "1", "hba": "2"},
    {"name": "Aspirin",    "smiles": "CC(=O)Oc1ccccc1C(O)=O",          "mw": "180.16", "logp": "1.43", "hbd": "1", "hba": "4"},
    {"name": "Paracetamol","smiles": "CC(=O)Nc1ccc(O)cc1",             "mw": "151.16", "logp": "0.91", "hbd": "2", "hba": "2"},
]


def _mock_session(fetchone=None, fetchall=None, scalar=None):
    """Build a minimal async-session mock."""
    result = MagicMock()
    result.fetchone.return_value = fetchone
    result.fetchall.return_value = fetchall or []
    result.scalar.return_value = scalar or 0
    result._mapping = fetchone._mapping if fetchone and hasattr(fetchone, "_mapping") else {}

    execute_mock = AsyncMock(return_value=result)
    session = AsyncMock()
    session.execute = execute_mock
    session.commit = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session, result


# ══════════════════════════════════════════════════════════════════════════════
# Section 1 — CSV Parsing Helpers
# ══════════════════════════════════════════════════════════════════════════════

class TestParseCsv:
    def test_parses_comma_delimited(self):
        from api.routes.pharma_library import _parse_csv
        content = _make_csv(_SAMPLE_ROWS)
        rows = _parse_csv(content)
        assert len(rows) == 3
        assert rows[0]["name"] == "Ibuprofen"

    def test_parses_tab_delimited(self):
        from api.routes.pharma_library import _parse_csv
        content = _make_csv(_SAMPLE_ROWS, sep="\t")
        rows = _parse_csv(content)
        assert len(rows) == 3

    def test_normalises_column_names(self):
        from api.routes.pharma_library import _parse_csv
        rows = [{"Name": "X", "SMILES": "C"}]
        content = _make_csv(rows)
        parsed = _parse_csv(content)
        assert "name" in parsed[0]
        assert "smiles" in parsed[0]

    def test_skips_rows_without_name(self):
        from api.routes.pharma_library import _parse_csv
        rows = [
            {"name": "Valid",   "smiles": "C"},
            {"name": "",        "smiles": "C"},
        ]
        content = _make_csv(rows)
        parsed = _parse_csv(content)
        assert len(parsed) == 1

    def test_raises_on_missing_required_cols(self):
        from api.routes.pharma_library import _parse_csv
        rows = [{"name": "X", "formula": "C6H12"}]   # missing smiles
        content = _make_csv(rows)
        with pytest.raises(ValueError, match="Missing required"):
            _parse_csv(content)

    def test_respects_max_rows(self):
        from api.routes.pharma_library import _parse_csv, _MAX_ROWS_PER_UPLOAD
        rows = [{"name": f"C{i}", "smiles": "C"} for i in range(_MAX_ROWS_PER_UPLOAD + 50)]
        content = _make_csv(rows)
        parsed = _parse_csv(content)
        assert len(parsed) == _MAX_ROWS_PER_UPLOAD

    def test_strips_whitespace_from_values(self):
        from api.routes.pharma_library import _parse_csv
        raw = b"name,smiles\n Ibuprofen , CC \n"
        parsed = _parse_csv(raw)
        assert parsed[0]["name"] == "Ibuprofen"
        assert parsed[0]["smiles"] == "CC"


# ══════════════════════════════════════════════════════════════════════════════
# Section 2 — Lipinski Helper
# ══════════════════════════════════════════════════════════════════════════════

class TestLipinski:
    def test_passes_compliant_compound(self):
        from api.routes.pharma_library import _lipinski
        assert _lipinski(300, 2.5, 3, 6) is True

    def test_fails_heavy_compound(self):
        from api.routes.pharma_library import _lipinski
        assert _lipinski(600, 2.5, 3, 6) is False

    def test_fails_high_hbd(self):
        from api.routes.pharma_library import _lipinski
        assert _lipinski(300, 2.5, 6, 6) is False

    def test_fails_high_hba(self):
        from api.routes.pharma_library import _lipinski
        assert _lipinski(300, 2.5, 3, 11) is False

    def test_fails_high_logp(self):
        from api.routes.pharma_library import _lipinski
        assert _lipinski(300, 5.5, 3, 6) is False

    def test_returns_none_on_bad_input(self):
        from api.routes.pharma_library import _lipinski
        assert _lipinski("bad", None, None, None) is None

    def test_boundary_values(self):
        from api.routes.pharma_library import _lipinski
        assert _lipinski(500, 5.0, 5, 10) is True  # exactly at limits


# ══════════════════════════════════════════════════════════════════════════════
# Section 3 — Safe Type Helpers
# ══════════════════════════════════════════════════════════════════════════════

class TestSafeHelpers:
    def test_safe_float_normal(self):
        from api.routes.pharma_library import _safe_float
        assert _safe_float("3.14") == pytest.approx(3.14)

    def test_safe_float_none(self):
        from api.routes.pharma_library import _safe_float
        assert _safe_float(None) is None

    def test_safe_float_na_strings(self):
        from api.routes.pharma_library import _safe_float
        for v in ("N/A", "NA", "-", ""):
            assert _safe_float(v) is None

    def test_safe_int_normal(self):
        from api.routes.pharma_library import _safe_int
        assert _safe_int("5") == 5

    def test_safe_int_float_string(self):
        from api.routes.pharma_library import _safe_int
        assert _safe_int("3.7") == 3

    def test_safe_int_bad(self):
        from api.routes.pharma_library import _safe_int
        assert _safe_int("abc") is None


# ══════════════════════════════════════════════════════════════════════════════
# Section 4 — Upload Endpoint
# ══════════════════════════════════════════════════════════════════════════════

class TestUploadEndpoint:
    def _upload(self, client, content, filename="compounds.csv"):
        return client.post(
            "/api/v1/pharma/library/upload",
            files={"file": (filename, content, "text/csv")},
            headers={"X-License-Key": "test-key"},
        )

    def test_upload_success(self, client):
        content = _make_csv(_SAMPLE_ROWS)
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=MagicMock())
            session.commit = AsyncMock()
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = self._upload(client, content)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["inserted"] == 3
        assert "library_id" in data

    def test_upload_wrong_extension(self, client):
        resp = self._upload(client, b"data", filename="compounds.xlsx")
        assert resp.status_code == 400

    def test_upload_too_large(self, client):
        big = b"name,smiles\n" + b"x," * (6 * 1024 * 1024)
        resp = self._upload(client, big)
        assert resp.status_code == 400
        assert "large" in resp.json()["detail"].lower()

    def test_upload_missing_required_col(self, client):
        bad_csv = b"name,formula\nTest,C6H12\n"
        resp = self._upload(client, bad_csv)
        assert resp.status_code == 400
        assert "Missing required" in resp.json()["detail"]

    def test_upload_empty_file(self, client):
        empty = b"name,smiles\n"   # header only, no data rows
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session
            resp = self._upload(client, empty)
        assert resp.status_code == 400

    def test_upload_tsv(self, client):
        content = _make_csv(_SAMPLE_ROWS, sep="\t")
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=MagicMock())
            session.commit = AsyncMock()
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session
            resp = self._upload(client, content, filename="data.tsv")
        assert resp.status_code == 200
        assert resp.json()["inserted"] == 3


# ══════════════════════════════════════════════════════════════════════════════
# Section 5 — List Endpoint
# ══════════════════════════════════════════════════════════════════════════════

class TestListEndpoint:
    def _list(self, client, **params):
        return client.get(
            "/api/v1/pharma/library",
            params=params,
            headers={"X-License-Key": "test-key"},
        )

    def _make_row(self, name="Aspirin"):
        row = MagicMock()
        row._mapping = {
            "id": 1, "library_id": "abc123", "name": name,
            "smiles": "C", "formula": None, "mw": 180.0, "logp": 1.4,
            "hbd": 1, "hba": 4, "rotatable_bonds": 3, "tpsa": 63.6,
            "source": None, "notes": None, "lipinski_pass": True,
            "created_at": None,
        }
        return row

    def test_list_ok(self, client):
        row = self._make_row()
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            result1 = MagicMock()
            result1.__iter__ = MagicMock(return_value=iter([row]))
            result2 = MagicMock()
            result2.scalar.return_value = 1
            session.execute = AsyncMock(side_effect=[result1, result2])
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = self._list(client)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Aspirin"

    def test_list_with_library_id_filter(self, client):
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            r1 = MagicMock()
            r1.__iter__ = MagicMock(return_value=iter([]))
            r2 = MagicMock()
            r2.scalar.return_value = 0
            session.execute = AsyncMock(side_effect=[r1, r2])
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = self._list(client, library_id="abc123")
        assert resp.status_code == 200

    def test_list_default_pagination(self, client):
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            r1 = MagicMock()
            r1.__iter__ = MagicMock(return_value=iter([]))
            r2 = MagicMock()
            r2.scalar.return_value = 0
            session.execute = AsyncMock(side_effect=[r1, r2])
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = self._list(client)
        data = resp.json()
        assert data["limit"] == 50
        assert data["offset"] == 0


# ══════════════════════════════════════════════════════════════════════════════
# Section 6 — Delete Endpoints
# ══════════════════════════════════════════════════════════════════════════════

class TestDeleteEndpoints:
    def test_delete_compound_ok(self, client):
        deleted_row = MagicMock()
        deleted_row.fetchone.return_value = (1,)
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=deleted_row)
            session.commit = AsyncMock()
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.delete(
                "/api/v1/pharma/library/1",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        assert resp.json()["deleted_id"] == 1

    def test_delete_compound_not_found(self, client):
        not_found = MagicMock()
        not_found.fetchone.return_value = None
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=not_found)
            session.commit = AsyncMock()
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.delete(
                "/api/v1/pharma/library/999",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 404

    def test_delete_library_batch(self, client):
        result = MagicMock()
        result.fetchall.return_value = [(1,), (2,), (3,)]
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=result)
            session.commit = AsyncMock()
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.delete(
                "/api/v1/pharma/library/batch/abc123",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        assert resp.json()["deleted_count"] == 3


# ══════════════════════════════════════════════════════════════════════════════
# Section 7 — Screen Endpoint
# ══════════════════════════════════════════════════════════════════════════════

class TestScreenEndpoint:
    def _compounds(self, n=5):
        return [
            {
                "id": i, "name": f"Compound_{i}", "smiles": "CC",
                "mw": 200 + i * 10, "logp": 2.0, "hbd": 1, "hba": 2,
                "rotatable_bonds": 3, "lipinski_pass": True
            }
            for i in range(n)
        ]

    def test_screen_returns_hits(self, client):
        comps = self._compounds(5)
        rows_mock = MagicMock()
        rows_mock.__iter__ = MagicMock(return_value=iter([
            MagicMock(_mapping=c) for c in comps
        ]))
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=rows_mock)
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            with patch("api.routes.pharma_library._amplitude", return_value=(0.85, 0.2, 0.9, "rust_native")):
                resp = client.post(
                    "/api/v1/pharma/library/screen",
                    json={"target_protein": "ACE2", "qubits": 512},
                    headers={"X-License-Key": "test-key"},
                )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["library_size"] == 5
        assert len(data["hits"]) == 5
        assert "binding_energy_kcal_mol" in data["hits"][0]

    def test_screen_hits_sorted_by_binding(self, client):
        comps = self._compounds(3)
        rows_mock = MagicMock()
        rows_mock.__iter__ = MagicMock(return_value=iter([
            MagicMock(_mapping=c) for c in comps
        ]))
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=rows_mock)
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            with patch("api.routes.pharma_library._amplitude", return_value=(0.8, 0.1, 0.85, "rust_native")):
                resp = client.post(
                    "/api/v1/pharma/library/screen",
                    json={"target_protein": "ACE2", "qubits": 256},
                    headers={"X-License-Key": "test-key"},
                )
        hits = resp.json()["hits"]
        energies = [h["binding_energy_kcal_mol"] for h in hits]
        assert energies == sorted(energies)

    def test_screen_empty_library(self, client):
        rows_mock = MagicMock()
        rows_mock.__iter__ = MagicMock(return_value=iter([]))
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=rows_mock)
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.post(
                "/api/v1/pharma/library/screen",
                json={"target_protein": "ACE2", "qubits": 256},
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 404

    def test_screen_lipinski_filter_applied(self, client):
        comps = [
            {"id": 1, "name": "Light",  "smiles": "C", "mw": 150, "logp": 1.0, "hbd": 1, "hba": 2, "rotatable_bonds": 1, "lipinski_pass": True},
            {"id": 2, "name": "Heavy",  "smiles": "C", "mw": 900, "logp": 2.0, "hbd": 1, "hba": 2, "rotatable_bonds": 3, "lipinski_pass": False},
        ]
        rows_mock = MagicMock()
        rows_mock.__iter__ = MagicMock(return_value=iter([MagicMock(_mapping=c) for c in comps]))
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=rows_mock)
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            with patch("api.routes.pharma_library._amplitude", return_value=(0.8, 0.1, 0.85, "rust_native")):
                resp = client.post(
                    "/api/v1/pharma/library/screen",
                    json={"target_protein": "ACE2", "qubits": 256, "max_mw": 500},
                    headers={"X-License-Key": "test-key"},
                )
        data = resp.json()
        assert data["after_lipinski_filter"] == 1
        assert data["hits"][0]["id"] == "Light"

    def test_screen_qubits_validation(self, client):
        resp = client.post(
            "/api/v1/pharma/library/screen",
            json={"target_protein": "ACE2", "qubits": 10},  # below min 64
            headers={"X-License-Key": "test-key"},
        )
        assert resp.status_code == 422


# ══════════════════════════════════════════════════════════════════════════════
# Section 7b — Similar Compounds Endpoint (2026-08-01, core/compound_similarity.py)
# ══════════════════════════════════════════════════════════════════════════════

class TestSimilarEndpoint:
    def _candidates(self, n=15):
        return [
            {
                "id": i, "name": f"Compound_{i}", "smiles": "CC",
                "mw": 200.0 + i * 5, "logp": 2.0 + i * 0.1, "hbd": 1, "hba": 2,
                "rotatable_bonds": 3,
            }
            for i in range(n)
        ]

    def _rows_mock(self, dicts):
        m = MagicMock()
        m.__iter__ = MagicMock(return_value=iter([MagicMock(_mapping=d) for d in dicts]))
        return m

    def test_raw_descriptors_returns_results(self, client):
        candidates = self._candidates(15)
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=self._rows_mock(candidates))
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.post(
                "/api/v1/pharma/library/similar",
                json={"molecular_weight": 300.0, "logp": 2.5, "hbd": 1, "hba": 2,
                      "rotatable_bonds": 3, "top_k": 5},
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["candidates_searched"] == 15
        assert len(data["results"]) == 5
        sims = [r["similarity"] for r in data["results"]]
        assert sims == sorted(sims, reverse=True)

    def test_compound_id_excludes_itself_from_results(self, client):
        query_row = MagicMock()
        query_row.id = 7
        query_row.mw, query_row.logp = 300.0, 2.5
        query_row.hbd, query_row.hba, query_row.rotatable_bonds = 1, 2, 3
        fetchone_result = MagicMock()
        fetchone_result.fetchone.return_value = query_row

        candidates = self._candidates(10)  # includes id=7
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(side_effect=[fetchone_result, self._rows_mock(candidates)])
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.post(
                "/api/v1/pharma/library/similar",
                json={"compound_id": 7, "top_k": 20},
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["candidates_searched"] == 9  # 10 candidates minus the query itself
        assert all(r["compound_id"] != 7 for r in data["results"])

    def test_compound_id_not_found_404(self, client):
        fetchone_result = MagicMock()
        fetchone_result.fetchone.return_value = None
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=fetchone_result)
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.post(
                "/api/v1/pharma/library/similar",
                json={"compound_id": 999},
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 404

    def test_neither_compound_id_nor_descriptors_400(self, client):
        resp = client.post(
            "/api/v1/pharma/library/similar",
            json={"top_k": 5},
            headers={"X-License-Key": "test-key"},
        )
        assert resp.status_code == 400

    def test_empty_library_returns_empty_results(self, client):
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=self._rows_mock([]))
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.post(
                "/api/v1/pharma/library/similar",
                json={"molecular_weight": 300.0, "top_k": 5},
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["candidates_searched"] == 0
        assert data["results"] == []


# ══════════════════════════════════════════════════════════════════════════════
# Section 8 — Stats Endpoint
# ══════════════════════════════════════════════════════════════════════════════

class TestStatsEndpoint:
    def test_stats_ok(self, client):
        stats_row = MagicMock()
        stats_row._mapping = {
            "total": 15, "libraries": 2,
            "lipinski_ok": 10, "avg_mw": 280.5, "avg_logp": 2.3
        }
        stats_row.fetchone.return_value = stats_row

        lib_row1 = MagicMock()
        lib_row1.library_id = "abc"
        lib_row1.cnt = 10
        lib_row1.created_at = None
        lib_row2 = MagicMock()
        lib_row2.library_id = "def"
        lib_row2.cnt = 5
        lib_row2.created_at = None

        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            r1 = MagicMock()
            r1.fetchone = MagicMock(return_value=stats_row)
            r2 = MagicMock()
            r2.__iter__ = MagicMock(return_value=iter([lib_row1, lib_row2]))
            session.execute = AsyncMock(side_effect=[r1, r2])
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.get(
                "/api/v1/pharma/library/stats",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["total_compounds"] == 15
        assert data["total_libraries"] == 2
        assert data["lipinski_pass_count"] == 10
        assert len(data["libraries"]) == 2

    def test_stats_empty_library(self, client):
        stats_row = MagicMock()
        stats_row._mapping = {
            "total": 0, "libraries": 0,
            "lipinski_ok": 0, "avg_mw": None, "avg_logp": None
        }
        stats_row.fetchone.return_value = stats_row

        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            r1 = MagicMock()
            r1.fetchone = MagicMock(return_value=stats_row)
            r2 = MagicMock()
            r2.__iter__ = MagicMock(return_value=iter([]))
            session.execute = AsyncMock(side_effect=[r1, r2])
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.get(
                "/api/v1/pharma/library/stats",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["avg_mw"] == 0.0
        assert data["avg_logp"] == 0.0


# ══════════════════════════════════════════════════════════════════════════════
# Section 9 — Export Endpoint
# ══════════════════════════════════════════════════════════════════════════════

class TestExportEndpoint:
    def _make_export_rows(self):
        rows = []
        for c in _SAMPLE_ROWS:
            row = MagicMock()
            row._mapping = {
                "name": c["name"], "smiles": c["smiles"],
                "formula": None, "mw": float(c["mw"]),
                "logp": float(c["logp"]), "hbd": int(c["hbd"]),
                "hba": int(c["hba"]), "rotatable_bonds": None,
                "tpsa": None, "source": None, "notes": None,
                "lipinski_pass": True, "library_id": "lib001",
            }
            rows.append(row)
        return rows

    def test_export_csv_content_type(self, client):
        rows = self._make_export_rows()
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            result = MagicMock()
            result.__iter__ = MagicMock(return_value=iter(rows))
            session.execute = AsyncMock(return_value=result)
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.get(
                "/api/v1/pharma/library/export",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        assert "text/csv" in resp.headers["content-type"]

    def test_export_has_content_disposition(self, client):
        rows = self._make_export_rows()
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            result = MagicMock()
            result.__iter__ = MagicMock(return_value=iter(rows))
            session.execute = AsyncMock(return_value=result)
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.get(
                "/api/v1/pharma/library/export",
                headers={"X-License-Key": "test-key"},
            )
        assert "attachment" in resp.headers.get("content-disposition", "")

    def test_export_empty_library(self, client):
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            result = MagicMock()
            result.__iter__ = MagicMock(return_value=iter([]))
            session.execute = AsyncMock(return_value=result)
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.get(
                "/api/v1/pharma/library/export",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        assert resp.content == b""


# ══════════════════════════════════════════════════════════════════════════════
# Section 10 — get_user_id Helper
# ══════════════════════════════════════════════════════════════════════════════

class TestGetUserId:
    def test_extracts_from_jwt_payload(self):
        from api.routes.pharma_library import _get_user_id
        req = MagicMock()
        req.state.jwt_payload = {"sub": "user-123"}
        req.headers = {}
        assert _get_user_id(req) == "user-123"

    def test_falls_back_to_license_key(self):
        from api.routes.pharma_library import _get_user_id
        req = MagicMock()
        req.state.jwt_payload = None
        req.headers = {"X-License-Key": "LIC-ABC"}
        assert _get_user_id(req) == "LIC-ABC"

    def test_anonymous_fallback(self):
        from api.routes.pharma_library import _get_user_id
        req = MagicMock()
        req.state.jwt_payload = None
        req.headers = {}
        assert _get_user_id(req) == "anonymous"
