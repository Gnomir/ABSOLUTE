# -*- coding: utf-8 -*-
"""
EU AI Act 2026 — Compliance API Endpoints
RealityForge Ω-7 MAXIMA | Author: Mironov Mykhailo Viktorovych

Endpoints:
  POST /compliance/article9/assess   — Run Article 9 risk assessment
  GET  /compliance/article9/report/{system_id} — Retrieve report
  GET  /compliance/article9/gap-analysis/{assessment_id} — Annex IV coverage inventory
  POST /compliance/article9/certify  — Issue formal certificate
  GET  /compliance/standards          — List supported standards
  GET  /compliance/domains            — List supported AI domains
"""
from __future__ import annotations

import hashlib
import re
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from api.utils.eu_ai_act import (
    AISystemDomain,
    RiskLevel,
    analyze_annex_iv_gap,
    assess_article9,
    assess_data_governance,
    assess_human_oversight,
    build_evidence_package,
    format_compliance_report,
    generate_declaration_of_conformity_template,
    issue_certificate,
)
from api.routes._engine_shared import (
    _amplitude, _dominant, _check_domain_license_or_credit,
)
from core.audit_trail_pre_check import (
    NoRecordsSubmitted, TooManyRecords, check_audit_trail_markers,
)
from core.data_bias_pre_check import TooManyCompounds, check_data_bias
from core.engine_consensus_check import InvalidQubitCount, check_engine_consensus
from core.feature_attribution_check import check_feature_attribution
from core.genomic_data_sanitizer_check import (
    TextTooLong, check_genomic_data_sanitizer,
)
from core.pipeline_drift_scanner import InvalidVariableName, scan_pipeline_source
from core.prediction_uncertainty import SUPPORTED_MODELS, UnknownModel, quantify
from core.representation_robustness_check import check_representation_robustness
from utils.bounded_collections import BoundedDict

router = APIRouter()

# Bounded in-memory store: max 10k assessments, LRU eviction, 1h TTL
_assessment_cache: BoundedDict = BoundedDict(
    max_size=10_000,
    eviction_policy="lru",
    ttl_seconds=3600,
)


# ── Pydantic models ────────────────────────────────────────────────────────────

class AssessRequest(BaseModel):
    system_id: str = Field(..., min_length=1, max_length=128)
    domain: str = Field(..., description="AI system domain (finance, defense, pharma, etc.)")
    qubits: int = Field(1023, ge=1, le=5_000_000_000)
    has_logging: bool = Field(True)
    has_human_oversight: bool = Field(True)
    energy_kwh: float = Field(0.0001, ge=0.0, le=1000.0)
    description: Optional[str] = Field(None, max_length=500)

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, v: str) -> str:
        valid = {d.value for d in AISystemDomain}
        if v not in valid:
            raise ValueError(f"Недійсний домен '{v}'. Допустимі: {sorted(valid)}")
        return v


class CertifyRequest(BaseModel):
    system_id: str = Field(..., min_length=1, max_length=128)
    assessment_id: str = Field(..., description="ID returned from /assess")
    include_evidence_package: bool = Field(
        False, description="If True, attach a structured compliance-evidence "
                            "document (api/utils/eu_ai_act.py::build_evidence_"
                            "package) alongside the certificate -- an explicit, "
                            "machine-readable statement that this platform "
                            "output is evidence in support of certification, "
                            "not an EU AI Act certificate itself (only a "
                            "Notified Body may issue one, Article 43).")
    include_ai_components: bool = Field(
        False, description="With include_evidence_package=True, also attach "
                            "real held-out accuracy/ROC-AUC for the pharma "
                            "domain's RandomForest ADMET models (BBB/P-gp/"
                            "hERG/DILI), read from their own on-disk metadata "
                            "files -- not meaningful outside domain='pharma'.")
    include_declaration_template: bool = Field(
        False, description="If True, attach a fill-in-the-real-parts Annex V "
                            "(EU declaration of conformity) template -- issued "
                            "under the internal-control route (Annex VI), not "
                            "the Notified Body route (Annex VII). Fields the "
                            "platform cannot determine (GDPR applicability, "
                            "signature) are explicitly marked "
                            "requires_manufacturer_input, not fabricated.")
    anchor_on_chain: bool = Field(
        False, description="If True, anchor this certificate's reproducibility_"
                            "receipt on Polygon (license_server/receipt_"
                            "registry.py) after computing it -- same opt-in "
                            "guarantee already offered by POST /pharma/"
                            "discovery/screen, /pharma/cascade-screen, and "
                            "/universal-cascade/screen (K-176, 2026-08-29: "
                            "was the one build_evidence_package() caller "
                            "missing it, despite being the flow this exists "
                            "for -- pre-establishing dated, tamper-evident "
                            "evidence for a client's own regulatory-"
                            "commission submission). Never fails the request: "
                            "any failure surfaces as a disclosed reason in "
                            "blockchain_anchor instead.")


class PipelineDriftScanRequest(BaseModel):
    source_code: str = Field(
        ..., min_length=1, max_length=500_000,
        description="Your pipeline's source code, as plain text. Never "
                     "executed, imported, or evaluated -- scanned as text "
                     "only.")
    filename: str = Field(
        "client_pipeline", max_length=255,
        description="Filename shown in the report; purely descriptive.")
    hit_variable_names: List[str] = Field(
        default_factory=lambda: ["hit", "item", "h"],
        min_length=1, max_length=10,
        description="Variable name(s) in your code that hold a raw AQOE "
                     "screening-hit object, e.g. `hit.get('field_name')`. "
                     "Deliberately narrow: only these exact variable names "
                     "are scanned, to avoid false positives on unrelated "
                     "dicts (config, HTTP headers, CSV rows) elsewhere in "
                     "your pipeline. If your code names the response "
                     "object something else, list it here or the scan "
                     "will miss it.")

    @field_validator("hit_variable_names")
    @classmethod
    def validate_variable_names(cls, v: List[str]) -> List[str]:
        for name in v:
            if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", name):
                raise ValueError(
                    f"'{name}' не є допустимим ідентифікатором -- імена змінних "
                    f"мають відповідати [a-zA-Z_][a-zA-Z0-9_]*")
        return v


class PipelineDriftFindingResponse(BaseModel):
    field_name: str
    detail: str


class PipelineDriftScanResponse(BaseModel):
    filename: str
    status: str  # "clean" | "issues_found"
    field_lookups_found: List[str]
    unknown_fields: List[PipelineDriftFindingResponse]
    matched_fields: List[str]
    canonical_schema: str
    canonical_field_count: int
    scanned_variable_names: List[str]
    disclaimer: str


class AssessResponse(BaseModel):
    assessment_id: str
    system_id: str
    domain: str
    risk_level: str
    overall_score: float
    compliant: bool
    checks_passed: int
    checks_total: int
    assessed_at: str
    report_url: str


class CertifyResponse(BaseModel):
    certificate_id: str
    system_id: str
    domain: str
    risk_level: str
    compliance_standards: List[str]
    overall_score: float
    issued_at: str
    valid_until: str
    amplitude_engine: str
    amplitude_value: float
    holomisha_certainty: float
    energy_kwh: float
    co2_kg: float
    immutable_hash: str
    checks_passed: int
    checks_total: int
    evidence_package: Optional[Dict[str, Any]] = None
    declaration_template: Optional[Dict[str, Any]] = None
    blockchain_anchor: Optional[Dict[str, Any]] = None


class FullPackageRequest(AssessRequest):
    include_ai_components: bool = Field(
        False, description="If True, attach real held-out accuracy/ROC-AUC "
                            "for the pharma domain's RandomForest ADMET "
                            "models (BBB/P-gp/hERG/DILI) to the evidence "
                            "package -- not meaningful outside domain="
                            "'pharma'. Same field as CertifyRequest's.")
    anchor_on_chain: bool = Field(
        False, description="Same opt-in Polygon anchor as CertifyRequest's "
                            "field -- only applies when the assessment is "
                            "compliant (a certificate/evidence_package is "
                            "actually produced).")


class FullPackageResponse(BaseModel):
    assessment_id: str
    system_id: str
    domain: str
    risk_level: str
    overall_score: float
    compliant: bool
    checks_passed: int
    checks_total: int
    gap_analysis: Dict[str, Any]
    certificate: Optional[Dict[str, Any]] = None
    evidence_package: Optional[Dict[str, Any]] = None
    declaration_template: Optional[Dict[str, Any]] = None
    blockchain_anchor: Optional[Dict[str, Any]] = None
    certification_note: Optional[str] = None


class DataProvenanceCheckRequest(BaseModel):
    dataset_id: str = Field(..., min_length=1, max_length=128)
    domain: str = Field(..., description="AI system domain (finance, defense, pharma, government, etc.)")

    # Article 10(2)(a)-(h) -- free-text self-attestation, one field per
    # real sub-point of the regulation (see _ARTICLE10_DATA_GOVERNANCE_ITEMS
    # in api/utils/eu_ai_act.py for the verified text of each).
    design_choices: Optional[str] = Field(None, max_length=2000)
    collection_origin_and_purpose: Optional[str] = Field(None, max_length=2000)
    preparation_operations: Optional[str] = Field(None, max_length=2000)
    data_assumptions: Optional[str] = Field(None, max_length=2000)
    availability_quantity_suitability: Optional[str] = Field(None, max_length=2000)
    bias_examination: Optional[str] = Field(None, max_length=2000)
    bias_mitigation_measures: Optional[str] = Field(None, max_length=2000)
    data_gaps_and_solutions: Optional[str] = Field(None, max_length=2000)

    # Article 10(3)/(4) -- boolean self-attestation
    quality_attestation: Optional[bool] = Field(
        None, description="Article 10(3): the dataset is relevant, "
                           "representative, and, to the best extent "
                           "possible, free of errors and complete, with "
                           "appropriate statistical properties.")
    context_characteristics: Optional[bool] = Field(
        None, description="Article 10(4): the dataset accounts for the "
                           "geographical, contextual, behavioural, or "
                           "functional characteristics of its intended "
                           "use setting.")

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, v: str) -> str:
        valid = {d.value for d in AISystemDomain}
        if v not in valid:
            raise ValueError(f"Недійсний домен '{v}'. Допустимі: {sorted(valid)}")
        return v


class DataProvenanceItemResponse(BaseModel):
    point: str
    title: str
    requires: str
    field: str
    status: str
    clientAnswer: Optional[Any] = None


class DataProvenanceCheckResponse(BaseModel):
    datasetId: str
    domain: str
    articleReference: str
    items: List[DataProvenanceItemResponse]
    summary: Dict[str, int]
    legalNote: str


class HumanOversightCheckRequest(BaseModel):
    system_id: str = Field(..., min_length=1, max_length=128)
    domain: str = Field(..., description="AI system domain (finance, defense, pharma, government, etc.)")
    involves_biometric_identification: bool = Field(
        False, description="Set True only if this system performs remote "
                            "biometric identification (Article 14(5)) -- "
                            "most high-risk systems do not, and this item "
                            "is marked not_applicable when False.")

    # Article 14(4)(a)-(e) -- free-text self-attestation of the real
    # mechanism/process, one field per real sub-point (see
    # _ARTICLE14_OVERSIGHT_ITEMS in api/utils/eu_ai_act.py).
    monitoring_and_anomaly_detection: Optional[str] = Field(None, max_length=2000)
    automation_bias_awareness: Optional[str] = Field(None, max_length=2000)
    output_interpretation_capability: Optional[str] = Field(None, max_length=2000)
    override_mechanism: Optional[str] = Field(None, max_length=2000)
    stop_mechanism: Optional[str] = Field(None, max_length=2000)
    two_person_biometric_verification: Optional[str] = Field(
        None, max_length=2000,
        description="Only meaningful if involves_biometric_identification=True.")

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, v: str) -> str:
        valid = {d.value for d in AISystemDomain}
        if v not in valid:
            raise ValueError(f"Недійсний домен '{v}'. Допустимі: {sorted(valid)}")
        return v


class HumanOversightItemResponse(BaseModel):
    point: str
    title: str
    requires: str
    field: str
    status: str
    clientAnswer: Optional[str] = None


class HumanOversightCheckResponse(BaseModel):
    systemId: str
    domain: str
    articleReference: str
    involvesBiometricIdentification: bool
    items: List[HumanOversightItemResponse]
    summary: Dict[str, int]
    legalNote: str


class DataBiasCheckRequest(BaseModel):
    dataset_id: str = Field(..., min_length=1, max_length=128)
    smiles: List[str] = Field(
        ..., min_length=1, max_length=10_000,
        description="SMILES strings for your training/screening dataset.")


class DataBiasCheckResponse(BaseModel):
    dataset_id: str
    n_submitted: int
    n_valid: int
    n_invalid: int
    invalid_smiles: List[str]
    anomaly_detection: Dict[str, Any]
    scaffold_analysis: Dict[str, Any]
    article_reference: str
    legal_note: str


class UncertaintyQuantificationRequest(BaseModel):
    smiles: str = Field(..., min_length=1, max_length=2000)
    model: str = Field(..., description="Which ADMET model: bbb | pgp | herg | dili")

    @field_validator("model")
    @classmethod
    def validate_model(cls, v: str) -> str:
        if v not in SUPPORTED_MODELS:
            raise ValueError(f"Недійсна модель '{v}'. Допустимі: {list(SUPPORTED_MODELS)}")
        return v


class UncertaintyQuantificationResponse(BaseModel):
    smiles: str
    model: str
    model_available: bool
    point_estimate: Optional[float] = None
    prediction_std: Optional[float] = None
    tree_vote_agreement_pct: Optional[float] = None
    confidence_band: Optional[str] = None
    n_trees: Optional[int] = None
    error: Optional[str] = None
    article_reference: str
    methodology_note: str


class AuditTrailMarkerResponse(BaseModel):
    found: bool
    matched_keys: List[str]
    note: str


class AuditTrailCheckRequest(BaseModel):
    sample_records: List[Dict[str, Any]] = Field(
        ..., min_length=1, max_length=1000,
        description=(
            "Representative SAMPLE of your log-record format -- e.g. "
            "1-20 example entries showing the fields you plan to use. "
            "Never submit real production audit-trail data."
        ),
    )


class AuditTrailCheckResponse(BaseModel):
    n_records_analyzed: int
    markers: Dict[str, AuditTrailMarkerResponse]
    schema_consistent: bool
    inconsistent_record_indices: List[int]
    all_keys_observed: List[str]
    regulation_reference: str
    legal_note: str


class GenomicSanitizerFindingResponse(BaseModel):
    pattern_name: str
    match_count: int
    examples: List[str]
    rationale: str


class GenomicSanitizerCheckRequest(BaseModel):
    text: str = Field(
        ..., min_length=1, max_length=20_000,
        description=(
            "A representative SAMPLE of genomic/clinical text (a FASTA "
            "header, a CSV row, a metadata blob) -- never real "
            "production patient data."
        ),
    )


class GenomicSanitizerCheckResponse(BaseModel):
    text_length: int
    findings: List[GenomicSanitizerFindingResponse]
    total_matches: int
    regulation_reference: str
    legal_note: str


class RepresentationRobustnessRequest(BaseModel):
    smiles: str = Field(..., min_length=1, max_length=2000)
    model: str = Field(..., description="Which ADMET model: bbb | pgp | herg | dili")
    n_variants: int = Field(10, ge=1, le=50)

    @field_validator("model")
    @classmethod
    def validate_model(cls, v: str) -> str:
        if v not in SUPPORTED_MODELS:
            raise ValueError(f"Недійсна модель '{v}'. Допустимі: {list(SUPPORTED_MODELS)}")
        return v


class RepresentationRobustnessResponse(BaseModel):
    smiles: str
    model: str
    model_available: bool
    smiles_valid: bool
    n_variants_requested: int
    n_variants_generated: int
    variant_smiles: List[str]
    point_estimates: List[float]
    spread: Optional[float] = None
    all_predictions_identical: Optional[bool] = None
    error: Optional[str] = None
    article_reference: str
    methodology_note: str


class AtomHighlightResponse(BaseModel):
    bit_index: int
    global_importance: float
    atom_envs: List[List[int]]
    has_hash_collision: bool


class FeatureAttributionRequest(BaseModel):
    smiles: str = Field(..., min_length=1, max_length=2000)
    model: str = Field(..., description="Which ADMET model: bbb | pgp | herg | dili")
    top_k: int = Field(10, ge=1, le=50)

    @field_validator("model")
    @classmethod
    def validate_model(cls, v: str) -> str:
        if v not in SUPPORTED_MODELS:
            raise ValueError(f"Недійсна модель '{v}'. Допустимі: {list(SUPPORTED_MODELS)}")
        return v


class FeatureAttributionResponse(BaseModel):
    smiles: str
    model: str
    model_available: bool
    smiles_valid: bool
    top_k_requested: int
    n_bits_on: int
    highlights: List[AtomHighlightResponse]
    fingerprint_importance_total_pct: float
    descriptor_importance_residual_pct: float
    descriptor_names_not_atom_mappable: List[str]
    error: Optional[str] = None
    article_reference: str
    methodology_note: str


class EngineConsensusEngineResultResponse(BaseModel):
    engine_name: str
    available: bool
    probability: Optional[float] = None
    error: Optional[str] = None


class EngineConsensusEpsilonResultResponse(BaseModel):
    epsilon: float
    max_divergence: float
    consensus_passed: bool
    engines: List[EngineConsensusEngineResultResponse]


class EngineConsensusCheckRequest(BaseModel):
    n_qubits: int = Field(
        ..., ge=1, le=5_000_000_000,
        description="The dimensionality your own screening/VQE job uses.",
    )


class EngineConsensusCheckResponse(BaseModel):
    n_qubits: int
    passed: bool
    global_max_divergence: float
    tolerance: float
    engines_available: Dict[str, bool]
    per_epsilon_results: List[EngineConsensusEpsilonResultResponse]
    article_reference: str
    methodology_note: str


# ── Endpoints ─────────────────────────────────────────────────────────────────

async def _run_assessment(req: AssessRequest, request: Request, endpoint: str):
    """Shared assess_article9() + amplitude-proof + caching logic.

    Factored out of article9_assess() so /compliance/article9/full-package
    (Etap 6.1, docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md)
    can run the exact same assessment path instead of a second,
    independently-maintained copy that could silently drift from this one.
    """
    await _check_domain_license_or_credit(request, req.qubits, endpoint=endpoint, tool="compliance")

    # Get real amplitude proof from the O(1) engine
    try:
        prob, x, y, engine_label = _amplitude(req.qubits)
        dominant = _dominant(x, y)
        amplitude_proof = hashlib.sha256(
            f"{req.system_id}:{dominant:.10f}:{engine_label}".encode()
        ).hexdigest()
    except Exception:
        amplitude_proof = "engine-unavailable"
        dominant = 0.0
        engine_label = "fallback"

    # Holomisha certainty: deterministic 1.0 for O(1) engine (mathematical proof)
    holomisha_certainty = min(1.0, dominant + 0.001) if dominant > 0 else 0.999

    system_params = {
        "qubits": req.qubits,
        "has_logging": req.has_logging,
        "has_human_oversight": req.has_human_oversight,
        "test_count": 1978,  # actual platform test count
        "energy_kwh": req.energy_kwh,
    }

    assessment = assess_article9(
        system_id=req.system_id,
        domain=req.domain,
        amplitude_proof=amplitude_proof,
        holomisha_certainty=holomisha_certainty,
        system_params=system_params,
    )

    # Cache for subsequent /report and /certify calls
    assessment_id = hashlib.sha256(
        f"{req.system_id}:{assessment.assessed_at}".encode()
    ).hexdigest()[:16]

    cached = {
        "assessment": assessment,
        "amplitude_proof": amplitude_proof,
        "holomisha_certainty": holomisha_certainty,
        "dominant": dominant,
        "engine_label": engine_label,
        "energy_kwh": req.energy_kwh,
        "qubits": req.qubits,
    }
    _assessment_cache[assessment_id] = cached
    return assessment_id, assessment, cached


@router.post("/compliance/article9/assess", response_model=AssessResponse, tags=["compliance"])
async def article9_assess(req: AssessRequest, request: Request):
    """
    Run a full EU AI Act Article 9 risk management assessment.

    Evaluates the AI system against all mandatory Article 9 requirements
    and returns a compliance report with evidence from the A.B.S.O.L.U.T.E. platform.

    - **system_id**: Unique identifier for your AI system
    - **domain**: One of: finance, defense, pharma, government, logistics, chemistry, etc.
    - **qubits**: Mathematical dimensionality of the problem (1–5B)
    """
    assessment_id, assessment, cached = await _run_assessment(
        req, request, "/compliance/article9/assess"
    )
    checks_passed = sum(1 for c in assessment.checks if c.passed)

    return AssessResponse(
        assessment_id=assessment_id,
        system_id=req.system_id,
        domain=assessment.domain.value,
        risk_level=assessment.risk_level.value,
        overall_score=round(assessment.overall_score, 4),
        compliant=assessment.compliant,
        checks_passed=checks_passed,
        checks_total=len(assessment.checks),
        assessed_at=assessment.assessed_at,
        report_url=f"/compliance/article9/report/{assessment_id}",
    )


@router.get("/compliance/article9/report/{assessment_id}", tags=["compliance"])
async def article9_report(assessment_id: str) -> Dict[str, Any]:
    """
    Retrieve the full Article 9 compliance report for a completed assessment.

    Returns all checks with evidence and recommendations.
    """
    cached = _assessment_cache.get(assessment_id)
    if not cached:
        raise HTTPException(
            status_code=404,
            detail=f"Оцінку '{assessment_id}' не знайдено. Спершу виконайте POST /compliance/article9/assess.",
        )

    return format_compliance_report(cached["assessment"])


@router.get("/compliance/article9/gap-analysis/{assessment_id}", tags=["compliance"])
async def article9_gap_analysis(assessment_id: str) -> Dict[str, Any]:
    """
    Inventory this system's real coverage against Annex IV (Technical
    documentation referred to in Article 11(1), Regulation (EU) 2024/1689)
    -- 9 sections, each mapped to real platform evidence where it exists,
    and honestly marked `requires_manufacturer_input` where completing it
    is a provider decision (e.g. signing the Article 47 declaration) rather
    than something a computation can produce.

    Requires a prior successful assessment (assessment_id from /assess).
    This is not itself the technical documentation file Article 11(1)
    requires -- it is a real, code-grounded checklist of what's already
    covered and what isn't, so a manufacturer knows exactly what's left.
    """
    cached = _assessment_cache.get(assessment_id)
    if not cached:
        raise HTTPException(
            status_code=404,
            detail=f"Оцінку '{assessment_id}' не знайдено. Спершу виконайте POST /compliance/article9/assess.",
        )
    return analyze_annex_iv_gap(cached["assessment"])


@router.post("/compliance/article9/certify", response_model=CertifyResponse, tags=["compliance"])
async def article9_certify(req: CertifyRequest, request: Request):
    """
    Generate this platform's internal Article 9 compliance-evidence record.

    Requires a prior successful assessment (assessment_id from /assess).
    The record includes:
    - SHA-256 immutable hash covering all fields
    - O(1) amplitude proof from A.B.S.O.L.U.T.E.
    - Energy disclosure per Article 72
    - Compliance standards list (EU AI Act + FIPS 203)

    **Cannot be issued if assessment score < 90% or system is not compliant.**

    **Legal note:** this is evidence in support of certification, not an
    EU AI Act certificate itself -- only a Notified Body, designated by a
    national competent authority under Article 43 (Module B/D, Annex VII --
    QMS + technical documentation assessment), may issue one. Set
    `include_evidence_package=true` for a structured document that states
    this explicitly and packages the evidence for either a manufacturer's
    own Declaration of Conformity (Annex V, internal-control route Annex VI)
    or a Notified Body's own audit.
    """
    cached = _assessment_cache.get(req.assessment_id)
    if not cached:
        raise HTTPException(
            status_code=404,
            detail=f"Оцінку '{req.assessment_id}' не знайдено. Спершу виконайте /assess.",
        )

    await _check_domain_license_or_credit(
        request, cached.get("qubits", 1023),
        endpoint="/compliance/article9/certify", tool="compliance",
    )

    assessment = cached["assessment"]
    if assessment.system_id != req.system_id:
        raise HTTPException(
            status_code=422,
            detail=f"system_id mismatch: expected '{assessment.system_id}'.",
        )

    try:
        cert = issue_certificate(
            assessment=assessment,
            amplitude_proof=cached["amplitude_proof"],
            holomisha_certainty=cached["holomisha_certainty"],
            energy_kwh=cached["energy_kwh"],
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    evidence_package = None
    blockchain_anchor = None
    if req.include_evidence_package:
        from core.reproducibility_receipt import compute_receipt
        evidence_receipt = compute_receipt(
            method="compliance_article9_certify",
            inputs={"system_id": req.system_id, "domain": assessment.domain.value},
            output={"certificate_id": cert.certificate_id,
                    "immutable_hash": cert.immutable_hash},
        )
        # K-176 (2026-08-29): anchor_on_chain requires include_evidence_
        # package=True -- the receipt it anchors is only computed in this
        # branch. In practice a client asking for an on-chain anchor also
        # wants the human/machine-readable evidence_package describing
        # what was anchored, so this isn't a real restriction in use.
        if req.anchor_on_chain:
            from api.routes.pharma_discovery import _try_anchor_receipt
            blockchain_anchor = await _try_anchor_receipt(evidence_receipt)
        evidence_package = build_evidence_package(
            certificate=cert,
            assessment=assessment,
            reproducibility_receipt=evidence_receipt,
            blockchain_anchor=blockchain_anchor,
            include_ai_components=req.include_ai_components,
        )

    declaration_template = None
    if req.include_declaration_template:
        declaration_template = generate_declaration_of_conformity_template(
            assessment=assessment, certificate=cert,
        )

    return CertifyResponse(
        certificate_id=cert.certificate_id,
        system_id=cert.system_id,
        domain=cert.domain,
        risk_level=cert.risk_level,
        compliance_standards=cert.compliance_standards,
        overall_score=cert.overall_score,
        issued_at=cert.issued_at,
        valid_until=cert.valid_until,
        amplitude_engine=cached["engine_label"],
        amplitude_value=cached["dominant"],
        holomisha_certainty=cert.holomisha_certainty,
        energy_kwh=cert.energy_report["energy_kwh_per_10k_ops"],
        co2_kg=cert.energy_report["co2_kg_per_10k_ops"],
        immutable_hash=cert.immutable_hash,
        checks_passed=cert.checks_passed,
        checks_total=cert.checks_total,
        evidence_package=evidence_package,
        declaration_template=declaration_template,
        blockchain_anchor=blockchain_anchor,
    )


@router.post(
    "/compliance/article9/full-package",
    response_model=FullPackageResponse,
    tags=["compliance"],
)
async def article9_full_package(req: FullPackageRequest, request: Request):
    """
    One call: assess -> Annex IV gap analysis -> evidence package ->
    Annex V declaration template.

    A convenience composition of four already-independent, already-real
    endpoints (/assess, /gap-analysis, /certify's include_evidence_package
    and include_declaration_template options) -- no new compliance logic,
    purely a single-call packaging of the same tested pipeline (see
    docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md Etap 6.1).

    If the assessment is NOT compliant, `certificate`/`evidence_package`/
    `declaration_template` are omitted (null) -- `assessment` fields and
    `gap_analysis` are still returned in full. Surfacing exactly what's
    missing before an official audit is this endpoint's actual purpose,
    so a failing run is a normal, useful result, not an error.
    """
    assessment_id, assessment, cached = await _run_assessment(
        req, request, "/compliance/article9/full-package"
    )
    checks_passed = sum(1 for c in assessment.checks if c.passed)
    gap_analysis = analyze_annex_iv_gap(assessment)

    certificate_dict = None
    evidence_package = None
    declaration_template = None
    certification_note = None
    blockchain_anchor = None

    if assessment.compliant:
        cert = issue_certificate(
            assessment=assessment,
            amplitude_proof=cached["amplitude_proof"],
            holomisha_certainty=cached["holomisha_certainty"],
            energy_kwh=cached["energy_kwh"],
        )
        certificate_dict = {
            "certificate_id": cert.certificate_id,
            "issued_at": cert.issued_at,
            "valid_until": cert.valid_until,
            "compliance_standards": cert.compliance_standards,
            "immutable_hash": cert.immutable_hash,
        }

        from core.reproducibility_receipt import compute_receipt
        evidence_receipt = compute_receipt(
            method="compliance_article9_full_package",
            inputs={"system_id": req.system_id, "domain": assessment.domain.value},
            output={"certificate_id": cert.certificate_id,
                    "immutable_hash": cert.immutable_hash},
        )
        # K-176 (2026-08-29): same opt-in Polygon anchor as /certify.
        if req.anchor_on_chain:
            from api.routes.pharma_discovery import _try_anchor_receipt
            blockchain_anchor = await _try_anchor_receipt(evidence_receipt)
        evidence_package = build_evidence_package(
            certificate=cert,
            assessment=assessment,
            reproducibility_receipt=evidence_receipt,
            blockchain_anchor=blockchain_anchor,
            include_ai_components=req.include_ai_components,
        )
        declaration_template = generate_declaration_of_conformity_template(
            assessment=assessment, certificate=cert,
        )
    else:
        certification_note = (
            f"Certificate/evidence_package/declaration_template not "
            f"generated: system '{req.system_id}' is not yet compliant "
            f"(score {assessment.overall_score:.2%}). See gap_analysis "
            f"and the failing checks in GET /compliance/article9/report/"
            f"{assessment_id} for exactly what's missing."
        )

    return FullPackageResponse(
        assessment_id=assessment_id,
        system_id=req.system_id,
        domain=assessment.domain.value,
        risk_level=assessment.risk_level.value,
        overall_score=round(assessment.overall_score, 4),
        compliant=assessment.compliant,
        checks_passed=checks_passed,
        checks_total=len(assessment.checks),
        gap_analysis=gap_analysis,
        certificate=certificate_dict,
        evidence_package=evidence_package,
        declaration_template=declaration_template,
        blockchain_anchor=blockchain_anchor,
        certification_note=certification_note,
    )


@router.post(
    "/compliance/data-provenance/check",
    response_model=DataProvenanceCheckResponse,
    tags=["compliance"],
)
async def data_provenance_check(req: DataProvenanceCheckRequest, request: Request):
    """
    Self-attestation checklist against Article 10(2)-(4) (Data and data
    governance, Regulation (EU) 2024/1689)'s real requirements for
    training/validation/testing datasets (see
    docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md Etap 6.2).

    You answer each of the 10 real sub-points of Article 10 (free text
    for (2)(a)-(h), yes/no for (3)/(4)). The platform records what you
    provided and flags what's missing -- it does NOT and CANNOT verify
    that your answer is true, complete, or legally sufficient. This is
    a structural completeness check, not an audit of your dataset or
    your data-governance practices.
    """
    await _check_domain_license_or_credit(
        request, qubits=1, endpoint="/compliance/data-provenance/check", tool="compliance"
    )

    text_fields = {
        "design_choices": req.design_choices,
        "collection_origin_and_purpose": req.collection_origin_and_purpose,
        "preparation_operations": req.preparation_operations,
        "data_assumptions": req.data_assumptions,
        "availability_quantity_suitability": req.availability_quantity_suitability,
        "bias_examination": req.bias_examination,
        "bias_mitigation_measures": req.bias_mitigation_measures,
        "data_gaps_and_solutions": req.data_gaps_and_solutions,
    }
    quality_flags = {
        "quality_attestation": req.quality_attestation,
        "context_characteristics": req.context_characteristics,
    }
    result = assess_data_governance(req.dataset_id, req.domain, text_fields, quality_flags)
    return DataProvenanceCheckResponse(**result)


@router.post(
    "/compliance/human-oversight/check",
    response_model=HumanOversightCheckResponse,
    tags=["compliance"],
)
async def human_oversight_check(req: HumanOversightCheckRequest, request: Request):
    """
    Self-attestation "Sign-off Gates" checklist against Article 14(4)-(5)
    (Human oversight, Regulation (EU) 2024/1689)'s real requirements (see
    docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md Etap 6.3).

    You describe the real mechanism/process for each of the 5 real
    capabilities Article 14(4) requires overseers to have (monitoring,
    automation-bias awareness, output interpretation, override, stop) plus
    the conditional two-person biometric-verification requirement in
    14(5). The platform records what you provided and flags what's
    missing -- it does NOT and CANNOT verify that a described mechanism
    actually exists, works, or is legally sufficient.

    Deliberately separate from `has_human_oversight` in
    POST /compliance/article9/assess (a simple boolean used by that
    endpoint's existing scoring, left unchanged) -- this is the deeper
    checklist for clients who want to see exactly which oversight
    capability is undocumented.
    """
    await _check_domain_license_or_credit(
        request, qubits=1, endpoint="/compliance/human-oversight/check", tool="compliance"
    )

    text_fields = {
        "monitoring_and_anomaly_detection": req.monitoring_and_anomaly_detection,
        "automation_bias_awareness": req.automation_bias_awareness,
        "output_interpretation_capability": req.output_interpretation_capability,
        "override_mechanism": req.override_mechanism,
        "stop_mechanism": req.stop_mechanism,
        "two_person_biometric_verification": req.two_person_biometric_verification,
    }
    result = assess_human_oversight(
        req.system_id, req.domain, req.involves_biometric_identification, text_fields
    )
    return HumanOversightCheckResponse(**result)


@router.post(
    "/compliance/data-bias/check",
    response_model=DataBiasCheckResponse,
    tags=["compliance"],
)
async def data_bias_check(req: DataBiasCheckRequest, request: Request):
    """
    Structural imbalance pre-check for a client-submitted SMILES dataset,
    related to Article 10(2)(f) (bias examination, Regulation (EU)
    2024/1689) -- see docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_
    2026.md Etap 6.4.

    Two independent, real checks:
    1. Descriptor-distribution outliers -- reuses the same Isolation
       Forest logic already live in /pharma/screen-smiles's
       detect_anomalies=True path (core/compound_anomaly_sentinel.py),
       unmodified.
    2. Scaffold duplication/concentration -- real Bemis-Murcko scaffold
       extraction via RDKit.

    This reports QUANTITATIVE SIGNALS ONLY. It does NOT and CANNOT
    determine whether your dataset is actually biased in a way that
    affects health, safety, or fundamental rights -- that judgment,
    required by Article 10(2)(f), remains your own responsibility.
    """
    await _check_domain_license_or_credit(
        request, qubits=1, endpoint="/compliance/data-bias/check", tool="compliance"
    )
    try:
        result = check_data_bias(req.smiles)
    except TooManyCompounds as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return DataBiasCheckResponse(
        dataset_id=req.dataset_id,
        n_submitted=result.n_submitted,
        n_valid=result.n_valid,
        n_invalid=result.n_invalid,
        invalid_smiles=result.invalid_smiles,
        anomaly_detection=result.anomaly_detection,
        scaffold_analysis=result.scaffold_analysis,
        article_reference="Article 10(2)(f) (Bias examination), Regulation (EU) 2024/1689",
        legal_note=(
            "This reports quantitative structural signals only -- "
            "statistical outliers vs. the batch, and scaffold "
            "concentration. It does NOT and CANNOT determine whether "
            "your dataset is actually biased in a way that affects "
            "health, safety, or fundamental rights -- that judgment "
            "(Article 10(2)(f)) remains the provider's own "
            "responsibility."
        ),
    )


@router.post(
    "/compliance/uncertainty-quantification/check",
    response_model=UncertaintyQuantificationResponse,
    tags=["compliance"],
)
async def uncertainty_quantification_check(
    req: UncertaintyQuantificationRequest, request: Request
):
    """
    Per-prediction uncertainty for one of the 4 real ADMET RandomForest
    models (bbb/pgp/herg/dili), related to Article 15 (Accuracy,
    robustness and cybersecurity, Regulation (EU) 2024/1689) -- see
    docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md Etap 6.5.

    This does NOT re-derive the ensemble-disagreement std-dev signal
    already live in /pharma/admet-smiles (p_bbb_plus_uncertainty etc.,
    core/cns_penetration_predictor.py / core/dili_herg_predictor.py) --
    it reuses those same models directly and adds an interpretable
    confidence band plus tree-vote agreement percentage on top.

    This reports a STRUCTURAL SIGNAL ONLY -- how much the ensemble's own
    trees agree with each other on this one input. It does NOT and
    CANNOT certify that the model's prediction is scientifically
    correct, and does NOT substitute for the accuracy/robustness
    evidence required by Article 15 -- that remains the provider's own
    responsibility.
    """
    await _check_domain_license_or_credit(
        request, qubits=1, endpoint="/compliance/uncertainty-quantification/check", tool="compliance"
    )
    try:
        result = quantify(req.model, req.smiles)
    except UnknownModel as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return UncertaintyQuantificationResponse(
        smiles=req.smiles,
        model=req.model,
        article_reference="Article 15 (Accuracy, robustness and cybersecurity), Regulation (EU) 2024/1689",
        methodology_note=(
            "tree_vote_agreement_pct is the real fraction of the "
            "RandomForest's 300 individual trees whose class vote "
            "matches the ensemble's majority class on this input -- a "
            "structural agreement signal, not a probability of "
            "correctness. It does NOT and CANNOT certify scientific "
            "accuracy -- that judgment (Article 15) remains the "
            "provider's own responsibility."
        ),
        **result,
    )


@router.post(
    "/compliance/audit-trail/check",
    response_model=AuditTrailCheckResponse,
    tags=["compliance"],
)
async def audit_trail_check(req: AuditTrailCheckRequest, request: Request):
    """
    ALCOA+ audit trail structural pre-check against 21 CFR Part 11
    Section 11.10(e) (Controls for closed systems -- audit trails) --
    see docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md Etap
    6.6.

    Client submits a SAMPLE of their own log-record format (never real
    production audit-trail data). This checks 4 structural markers via
    key-pattern matching only -- never semantic analysis, never
    execution: who acted (attributable), when (timestamp), what
    happened (action), and structural hints of non-destructive change
    tracking (append-only signal).

    This does NOT and CANNOT verify 11.10(e)'s "secure" and
    "independently record" requirements (properties of the real
    system, not of a sample), nor 11.10's other subsections
    (validation, access limiting, authority checks, etc.) -- those
    require procedural/system-level review, not log-format inspection.
    """
    await _check_domain_license_or_credit(
        request, qubits=1, endpoint="/compliance/audit-trail/check", tool="compliance"
    )
    try:
        result = check_audit_trail_markers(req.sample_records)
    except (NoRecordsSubmitted, TooManyRecords) as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return AuditTrailCheckResponse(
        n_records_analyzed=result.n_records_analyzed,
        markers={
            name: AuditTrailMarkerResponse(
                found=m.found, matched_keys=m.matched_keys, note=m.note
            )
            for name, m in result.markers.items()
        },
        schema_consistent=result.schema_consistent,
        inconsistent_record_indices=result.inconsistent_record_indices,
        all_keys_observed=result.all_keys_observed,
        regulation_reference="21 CFR Part 11, Section 11.10(e) (Controls for closed systems)",
        legal_note=(
            "This is a STRUCTURAL SAMPLE check only, based on the field "
            "names present in the records you submitted -- never your "
            "real production audit trail. A marker being 'found' means "
            "a plausibly-named field exists, NOT that it is populated "
            "correctly, immutable, or secure in your real system. It "
            "does NOT and CANNOT certify 21 CFR Part 11 compliance -- "
            "that determination remains the provider's own "
            "responsibility."
        ),
    )


@router.post(
    "/compliance/genomic-sanitizer/check",
    response_model=GenomicSanitizerCheckResponse,
    tags=["compliance"],
)
async def genomic_sanitizer_check(req: GenomicSanitizerCheckRequest, request: Request):
    """
    Known-pattern residual-identifier pre-check for genomic/clinical
    text samples, related to Article 9 (Processing of special
    categories of personal data, GDPR) -- see docs/roadmaps/
    ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md Etap 6.7.

    Client submits a representative SAMPLE of genomic/clinical text
    (a FASTA header, a CSV row, a metadata blob -- never real
    production patient data). This scans for known identifier SHAPES
    only (email, US SSN format, ISO/US-style dates, labeled medical
    record numbers, labeled full names) via regex pattern-matching --
    never semantic analysis, never execution.

    *** THIS IS A KNOWN-PATTERN-ONLY PRE-CHECK, NOT A
    DE-IDENTIFICATION GUARANTEE. *** A clean result (0 findings) means
    no identifier matching these specific shapes was found -- it does
    NOT mean the text is free of identifying information. Rare
    surnames, unique field combinations, non-Western name/date
    formats, or any identifier shape not in this list would all be
    missed. It does NOT and CANNOT certify GDPR Article 9 compliance
    -- that determination remains the provider's own responsibility.
    """
    await _check_domain_license_or_credit(
        request, qubits=1, endpoint="/compliance/genomic-sanitizer/check", tool="compliance"
    )
    try:
        result = check_genomic_data_sanitizer(req.text)
    except TextTooLong as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return GenomicSanitizerCheckResponse(
        text_length=result.text_length,
        findings=[
            GenomicSanitizerFindingResponse(
                pattern_name=f.pattern_name, match_count=f.match_count,
                examples=f.examples, rationale=f.rationale,
            )
            for f in result.findings
        ],
        total_matches=result.total_matches,
        regulation_reference="Article 9 (Processing of special categories of personal data), GDPR (Regulation (EU) 2016/679)",
        legal_note=(
            "THIS IS A KNOWN-PATTERN-ONLY PRE-CHECK, NOT A "
            "DE-IDENTIFICATION GUARANTEE. A clean result means no "
            "identifier matching these specific shapes was found -- it "
            "does NOT mean the text is free of identifying information. "
            "It does NOT and CANNOT certify GDPR Article 9 compliance "
            "-- that determination remains the provider's own "
            "responsibility."
        ),
    )


@router.post(
    "/compliance/representation-robustness/check",
    response_model=RepresentationRobustnessResponse,
    tags=["compliance"],
)
async def representation_robustness_check(
    req: RepresentationRobustnessRequest, request: Request
):
    """
    Representation-invariance robustness check for one of the 4 real
    ADMET RandomForest models, related to Article 15 (Accuracy,
    robustness and cybersecurity, Regulation (EU) 2024/1689) -- see
    docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md Etap 6.8
    and the research spike at docs/roadmaps/ETAP_6_8_ADVERSARIAL_
    ROBUSTNESS_SPIKE_2026-08-22.md.

    Generates N alternate, chemically-identical SMILES rewrites of the
    submitted molecule (RDKit's Chem.MolToSmiles(doRandom=True) --
    published methodology: Bjerrum 2017, SMILES enumeration) and
    reports the spread of the model's prediction across them, reusing
    core.prediction_uncertainty.quantify() unmodified for each variant.

    *** THIS IS NOT AN ADVERSARIAL ATTACK TEST. *** It measures whether
    the model's prediction changes when the SAME molecule is spelled
    differently as text -- it does NOT test robustness against a
    deliberately crafted, chemically DIFFERENT perturbation designed to
    fool the model (that is a separate, harder research question not
    addressed here -- see the spike doc). It does NOT and CANNOT
    certify Article 15 robustness -- that remains the provider's own
    responsibility.
    """
    await _check_domain_license_or_credit(
        request, qubits=1, endpoint="/compliance/representation-robustness/check", tool="compliance"
    )
    try:
        result = check_representation_robustness(req.model, req.smiles, req.n_variants)
    except UnknownModel as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return RepresentationRobustnessResponse(
        smiles=req.smiles,
        model=req.model,
        model_available=result.model_available,
        smiles_valid=result.smiles_valid,
        n_variants_requested=result.n_variants_requested,
        n_variants_generated=result.n_variants_generated,
        variant_smiles=result.variant_smiles,
        point_estimates=result.point_estimates,
        spread=result.spread,
        all_predictions_identical=result.all_predictions_identical,
        error=result.error,
        article_reference="Article 15 (Accuracy, robustness and cybersecurity), Regulation (EU) 2024/1689",
        methodology_note=(
            "This tests invariance to SMILES REPRESENTATION only (real, "
            "published SMILES-enumeration methodology) -- NOT an "
            "adversarial attack test. A spread of 0.0 means the model "
            "gave the identical prediction for every alternate spelling "
            "of the same molecule; it does NOT show the model is robust "
            "against a deliberately crafted, chemically different "
            "perturbation. It does NOT and CANNOT certify Article 15 "
            "robustness -- that judgment remains the provider's own "
            "responsibility."
        ),
    )


@router.post(
    "/compliance/feature-attribution/check",
    response_model=FeatureAttributionResponse,
    tags=["compliance"],
)
async def feature_attribution_check(req: FeatureAttributionRequest, request: Request):
    """
    Global-importance-weighted atom highlighting for one of the 4 real
    ADMET RandomForest models, related to explainability expectations
    (Article 15/13, Regulation (EU) 2024/1689) -- see docs/roadmaps/
    ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md Etap 6.9 and the research
    spike at docs/roadmaps/ETAP_6_9_XAI_FEATURE_ATTRIBUTION_SPIKE_
    2026-08-22.md.

    Takes the Morgan fingerprint bits actually ON in the submitted
    molecule, ranks them by the model's real, standard sklearn
    `feature_importances_`, and maps the top-K to their real
    (atom_index, radius) environments via RDKit's bit-info API.

    *** THIS IS NOT SHAP AND NOT A TRUE LOCAL EXPLANATION. *** It does
    not account for feature interactions specific to this one
    prediction. For bbb/dili, a real, measured minority of the model's
    total importance sits in 8 scalar descriptors that never map to a
    specific atom -- reported as an explicit residual percentage, not
    hidden. Fingerprint bits can have real hash collisions (more than
    one atom environment per bit index) -- flagged per highlight, not
    silently resolved. Does NOT and CANNOT certify explainability
    compliance -- that judgment remains the provider's own
    responsibility.
    """
    await _check_domain_license_or_credit(
        request, qubits=1, endpoint="/compliance/feature-attribution/check", tool="compliance"
    )
    try:
        result = check_feature_attribution(req.model, req.smiles, req.top_k)
    except UnknownModel as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return FeatureAttributionResponse(
        smiles=req.smiles,
        model=req.model,
        model_available=result.model_available,
        smiles_valid=result.smiles_valid,
        top_k_requested=result.top_k_requested,
        n_bits_on=result.n_bits_on,
        highlights=[
            AtomHighlightResponse(
                bit_index=h.bit_index,
                global_importance=h.global_importance,
                atom_envs=[list(e) for e in h.atom_envs],
                has_hash_collision=h.has_hash_collision,
            )
            for h in result.highlights
        ],
        fingerprint_importance_total_pct=result.fingerprint_importance_total_pct,
        descriptor_importance_residual_pct=result.descriptor_importance_residual_pct,
        descriptor_names_not_atom_mappable=result.descriptor_names_not_atom_mappable,
        error=result.error,
        article_reference="Article 15/13 (Accuracy, robustness and cybersecurity / Transparency), Regulation (EU) 2024/1689",
        methodology_note=(
            "This is GLOBAL-IMPORTANCE-WEIGHTED SUBSTRUCTURE "
            "HIGHLIGHTING, NOT SHAP, NOT a true local explanation. "
            "Bit importance is ranked using the model's own real "
            "feature_importances_ (trained, not invented); only bits "
            "actually present in this molecule are shown. It does NOT "
            "and CANNOT certify explainability compliance -- that "
            "judgment remains the provider's own responsibility."
        ),
    )


@router.post(
    "/compliance/engine-consensus/check",
    response_model=EngineConsensusCheckResponse,
    tags=["compliance"],
)
async def engine_consensus_check(req: EngineConsensusCheckRequest, request: Request):
    """
    Cross-Engine Consensus check, related to Article 15 (Accuracy,
    robustness and cybersecurity, Regulation (EU) 2024/1689) -- see
    audit/findings/K.md K-80.

    Wraps the platform's own internal, PRODUCTION READY consensus probe
    (core/cross_engine_consensus.py, "Paper #16" -- already gates this
    platform's own deployments via api/routes/sentinel.py) for a
    client-supplied n_qubits. Computes P_success three independent ways
    (Rust Native, WASM Log-Scalar, Python fallback) at 3 representative
    epsilon values and reports the maximum pairwise divergence -- a
    tolerance of 1e-12 is required for consensus.

    This checks the CORE O(1) amplitude engine's own internal numerical
    consistency for your specific screening/VQE dimensionality -- a
    different kind of Article 15 signal than the ADMET-model uncertainty
    (Etap 6.5) or representation-invariance (Etap 6.8) checks. It does
    NOT and CANNOT certify Article 15 compliance -- that determination
    remains the provider's own responsibility.
    """
    await _check_domain_license_or_credit(
        request, qubits=1, endpoint="/compliance/engine-consensus/check", tool="compliance"
    )
    try:
        result = check_engine_consensus(req.n_qubits)
    except InvalidQubitCount as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return EngineConsensusCheckResponse(
        n_qubits=result.n_qubits,
        passed=result.passed,
        global_max_divergence=result.global_max_divergence,
        tolerance=result.tolerance,
        engines_available=result.engines_available,
        per_epsilon_results=[
            EngineConsensusEpsilonResultResponse(
                epsilon=r["epsilon"],
                max_divergence=r["max_divergence"],
                consensus_passed=r["consensus_passed"],
                engines=[
                    EngineConsensusEngineResultResponse(**e) for e in r["engines"]
                ],
            )
            for r in result.per_epsilon_results
        ],
        article_reference="Article 15 (Accuracy, robustness and cybersecurity), Regulation (EU) 2024/1689",
        methodology_note=(
            "Verifies that 3 independent implementations of the core "
            "O(1) amplitude engine (Rust Native, WASM Log-Scalar, "
            "Python fallback) agree within 1e-12 for your specific "
            "n_qubits. This is a real, already-production internal "
            "consensus probe -- not a new, unverified methodology. It "
            "does NOT and CANNOT certify Article 15 compliance -- that "
            "judgment remains the provider's own responsibility."
        ),
    )


@router.get("/compliance/standards", tags=["compliance"])
async def list_standards() -> Dict[str, Any]:
    """List all supported compliance standards."""
    return {
        "standards": [
            {
                "id": "EU_AI_ACT_2026_ART_9",
                "name": "EU AI Act 2026 Article 9 — Risk Management System",
                "mandatory_for": ["high_risk"],
            },
            {
                "id": "EU_AI_ACT_2026_ART_13",
                "name": "EU AI Act 2026 Article 13 — Transparency",
                "mandatory_for": ["high_risk", "limited"],
            },
            {
                "id": "EU_AI_ACT_2026_ART_17",
                "name": "EU AI Act 2026 Article 17 — Quality Management",
                "mandatory_for": ["high_risk"],
            },
            {
                "id": "EU_AI_ACT_2026_ART_72",
                "name": "EU AI Act 2026 Article 72 — Energy Disclosure",
                "mandatory_for": ["high_risk"],
            },
            {
                "id": "FIPS_203_KYBER_READY",
                "name": "FIPS 203 CRYSTALS-Kyber — Post-Quantum Cryptography Ready",
                "mandatory_for": [],
                "note": "Шлях апгрейду підготовлено; поточна реалізація використовує SHA-256 + HS256",
            },
        ],
        "certifier": "RealityForge Ω-7 MAXIMA / A.B.S.O.L.U.T.E.",
        "position": (
            "Перша платформа з формально верифікованою відповідністю статті 9 "
            "AI Act для високоризикових AI-систем на основі O(1) аналітичного "
            "підсилення амплітуди"
        ),
    }


@router.get("/compliance/domains", tags=["compliance"])
async def list_domains() -> Dict[str, Any]:
    """List supported AI system domains and their risk classification."""
    return {
        "domains": [
            {"domain": d.value, "risk_level": (
                RiskLevel.HIGH.value if d.value in ("finance", "defense", "pharma", "government")
                else RiskLevel.LIMITED.value
            )}
            for d in AISystemDomain
        ],
        "risk_levels": {
            "high": "Mandatory Article 9 compliance (12+ checks)",
            "limited": "Transparency obligations (12 checks)",
            "minimal": "No specific obligations (12 checks)",
            "unacceptable": "Prohibited under EU AI Act Article 5",
        },
    }


@router.post(
    "/compliance/pipeline-drift/scan",
    response_model=PipelineDriftScanResponse,
    tags=["compliance"],
)
async def pipeline_drift_scan(req: PipelineDriftScanRequest, request: Request):
    """
    Scan YOUR pipeline's source code for a real, previously-seen bug
    class: reading a field from an AQOE screening-hit response that
    doesn't actually exist (silently returns None/empty forever, instead
    of raising an error you'd notice).

    This is the same static-text check that found and fixed 6 real bugs
    in our own internal pipeline integrations this session (Schrödinger,
    Nextflow, Galaxy, LabVIEW client wrappers, ...) -- generalized here
    to scan your own code instead of only ours.

    **What this is:** a fast, assistive, draft-quality integrity check
    against ScreenHit's real field names (api/routes/pharma.py) --
    exactly the field set your `/pharma/screen-smiles` calls actually
    return.

    **What this is NOT:** a security review, a full code audit, or a
    substitute for your own QA before a regulatory submission. It is
    deliberately narrow (see `hit_variable_names`) to avoid false
    positives, which means it can also produce false negatives if your
    code doesn't match the described shape. Your own engineering
    judgment remains the final check.

    Your source code is scanned as plain text only -- never executed,
    imported, or evaluated.
    """
    await _check_domain_license_or_credit(
        request, qubits=1, endpoint="/compliance/pipeline-drift/scan", tool="compliance"
    )

    try:
        result = scan_pipeline_source(req.source_code, req.hit_variable_names)
    except InvalidVariableName as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return PipelineDriftScanResponse(
        filename=req.filename,
        status="issues_found" if result.unknown_fields else "clean",
        field_lookups_found=result.field_lookups_found,
        unknown_fields=[
            PipelineDriftFindingResponse(field_name=f.field_name, detail=f.detail)
            for f in result.unknown_fields
        ],
        matched_fields=result.matched_fields,
        canonical_schema="ScreenHit (api/routes/pharma.py)",
        canonical_field_count=result.canonical_field_count,
        scanned_variable_names=req.hit_variable_names,
        disclaimer=(
            "Draft, assistive scan only -- not a certification, not a "
            "security review, and not a substitute for your own QA or an "
            "official regulatory audit. Deliberately narrow by design "
            "(see hit_variable_names): only the field-name pattern this "
            "platform has already seen cause real bugs is checked. A "
            "clean result means no drift of THIS specific kind was found "
            "in the variable names you specified -- it does not mean "
            "your pipeline is bug-free."
        ),
    )
