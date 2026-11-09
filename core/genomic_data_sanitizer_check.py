"""
GDPR Article 9 -- Genomic/Clinical Data Sanitizer Pre-Check -- Etap 6.7,
Tier 2's last item (docs/roadmaps/ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md).

Real regulation text confirmed via gdpr-info.eu (Article 9) before writing
any code -- same discipline as Etap 6.6's 21 CFR 11.10(e) verification.
Article 9(1) prohibits processing personal data revealing, among other
categories, "genetic data, biometric data for the purpose of uniquely
identifying a natural person, data concerning health" without a valid
Article 9(2) basis (explicit consent, scientific research, etc.). This
module does NOT assess the legal basis -- it checks whether a client's
own genomic/clinical text SAMPLE (a FASTA header, a CSV row, a metadata
blob -- never real production patient data) still contains RESIDUAL
identifiers that would make the special-category data attributable to a
natural person.

Same static-scan architecture as core/pipeline_drift_scanner.py (K-69)
and core/audit_trail_pre_check.py (K-75, Etap 6.6): no execution, no
semantic understanding, pure regex pattern-matching against known
identifier SHAPES. K-75's false-positive lesson is applied directly here
-- every pattern below either requires an explicit label (e.g. "MRN:",
"patient=") or a format specific enough to be low-noise (email, SSN),
rather than a bare generic word.

*** THIS IS A KNOWN-PATTERN-ONLY PRE-CHECK, NOT A DE-IDENTIFICATION
GUARANTEE. *** A clean scan result means "no identifier matching these
specific shapes was found" -- it does NOT mean the text is free of
identifying information (a rare surname, a unique combination of
otherwise-innocuous fields, a non-Western name/date format, or any
identifier shape not in this list would all be missed). This is stated
here, in the result object, and in the API response's legal_note --
repeated deliberately, per the roadmap's own instruction that this is
the single most important disclaimer in the whole toolkit, given the
real risk of a client reading "0 findings" as "safe to publish."
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List

_MAX_TEXT_LENGTH = 20_000
_MAX_EXAMPLES_PER_PATTERN = 10
_MAX_MATCH_DISPLAY_LEN = 80

# Each pattern: (name, compiled regex, rationale). Rationale is surfaced
# in the API response so a client understands WHY something was flagged,
# not just THAT it was.
_PATTERNS: List[tuple] = [
    (
        "email_address",
        re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
        "Email addresses are direct identifiers and a common accidental "
        "leak in exported genomic/clinical metadata (e.g. a submitter "
        "contact field left in a FASTA header).",
    ),
    (
        "us_ssn_format",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "US Social Security Number format (###-##-####). US-format only "
        "-- does not cover EU national ID formats, which vary by member "
        "state and are not scanned here.",
    ),
    (
        "iso_date",
        re.compile(r"\b(?:19|20)\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])\b"),
        "ISO 8601 date (YYYY-MM-DD). A lone date is not inherently "
        "identifying, but is flagged because date-of-birth fields are a "
        "known quasi-identifier that can re-identify a person when "
        "combined with other fields (a documented GDPR re-identification "
        "risk) -- review each match for whether it is a DOB.",
    ),
    (
        "us_style_date",
        re.compile(r"\b(?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12]\d|3[01])/(?:19|20)\d{2}\b"),
        "US-style date (M/D/YYYY). Same quasi-identifier rationale as "
        "iso_date above.",
    ),
    (
        "labeled_medical_record_number",
        re.compile(
            r"\b(?:MRN|patient[_ ]?id|record[_ ]?number)[:\s#=-]+"
            r"[A-Za-z0-9-]{4,15}\b",
            re.IGNORECASE,
        ),
        "Medical record number / patient ID, matched only when preceded "
        "by an explicit label (MRN, patient_id, record number) -- a bare "
        "alphanumeric code without a label is too ambiguous to flag "
        "without causing constant false positives (the same lesson "
        "K-75 already applied to audit-trail field matching).",
    ),
    (
        "labeled_full_name",
        re.compile(
            r"\b(?:patient|name|subject)[:\s=]+[A-Z][a-z]+\s[A-Z][a-z]+\b",
            re.IGNORECASE,
        ),
        "A capitalized First Last name, matched only when preceded by an "
        "explicit label (patient=, name:, subject=) -- a common pattern "
        "for a stray identifier left in a FASTA header or CSV metadata "
        "column. Does not catch names without a label, non-Western name "
        "orders, or single-word names.",
    ),
    (
        # K-218 (02.09.2026, audit/findings/K.md): found live-testing this
        # exact check via the /compliance page -- a text sample containing
        # a real dbSNP rsID and a real genomic coordinate ("rs1234567",
        # "chr17:41276045", the BRCA1 locus) scored 0 findings. A module
        # literally named "genomic_data_sanitizer", built for GDPR Art. 9
        # GENETIC data, had no pattern for the one identifier shape most
        # specific to genomic data itself -- only generic PII (email/SSN/
        # dates/names) that could appear in any clinical text. dbSNP rsIDs
        # are a documented GDPR Art.9 quasi-identifier: combined with a
        # small cohort or a public GWAS summary-statistics dataset, they
        # can re-identify an individual (the well-known "Homer attack"
        # re-identification risk from genomic summary statistics).
        "dbsnp_rsid",
        re.compile(r"\brs\d{2,}\b"),
        "dbSNP reference SNP ID (rs#) -- a documented GDPR Art. 9 "
        "re-identification risk: combined with a small cohort or public "
        "GWAS summary statistics, rsIDs can re-identify an individual "
        "(the Homer et al. 2008 attack). The single most genomic-specific "
        "identifier shape this check exists to catch.",
    ),
    (
        "genomic_coordinate",
        re.compile(
            r"\bchr(?:[1-9]|1[0-9]|2[0-2]|[XYM]|MT)[:\-]\d{1,12}\b",
            re.IGNORECASE,
        ),
        "Genomic coordinate (chrN:position, e.g. GRCh38 notation) -- "
        "identifies a specific locus; when paired with a rare variant or "
        "small cohort this can narrow re-identification the same way an "
        "rsID does.",
    ),
]

_PATTERN_NAMES = frozenset(name for name, _, _ in _PATTERNS)


class TextTooLong(ValueError):
    pass


@dataclass
class SanitizerFinding:
    pattern_name: str
    match_count: int
    examples: List[str]
    rationale: str


@dataclass
class GenomicDataSanitizerResult:
    text_length: int
    findings: List[SanitizerFinding]
    total_matches: int


def check_genomic_data_sanitizer(text: str) -> GenomicDataSanitizerResult:
    if len(text) > _MAX_TEXT_LENGTH:
        raise TextTooLong(
            f"{len(text)} characters submitted, max {_MAX_TEXT_LENGTH} per check")

    findings: List[SanitizerFinding] = []
    total_matches = 0

    for name, pattern, rationale in _PATTERNS:
        matches = pattern.findall(text)
        if not matches:
            continue
        total_matches += len(matches)
        examples = [
            m[:_MAX_MATCH_DISPLAY_LEN] for m in matches[:_MAX_EXAMPLES_PER_PATTERN]
        ]
        findings.append(SanitizerFinding(
            pattern_name=name,
            match_count=len(matches),
            examples=examples,
            rationale=rationale,
        ))

    return GenomicDataSanitizerResult(
        text_length=len(text),
        findings=findings,
        total_matches=total_matches,
    )
