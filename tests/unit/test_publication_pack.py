"""
Tests for Publication Pack — PDF certificate + BibTeX generation.
Session 69 — Publication Pack (Session 74 roadmap item).
"""
import importlib.util
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock

import pytest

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
        assert b"b" * 48 in pdf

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
        assert b"Come Back Alive" in pdf

    def test_contains_realityforge(self):
        req = self._make_req()
        pdf = pub._build_pdf_bytes(req, "2026-01-01 12:00 UTC")
        assert b"realityforge" in pdf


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
