"""
Tests for Publication Pack — PDF certificate + BibTeX generation.
Session 69 — Publication Pack (Session 74 roadmap item).
"""
import importlib.util
import io
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock

import pytest
from pypdf import PdfReader


def _pdf_text(pdf_bytes: bytes) -> str:
    """Extract all text from a generated PDF (K-413, audit/findings/K.md:
    the previous hand-rolled base-14-Helvetica generator wrote literal
    ASCII into the content stream, so raw-byte substring search happened
    to work; fpdf2's embedded-TTF output encodes text via glyph indices
    instead, so tests need to go through a real PDF text extractor)."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return "\n".join(page.extract_text() for page in reader.pages)

# ---------------------------------------------------------------------------
# Load module via spec_from_file_location (avoids full app import chain)
# ---------------------------------------------------------------------------

def _load_module(rel_path: str, name: str):
    spec = importlib.util.spec_from_file_location(
        name, Path(__file__).parent.parent.parent / rel_path
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


pub = _load_module("api/routes/publication_pack.py", "publication_pack")
CertificateRequest = pub.CertificateRequest
BibtexRequest = pub.BibtexRequest


# ---------------------------------------------------------------------------
# TestBibTexTemplate
# ---------------------------------------------------------------------------

class TestBibTexTemplate:
    def test_contains_mironov_author(self):
        bibtex = pub._BIBTEX_TEMPLATE.format(
            computation_type="Virtual Screening",
            certificate_hash="abc123",
            date="2026-01-01",
        )
        assert "Mironov" in bibtex

    def test_contains_realityforge(self):
        bibtex = pub._BIBTEX_TEMPLATE.format(
            computation_type="VQE",
            certificate_hash="abc",
            date="2026-01-01",
        )
        assert "RealityForge" in bibtex

    def test_contains_certificate_hash(self):
        bibtex = pub._BIBTEX_TEMPLATE.format(
            computation_type="x",
            certificate_hash="myhash123",
            date="2026-01-01",
        )
        assert "myhash123" in bibtex

    def test_is_bibtex_software_entry(self):
        bibtex = pub._BIBTEX_TEMPLATE.format(
            computation_type="x",
            certificate_hash="x",
            date="2026-01-01",
        )
        assert "@software" in bibtex


# ---------------------------------------------------------------------------
# TestMethodsTemplate
# ---------------------------------------------------------------------------

class TestMethodsTemplate:
    def test_contains_formula(self):
        assert "cos" in pub._METHODS_TEMPLATE

    def test_contains_holomisha(self):
        assert "holomisha" in pub._METHODS_TEMPLATE

    def test_contains_eu_ai_act(self):
        assert "EU AI Act" in pub._METHODS_TEMPLATE

    def test_has_cert_hash_placeholder(self):
        assert "{certificate_hash}" in pub._METHODS_TEMPLATE

    def test_format_works(self):
        text = pub._METHODS_TEMPLATE.format(certificate_hash="TESTHASH")
        assert "TESTHASH" in text
        # LaTeX braces remain in the text (e.g. \vartheta, \sqrt{N}) — that's expected
        assert "{certificate_hash}" not in text


# ---------------------------------------------------------------------------
# TestPdfGeneration
# ---------------------------------------------------------------------------

class TestPdfGeneration:
    def _make_req(self, **kwargs):
        defaults = {
            "certificate_hash": "a" * 64,
            "computation_type": "virtual_screening",
            "result_summary": "Found 42 hits with IC50 < 100nM",
            "author_name": "Test Author",
            "institution": "Test University",
            "journal": "Nature Chemistry",
        }
        defaults.update(kwargs)
        return CertificateRequest(**defaults)

    def test_returns_bytes(self):
        req = self._make_req()
        pdf = pub._build_pdf_bytes(req, "2026-01-01 12:00 UTC")
        assert isinstance(pdf, bytes)

    def test_starts_with_pdf_header(self):
        req = self._make_req()
        pdf = pub._build_pdf_bytes(req, "2026-01-01 12:00 UTC")
        assert pdf.startswith(b"%PDF-")

    def test_ends_with_eof(self):
        req = self._make_req()
        pdf = pub._build_pdf_bytes(req, "2026-01-01 12:00 UTC")
        assert b"%%EOF" in pdf

    def test_contains_certificate_hash(self):
        req = self._make_req(certificate_hash="b" * 64)
        pdf = pub._build_pdf_bytes(req, "2026-01-01 12:00 UTC")
        assert "b" * 48 in _pdf_text(pdf)

    def test_empty_journal_no_crash(self):
        req = self._make_req(journal="")
        pdf = pub._build_pdf_bytes(req, "2026-01-01 12:00 UTC")
        assert b"%PDF-" in pdf

    def test_long_summary_no_crash(self):
        req = self._make_req(result_summary="X" * 300)
        pdf = pub._build_pdf_bytes(req, "2026-01-01 12:00 UTC")
        assert b"%PDF-" in pdf

    def test_contains_xref(self):
        req = self._make_req()
        pdf = pub._build_pdf_bytes(req, "2026-01-01 12:00 UTC")
        assert b"xref" in pdf

    def test_contains_come_back_alive(self):
        req = self._make_req()
        pdf = pub._build_pdf_bytes(req, "2026-01-01 12:00 UTC")
        assert "Повернись живим" in _pdf_text(pdf)

    def test_contains_realityforge(self):
        req = self._make_req()
        pdf = pub._build_pdf_bytes(req, "2026-01-01 12:00 UTC")
        assert "realityforge" in _pdf_text(pdf)


# ---------------------------------------------------------------------------
# TestCertificateRequest (Pydantic model)
# ---------------------------------------------------------------------------

class TestCertificateRequest:
    def test_default_computation_type(self):
        req = CertificateRequest(certificate_hash="abc")
        assert req.computation_type == "virtual_screening"

    def test_custom_computation_type(self):
        req = CertificateRequest(certificate_hash="abc", computation_type="admet_profiling")
        assert req.computation_type == "admet_profiling"

    def test_optional_fields_default_none(self):
        req = CertificateRequest(certificate_hash="abc")
        assert req.result_summary is None
        assert req.journal is None or req.journal == ""

    def test_default_author_name(self):
        req = CertificateRequest(certificate_hash="abc")
        assert "Mironov" in (req.author_name or "")


# ---------------------------------------------------------------------------
# TestBibtexRequest (Pydantic model)
# ---------------------------------------------------------------------------

class TestBibtexRequest:
    def test_required_field(self):
        req = BibtexRequest(certificate_hash="xyz")
        assert req.certificate_hash == "xyz"

    def test_default_computation_type(self):
        req = BibtexRequest(certificate_hash="xyz")
        assert req.computation_type == "virtual_screening"


# ---------------------------------------------------------------------------
# TestEndpointHandlers (async, no FastAPI TestClient)
# ---------------------------------------------------------------------------

class TestEndpointHandlers:
    @pytest.mark.asyncio
    async def test_generate_certificate_returns_response(self):
        req = CertificateRequest(certificate_hash="c" * 64)
        mock_request = MagicMock()
        resp = await pub.generate_certificate(req, mock_request)
        assert resp.status_code == 200
        assert resp.media_type == "application/pdf"
        assert resp.body[:4] == b"%PDF"

    @pytest.mark.asyncio
    async def test_generate_certificate_short_hash_raises(self):
        req = CertificateRequest(certificate_hash="a")
        mock_request = MagicMock()
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            await pub.generate_certificate(req, mock_request)
        assert exc.value.status_code == 422

    @pytest.mark.asyncio
    async def test_generate_bibtex_returns_dict(self):
        req = BibtexRequest(certificate_hash="d" * 64)
        result = await pub.generate_bibtex(req)
        assert isinstance(result, dict)
        assert "bibtex" in result
        assert "methods_text" in result
        assert "certificate_hash" in result

    @pytest.mark.asyncio
    async def test_generate_bibtex_contains_hash(self):
        req = BibtexRequest(certificate_hash="e" * 64)
        result = await pub.generate_bibtex(req)
        assert "e" * 64 in result["bibtex"]

    @pytest.mark.asyncio
    async def test_generate_bibtex_methods_text_has_cert(self):
        req = BibtexRequest(certificate_hash="f" * 64)
        result = await pub.generate_bibtex(req)
        assert "f" * 64 in result["methods_text"]

    @pytest.mark.asyncio
    async def test_publication_info_returns_pricing(self):
        result = await pub.publication_info()
        assert "pricing" in result
        assert "per_certificate" in result["pricing"]
        assert "€49" in result["pricing"]["per_certificate"]

    @pytest.mark.asyncio
    async def test_publication_info_has_computation_types(self):
        result = await pub.publication_info()
        assert "virtual_screening" in result["supported_computation_types"]

    @pytest.mark.asyncio
    async def test_pdf_filename_contains_hash_prefix(self):
        req = CertificateRequest(certificate_hash="g" * 64)
        mock_request = MagicMock()
        resp = await pub.generate_certificate(req, mock_request)
        cd = resp.headers.get("content-disposition", "")
        assert "gggggggggggg" in cd


# ---------------------------------------------------------------------------
# K-329: Compound Trust Passport (audit/findings/K.md)
# ---------------------------------------------------------------------------

CompoundPassportRequest = pub.CompoundPassportRequest


class TestFmtKvLines:
    def test_skips_nested_dict_and_list_values(self):
        lines = pub._fmt_kv_lines({"a": 1, "nested": {"x": 1}, "lst": [1, 2], "b": "ok"})
        joined = "\n".join(lines)
        assert "a: 1" in joined
        assert "b: ok" in joined
        assert "nested" not in joined
        assert "lst" not in joined

    def test_caps_item_count(self):
        d = {f"k{i}": i for i in range(20)}
        lines = pub._fmt_kv_lines(d, max_items=3)
        assert len(lines) == 3


class TestCompoundPassportRequest:
    def _make_req(self, **kwargs):
        defaults = {
            "pipeline_id": "PD_ABC123",
            "target": "EGFR",
            "best_compound": {"smiles": "CCO", "compound_id": "C1", "binding_affinity_kcal_mol": -8.5},
        }
        defaults.update(kwargs)
        return CompoundPassportRequest(**defaults)

    def test_defaults_to_real_compound_library(self):
        req = self._make_req()
        assert req.data_source == "real_compound_library"

    def test_optional_fields_default_none(self):
        req = self._make_req()
        assert req.admet_best is None
        assert req.certificate is None
        assert req.blockchain_anchor is None
        assert req.vqe_job_id is None

    def test_requires_best_compound(self):
        with pytest.raises(Exception):
            CompoundPassportRequest(pipeline_id="X", target="Y")


class TestBuildPassportSections:
    def _make_req(self, **kwargs):
        defaults = {
            "pipeline_id": "PD_ABC123",
            "target": "EGFR",
            "best_compound": {"smiles": "CC(=O)O", "compound_id": "C1", "mw": 60.05,
                               "binding_affinity_kcal_mol": -8.5},
        }
        defaults.update(kwargs)
        return CompoundPassportRequest(**defaults)

    def test_minimal_request_has_header_and_lead_and_footer_only(self):
        req = self._make_req()
        sections = pub._build_passport_sections(req, None, "2026-01-01 12:00 UTC")
        headings = [h for h, _ in sections]
        assert "ПАСПОРТ ДОВІРИ СПОЛУКИ" in headings
        assert "ЛІДЕР-СПОЛУКА" in headings
        # optional sections must NOT appear when the field wasn't sent
        assert "РОЗБИВКА БАЛУ ADMET" not in headings
        assert "СЕРТИФІКАТ СТАТТІ 9 EU AI ACT" not in headings
        assert "ELECTRONIC STRUCTURE AB INITIO VQE" not in headings
        assert "ПРИМІТКА ЩОДО КОНТРОЛЬОВАНОЇ РЕЧОВИНИ" not in headings

    def test_admet_section_appears_when_present(self):
        req = self._make_req(admet_best={"overall": 0.82, "toxicity": 0.1})
        sections = pub._build_passport_sections(req, None, "2026-01-01 12:00 UTC")
        assert "РОЗБИВКА БАЛУ ADMET" in [h for h, _ in sections]

    def test_evidence_package_section_appears_when_present(self):
        req = self._make_req(evidence_package={
            "legalStatus": {"isOfficialCertificate": False, "note": "not an official certificate"},
            "aiComponents": [{"componentId": "amplitude_oracle", "heldOutAccuracy": 0.9, "heldOutRocAuc": 0.95}],
        })
        sections = pub._build_passport_sections(req, None, "2026-01-01 12:00 UTC")
        headings = [h for h, _ in sections]
        assert "ПАКЕТ ДОКАЗОВОСТІ EU AI ACT" in headings
        ep_lines = dict(sections)["ПАКЕТ ДОКАЗОВОСТІ EU AI ACT"]
        assert any("amplitude_oracle" in line for line in ep_lines)

    def test_annex_iv_gap_analysis_section_appears_when_present(self):
        req = self._make_req(annex_iv_gap_analysis={
            "annexReference": "Annex IV",
            "summary": {"total": 10, "covered": 6, "partial": 3, "requires_manufacturer_input": 1},
        })
        sections = pub._build_passport_sections(req, None, "2026-01-01 12:00 UTC")
        gap_lines = dict(sections)["ANNEX IV GAP-АНАЛІЗ"]
        assert any("6 покрито" in line for line in gap_lines)

    def test_blockchain_anchor_not_anchored_shows_reason(self):
        req = self._make_req(blockchain_anchor={"anchored": False, "reason": "not configured"})
        sections = pub._build_passport_sections(req, None, "2026-01-01 12:00 UTC")
        ba_lines = dict(sections)["БЛОКЧЕЙН-ЯКІР ВІДТВОРЮВАНОСТІ"]
        assert any("not configured" in line for line in ba_lines)
        assert not any("хеш транзакції" in line.lower() and "-" not in line for line in ba_lines)

    def test_controlled_substance_notice_hidden_when_not_flagged(self):
        req = self._make_req(controlled_substance_notice={"flagged": False})
        sections = pub._build_passport_sections(req, None, "2026-01-01 12:00 UTC")
        assert "ПРИМІТКА ЩОДО КОНТРОЛЬОВАНОЇ РЕЧОВИНИ" not in [h for h, _ in sections]

    def test_controlled_substance_notice_shown_when_flagged(self):
        req = self._make_req(controlled_substance_notice={
            "flagged": True, "target_class": "opioid receptor",
            "explanation": "test", "legal_basis": "test", "reference": "ref",
        })
        sections = pub._build_passport_sections(req, None, "2026-01-01 12:00 UTC")
        assert "ПРИМІТКА ЩОДО КОНТРОЛЬОВАНОЇ РЕЧОВИНИ" in [h for h, _ in sections]

    def test_vqe_completed_job_renders_energy_lines(self):
        req = self._make_req()
        vqe_job = {
            "status": "completed", "smiles": "CC(=O)O", "basis_set": "sto-3g",
            "n_qubits_used": 8, "ground_state_energy_hartree": -75.0,
            "exact_ground_state_energy_hartree": -75.01, "vqe_error_hartree": 0.01,
            "job_id": "vqe-1",
        }
        sections = pub._build_passport_sections(req, vqe_job, "2026-01-01 12:00 UTC")
        vqe_section = dict(sections)["ELECTRONIC STRUCTURE AB INITIO VQE"]
        assert any("Енергія основного стану" in line for line in vqe_section)

    def test_vqe_pending_job_renders_status_only(self):
        req = self._make_req()
        vqe_job = {"status": "running", "job_id": "vqe-2"}
        sections = pub._build_passport_sections(req, vqe_job, "2026-01-01 12:00 UTC")
        vqe_section = dict(sections)["ELECTRONIC STRUCTURE AB INITIO VQE"]
        assert any("ще не завершено" in line for line in vqe_section)

    def test_blockchain_anchor_takes_priority_over_receipt(self):
        req = self._make_req(
            blockchain_anchor={"anchored": True, "tx_hash": "0xabc"},
            reproducibility_receipt={"some_field": "value"},
        )
        sections = pub._build_passport_sections(req, None, "2026-01-01 12:00 UTC")
        headings = [h for h, _ in sections]
        assert "БЛОКЧЕЙН-ЯКІР ВІДТВОРЮВАНОСТІ" in headings
        assert not any("ще не закріплена" in h for h in headings)


class TestRenderPassportPdf:
    def test_valid_pdf_for_minimal_sections(self):
        sections = [("HEADER", ["line1", "line2"])]
        pdf = pub._render_passport_pdf(sections, "TITLE", "SUBTITLE")
        assert pdf.startswith(b"%PDF-")
        assert b"%%EOF" in pdf
        assert b"xref" in pdf

    def test_page_height_grows_with_more_sections(self):
        small = pub._render_passport_pdf([("H", ["a"])], "T", "S")
        big_sections = [(f"H{i}", [f"line-{j}" for j in range(10)]) for i in range(10)]
        big = pub._render_passport_pdf(big_sections, "T", "S")
        assert len(big) > len(small)

    def test_parens_in_lines_do_not_break_pdf_structure(self):
        sections = [("SMILES", ["CC(=O)Oc1ccccc1C(=O)O"])]
        pdf = pub._render_passport_pdf(sections, "T", "S")
        assert pdf.startswith(b"%PDF-")
        assert "CC(=O)Oc1ccccc1C(=O)O" in _pdf_text(pdf)


class TestCompoundPassportEndpoint:
    def _make_req(self, **kwargs):
        defaults = {
            "pipeline_id": "PD_ABC123",
            "target": "EGFR",
            "best_compound": {"smiles": "CCO", "binding_affinity_kcal_mol": -8.5},
        }
        defaults.update(kwargs)
        return CompoundPassportRequest(**defaults)

    @pytest.mark.asyncio
    async def test_returns_pdf_without_vqe(self):
        req = self._make_req()
        mock_request = MagicMock()
        resp = await pub.generate_compound_passport(req, mock_request)
        assert resp.status_code == 200
        assert resp.media_type == "application/pdf"
        assert resp.body[:4] == b"%PDF"

    @pytest.mark.asyncio
    async def test_attaches_vqe_job_when_owned_by_caller(self, monkeypatch):
        req = self._make_req(vqe_job_id="vqe-123")
        mock_request = MagicMock()

        async def fake_resolve_account_id(request):
            return "user@test.com"

        async def fake_get_vqe_job(job_id):
            return {"account_id": "user@test.com", "status": "completed",
                    "smiles": "CCO", "job_id": job_id}

        monkeypatch.setattr(pub, "resolve_account_id", fake_resolve_account_id)
        monkeypatch.setattr(pub, "get_vqe_job", fake_get_vqe_job)

        resp = await pub.generate_compound_passport(req, mock_request)
        assert resp.status_code == 200
        assert "AB INITIO VQE" in _pdf_text(resp.body)

    @pytest.mark.asyncio
    async def test_404_when_vqe_job_not_found(self, monkeypatch):
        req = self._make_req(vqe_job_id="does-not-exist")
        mock_request = MagicMock()

        async def fake_resolve_account_id(request):
            return "user@test.com"

        async def fake_get_vqe_job(job_id):
            return None

        monkeypatch.setattr(pub, "resolve_account_id", fake_resolve_account_id)
        monkeypatch.setattr(pub, "get_vqe_job", fake_get_vqe_job)

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            await pub.generate_compound_passport(req, mock_request)
        assert exc.value.status_code == 404

    @pytest.mark.asyncio
    async def test_403_when_vqe_job_belongs_to_another_account(self, monkeypatch):
        """Same IDOR discipline as GET /pharma/ab-initio-vqe/jobs/{job_id}
        (api/routes/pharma_vqe_universal.py) -- must not let one account
        pull another account's VQE result into their passport."""
        req = self._make_req(vqe_job_id="someone-elses-job")
        mock_request = MagicMock()

        async def fake_resolve_account_id(request):
            return "attacker@test.com"

        async def fake_get_vqe_job(job_id):
            return {"account_id": "victim@test.com", "status": "completed"}

        monkeypatch.setattr(pub, "resolve_account_id", fake_resolve_account_id)
        monkeypatch.setattr(pub, "get_vqe_job", fake_get_vqe_job)

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            await pub.generate_compound_passport(req, mock_request)
        assert exc.value.status_code == 403

    @pytest.mark.asyncio
    async def test_filename_contains_pipeline_id(self):
        req = self._make_req(pipeline_id="PD_XYZ789")
        mock_request = MagicMock()
        resp = await pub.generate_compound_passport(req, mock_request)
        cd = resp.headers.get("content-disposition", "")
        assert "PD_XYZ789" in cd
