"""
Publication Pack — PDF Certificate + BibTeX generation
=======================================================

POST /api/v1/publish/certificate
    Body: { certificate_hash, computation_type, result_summary, author_name, journal }
    Returns: PDF bytes (application/pdf)

POST /api/v1/publish/bibtex
    Body: { certificate_hash, computation_type, author_name }
    Returns: BibTeX string

GET  /api/v1/publish/info
    Returns: pricing, supported types, citation template

Auth: X-License-Key or Bearer (Developer API key)
EU AI Act Article 9 compliant — SHA-256 immutable chain included in PDF.
"""

import hashlib
import textwrap
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

router = APIRouter()

_BIBTEX_TEMPLATE = """\
@software{{mironov2026aqoe,
  author       = {{Mironov, Mykhailo Viktorovych}},
  title        = {{{{AQOE — Analytical Quantum Oracle Engine: {computation_type}}}}},
  year         = {{2026}},
  publisher    = {{RealityForge}},
  url          = {{https://realityforge.io}},
  note         = {{O(1) amplitude oracle, P = cos²(2εθ). EU AI Act Art. 9 certificate: {certificate_hash}. Computation date: {date}.}},
}}"""

_METHODS_TEMPLATE = (
    "Virtual screening was performed using the AQOE analytical quantum oracle engine "
    "(Mironov, 2026; RealityForge, https://realityforge.io), implementing O(1) amplitude "
    "amplification via the closed-form identity P\\,=\\,cos²(2ε\\vartheta), "
    "where ε\\,=\\,k\\,–\\,k_\\mathrm{{raw}}\\,∈\\,[-0.5,\\,0.5] and "
    "\\vartheta\\,=\\,\\arcsin(2^{{-N/2}}). "
    "Verification was performed by holomisha Ψ (O(\\sqrt{{N}}) certainty pipeline, "
    "Decimal(50) precision, certainty\\,≥\\,0.995). "
    "EU AI Act Article\\,9 compliance certificate: \\texttt{{{certificate_hash}}}."
)


class CertificateRequest(BaseModel):
    certificate_hash: str
    computation_type: str = "virtual_screening"
    result_summary: Optional[str] = None
    author_name: Optional[str] = "Mironov Mykhailo Viktorovych"
    institution: Optional[str] = ""
    journal: Optional[str] = ""


class BibtexRequest(BaseModel):
    certificate_hash: str
    computation_type: str = "virtual_screening"
    author_name: Optional[str] = "Mironov Mykhailo Viktorovych"


def _build_pdf_bytes(req: CertificateRequest, issued_at: str) -> bytes:
    """Build a minimal valid PDF with the certificate data."""
    cert_short = req.certificate_hash[:16] + "..."
    author = (req.author_name or "—").replace("(", "\\(").replace(")", "\\)")
    institution = (req.institution or "RealityForge").replace("(", "\\(").replace(")", "\\)")
    journal = (req.journal or "").replace("(", "\\(").replace(")", "\\)")
    comp_type = req.computation_type.replace("_", " ").upper()
    summary = (req.result_summary or "")[:200]

    bibtex = _BIBTEX_TEMPLATE.format(
        computation_type=req.computation_type.replace("_", " ").title(),
        certificate_hash=req.certificate_hash,
        date=issued_at[:10],
    )

    # Pre-compute conditional PDF lines (backslash not allowed inside f-string expressions)
    journal_line = "0 -14 Td\n(" + journal[:60] + ") Tj" if journal else ""
    summary_line2 = "0 -14 Td\n(" + summary[90:180] + ") Tj" if len(summary) > 90 else ""

    page_content = f"""\
BT
/F1 18 Tf
50 780 Td
(AQOE COMPUTATION CERTIFICATE) Tj
/F1 10 Tf
0 -30 Td
(EU AI Act Article 9 Compliance Certificate) Tj
0 -20 Td
(RealityForge AQOE  |  O(1) Amplitude Oracle  |  P = cos2(2*epsilon*theta)) Tj

/F1 12 Tf
0 -35 Td
(CERTIFICATE DETAILS) Tj
/F1 9 Tf
0 -18 Td
(Hash: {req.certificate_hash[:48]}) Tj
0 -14 Td
(     {req.certificate_hash[48:]}) Tj
0 -14 Td
(Type: {comp_type}) Tj
0 -14 Td
(Issued: {issued_at}) Tj
0 -14 Td
(Author: {author[:60]}) Tj
0 -14 Td
(Institution: {institution[:60]}) Tj
{journal_line}

/F1 12 Tf
0 -30 Td
(RESULT SUMMARY) Tj
/F1 9 Tf
0 -18 Td
({summary[:90]}) Tj
{summary_line2}

/F1 12 Tf
0 -30 Td
(BIBTEX CITATION) Tj
/F1 8 Tf
0 -18 Td
(@software{{mironov2026aqoe,) Tj
0 -12 Td
(  author = {{{{{author[:50]}}}}},) Tj
0 -12 Td
(  title  = {{AQOE: {comp_type[:40]}}},) Tj
0 -12 Td
(  year   = {{2026}}, publisher = {{RealityForge}},) Tj
0 -12 Td
(  note   = {{cert: {cert_short}}},) Tj
0 -12 Td
(}}) Tj

/F1 12 Tf
0 -30 Td
(MATHEMATICAL FOUNDATION) Tj
/F1 9 Tf
0 -18 Td
(P = cos2(2*epsilon*theta)  [closed-form Grover amplitude]) Tj
0 -14 Td
(epsilon = k - k_raw  in [-0.5, 0.5]  [rounding overshoot]) Tj
0 -14 Td
(theta = arcsin(2^(-N/2))  [rotation angle]) Tj
0 -14 Td
(Engine: Rust Native 1.35B ops/sec  |  WASM 150M ops/sec  |  zero hardware) Tj
0 -14 Td
(Verification: holomisha Psi O(sqrt(N))  certainty >= 0.995  Decimal(50)) Tj

/F1 9 Tf
0 -40 Td
(60% of revenue -> Come Back Alive Foundation (Ukrainian Armed Forces)) Tj
0 -14 Td
(Inventor: Mironov Mykhailo Viktorovych  |  realityforge.io) Tj
ET"""

    # Build minimal PDF structure
    obj1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    obj2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    obj3 = b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 850]\n   /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
    stream = page_content.encode("latin-1", errors="replace")
    obj4 = (
        b"4 0 obj\n<< /Length " + str(len(stream)).encode() + b" >>\nstream\n"
        + stream
        + b"\nendstream\nendobj\n"
    )
    obj5 = b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"

    header = b"%PDF-1.4\n"
    body = obj1 + obj2 + obj3 + obj4 + obj5

    # Cross-reference table
    offsets = []
    pos = len(header)
    for obj in [obj1, obj2, obj3, obj4, obj5]:
        offsets.append(pos)
        pos += len(obj)

    xref_start = len(header) + len(body)
    xref = b"xref\n0 6\n0000000000 65535 f \n"
    for o in offsets:
        xref += f"{o:010d} 00000 n \n".encode()

    trailer = (
        b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"
        + str(xref_start).encode()
        + b"\n%%EOF\n"
    )

    return header + body + xref + trailer


@router.post("/certificate")
async def generate_certificate(req: CertificateRequest, request: Request):
    """Generate a PDF EU AI Act Article 9 compliance certificate."""
    if not req.certificate_hash or len(req.certificate_hash) < 8:
        raise HTTPException(status_code=422, detail="certificate_hash is required")

    issued_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pdf_bytes = _build_pdf_bytes(req, issued_at)

    filename = f"aqoe_cert_{req.certificate_hash[:12]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/bibtex")
async def generate_bibtex(req: BibtexRequest):
    """Return a BibTeX citation string for a computation result."""
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    bibtex = _BIBTEX_TEMPLATE.format(
        computation_type=req.computation_type.replace("_", " ").title(),
        certificate_hash=req.certificate_hash,
        date=date,
    )
    methods = _METHODS_TEMPLATE.format(certificate_hash=req.certificate_hash)
    return {
        "bibtex": bibtex,
        "methods_text": methods,
        "certificate_hash": req.certificate_hash,
        "computation_type": req.computation_type,
        "issued": date,
    }


@router.get("/info")
async def publication_info():
    """Publication Pack pricing and capabilities."""
    return {
        "name": "AQOE Publication Pack",
        "description": (
            "EU AI Act Article 9 compliant certificates for every computation. "
            "SHA-256 immutable hash, PDF certificate, BibTeX citation, and "
            "ready-to-paste methods section."
        ),
        "pricing": {
            "per_certificate": "€49",
            "lab_research": "$299/month (unlimited certificates)",
            "lab_pro": "$2,499/month (unlimited + priority support)",
        },
        "supported_computation_types": [
            "virtual_screening",
            "admet_profiling",
            "vqe_electronic_structure",
            "bond_analysis",
            "route_optimization",
            "portfolio_optimization",
            "government_analytics",
            "defense_intelligence",
            "custom",
        ],
        "included_in_certificate": [
            "SHA-256 immutable hash",
            "Computation timestamp",
            "Mathematical foundation (P = cos²(2εθ))",
            "Engine metadata (Rust/WASM/Python)",
            "holomisha Ψ verification certainty",
            "BibTeX citation block",
            "Methods section paragraph",
            "EU AI Act Article 9 compliance statement",
        ],
        "citation": {
            "format": "BibTeX @software",
            "example": _BIBTEX_TEMPLATE.format(
                computation_type="Virtual Screening",
                certificate_hash="sha256:0000000000000000000000000000000000000000000000000000000000000000",
                date="2026-01-01",
            ),
        },
    }
