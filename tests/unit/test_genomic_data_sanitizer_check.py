# -*- coding: utf-8 -*-
"""
Tests for core/genomic_data_sanitizer_check.py -- Etap 6.7 (docs/roadmaps/
ROADMAP_AI_ACT_EVIDENCE_COMPLIANCE_2026.md), GDPR Article 9 known-pattern
residual-identifier pre-check.
"""
import pytest

from core.genomic_data_sanitizer_check import (
    TextTooLong,
    check_genomic_data_sanitizer,
)


class TestEachPatternDetected:
    def test_email_detected(self):
        result = check_genomic_data_sanitizer(">seq1 contact=researcher@university.edu")
        names = [f.pattern_name for f in result.findings]
        assert "email_address" in names

    def test_us_ssn_detected(self):
        result = check_genomic_data_sanitizer("patient record 123-45-6789")
        names = [f.pattern_name for f in result.findings]
        assert "us_ssn_format" in names

    def test_iso_date_detected(self):
        result = check_genomic_data_sanitizer("collection_date=2026-08-22")
        names = [f.pattern_name for f in result.findings]
        assert "iso_date" in names

    def test_us_style_date_detected(self):
        result = check_genomic_data_sanitizer("DOB: 5/14/1990")
        names = [f.pattern_name for f in result.findings]
        assert "us_style_date" in names

    def test_labeled_mrn_detected(self):
        result = check_genomic_data_sanitizer("MRN: A1234567")
        names = [f.pattern_name for f in result.findings]
        assert "labeled_medical_record_number" in names

    def test_labeled_full_name_detected(self):
        result = check_genomic_data_sanitizer(">seq1 patient=John Smith")
        names = [f.pattern_name for f in result.findings]
        assert "labeled_full_name" in names

    def test_dbsnp_rsid_detected(self):
        # K-218 (02.09.2026): live-tested with a real dbSNP ID + real BRCA1
        # coordinate -- 0 findings before this pattern existed, despite the
        # module's own name promising genomic identifier coverage.
        result = check_genomic_data_sanitizer(
            "Patient rs1234567 has BRCA1 mutation, sample from chr17:41276045")
        names = [f.pattern_name for f in result.findings]
        assert "dbsnp_rsid" in names

    def test_genomic_coordinate_detected(self):
        result = check_genomic_data_sanitizer("variant located at chr17:41276045")
        names = [f.pattern_name for f in result.findings]
        assert "genomic_coordinate" in names


class TestNoFalsePositivesOnCleanFasta:
    def test_clean_fasta_header_finds_nothing(self):
        result = check_genomic_data_sanitizer(
            ">NC_000001.11 Homo sapiens chromosome 1, GRCh38 reference primary assembly\n"
            "ACGTACGTACGTACGTACGTACGTACGTACGT"
        )
        assert result.findings == []
        assert result.total_matches == 0

    def test_bare_unlabeled_alphanumeric_code_not_flagged(self):
        """A bare code without a label (MRN:, patient_id, etc.) must NOT
        be flagged -- too ambiguous, would false-positive constantly on
        real accession numbers / sequence IDs."""
        result = check_genomic_data_sanitizer(">A1234567 some sequence identifier")
        names = [f.pattern_name for f in result.findings]
        assert "labeled_medical_record_number" not in names

    def test_bare_capitalized_two_words_not_flagged_as_name(self):
        """Common bio nomenclature (species names, gene names) uses
        Capitalized Word pairs too -- must not false-positive without an
        explicit patient/name/subject label."""
        result = check_genomic_data_sanitizer("Homo Sapiens reference genome")
        names = [f.pattern_name for f in result.findings]
        assert "labeled_full_name" not in names


class TestResultStructure:
    def test_examples_capped_and_rationale_present(self):
        text = " ".join(f"user{i}@example.com" for i in range(20))
        result = check_genomic_data_sanitizer(text)
        finding = next(f for f in result.findings if f.pattern_name == "email_address")
        assert finding.match_count == 20
        assert len(finding.examples) <= 10
        assert finding.rationale

    def test_total_matches_sums_across_patterns(self):
        text = "email=a@b.com MRN: XYZ1234"
        result = check_genomic_data_sanitizer(text)
        assert result.total_matches == sum(f.match_count for f in result.findings)


class TestInputValidation:
    def test_too_long_text_rejected(self):
        with pytest.raises(TextTooLong):
            check_genomic_data_sanitizer("a" * 20_001)
