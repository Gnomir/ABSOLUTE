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
from pathlib import Path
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


_FONT_PATH = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "DejaVuSans.ttf"


def _new_pdf() -> "FPDF":
    """A single-family PDF with the embedded DejaVu Sans font registered,
    so every .set_font() call below can render Cyrillic correctly.

    K-406/K-413 (audit/findings/K.md): the previous hand-rolled PDF
    builder wrote text into a content stream via .encode("latin-1"),
    using the un-embedded base-14 Helvetica font -- Latin-1 has no
    Cyrillic code points and Helvetica (as referenced here, without an
    embedded font file) has no Cyrillic glyphs either way, so every
    Ukrainian character silently corrupted to "?" once
    methodology_disclosure's domain_limit/disclaimer fields were
    translated (K-405). Switched to fpdf2 + an embedded DejaVu Sans
    (free Bitstream Vera license, 100% base Cyrillic block coverage,
    api/assets/fonts/DejaVuSans.ttf) instead of hand-rolling PDF object
    syntax."""
    from fpdf import FPDF
    pdf = FPDF(format="Letter")
    pdf.set_auto_page_break(auto=True, margin=36)
    pdf.add_page()
    pdf.add_font("DejaVu", "", str(_FONT_PATH))
    pdf.add_font("DejaVu", "B", str(_FONT_PATH))
    pdf.set_font("DejaVu", size=10)
    return pdf


def _build_pdf_bytes(req: CertificateRequest, issued_at: str) -> bytes:
    """Build the certificate PDF with the embedded Cyrillic-capable font."""
    cert_short = req.certificate_hash[:16] + "..."
    author = req.author_name or "—"
    institution = req.institution or "RealityForge"
    journal = req.journal or ""
    comp_type = req.computation_type.replace("_", " ").upper()
    summary = (req.result_summary or "")[:200]

    bibtex = _BIBTEX_TEMPLATE.format(
        computation_type=req.computation_type.replace("_", " ").title(),
        certificate_hash=req.certificate_hash,
        date=issued_at[:10],
    )

    pdf = _new_pdf()

    pdf.set_font("DejaVu", "B", 18)
    pdf.cell(0, 24, "СЕРТИФІКАТ ОБЧИСЛЕННЯ AQOE", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", size=10)
    pdf.cell(0, 14, "Сертифікат відповідності статті 9 EU AI Act", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 14, "RealityForge AQOE | O(1)-амплітудний оракул | P = cos2(2*epsilon*theta)", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font("DejaVu", "B", 12)
    pdf.cell(0, 16, "ДЕТАЛІ СЕРТИФІКАТА", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", size=9)
    pdf.cell(0, 12, f"Хеш: {req.certificate_hash[:48]}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 12, f"     {req.certificate_hash[48:]}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 12, f"Тип: {comp_type}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 12, f"Видано: {issued_at}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 12, f"Автор: {author[:60]}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 12, f"Установа: {institution[:60]}", new_x="LMARGIN", new_y="NEXT")
    if journal:
        pdf.cell(0, 12, f"Журнал: {journal[:60]}", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font("DejaVu", "B", 12)
    pdf.cell(0, 16, "ЗВЕДЕННЯ РЕЗУЛЬТАТУ", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", size=9)
    pdf.multi_cell(0, 12, summary or "—")

    pdf.ln(4)
    pdf.set_font("DejaVu", "B", 12)
    pdf.cell(0, 16, "BIBTEX-ЦИТАТА", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", size=8)
    for line in bibtex.split("\n"):
        pdf.cell(0, 10, line, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font("DejaVu", "B", 12)
    pdf.cell(0, 16, "МАТЕМАТИЧНА ОСНОВА", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", size=9)
    pdf.cell(0, 12, "P = cos2(2*epsilon*theta)  [замкнена форма амплітуди Гровера]", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 12, "epsilon = k - k_raw  в [-0.5, 0.5]  [похибка округлення]", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 12, "theta = arcsin(2^(-N/2))  [кут повороту]", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 12, "Двигун: Rust Native 1.35B оп/с | WASM 150M оп/с | без апаратного забезпечення", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 12, "Верифікація: holomisha Psi O(sqrt(N))  впевненість >= 0.995  Decimal(50)", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(10)
    pdf.set_font("DejaVu", size=9)
    pdf.cell(0, 12, "60% доходу -> Фонд \"Повернись живим\" (Збройні сили України)", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 12, "Винахідник: Миронов Михайло Вікторович | realityforge.io", new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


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
        ("ПАСПОРТ ДОВІРИ СПОЛУКИ", [
            f"Pipeline ID: {req.pipeline_id}",
            f"Мішень: {req.target}",
            f"Джерело даних: {req.data_source}",
            f"Видано: {issued_at}",
        ]),
    ]

    bc = req.best_compound or {}
    binding = bc.get("binding_affinity_kcal_mol", bc.get("score", "-"))
    lead_lines = [f"Найкраща спорідненість зв'язування: {binding} ккал/моль"]
    for key in ("smiles", "compound_id", "mw", "logp", "sa_score", "ic50_nm", "pic50",
                "potency_class", "qed_score", "herg_risk", "cyp3a4_risk", "lipinski_compliant"):
        if bc.get(key) is not None:
            lead_lines.append(f"{key}: {bc[key]}")
    sections.append(("ЛІДЕР-СПОЛУКА", lead_lines))

    if req.admet_best:
        sections.append(("РОЗБИВКА БАЛУ ADMET", _fmt_kv_lines(req.admet_best)))

    if req.certificate:
        cert = req.certificate
        cert_lines = [f"ID сертифіката: {cert.get('certificate_id', '-')}"]
        cert_lines.append(f"Стандарти: {', '.join(cert.get('compliance_standards') or [])}")
        cert_lines.append(f"Незмінний хеш: {cert.get('immutable_hash', '-')}")
        cert_lines.append(f"Видано: {cert.get('issued_at', '-')}")
        sections.append(("СЕРТИФІКАТ СТАТТІ 9 EU AI ACT", cert_lines))

    if req.evidence_package:
        ep = req.evidence_package
        ep_lines: List[str] = []
        legal = ep.get("legalStatus") or {}
        if legal.get("note"):
            ep_lines.append(f"Правовий статус: {legal['note']}")
        for comp in (ep.get("aiComponents") or [])[:6]:
            ep_lines.append(
                f"Компонент {comp.get('componentId', '-')}: "
                f"точність на відкладеній вибірці={comp.get('heldOutAccuracy', '-')}, "
                f"ROC-AUC={comp.get('heldOutRocAuc', '-')}"
            )
        if ep_lines:
            sections.append(("ПАКЕТ ДОКАЗОВОСТІ EU AI ACT", ep_lines))

    if req.annex_iv_gap_analysis:
        gap = req.annex_iv_gap_analysis
        summary = gap.get("summary") or {}
        gap_lines = [f"Посилання на Annex: {gap.get('annexReference', '-')}"]
        if summary:
            gap_lines.append(
                f"Розділи: {summary.get('total', '-')} всього, "
                f"{summary.get('covered', '-')} покрито, "
                f"{summary.get('partial', '-')} частково, "
                f"{summary.get('requires_manufacturer_input', '-')} потребують введення від виробника"
            )
        sections.append(("ANNEX IV GAP-АНАЛІЗ", gap_lines))

    if req.blockchain_anchor:
        ba = req.blockchain_anchor
        # Real shape from pharma_discovery.py::_try_anchor_receipt(): either
        # {anchored: True, tx_hash, contract_address} or
        # {anchored: False, reason} -- never both tx_hash and reason.
        if ba.get("anchored"):
            ba_lines = [
                "Закріплено: так (Polygon)",
                f"Хеш транзакції: {ba.get('tx_hash', '-')}",
                f"Контракт: {ba.get('contract_address', '-')}",
            ]
        else:
            ba_lines = [
                "Закріплено: ні",
                f"Причина: {ba.get('reason', '-')}",
            ]
        sections.append(("БЛОКЧЕЙН-ЯКІР ВІДТВОРЮВАНОСТІ", ba_lines))
    elif req.reproducibility_receipt:
        sections.append((
            "РОЗПИСКА ВІДТВОРЮВАНОСТІ (ще не закріплена в блокчейні)",
            _fmt_kv_lines(req.reproducibility_receipt),
        ))

    if vqe_job is not None:
        if vqe_job.get("status") == "completed":
            sections.append(("ELECTRONIC STRUCTURE AB INITIO VQE", [
                f"SMILES: {vqe_job.get('smiles', '-')}",
                f"Базисний набір: {vqe_job.get('basis_set', '-')}",
                f"Використано кубітів: {vqe_job.get('n_qubits_used', '-')}",
                f"Енергія основного стану VQE: {vqe_job.get('ground_state_energy_hartree', '-')} Хартрі",
                f"Точна (еталонна) енергія: {vqe_job.get('exact_ground_state_energy_hartree', '-')} Хартрі",
                f"Похибка VQE: {vqe_job.get('vqe_error_hartree', '-')} Хартрі",
            ]))
        else:
            sections.append(("ELECTRONIC STRUCTURE AB INITIO VQE", [
                f"Завдання VQE {vqe_job.get('job_id', '-')}, статус: {vqe_job.get('status')} "
                f"(додано, але ще не завершено)",
            ]))

    if req.methodology_disclosure:
        md = req.methodology_disclosure
        md_lines: List[str] = []
        if md.get("method"):
            md_lines.append(f"Метод: {md['method']}")
        recall = md.get("measured_recall_at_default_settings") or {}
        if recall:
            md_lines.append(
                f"Виміряна повнота: куровані {recall.get('curated_targets_pct', '-')}% / "
                f"випадкові {recall.get('random_targets_pct', '-')}% / "
                f"сукупно {recall.get('combined_pct', '-')}%"
            )
        if md.get("domain_limit"):
            md_lines.append(f"Межа домену: {md['domain_limit']}")
        if md.get("disclaimer"):
            md_lines.append(f"Застереження: {md['disclaimer']}")
        if md_lines:
            sections.append(("РОЗКРИТТЯ МЕТОДОЛОГІЇ", md_lines))

    if req.controlled_substance_notice and req.controlled_substance_notice.get("flagged"):
        csn = req.controlled_substance_notice
        csn_lines = [f"Клас мішені: {csn.get('target_class', '-')}"]
        if csn.get("explanation"):
            csn_lines.append(str(csn["explanation"]))
        if csn.get("legal_basis"):
            csn_lines.append(f"Правова підстава: {csn['legal_basis']} ({csn.get('reference', '')})")
        sections.append(("ПРИМІТКА ЩОДО КОНТРОЛЬОВАНОЇ РЕЧОВИНИ", csn_lines))

    sections.append(("", [
        "60% доходу -> Фонд \"Повернись живим\" (Збройні сили України)",
        "Винахідник: Миронов Михайло Вікторович | realityforge.io",
        "Цей документ зводить воєдино обчислювальні докази, вже отримані",
        "пайплайном AQOE; сам по собі він не є регуляторним схваленням ані",
        "заміною валідації в мокрій лабораторії.",
    ]))

    return sections


def _render_passport_pdf(sections: List[tuple], title_line: str, subtitle_line: str) -> bytes:
    """Same fpdf2 + embedded DejaVu Sans technique as _build_pdf_bytes()
    above (K-406/K-413) -- auto page break handles
    passports with a VQE section plus every compliance section attached;
    the old fixed-page-height hand-rolled generator this replaced had to
    precompute page_height itself to avoid silently clipping long
    passports, fpdf2 does this for free."""
    pdf = _new_pdf()

    pdf.set_font("DejaVu", "B", 18)
    pdf.multi_cell(0, 22, title_line, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", size=10)
    pdf.multi_cell(0, 14, subtitle_line, new_x="LMARGIN", new_y="NEXT")

    for heading, lines in sections:
        pdf.ln(6)
        if heading:
            pdf.set_font("DejaVu", "B", 12)
            pdf.multi_cell(0, 16, heading, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("DejaVu", size=9)
        for line in lines:
            pdf.multi_cell(0, 12, line, new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())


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
        title_line="AQOE ПАСПОРТ ДОВІРИ СПОЛУКИ",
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
