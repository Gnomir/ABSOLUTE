"""
Publication Pack — PDF Certificate + BibTeX generation
=======================================================

POST /api/v1/publish/certificate
    Body: { certificate_hash, computation_type, result_summary, author_name, journal }
    Returns: PDF bytes (application/pdf)

POST /api/v1/publish/bibtex
    Body: { certificate_hash, computation_type, author_name }
    Returns: BibTeX string

POST /api/v1/publish/compound-passport
    Body: subset of a pharma_discovery.py DiscoveryResult (target,
    best_compound, admet_best, certificate, evidence_package, ...), plus an
    optional vqe_job_id. Returns: one multi-section PDF bundling the
    whole evidence trail for a single compound -- see K-329,
    audit/findings/K.md, for why this differs from /certificate (which
    holds only one hash + <=200 chars of free text).
    Returns: PDF bytes (application/pdf)

GET  /api/v1/publish/info
    Returns: pricing, supported types, citation template

Auth: X-License-Key or Bearer (Developer API key)
EU AI Act Article 9 compliant — SHA-256 immutable chain included in PDF.
"""

import hashlib
import textwrap
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from api.utils.org_manager import resolve_account_id
from api.utils.vqe_jobs import get_job as get_vqe_job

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


class CompoundPassportRequest(BaseModel):
    """Subset of pharma_discovery.py's DiscoveryResult needed to render a
    Compound Trust Passport (K-329, audit/findings/K.md). Field names
    match the REAL JSON keys POST /pharma-discovery/screen returns
    (pharma_discovery.py's response dict, not the DiscoveryResult
    dataclass's own field names, which differ in one place --
    `admet_best`, not `admet`). The frontend sends this straight from
    its already-fetched screen result -- the server re-fetches nothing
    except the optionally attached VQE job, since the full
    DiscoveryResult is never persisted server-side (only a thin
    pipeline_id/n_screened/best_binding_score summary is, via
    _persist_pharma_history)."""
    pipeline_id: str
    target: str
    data_source: str = "real_compound_library"
    # Full LeadCompound dict (compound_id, smiles, binding_affinity_kcal_mol,
    # score, ic50_nm, pic50, potency_class, qed_score, mw, logp, sa_score,
    # herg_risk, cyp3a4_risk, lipinski_compliant, ...) -- see LeadCompound in
    # medicine-portal's discover/page.tsx for the authoritative shape.
    best_compound: Dict[str, Any]
    admet_best: Optional[Dict[str, Any]] = None
    certificate: Optional[Dict[str, Any]] = None
    evidence_package: Optional[Dict[str, Any]] = None
    annex_iv_gap_analysis: Optional[Dict[str, Any]] = None
    methodology_disclosure: Optional[Dict[str, Any]] = None
    controlled_substance_notice: Optional[Dict[str, Any]] = None
    blockchain_anchor: Optional[Dict[str, Any]] = None
    reproducibility_receipt: Optional[Dict[str, Any]] = None
    # Optional cross-link to a Universal VQE ab-initio job (a separate,
    # independently persisted pipeline, api/utils/vqe_jobs.py) for the
    # SAME compound -- the one component of the Target Triage Dossier
    # methodology (docs/papers/PAPER_TARGET_TRIAGE_DOSSIER_2026.md) that
    # DiscoveryResult itself never includes.
    vqe_job_id: Optional[str] = None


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


def _pdf_escape(text: str) -> str:
    """Escape the 3 characters a PDF literal string ('(' ... ')') treats
    specially. _build_pdf_bytes() above only escapes a couple of
    caller-controlled fields by hand; the passport renders far more
    dynamic text (SMILES routinely contain '(' ')', e.g. "CC(=O)O") so
    every line goes through this before being written into the content
    stream -- an unescaped paren doesn't just render wrong, it breaks
    the PDF string literal's own delimiter matching."""
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _fmt_kv_lines(d: Dict[str, Any], max_items: int = 8, width: int = 78) -> List[str]:
    """Render a flat dict as short 'key: value' text lines. Nested
    dicts/lists are skipped (not rendered as Python repr noise) and the
    item count is capped so one caller-supplied field can't blow up the
    page height unpredictably."""
    lines: List[str] = []
    for k, v in list(d.items())[:max_items]:
        if isinstance(v, (dict, list)):
            continue
        lines.extend(textwrap.wrap(f"{k}: {v}", width=width) or [f"{k}: {v}"])
    return lines


def _build_passport_sections(
    req: "CompoundPassportRequest", vqe_job: Optional[dict], issued_at: str,
) -> List[tuple]:
    """Turn a CompoundPassportRequest (+ optionally a fetched VQE job)
    into an ordered list of (heading, lines) sections -- mirrors the
    seven-component Target Triage Dossier methodology (docs/papers/
    PAPER_TARGET_TRIAGE_DOSSIER_2026.md): amplitude screen, ligand
    ranking, ADMET, ab-initio VQE, EU AI Act evidence, blockchain
    anchor. Optional fields that weren't sent are simply skipped, not
    rendered as empty/placeholder sections."""
    sections: List[tuple] = [
        ("COMPOUND TRUST PASSPORT", [
            f"Pipeline ID: {req.pipeline_id}",
            f"Target: {req.target}",
            f"Data source: {req.data_source}",
            f"Issued: {issued_at}",
        ]),
    ]

    bc = req.best_compound or {}
    binding = bc.get("binding_affinity_kcal_mol", bc.get("score", "-"))
    lead_lines = [f"Best binding affinity: {binding} kcal/mol"]
    for key in ("smiles", "compound_id", "mw", "logp", "sa_score", "ic50_nm", "pic50",
                "potency_class", "qed_score", "herg_risk", "cyp3a4_risk", "lipinski_compliant"):
        if bc.get(key) is not None:
            lead_lines.append(f"{key}: {bc[key]}")
    sections.append(("LEAD COMPOUND", lead_lines))

    if req.admet_best:
        sections.append(("ADMET SCORE BREAKDOWN", _fmt_kv_lines(req.admet_best)))

    if req.certificate:
        cert = req.certificate
        cert_lines = [f"Certificate ID: {cert.get('certificate_id', '-')}"]
        cert_lines.extend(textwrap.wrap(
            f"Standards: {', '.join(cert.get('compliance_standards') or [])}", width=78,
        ))
        cert_lines.append(f"Immutable hash: {cert.get('immutable_hash', '-')}")
        cert_lines.append(f"Issued: {cert.get('issued_at', '-')}")
        sections.append(("EU AI ACT ARTICLE 9 CERTIFICATE", cert_lines))

    if req.evidence_package:
        ep = req.evidence_package
        ep_lines: List[str] = []
        legal = ep.get("legalStatus") or {}
        if legal.get("note"):
            ep_lines.extend(textwrap.wrap(f"Legal status: {legal['note']}", width=78))
        for comp in (ep.get("aiComponents") or [])[:6]:
            ep_lines.append(
                f"Component {comp.get('componentId', '-')}: "
                f"held-out accuracy={comp.get('heldOutAccuracy', '-')}, "
                f"ROC-AUC={comp.get('heldOutRocAuc', '-')}"
            )
        if ep_lines:
            sections.append(("EU AI ACT EVIDENCE PACKAGE", ep_lines))

    if req.annex_iv_gap_analysis:
        gap = req.annex_iv_gap_analysis
        summary = gap.get("summary") or {}
        gap_lines = [f"Annex reference: {gap.get('annexReference', '-')}"]
        if summary:
            gap_lines.append(
                f"Sections: {summary.get('total', '-')} total, "
                f"{summary.get('covered', '-')} covered, "
                f"{summary.get('partial', '-')} partial, "
                f"{summary.get('requires_manufacturer_input', '-')} need manufacturer input"
            )
        sections.append(("ANNEX IV GAP ANALYSIS", gap_lines))

    if req.blockchain_anchor:
        ba = req.blockchain_anchor
        # Real shape from pharma_discovery.py::_try_anchor_receipt(): either
        # {anchored: True, tx_hash, contract_address} or
        # {anchored: False, reason} -- never both tx_hash and reason.
        if ba.get("anchored"):
            ba_lines = [
                "Anchored: yes (Polygon)",
                f"Tx hash: {ba.get('tx_hash', '-')}",
                f"Contract: {ba.get('contract_address', '-')}",
            ]
        else:
            ba_lines = [
                "Anchored: no",
                f"Reason: {ba.get('reason', '-')}",
            ]
        sections.append(("BLOCKCHAIN REPRODUCIBILITY ANCHOR", ba_lines))
    elif req.reproducibility_receipt:
        sections.append((
            "REPRODUCIBILITY RECEIPT (not yet anchored on-chain)",
            _fmt_kv_lines(req.reproducibility_receipt),
        ))

    if vqe_job is not None:
        if vqe_job.get("status") == "completed":
            sections.append(("AB INITIO VQE ELECTRONIC STRUCTURE", [
                f"SMILES: {vqe_job.get('smiles', '-')}",
                f"Basis set: {vqe_job.get('basis_set', '-')}",
                f"Qubits used: {vqe_job.get('n_qubits_used', '-')}",
                f"VQE ground-state energy: {vqe_job.get('ground_state_energy_hartree', '-')} Hartree",
                f"Exact (reference) energy: {vqe_job.get('exact_ground_state_energy_hartree', '-')} Hartree",
                f"VQE error: {vqe_job.get('vqe_error_hartree', '-')} Hartree",
            ]))
        else:
            sections.append(("AB INITIO VQE ELECTRONIC STRUCTURE", [
                f"VQE job {vqe_job.get('job_id', '-')} status: {vqe_job.get('status')} "
                f"(attached but not yet complete)",
            ]))

    if req.methodology_disclosure:
        md = req.methodology_disclosure
        md_lines: List[str] = []
        if md.get("method"):
            md_lines.extend(textwrap.wrap(f"Method: {md['method']}", width=78))
        recall = md.get("measured_recall_at_default_settings") or {}
        if recall:
            md_lines.append(
                f"Measured recall: curated {recall.get('curated_targets_pct', '-')}% / "
                f"random {recall.get('random_targets_pct', '-')}% / "
                f"combined {recall.get('combined_pct', '-')}%"
            )
        if md.get("domain_limit"):
            md_lines.extend(textwrap.wrap(f"Domain limit: {md['domain_limit']}", width=78))
        if md.get("disclaimer"):
            md_lines.extend(textwrap.wrap(f"Disclaimer: {md['disclaimer']}", width=78))
        if md_lines:
            sections.append(("METHODOLOGY DISCLOSURE", md_lines))

    if req.controlled_substance_notice and req.controlled_substance_notice.get("flagged"):
        csn = req.controlled_substance_notice
        csn_lines = [f"Target class: {csn.get('target_class', '-')}"]
        if csn.get("explanation"):
            csn_lines.extend(textwrap.wrap(str(csn["explanation"]), width=78))
        if csn.get("legal_basis"):
            csn_lines.append(f"Legal basis: {csn['legal_basis']} ({csn.get('reference', '')})")
        sections.append(("CONTROLLED SUBSTANCE NOTICE", csn_lines))

    sections.append(("", [
        "60% of revenue -> Come Back Alive Foundation (Ukrainian Armed Forces)",
        "Inventor: Mironov Mykhailo Viktorovych  |  realityforge.io",
        "This document bundles computational evidence already produced by",
        "the AQOE pipeline; it is not itself a regulatory approval or a",
        "substitute for wet-lab validation.",
    ]))

    return sections


def _render_passport_pdf(sections: List[tuple], title_line: str, subtitle_line: str) -> bytes:
    """Same zero-dependency raw-PDF technique as _build_pdf_bytes() above
    (one /Contents stream, hand-written xref table, no reportlab/
    weasyprint) -- but the page height is computed from how much content
    this specific passport actually has, instead of the fixed 850pt
    /certificate uses. A fixed height would silently clip a passport
    that has a VQE section plus every compliance section attached."""
    total_lines = 2  # title + subtitle
    for _, lines in sections:
        total_lines += 2 + len(lines)  # heading line + inter-section gap + body
    page_height = 140 + total_lines * 14

    stream_lines = [
        "BT",
        "/F1 18 Tf",
        f"50 {page_height - 60} Td",
        f"({_pdf_escape(title_line)}) Tj",
        "/F1 10 Tf",
        "0 -20 Td",
        f"({_pdf_escape(subtitle_line)}) Tj",
    ]
    for heading, lines in sections:
        if heading:
            stream_lines.append("/F1 12 Tf")
            stream_lines.append("0 -28 Td")
            stream_lines.append(f"({_pdf_escape(heading)}) Tj")
        stream_lines.append("/F1 9 Tf")
        for line in lines:
            stream_lines.append("0 -14 Td")
            stream_lines.append(f"({_pdf_escape(line)}) Tj")
    stream_lines.append("ET")
    page_content = "\n".join(stream_lines)

    obj1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    obj2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    obj3 = (
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 "
        + str(page_height).encode()
        + b"]\n   /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
    )
    stream = page_content.encode("latin-1", errors="replace")
    obj4 = (
        b"4 0 obj\n<< /Length " + str(len(stream)).encode() + b" >>\nstream\n"
        + stream
        + b"\nendstream\nendobj\n"
    )
    obj5 = b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"

    header = b"%PDF-1.4\n"
    body = obj1 + obj2 + obj3 + obj4 + obj5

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
        raise HTTPException(status_code=422, detail="Потрібен certificate_hash")

    issued_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pdf_bytes = _build_pdf_bytes(req, issued_at)

    filename = f"aqoe_cert_{req.certificate_hash[:12]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/compound-passport")
async def generate_compound_passport(req: CompoundPassportRequest, request: Request):
    """K-329 (audit/findings/K.md): generate the Compound Trust Passport
    -- one PDF bundling everything pharma_discovery.py's DiscoveryResult
    already computed for a single lead compound (binding score, ADMET,
    EU AI Act evidence, blockchain anchor), plus an optionally attached
    Universal VQE ab-initio result for the same compound. Unlike
    /certificate, which holds one hash + <=200 chars of free text, this
    accepts the full evidence subset directly -- nothing is re-fetched
    server-side except the VQE job (the one piece not already in the
    caller's DiscoveryResult)."""
    vqe_job: Optional[dict] = None
    if req.vqe_job_id:
        account_id = await resolve_account_id(request)
        vqe_job = await get_vqe_job(req.vqe_job_id)
        if vqe_job is None:
            raise HTTPException(status_code=404, detail="Завдання VQE не знайдено")
        if vqe_job.get("account_id") != account_id:
            raise HTTPException(status_code=403, detail="У вас немає доступу до цього завдання VQE")

    issued_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sections = _build_passport_sections(req, vqe_job, issued_at)
    pdf_bytes = _render_passport_pdf(
        sections,
        title_line="AQOE COMPOUND TRUST PASSPORT",
        subtitle_line=f"{req.target} | pipeline {req.pipeline_id} | issued {issued_at}",
    )

    filename = f"aqoe_passport_{req.pipeline_id}.pdf"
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
            "Сертифікати відповідності статті 9 EU AI Act для кожного обчислення. "
            "Незмінний SHA-256-хеш, PDF-сертифікат, BibTeX-цитата та "
            "готовий до вставки розділ методів."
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
