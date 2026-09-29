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
# 2026-08-03: pharma_library.py now resolves identity via the real JWT
# (api.utils.org_manager.resolve_account_id), not the old broken
# request.state.jwt_payload / X-License-Key fallback. All route-level tests
# below need a patched get_current_user_from_request to authenticate as
# _DEFAULT_TEST_USER; org-sharing tests further down swap the patch per-call
# to simulate two distinct members.

_DEFAULT_TEST_USER = "pharmalib_test@example.com"


async def _fake_default_user(request):
    return {"user_id": _DEFAULT_TEST_USER, "sub": _DEFAULT_TEST_USER}


@pytest.fixture(scope="module")
def app():
    from api.routes.pharma_library import router
    _app = FastAPI()
    _app.include_router(router, prefix="/api/v1")
    return _app


@pytest.fixture(scope="module")
def client(app):
    with patch("api.middleware.jwt_auth.get_current_user_from_request",
               side_effect=_fake_default_user):
        yield TestClient(app, raise_server_exceptions=False)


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
        rows, truncated = _parse_csv(content)
        assert len(rows) == 3
        assert rows[0]["name"] == "Ibuprofen"
        assert truncated is False

    def test_parses_tab_delimited(self):
        from api.routes.pharma_library import _parse_csv
        content = _make_csv(_SAMPLE_ROWS, sep="\t")
        rows, truncated = _parse_csv(content)
        assert len(rows) == 3

    def test_normalises_column_names(self):
        from api.routes.pharma_library import _parse_csv
        rows = [{"Name": "X", "SMILES": "C"}]
        content = _make_csv(rows)
        parsed, truncated = _parse_csv(content)
        assert "name" in parsed[0]
        assert "smiles" in parsed[0]

    def test_skips_rows_without_name(self):
        from api.routes.pharma_library import _parse_csv
        rows = [
            {"name": "Valid",   "smiles": "C"},
            {"name": "",        "smiles": "C"},
        ]
        content = _make_csv(rows)
        parsed, truncated = _parse_csv(content)
        assert len(parsed) == 1

    def test_raises_on_missing_required_cols(self):
        from api.routes.pharma_library import _parse_csv
        rows = [{"name": "X", "formula": "C6H12"}]   # missing smiles
        content = _make_csv(rows)
        with pytest.raises(ValueError, match="Відсутні обов'язкові"):
            _parse_csv(content)

    def test_respects_max_rows(self):
        from api.routes.pharma_library import _parse_csv, _MAX_ROWS_PER_UPLOAD
        rows = [{"name": f"C{i}", "smiles": "C"} for i in range(_MAX_ROWS_PER_UPLOAD + 50)]
        content = _make_csv(rows)
        parsed, truncated = _parse_csv(content)
        assert len(parsed) == _MAX_ROWS_PER_UPLOAD
        assert truncated is True

    def test_does_not_report_truncated_when_under_limit(self):
        """K-288: truncated must be False whenever the file's real row
        count is below _MAX_ROWS_PER_UPLOAD -- only True when rows were
        actually dropped."""
        from api.routes.pharma_library import _parse_csv, _MAX_ROWS_PER_UPLOAD
        rows = [{"name": f"C{i}", "smiles": "C"} for i in range(_MAX_ROWS_PER_UPLOAD - 1)]
        content = _make_csv(rows)
        parsed, truncated = _parse_csv(content)
        assert len(parsed) == _MAX_ROWS_PER_UPLOAD - 1
        assert truncated is False

    def test_strips_whitespace_from_values(self):
        from api.routes.pharma_library import _parse_csv
        raw = b"name,smiles\n Ibuprofen , CC \n"
        parsed, truncated = _parse_csv(raw)
        assert parsed[0]["name"] == "Ibuprofen"
        assert parsed[0]["smiles"] == "CC"

    def test_missing_cols_message_has_no_python_set_repr(self):
        """K-436 (30.09.2026): the missing-columns message used to embed a
        raw Python set repr (e.g. "{'smiles'}"), not a clean list."""
        from api.routes.pharma_library import _parse_csv
        rows = [{"name": "X", "formula": "C6H12"}]  # missing smiles
        content = _make_csv(rows)
        with pytest.raises(ValueError) as exc_info:
            _parse_csv(content)
        assert "{" not in str(exc_info.value) and "}" not in str(exc_info.value)

    def test_single_column_file_raises_ukrainian_not_raw_csv_error(self):
        """K-436 (30.09.2026, site-wide adversarial-input audit): a
        single-column (or otherwise delimiter-less) file makes
        csv.Sniffer().sniff() raise its own csv.Error ("Could not
        determine delimiter") -- live-reproduced via the real upload
        endpoint showing "Не вдалося розібрати файл: Could not determine
        delimiter", English glued onto a Ukrainian prefix. Must now raise
        a clean, fully Ukrainian ValueError instead."""
        from api.routes.pharma_library import _parse_csv
        raw = b"name\nAspirin\n"
        with pytest.raises(ValueError) as exc_info:
            _parse_csv(raw)
        message = str(exc_info.value)
        assert "Could not determine delimiter" not in message
        assert "роздільник" in message

    def test_empty_file_raises_ukrainian_not_raw_csv_error(self):
        """Same root cause as the single-column case -- an empty file also
        makes csv.Sniffer raise csv.Error rather than hitting the
        empty-rows check further down."""
        from api.routes.pharma_library import _parse_csv
        with pytest.raises(ValueError) as exc_info:
            _parse_csv(b"")
        assert "Could not determine delimiter" not in str(exc_info.value)

    def test_non_utf8_encoding_rejected_not_silently_corrupted(self):
        """K-436 (30.09.2026): live-reproduced -- a Windows-1251-encoded
        Cyrillic compound name ("Аспірин", a real Ukrainian-researcher
        Excel-export scenario) used to be silently decoded with
        errors="replace" into "������" and stored permanently with
        status":"ok", no warning at all. Must now be rejected up front."""
        from api.routes.pharma_library import _parse_csv
        content = "name,smiles\nАспірин,CC(=O)Oc1ccccc1C(=O)O\n".encode("cp1251")
        with pytest.raises(ValueError) as exc_info:
            _parse_csv(content)
        message = str(exc_info.value)
        assert "UTF-8" in message
        assert "�" not in message

    def test_valid_utf8_with_cyrillic_still_parses_correctly(self):
        """Guards against an over-broad fix -- real UTF-8 Cyrillic content
        (the correct encoding) must keep working exactly as before."""
        from api.routes.pharma_library import _parse_csv
        content = "name,smiles\nАспірин,CC(=O)Oc1ccccc1C(=O)O\n".encode("utf-8")
        parsed, truncated = _parse_csv(content)
        assert parsed[0]["name"] == "Аспірин"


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
        assert data["truncated"] is False
        assert data["max_rows_per_upload"] is None

    def test_upload_reports_truncation_honestly(self, client):
        """K-288 (15.09.2026, audit/findings/K.md): a file exceeding
        _MAX_ROWS_PER_UPLOAD used to be silently cut to 10,000 rows with
        no way for the caller to know from the response -- found live
        building K-284's 41,483-row real DUD-E test. The real HTTP
        response must now disclose it, not just the internal helper."""
        from api.routes.pharma_library import _MAX_ROWS_PER_UPLOAD
        rows = [{"name": f"C{i}", "smiles": "C"} for i in range(_MAX_ROWS_PER_UPLOAD + 50)]
        content = _make_csv(rows)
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
        assert data["inserted"] == _MAX_ROWS_PER_UPLOAD
        assert data["truncated"] is True
        assert data["max_rows_per_upload"] == _MAX_ROWS_PER_UPLOAD

    def test_upload_wrong_extension(self, client):
        resp = self._upload(client, b"data", filename="compounds.xlsx")
        assert resp.status_code == 400

    def test_upload_too_large(self, client):
        big = b"name,smiles\n" + b"x," * (6 * 1024 * 1024)
        resp = self._upload(client, big)
        assert resp.status_code == 400
        assert "завеликий" in resp.json()["detail"].lower()

    def test_upload_missing_required_col(self, client):
        bad_csv = b"name,formula\nTest,C6H12\n"
        resp = self._upload(client, bad_csv)
        assert resp.status_code == 400
        assert "Відсутні обов'язкові" in resp.json()["detail"]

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

    def test_upload_omitted_descriptors_computed_via_rdkit(self, client):
        # 2026-08-23 regression test for the real bug this fix closed:
        # a CSV with only name+smiles (mw/logp/hbd/hba all omitted) used to
        # insert those columns as NULL forever, and _lipinski()'s old
        # `or 0` bug then marked every such compound Lipinski-compliant by
        # default. The upload handler must now call parse_smiles() to fill
        # in real descriptors, and _lipinski() must use them honestly.
        content = _make_csv([{"name": "Ibuprofen", "smiles": "CC(C)Cc1ccc(cc1)C(C)C(O)=O"}])
        fake_parsed = {
            "mw": 206.28, "logp": 3.97, "hbd": 1, "hba": 2,
            "rot_bonds": 4, "formula": "C13H18O2", "error": None,
        }
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx, \
             patch("api.routes.pharma_library.parse_smiles", return_value=fake_parsed) as mock_parse:
            session = AsyncMock()
            session.execute = AsyncMock(return_value=MagicMock())
            session.commit = AsyncMock()
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = self._upload(client, content)

        assert resp.status_code == 200
        assert resp.json()["inserted"] == 1
        mock_parse.assert_called_once_with("CC(C)Cc1ccc(cc1)C(C)C(O)=O")

        insert_call = session.execute.call_args
        params = insert_call[0][1]
        assert params["mw"] == 206.28
        assert params["logp"] == 3.97
        assert params["hbd"] == 1
        assert params["hba"] == 2
        assert params["rotatable_bonds"] == 4
        assert params["lipinski_pass"] is True  # real values, not a false-positive default

    def test_upload_invalid_smiles_leaves_lipinski_unknown(self, client):
        # The other half of the same fix: when parse_smiles can't compute
        # real descriptors at all (invalid SMILES), lipinski_pass must stay
        # None ("unknown"), never fall back to a fabricated True.
        content = _make_csv([{"name": "Garbage", "smiles": "not_a_real_smiles"}])
        fake_parsed = {
            "mw": None, "logp": None, "hbd": None, "hba": None,
            "rot_bonds": None, "formula": None, "error": "Invalid SMILES",
        }
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx, \
             patch("api.routes.pharma_library.parse_smiles", return_value=fake_parsed):
            session = AsyncMock()
            session.execute = AsyncMock(return_value=MagicMock())
            session.commit = AsyncMock()
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = self._upload(client, content)

        assert resp.status_code == 200
        params = session.execute.call_args[0][1]
        assert params["mw"] is None
        assert params["lipinski_pass"] is None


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

    def test_list_search_uses_separate_case_params_for_name_and_smiles(self, client):
        """2026-08-15 regression guard: name-search and SMILES-search used
        to share one lowercased :search param. On Postgres (case-sensitive
        LIKE -- production; SQLite's LIKE is case-insensitive for ASCII by
        default, masking this in dev/tests), the SMILES half could then
        only ever match an all-lowercase SMILES. Real SMILES use uppercase
        for aliphatic atoms (C, N, O, Cl...), so searching "CCO" or "Cl"
        silently matched nothing. Now two params: search_name (lowered, for
        LOWER(name) LIKE ...), search_smiles (original case preserved,
        since SMILES case is chemically meaningful, not a formatting
        inconsistency to normalize away)."""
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

            resp = self._list(client, search="CCO")
        assert resp.status_code == 200

        query_text, params = session.execute.call_args_list[0][0]
        assert "search_name" in str(query_text)
        assert "search_smiles" in str(query_text)
        assert params["search_name"] == "%cco%"
        assert params["search_smiles"] == "%CCO%"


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

    def _count_session(self, count):
        # K-245 (06.09.2026): screen_library() now runs its own COUNT(*)
        # query (api.routes.pharma_library.AsyncSessionLocal) before
        # gating/executing -- a live audit found this synchronous endpoint
        # (unlike its async /screen/jobs twin) had NO license/qubit/tool
        # check at all. Mirrors TestScreenJobEndpoints._count_session.
        result = MagicMock()
        result.scalar.return_value = count
        session = AsyncMock()
        session.execute = AsyncMock(return_value=result)
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)
        return session

    def test_screen_returns_hits(self, client):
        comps = self._compounds(5)
        rows_mock = MagicMock()
        rows_mock.__iter__ = MagicMock(return_value=iter([
            MagicMock(_mapping=c) for c in comps
        ]))
        with patch("api.routes.pharma_library.AsyncSessionLocal") as count_ctx, \
             patch("api.utils.credit_manager.deduct_credit", AsyncMock(return_value=(True, 19))):
            count_ctx.return_value = self._count_session(5)
            with patch("api.utils.screening_jobs.AsyncSessionLocal") as mock_ctx:
                session = AsyncMock()
                session.execute = AsyncMock(return_value=rows_mock)
                session.__aenter__ = AsyncMock(return_value=session)
                session.__aexit__ = AsyncMock(return_value=False)
                mock_ctx.return_value = session

                with patch("api.routes._engine_shared._amplitude", return_value=(0.85, 0.2, 0.9, "rust_native")):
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
        with patch("api.routes.pharma_library.AsyncSessionLocal") as count_ctx, \
             patch("api.utils.credit_manager.deduct_credit", AsyncMock(return_value=(True, 19))):
            count_ctx.return_value = self._count_session(3)
            with patch("api.utils.screening_jobs.AsyncSessionLocal") as mock_ctx:
                session = AsyncMock()
                session.execute = AsyncMock(return_value=rows_mock)
                session.__aenter__ = AsyncMock(return_value=session)
                session.__aexit__ = AsyncMock(return_value=False)
                mock_ctx.return_value = session

                with patch("api.routes._engine_shared._amplitude", return_value=(0.8, 0.1, 0.85, "rust_native")):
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
        with patch("api.routes.pharma_library.AsyncSessionLocal") as count_ctx, \
             patch("api.utils.credit_manager.deduct_credit", AsyncMock(return_value=(True, 19))):
            count_ctx.return_value = self._count_session(0)
            with patch("api.utils.screening_jobs.AsyncSessionLocal") as mock_ctx:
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
        with patch("api.routes.pharma_library.AsyncSessionLocal") as count_ctx, \
             patch("api.utils.credit_manager.deduct_credit", AsyncMock(return_value=(True, 19))):
            count_ctx.return_value = self._count_session(2)
            with patch("api.utils.screening_jobs.AsyncSessionLocal") as mock_ctx:
                session = AsyncMock()
                session.execute = AsyncMock(return_value=rows_mock)
                session.__aenter__ = AsyncMock(return_value=session)
                session.__aexit__ = AsyncMock(return_value=False)
                mock_ctx.return_value = session

                with patch("api.routes._engine_shared._amplitude", return_value=(0.8, 0.1, 0.85, "rust_native")):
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
# Section 7a — Screen Endpoint (async job, 2026-08-03)
# ══════════════════════════════════════════════════════════════════════════════

class TestScreenJobEndpoints:
    def _count_session(self, count):
        result = MagicMock()
        result.scalar.return_value = count
        session = AsyncMock()
        session.execute = AsyncMock(return_value=result)
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)
        return session

    def test_submit_no_compounds_404(self, client):
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            mock_ctx.return_value = self._count_session(0)
            resp = client.post(
                "/api/v1/pharma/library/screen/jobs",
                json={"qubits": 256},
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 404

    def test_submit_requires_license(self, client):
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            mock_ctx.return_value = self._count_session(50)
            resp = client.post(
                "/api/v1/pharma/library/screen/jobs",
                json={"qubits": 256},
                headers={"X-License-Key": "test-key"},
            )
        # 2026-08-08: no request.state.license in this minimal test app ->
        # _check_domain_license_or_credit falls back to the free tier, whose
        # qubit cap (DOMAIN_LICENSE_LIMITS["free"] = 100) is below the 256
        # requested here -> 403, not a blanket 401.
        assert resp.status_code == 403

    def test_submit_success_returns_202_and_job_id(self, client):
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            mock_ctx.return_value = self._count_session(1234)
            with patch("api.routes.pharma_library._check_domain_license_or_credit",
                       AsyncMock(return_value="unlimited")):
                with patch("api.routes.pharma_library.create_job",
                           AsyncMock(return_value="job-abc-123")) as mock_create:
                    with patch("api.routes.pharma_library.run_screen_job", AsyncMock()) as mock_run:
                        resp = client.post(
                            "/api/v1/pharma/library/screen/jobs",
                            json={"qubits": 256, "callback_url": "https://example.com/hook"},
                            headers={"X-License-Key": "test-key"},
                        )
        assert resp.status_code == 202
        data = resp.json()
        assert data["job_id"] == "job-abc-123"
        assert data["job_status"] == "queued"
        assert data["library_size"] == 1234
        mock_create.assert_awaited_once()
        mock_run.assert_awaited_once()

    def test_poll_job_not_found(self, client):
        with patch("api.routes.pharma_library.get_job", AsyncMock(return_value=None)):
            resp = client.get(
                "/api/v1/pharma/library/screen/jobs/does-not-exist",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 404

    def test_poll_job_wrong_owner_403(self, client):
        job = {"job_id": "job-1", "account_id": "someone-else@example.com",
               "status": "completed", "result": {}, "error": None,
               "created_at": None, "started_at": None, "completed_at": None,
               "callback_url": None, "request_params": {}}
        with patch("api.routes.pharma_library.get_job", AsyncMock(return_value=job)):
            resp = client.get(
                "/api/v1/pharma/library/screen/jobs/job-1",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 403

    def test_poll_job_owner_sees_result(self, client):
        job = {"job_id": "job-1", "account_id": _DEFAULT_TEST_USER,
               "status": "completed", "result": {"hits": []}, "error": None,
               "created_at": None, "started_at": None, "completed_at": None,
               "callback_url": None, "request_params": {}}
        with patch("api.routes.pharma_library.get_job", AsyncMock(return_value=job)):
            resp = client.get(
                "/api/v1/pharma/library/screen/jobs/job-1",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        assert resp.json()["status"] == "completed"

    def test_list_jobs_returns_history_for_caller(self, client):
        history = [
            {"job_id": "job-2", "status": "completed", "error": None,
             "created_at": "2026-08-20T10:00:00", "started_at": "2026-08-20T10:00:01",
             "completed_at": "2026-08-20T10:00:02"},
            {"job_id": "job-1", "status": "failed", "error": "boom",
             "created_at": "2026-08-19T10:00:00", "started_at": "2026-08-19T10:00:01",
             "completed_at": "2026-08-19T10:00:02"},
        ]
        with patch("api.routes.pharma_library.list_jobs",
                   AsyncMock(return_value=history)) as mock_list:
            resp = client.get(
                "/api/v1/pharma/library/screen/jobs",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 2
        assert data["jobs"][0]["job_id"] == "job-2"
        mock_list.assert_awaited_once_with(_DEFAULT_TEST_USER, limit=20, offset=0)

    def test_list_jobs_clamps_limit_to_100(self, client):
        with patch("api.routes.pharma_library.list_jobs",
                   AsyncMock(return_value=[])) as mock_list:
            resp = client.get(
                "/api/v1/pharma/library/screen/jobs?limit=999&offset=-5",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        mock_list.assert_awaited_once_with(_DEFAULT_TEST_USER, limit=100, offset=0)

    def test_list_jobs_empty_history(self, client):
        with patch("api.routes.pharma_library.list_jobs",
                   AsyncMock(return_value=[])):
            resp = client.get(
                "/api/v1/pharma/library/screen/jobs",
                headers={"X-License-Key": "test-key"},
            )
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok", "jobs": [], "count": 0}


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
        # 2026-08-23 fix: an empty library has no real mw/logp data to
        # average -- SQL AVG() over zero/all-NULL rows returns NULL, and
        # the endpoint now preserves that as None instead of coercing it
        # to a fabricated 0.0 (physically impossible for a real molecule).
        assert data["avg_mw"] is None
        assert data["avg_logp"] is None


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
# Section 10 — Account Resolution (real JWT identity + org sharing, 2026-08-03)
# ══════════════════════════════════════════════════════════════════════════════
# resolve_account_id() itself (personal vs org:{id}, membership 403) is
# covered exhaustively in tests/unit/test_org_manager.py. These tests verify
# the wiring: pharma_library routes actually use whichever account id it
# resolves to, both for personal identity (regression — no longer the old
# broken jwt_payload/X-License-Key/"anonymous" fallback) and for a shared
# org library.

class TestAccountResolutionWiring:
    def test_list_uses_resolved_personal_user_id(self, client):
        """No X-Organization-Id header -> scoped to the real JWT user, not
        X-License-Key or 'anonymous' (the bug fixed 2026-08-03)."""
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            session = AsyncMock()
            count_result = MagicMock()
            count_result.scalar.return_value = 0
            rows_result = MagicMock()
            rows_result.__iter__ = lambda self: iter([])
            session.execute = AsyncMock(side_effect=[rows_result, count_result])
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            mock_ctx.return_value = session

            resp = client.get("/api/v1/pharma/library")

        assert resp.status_code == 200
        # first execute() call is the SELECT; its bound params carry user_id
        params = session.execute.call_args_list[0][0][1]
        assert params["user_id"] == _DEFAULT_TEST_USER

    def test_org_header_without_membership_is_rejected(self, client):
        with patch("api.utils.org_manager.get_role", AsyncMock(return_value=None)):
            resp = client.get(
                "/api/v1/pharma/library",
                headers={"X-Organization-Id": "some-org-id"},
            )
        assert resp.status_code == 403

    def test_two_members_share_the_same_org_library(self, client):
        """Two different real users, both verified members of the same org,
        resolve to the identical org:{id} account -> see the same rows."""
        user_a = "org_member_a@example.com"
        user_b = "org_member_b@example.com"
        org_id = "test-org-123"
        seen_user_ids = []

        async def fake_user_a(request):
            return {"user_id": user_a, "sub": user_a}

        async def fake_user_b(request):
            return {"user_id": user_b, "sub": user_b}

        def make_session():
            session = AsyncMock()
            count_result = MagicMock()
            count_result.scalar.return_value = 0
            rows_result = MagicMock()
            rows_result.__iter__ = lambda self: iter([])
            session.execute = AsyncMock(side_effect=[rows_result, count_result])
            session.__aenter__ = AsyncMock(return_value=session)
            session.__aexit__ = AsyncMock(return_value=False)
            return session

        with patch("api.utils.org_manager.get_role", AsyncMock(return_value="member")):
            with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
                session_a = make_session()
                mock_ctx.return_value = session_a
                with patch("api.middleware.jwt_auth.get_current_user_from_request",
                           side_effect=fake_user_a):
                    client.get("/api/v1/pharma/library",
                               headers={"X-Organization-Id": org_id})
                seen_user_ids.append(session_a.execute.call_args_list[0][0][1]["user_id"])

                session_b = make_session()
                mock_ctx.return_value = session_b
                with patch("api.middleware.jwt_auth.get_current_user_from_request",
                           side_effect=fake_user_b):
                    client.get("/api/v1/pharma/library",
                               headers={"X-Organization-Id": org_id})
                seen_user_ids.append(session_b.execute.call_args_list[0][0][1]["user_id"])

        assert seen_user_ids[0] == seen_user_ids[1] == f"org:{org_id}"


# ══════════════════════════════════════════════════════════════════════════════
# Section 11 — Structure Rendering Endpoints (2026-08-03, real RDKit)
# ══════════════════════════════════════════════════════════════════════════════
# render_structure_2d() itself is covered exhaustively in
# tests/unit/test_cheminformatics.py — these tests verify the route wiring:
# ownership, status codes, content-type, against real RDKit output.

_ASPIRIN_SMILES = "CC(=O)Oc1ccccc1C(O)=O"


class TestCompoundStructureEndpoint:
    def _row_session(self, smiles):
        rec = MagicMock()
        rec.smiles = smiles
        result = MagicMock()
        result.fetchone.return_value = rec if smiles is not None else None
        session = AsyncMock()
        session.execute = AsyncMock(return_value=result)
        session.__aenter__ = AsyncMock(return_value=session)
        session.__aexit__ = AsyncMock(return_value=False)
        return session

    def test_returns_png_by_default(self, client):
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            mock_ctx.return_value = self._row_session(_ASPIRIN_SMILES)
            resp = client.get("/api/v1/pharma/library/1/structure",
                               headers={"X-License-Key": "test-key"})
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/png"
        assert resp.content[:8] == b"\x89PNG\r\n\x1a\n"

    def test_svg_format(self, client):
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            mock_ctx.return_value = self._row_session(_ASPIRIN_SMILES)
            resp = client.get("/api/v1/pharma/library/1/structure?format=svg",
                               headers={"X-License-Key": "test-key"})
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/svg+xml"
        assert b"<svg" in resp.content[:200]

    def test_not_found_or_foreign_owner(self, client):
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            mock_ctx.return_value = self._row_session(None)
            resp = client.get("/api/v1/pharma/library/999/structure",
                               headers={"X-License-Key": "test-key"})
        assert resp.status_code == 404

    def test_compound_without_smiles(self, client):
        with patch("api.routes.pharma_library.AsyncSessionLocal") as mock_ctx:
            mock_ctx.return_value = self._row_session("")
            resp = client.get("/api/v1/pharma/library/1/structure",
                               headers={"X-License-Key": "test-key"})
        assert resp.status_code == 422

    def test_width_height_bounds_enforced(self, client):
        resp = client.get("/api/v1/pharma/library/1/structure?width=5000",
                           headers={"X-License-Key": "test-key"})
        assert resp.status_code == 422


class TestStructurePreviewEndpoint:
    def test_valid_smiles_returns_image(self, client):
        resp = client.post(
            "/api/v1/pharma/library/structure/preview",
            json={"smiles": _ASPIRIN_SMILES},
            headers={"X-License-Key": "test-key"},
        )
        assert resp.status_code == 200
        assert resp.content[:8] == b"\x89PNG\r\n\x1a\n"

    def test_svg_format(self, client):
        resp = client.post(
            "/api/v1/pharma/library/structure/preview",
            json={"smiles": _ASPIRIN_SMILES, "format": "svg"},
            headers={"X-License-Key": "test-key"},
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/svg+xml"

    def test_invalid_smiles_returns_400(self, client):
        resp = client.post(
            "/api/v1/pharma/library/structure/preview",
            json={"smiles": "not a smiles !!!"},
            headers={"X-License-Key": "test-key"},
        )
        assert resp.status_code == 400

    def test_empty_smiles_rejected_by_model(self, client):
        resp = client.post(
            "/api/v1/pharma/library/structure/preview",
            json={"smiles": ""},
            headers={"X-License-Key": "test-key"},
        )
        assert resp.status_code == 422


class TestStructurePreviewGetEndpoint:
    """2026-08-22: GET variant so MoleculeStructure.tsx can use a plain
    <img src="..."> instead of fetch()+blob:-URL (reported live: a bare
    "blob:http://localhost:3000/..." address visible on a rendered Aspirin
    structure)."""

    def test_valid_smiles_returns_image(self, client):
        resp = client.get(
            f"/api/v1/pharma/library/structure/preview?smiles={_ASPIRIN_SMILES}",
        )
        assert resp.status_code == 200
        assert resp.content[:8] == b"\x89PNG\r\n\x1a\n"

    def test_no_auth_header_required(self, client):
        # This is the whole point of switching to a plain <img src> -- the
        # browser cannot attach an Authorization header to an <img> request,
        # so this endpoint must stay genuinely unauthenticated (same as the
        # POST version, which never scopes to a user either).
        resp = client.get(
            f"/api/v1/pharma/library/structure/preview?smiles={_ASPIRIN_SMILES}",
        )
        assert resp.status_code == 200

    def test_svg_format(self, client):
        resp = client.get(
            f"/api/v1/pharma/library/structure/preview?smiles={_ASPIRIN_SMILES}&format=svg",
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/svg+xml"

    def test_width_height_respected(self, client):
        resp = client.get(
            f"/api/v1/pharma/library/structure/preview?smiles={_ASPIRIN_SMILES}&width=200&height=200",
        )
        assert resp.status_code == 200

    def test_width_below_minimum_rejected(self, client):
        resp = client.get(
            f"/api/v1/pharma/library/structure/preview?smiles={_ASPIRIN_SMILES}&width=50",
        )
        assert resp.status_code == 422

    def test_invalid_smiles_returns_400(self, client):
        resp = client.get(
            "/api/v1/pharma/library/structure/preview?smiles=not+a+smiles+!!!",
        )
        assert resp.status_code == 400

    def test_missing_smiles_returns_422(self, client):
        resp = client.get("/api/v1/pharma/library/structure/preview")
        assert resp.status_code == 422

    def test_highlight_atoms_renders_successfully(self, client):
        """K-263: highlight_atoms is what MoleculeStructure.tsx passes
        through for a real PAINS SMARTS match's matched_atom_indices."""
        resp = client.get(
            f"/api/v1/pharma/library/structure/preview?smiles={_ASPIRIN_SMILES}&highlight_atoms=0,1,2",
        )
        assert resp.status_code == 200
        assert resp.content[:8] == b"\x89PNG\r\n\x1a\n"

    def test_non_numeric_highlight_atoms_ignored_not_400(self, client):
        # A pure visual aid -- a malformed/stale index must never fail the
        # whole image request.
        resp = client.get(
            f"/api/v1/pharma/library/structure/preview?smiles={_ASPIRIN_SMILES}&highlight_atoms=abc,9999,-1",
        )
        assert resp.status_code == 200
