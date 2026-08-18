"""
Regulatory Versioning System for EU AI Act Compliance

This module provides a flexible, versioned approach to regulatory compliance
standards, allowing the system to adapt to changing EU regulations without
breaking existing certificate immutability.

ARCHITECTURE:
  - Compliance standards are versioned (e.g., "EU_AI_ACT_2026_ART_9_V1")
  - Each version has a validity period (effective_date → superseded_date)
  - Certificates reference specific standard versions
  - Old certificates remain valid under old versions (grandfathering)
  - New certificates use latest standard versions

DATABASE SCHEMA:
  - compliance_standards_registry: Stores all standard versions
  - Certificates reference standard_version, not just standard_id

MIGRATION STRATEGY:
  - When EU regulations change, add NEW version to registry
  - DO NOT modify existing certificates
  - New certificates automatically use latest versions
  - Validation engine checks against correct version

Author: Mironov Mykhailo Viktorovych
Date: 2026-05-19
Classification: ULTRA-SECRET
"""

from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
import json


@dataclass
class ComplianceStandardVersion:
    """Represents a specific version of a compliance standard."""

    standard_id: str  # e.g., "EU_AI_ACT_ART_9"
    version: str  # e.g., "V1", "V2"
    full_id: str  # e.g., "EU_AI_ACT_ART_9_V1"

    # Version metadata
    effective_date: datetime  # When this version became active

    # Standard definition
    title: str
    description: str

    # Regulatory reference
    regulation_name: str  # e.g., "EU_AI_ACT_2026"
    article_number: str  # e.g., "Article 9"

    # Fields below all have defaults -- dataclass requires them last.
    # When replaced by newer version
    superseded_date: Optional[datetime] = None
    required_fields: List[str] = field(default_factory=list)
    optional_fields: List[str] = field(default_factory=list)
    official_url: Optional[str] = None

    def is_active(self, at_date: Optional[datetime] = None) -> bool:
        """Check if this version is active at given date."""
        check_date = at_date or datetime.now(timezone.utc)

        if check_date < self.effective_date:
            return False

        if self.superseded_date and check_date >= self.superseded_date:
            return False

        return True


class ComplianceStandardsRegistry:
    """
    Registry of all compliance standard versions.

    This replaces hardcoded compliance_standards lists with a versioned,
    extensible system that adapts to regulatory changes.
    """

    def __init__(self):
        self._standards: Dict[str, ComplianceStandardVersion] = {}
        self._initialize_current_standards()

    def _initialize_current_standards(self):
        """Initialize with current EU AI Act 2026 standards (V1)."""

        # EU AI Act Article 9 - Risk Management (V1 - June 2026)
        self.register_standard(ComplianceStandardVersion(
            standard_id="EU_AI_ACT_ART_9",
            version="V1",
            full_id="EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT_V1",
            effective_date=datetime(2026, 6, 1, tzinfo=timezone.utc),
            title="Risk Management System",
            description="AI systems shall have a risk management system established, implemented, documented and maintained.",
            required_fields=[
                "risk_analysis",
                "risk_mitigation_measures",
                "residual_risk_assessment",
                "risk_management_plan",
            ],
            optional_fields=[
                "third_party_risk_assessment",
                "continuous_monitoring",
            ],
            regulation_name="EU_AI_ACT_2026",
            article_number="Article 9",
            official_url="https://artificialintelligenceact.eu/article/9/",
        ))

        # EU AI Act Article 13 - Transparency (V1 - June 2026)
        self.register_standard(ComplianceStandardVersion(
            standard_id="EU_AI_ACT_ART_13",
            version="V1",
            full_id="EU_AI_ACT_2026_ART_13_TRANSPARENCY_V1",
            effective_date=datetime(2026, 6, 1, tzinfo=timezone.utc),
            title="Transparency Obligations",
            description="AI systems shall be designed and developed in such a way to ensure transparency of their operation.",
            required_fields=[
                "system_capabilities",
                "intended_purpose",
                "performance_levels",
                "limitations",
                "human_oversight_measures",
            ],
            optional_fields=[
                "technical_documentation",
                "user_instructions",
            ],
            regulation_name="EU_AI_ACT_2026",
            article_number="Article 13",
            official_url="https://artificialintelligenceact.eu/article/13/",
        ))

        # Energy Disclosure (V1 - Anticipated June 2026)
        # NOTE: This is a PLACEHOLDER - actual requirements may change
        self.register_standard(ComplianceStandardVersion(
            standard_id="EU_AI_ACT_ENERGY_DISCLOSURE",
            version="V1",
            full_id="EU_AI_ACT_2026_ENERGY_DISCLOSURE_V1",
            effective_date=datetime(2026, 6, 1, tzinfo=timezone.utc),
            title="Energy Efficiency Disclosure",
            description="General-purpose AI models shall disclose energy consumption information.",
            required_fields=[
                "absolute_energy_kwh",
                "classical_energy_mwh",
                "displacement_factor",
                "co2_saved_tonnes",
            ],
            optional_fields=[
                "energy_efficiency_class",
                "renewable_energy_percentage",
                "carbon_offset_purchases",
            ],
            regulation_name="EU_AI_ACT_2026",
            article_number="Article 53 (Energy Disclosure)",
            official_url=None,  # TBD
        ))

        # FIPS 203 - Kyber (V1 - Current)
        self.register_standard(ComplianceStandardVersion(
            standard_id="FIPS_203",
            version="V1",
            full_id="FIPS_203_KYBER_V1",
            effective_date=datetime(2024, 8, 13, tzinfo=timezone.utc),
            title="Module-Lattice-Based Key-Encapsulation Mechanism",
            description="Post-quantum cryptographic standard for key encapsulation.",
            required_fields=[
                "kyber_parameter_set",
                "public_key_format",
                "ciphertext_format",
            ],
            optional_fields=[],
            regulation_name="FIPS",
            article_number="FIPS 203",
            official_url="https://csrc.nist.gov/pubs/fips/203/final",
        ))

        # FIPS 204 - Dilithium (V1 - Current)
        self.register_standard(ComplianceStandardVersion(
            standard_id="FIPS_204",
            version="V1",
            full_id="FIPS_204_DILITHIUM_V1",
            effective_date=datetime(2024, 8, 13, tzinfo=timezone.utc),
            title="Module-Lattice-Based Digital Signature Standard",
            description="Post-quantum cryptographic standard for digital signatures.",
            required_fields=[
                "dilithium_parameter_set",
                "signature_format",
                "public_key_format",
            ],
            optional_fields=[],
            regulation_name="FIPS",
            article_number="FIPS 204",
            official_url="https://csrc.nist.gov/pubs/fips/204/final",
        ))

    def register_standard(self, standard: ComplianceStandardVersion):
        """Register a new compliance standard version."""
        self._standards[standard.full_id] = standard

    def get_standard(self, full_id: str) -> Optional[ComplianceStandardVersion]:
        """Get a specific standard version by full_id."""
        return self._standards.get(full_id)

    def get_active_standards(
        self,
        at_date: Optional[datetime] = None,
        regulation: Optional[str] = None,
    ) -> List[ComplianceStandardVersion]:
        """Get all active standard versions at given date."""
        check_date = at_date or datetime.now(timezone.utc)

        active = []
        for standard in self._standards.values():
            if not standard.is_active(check_date):
                continue

            if regulation and not standard.regulation_name.startswith(regulation):
                continue

            active.append(standard)

        return active

    def get_latest_version(self, standard_id: str) -> Optional[ComplianceStandardVersion]:
        """Get the latest version of a standard (active or superseded)."""
        latest = None
        for std in self._standards.values():
            if std.standard_id == standard_id:
                if latest is None or std.version > latest.version:
                    latest = std

        return latest

    def get_standards_for_certificate(
        self,
        issued_at: datetime,
        regulation: str = "EU_AI_ACT_2026",
    ) -> List[str]:
        """
        Get the list of standard full_ids that should be used for a certificate
        issued at a specific date.

        This is the KEY FUNCTION for regulatory drift handling.
        """
        active_standards = self.get_active_standards(
            at_date=issued_at,
            regulation=regulation,
        )

        return [std.full_id for std in active_standards]

    def migrate_standards(
        self,
        old_standards: List[str],
        new_issue_date: datetime,
    ) -> List[str]:
        """
        Migrate old certificate standards to new versions for new certificates.

        DOES NOT modify old certificates (they remain valid under old versions).
        Returns the new list of standards for NEW certificates.
        """
        # Extract base standard IDs from old standards
        base_ids = set()
        for old_std in old_standards:
            # "EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT_V1" → "EU_AI_ACT_ART_9"
            parts = old_std.split("_")
            if len(parts) >= 4:
                # Reconstruct base ID
                base_id = f"{parts[0]}_{parts[1]}_{parts[2]}_{parts[3]}"
                base_ids.add(base_id)

        # Get latest versions for new certificate
        new_standards = []
        for base_id in base_ids:
            latest = self.get_latest_version(base_id)
            if latest and latest.is_active(new_issue_date):
                new_standards.append(latest.full_id)

        return new_standards

    def to_dict(self) -> Dict[str, Any]:
        """Convert registry to dictionary (for storage/export)."""
        return {
            full_id: {
                "standard_id": std.standard_id,
                "version": std.version,
                "effective_date": std.effective_date.isoformat(),
                "superseded_date": std.superseded_date.isoformat() if std.superseded_date else None,
                "title": std.title,
                "description": std.description,
                "required_fields": std.required_fields,
                "optional_fields": std.optional_fields,
                "regulation_name": std.regulation_name,
                "article_number": std.article_number,
                "official_url": std.official_url,
            }
            for full_id, std in self._standards.items()
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ComplianceStandardsRegistry":
        """Create registry from dictionary (for loading from database)."""
        registry = cls()
        registry._standards.clear()

        for full_id, std_data in data.items():
            standard = ComplianceStandardVersion(
                standard_id=std_data["standard_id"],
                version=std_data["version"],
                full_id=full_id,
                effective_date=datetime.fromisoformat(
                    std_data["effective_date"]),
                superseded_date=datetime.fromisoformat(
                    std_data["superseded_date"]) if std_data["superseded_date"] else None,
                title=std_data["title"],
                description=std_data["description"],
                required_fields=std_data["required_fields"],
                optional_fields=std_data["optional_fields"],
                regulation_name=std_data["regulation_name"],
                article_number=std_data["article_number"],
                official_url=std_data["official_url"],
            )
            registry.register_standard(standard)

        return registry


# Global registry instance (singleton pattern)
_global_registry: Optional[ComplianceStandardsRegistry] = None


def get_registry() -> ComplianceStandardsRegistry:
    """Get the global compliance standards registry."""
    global _global_registry
    if _global_registry is None:
        _global_registry = ComplianceStandardsRegistry()
    return _global_registry


def reset_registry():
    """Reset the global registry (for testing)."""
    global _global_registry
    _global_registry = None
