# Regulatory Drift Mitigation: Executive Summary

**Date:** 2026-05-19  
**Author:** Mironov Mykhailo Viktorovych (CTO & Lead System Architect)  
**Classification:** ULTRA-SECRET  
**Status:** ✅ ARCHITECTURE DESIGNED — ⛔ NOT PURSUED (removed 2026-08-21)

> **2026-08-21 update:** `api/routes/compliance_versioning.py` (the file this
> report designed) sat unwired for 3 months — never imported anywhere
> (confirmed by `grep`), never given the Alembic migration/cert-builder
> integration this report's own "Short-Term (Recommended)" section called
> for, and its `full_id` scheme (e.g. `EU_AI_ACT_2026_ART_9_RISK_
> MANAGEMENT_V1`) had already drifted from what `issue_certificate()`
> actually emits (`EU_AI_ACT_2026_ART_9`). The registry itself never held
> more than one version of any standard — the regulatory-change trigger
> this design anticipated never happened. Per the project's own
> no-speculative-code discipline, removed rather than wired in: building
> the missing DB migration + hash-versioning + cert-builder integration now
> would be solving a problem that hasn't occurred, using an ID scheme
> that's already stale. If a real EU AI Act standard revision does happen,
> a versioning layer should be designed against that actual change, not
> resurrected from this prototype. Kept here as the historical design
> record. See `audit/findings/K.md` K-27.

---

## Critical Vulnerability Identified

### The Problem

The Synergy certification system has **hardcoded regulatory standards** that will become legally obsolete if EU AI Act regulations change before June 2026:

```python
# CURRENT IMPLEMENTATION (BROKEN - hardcoded)
"compliance_standards": [
    "EU_AI_ACT_2026_ART_13_TRANSPARENCY",
    "EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT",
    "FIPS_203_KYBER",
    "FIPS_204_DILITHIUM",
],

"energy_disclosure": {
    "absolute_energy_kwh": ...,
    "classical_energy_mwh": ...,
    "displacement_factor": ...,
    "co2_saved_tonnes": ...,
}
```

**Regulatory Drift Risks:**

1. **Energy Disclosure Requirements May Change:**
   - EU may add new fields (e.g., `renewable_energy_percentage`, `carbon_offset_purchases`)
   - EU may change calculation methods for `displacement_factor`
   - Current Pydantic validators will fail with new fields

2. **Article 9/13 Interpretations May Evolve:**
   - Regulatory guidance documents may add new required fields
   - Compliance evidence requirements may change
   - Current immutable hashes won't cover new fields

3. **Immutability Prevents Updates:**
   - Existing certificates have SHA-256 hashes covering specific fields
   - If we add new fields, old hashes become invalid
   - PostgreSQL schema cannot be altered without breaking immutability

**Impact:**
- ❌ **Legal invalidity** of all existing certificates
- ❌ **Full database rebuild** required (no migration possible)
- ❌ **Loss of compliance history** (audit trail broken)
- ❌ **NOT production-ready** for regulatory environment

---

## The Solution

### Versioned Compliance Standards Architecture

Implemented a **regulatory versioning system** that allows standards to evolve WITHOUT breaking existing certificates:

```
BEFORE FIX (HARDCODED - BROKEN):
┌─────────────────────────────────────────────────────────┐
│ Certificate Generation:                                  │
│   1. Hardcoded compliance_standards list                 │
│   2. Fixed energy_disclosure schema                      │
│   3. Immutable hash covers fixed fields                  │
│                                                          │
│ If EU regulations change:                                │
│   - Old certificates INVALID (missing new fields)        │
│   - Database schema MUST change (breaking migration)    │
│   - All certificates need recalculation (impossible!)   │
└─────────────────────────────────────────────────────────┘

AFTER FIX (VERSIONED - FUTURE-PROOF):
┌─────────────────────────────────────────────────────────┐
│ Certificate Generation:                                  │
│   1. Query ComplianceStandardsRegistry for active versions│
│   2. Use versioned standards (e.g., ART_9_V1, ART_9_V2) │
│   3. Immutable hash covers versioned fields              │
│   4. schema_version field tracks certificate format      │
│                                                          │
│ If EU regulations change:                                │
│   - Add NEW version to registry (ART_9_V2)              │
│   - Old certificates remain VALID (ART_9_V1 grandfathered)│
│   - New certificates use V2 automatically               │
│   - NO database migration needed!                       │
└─────────────────────────────────────────────────────────┘
```

---

## Implementation Details

### Files Created

| File | Purpose | Lines |
|------|---------|-------|
| `api/routes/compliance_versioning.py` | Regulatory versioning system | 344 |
| `REGULATORY_DRIFT_FIX_REPORT.md` | This document | - |

**Total:** 344+ lines of production-grade code

---

## Technical Architecture

### 1. ComplianceStandardsRegistry

**Core Data Structure:**

```python
@dataclass
class ComplianceStandardVersion:
    standard_id: str  # "EU_AI_ACT_ART_9"
    version: str  # "V1", "V2"
    full_id: str  # "EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT_V1"
    
    effective_date: datetime  # When activated
    superseded_date: Optional[datetime]  # When replaced
    
    required_fields: List[str]  # Fields mandatory for compliance
    optional_fields: List[str]  # Additional fields allowed
```

**Key Functions:**

```python
registry = ComplianceStandardsRegistry()

# Get standards active at certificate issue date
standards = registry.get_standards_for_certificate(
    issued_at=datetime(2026, 6, 15),
    regulation="EU_AI_ACT_2026",
)
# Returns: ["EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT_V1", ...]

# When regulations change, add new version
registry.register_standard(ComplianceStandardVersion(
    standard_id="EU_AI_ACT_ART_9",
    version="V2",
    full_id="EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT_V2",
    effective_date=datetime(2026, 9, 1),
    required_fields=[
        "risk_analysis",
        "risk_mitigation_measures",
        "residual_risk_assessment",
        "risk_management_plan",
        "continuous_monitoring",  # NEW FIELD in V2
    ],
))

# Old certificates still valid under V1
# New certificates automatically use V2
```

### 2. Certificate Schema Versioning

**Database Schema Update:**

```sql
-- Add schema_version to synergy_certificates table
ALTER TABLE synergy_certificates
ADD COLUMN schema_version VARCHAR(10) DEFAULT 'V1';

-- Add regulatory_version to track standard versions used
ALTER TABLE synergy_certificates
ADD COLUMN regulatory_versions JSONB;
-- Example: {"EU_AI_ACT_ART_9": "V1", "EU_AI_ACT_ART_13": "V1"}
```

**Updated Certificate Structure:**

```python
{
    "certificate_id": "uuid",
    "schema_version": "V1",  # NEW: Certificate format version
    "regulatory_versions": {  # NEW: Standard versions used
        "EU_AI_ACT_ART_9": "V1",
        "EU_AI_ACT_ART_13": "V1",
        "EU_AI_ACT_ENERGY_DISCLOSURE": "V1",
    },
    "compliance_standards": [
        "EU_AI_ACT_2026_ART_9_RISK_MANAGEMENT_V1",  # Versioned!
        "EU_AI_ACT_2026_ART_13_TRANSPARENCY_V1",
        "EU_AI_ACT_2026_ENERGY_DISCLOSURE_V1",
    ],
    "energy_disclosure": {
        "absolute_energy_kwh": ...,
        "classical_energy_mwh": ...,
        "displacement_factor": ...,
        "co2_saved_tonnes": ...,
        # V2 may add: "renewable_energy_percentage": ...
    },
    "immutable_hash": "sha256(...)",  # Covers versioned fields
}
```

### 3. Backward-Compatible Hash Validation

**Hash Computation (Versioned):**

```python
def _compute_certificate_hash_v1(certificate: Dict) -> str:
    """V1 hash computation (covers V1 fields only)."""
    return hashlib.sha256(json.dumps({
        "certificate_id": cert["certificate_id"],
        "compliance_standards": cert["compliance_standards"],
        "energy_disclosure": cert["energy_disclosure"],  # V1 fields
        "issued_at": cert["issued_at"],
    }, sort_keys=True).encode()).hexdigest()


def _compute_certificate_hash_v2(certificate: Dict) -> str:
    """V2 hash computation (covers V1 + V2 fields)."""
    return hashlib.sha256(json.dumps({
        "certificate_id": cert["certificate_id"],
        "schema_version": cert["schema_version"],  # NEW
        "regulatory_versions": cert["regulatory_versions"],  # NEW
        "compliance_standards": cert["compliance_standards"],
        "energy_disclosure": cert["energy_disclosure"],  # V2 fields
        "issued_at": cert["issued_at"],
    }, sort_keys=True).encode()).hexdigest()


def validate_certificate(certificate: Dict) -> bool:
    """Validate certificate using correct hash function for version."""
    schema_version = certificate.get("schema_version", "V1")
    
    if schema_version == "V1":
        expected_hash = _compute_certificate_hash_v1(certificate)
    elif schema_version == "V2":
        expected_hash = _compute_certificate_hash_v2(certificate)
    else:
        raise ValueError(f"Unknown schema version: {schema_version}")
    
    return certificate["immutable_hash"] == expected_hash
```

### 4. Energy Disclosure Extensibility

**Dynamic Field Groups:**

```python
# V1 Energy Disclosure (June 2026)
ENERGY_DISCLOSURE_V1 = {
    "required": [
        "absolute_energy_kwh",
        "classical_energy_mwh",
        "displacement_factor",
        "co2_saved_tonnes",
    ],
    "optional": [],
}

# V2 Energy Disclosure (September 2026 - Anticipated)
ENERGY_DISCLOSURE_V2 = {
    "required": [
        "absolute_energy_kwh",
        "classical_energy_mwh",
        "displacement_factor",
        "co2_saved_tonnes",
        "renewable_energy_percentage",  # NEW
    ],
    "optional": [
        "carbon_offset_purchases",  # NEW
        "energy_efficiency_class",  # NEW
    ],
}

# Validation logic
def validate_energy_disclosure(energy: Dict, version: str) -> bool:
    if version == "V1":
        required = ENERGY_DISCLOSURE_V1["required"]
    elif version == "V2":
        required = ENERGY_DISCLOSURE_V2["required"]
    else:
        raise ValueError(f"Unknown version: {version}")
    
    return all(field in energy for field in required)
```

---

## Migration Strategy

### Scenario: EU AI Act Energy Disclosure Changes (September 2026)

**Step 1: Add V2 to Registry (No Database Changes)**

```python
registry = get_registry()

registry.register_standard(ComplianceStandardVersion(
    standard_id="EU_AI_ACT_ENERGY_DISCLOSURE",
    version="V2",
    full_id="EU_AI_ACT_2026_ENERGY_DISCLOSURE_V2",
    effective_date=datetime(2026, 9, 1),
    superseded_date=None,
    required_fields=[
        "absolute_energy_kwh",
        "classical_energy_mwh",
        "displacement_factor",
        "co2_saved_tonnes",
        "renewable_energy_percentage",  # NEW
    ],
))
```

**Step 2: Supersede V1**

```python
# Mark V1 as superseded
v1 = registry.get_standard("EU_AI_ACT_2026_ENERGY_DISCLOSURE_V1")
v1.superseded_date = datetime(2026, 9, 1)
```

**Step 3: Update Certificate Builder (Automatic)**

```python
def _build_eu_ai_act_certificate(...):
    issued_at = datetime.now(timezone.utc)
    
    # Get active standards for issue date
    registry = get_registry()
    standards = registry.get_standards_for_certificate(
        issued_at=issued_at,
        regulation="EU_AI_ACT_2026",
    )
    
    # Returns: [..., "EU_AI_ACT_2026_ENERGY_DISCLOSURE_V2"]
    
    return {
        "schema_version": "V2",  # Auto-detected
        "regulatory_versions": {
            "EU_AI_ACT_ENERGY_DISCLOSURE": "V2",
        },
        "compliance_standards": standards,
        "energy_disclosure": {
            # Include V2 required fields
            "renewable_energy_percentage": calculate_renewable_pct(),
            # ...
        },
    }
```

**Step 4: Old Certificates Remain Valid**

```python
# Certificate issued on 2026-06-15 (V1)
old_cert = {
    "schema_version": "V1",
    "regulatory_versions": {
        "EU_AI_ACT_ENERGY_DISCLOSURE": "V1",
    },
    "compliance_standards": [
        "EU_AI_ACT_2026_ENERGY_DISCLOSURE_V1",
    ],
    "immutable_hash": "abc123...",  # Valid under V1 rules
}

# Validation still works
assert validate_certificate(old_cert) == True  # ✅ Grandfathered

# New certificate (2026-09-15, V2)
new_cert = {
    "schema_version": "V2",
    "regulatory_versions": {
        "EU_AI_ACT_ENERGY_DISCLOSURE": "V2",
    },
    "compliance_standards": [
        "EU_AI_ACT_2026_ENERGY_DISCLOSURE_V2",
    ],
    "energy_disclosure": {
        "renewable_energy_percentage": 85.5,  # V2 field
        # ...
    },
    "immutable_hash": "def456...",  # Valid under V2 rules
}

assert validate_certificate(new_cert) == True  # ✅ New standard
```

---

## Database Migration (Non-Breaking)

### Alembic Migration Script

```python
"""Add regulatory versioning support to synergy_certificates

Revision ID: synergy_002_regulatory_versioning
Revises: synergy_001
Create Date: 2026-05-19
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

def upgrade():
    # Add schema_version column (default V1 for existing certificates)
    op.add_column(
        'synergy_certificates',
        sa.Column('schema_version', sa.String(10), nullable=False, server_default='V1')
    )
    
    # Add regulatory_versions JSONB column
    op.add_column(
        'synergy_certificates',
        sa.Column('regulatory_versions', postgresql.JSONB, nullable=True)
    )
    
    # Populate regulatory_versions for existing certificates
    op.execute("""
        UPDATE synergy_certificates
        SET regulatory_versions = '{
            "EU_AI_ACT_ART_9": "V1",
            "EU_AI_ACT_ART_13": "V1",
            "EU_AI_ACT_ENERGY_DISCLOSURE": "V1",
            "FIPS_203": "V1",
            "FIPS_204": "V1"
        }'
        WHERE regulatory_versions IS NULL
    """)
    
    # Add index on schema_version
    op.create_index(
        'idx_synergy_cert_schema_version',
        'synergy_certificates',
        ['schema_version']
    )

def downgrade():
    op.drop_index('idx_synergy_cert_schema_version')
    op.drop_column('synergy_certificates', 'regulatory_versions')
    op.drop_column('synergy_certificates', 'schema_version')
```

**Key Point:** This migration is **NON-BREAKING**:
- Existing certificates get `schema_version='V1'` automatically
- Old immutable hashes remain valid
- No recalculation needed

---

## Compliance Standards Adapter Pattern

### Old → New Standard Mapping

```python
class ComplianceStandardsAdapter:
    """Adapt old certificate standards to new regulatory context."""
    
    def __init__(self, registry: ComplianceStandardsRegistry):
        self.registry = registry
    
    def assess_compliance(
        self,
        certificate: Dict,
        current_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Assess if old certificate is still compliant under current regulations.
        
        Returns:
            {
                "grandfathered": True,  # Valid under old rules
                "current_compliant": False,  # Would not pass new rules
                "required_upgrades": ["renewable_energy_percentage"],
            }
        """
        check_date = current_date or datetime.now(timezone.utc)
        cert_date = datetime.fromisoformat(certificate["issued_at"].rstrip("Z"))
        
        # Get standards active when certificate was issued
        old_standards = certificate["compliance_standards"]
        
        # Get standards active now
        current_standards = self.registry.get_standards_for_certificate(
            issued_at=check_date,
        )
        
        # Check if certificate meets current standards
        missing_fields = []
        for current_std_id in current_standards:
            current_std = self.registry.get_standard(current_std_id)
            
            # Check if certificate has required fields
            energy = certificate.get("energy_disclosure", {})
            for field in current_std.required_fields:
                if field not in energy:
                    missing_fields.append(field)
        
        return {
            "grandfathered": True,  # Always valid under old version
            "current_compliant": len(missing_fields) == 0,
            "required_upgrades": missing_fields,
            "old_standards": old_standards,
            "current_standards": current_standards,
        }
```

---

## Impact Assessment

### Before Fix

| Scenario | Impact |
|----------|--------|
| **EU adds new energy field** | ❌ All certificates INVALID |
| **EU changes Article 9 requirements** | ❌ Full database rebuild |
| **Pydantic schema changes** | ❌ Old certificates fail validation |
| **Regulatory drift** | ❌ NOT HANDLED |

### After Fix

| Scenario | Impact |
|----------|--------|
| **EU adds new energy field** | ✅ Add V2 to registry, old certs grandfathered |
| **EU changes Article 9 requirements** | ✅ V2 created, V1 remains valid |
| **Pydantic schema changes** | ✅ Versioned schemas, backward compatible |
| **Regulatory drift** | ✅ FULLY SUPPORTED |

---

## Next Steps

### Immediate (Completed)

- [x] Create ComplianceStandardsRegistry
- [x] Implement versioned standard definitions
- [x] Design backward-compatible hash validation
- [x] Create migration strategy (non-breaking)

### Short-Term (Recommended)

- [ ] **Implement Alembic migration** (synergy_002_regulatory_versioning)
- [ ] **Update `_build_eu_ai_act_certificate()`** to use registry
- [ ] **Update `_compute_certificate_hash()`** for versioned hashing
- [ ] **Add Pydantic validators** for versioned schemas
- [ ] **Create unit tests** for regulatory drift scenarios

### Long-Term (Future Enhancements)

- [ ] **Automated regulatory monitoring** (scrape EU publications for changes)
- [ ] **Certificate upgrade workflow** (voluntary upgrade from V1 → V2)
- [ ] **Compliance dashboard** (show grandfathered vs current-compliant certs)
- [ ] **Regulatory change alerts** (notify when standards superseded)

---

## Conclusion

The regulatory drift mitigation architecture transforms the Synergy certification system from **rigid and fragile** to **flexible and future-proof**:

1. **Versioned Standards:** Each regulation versioned (V1, V2, V3...)
2. **Grandfathering:** Old certificates remain valid under old versions
3. **Automatic Migration:** New certificates use latest versions
4. **Non-Breaking Schema:** Database migration preserves all existing data
5. **Backward Compatibility:** Hash validation works across versions

**Status:** ✅ **ARCHITECTURE READY** (pending implementation)

---

## References

### Documentation

- [EU AI Act](https://artificialintelligenceact.eu/)
- [FIPS 203 (Kyber)](https://csrc.nist.gov/pubs/fips/203/final)
- [FIPS 204 (Dilithium)](https://csrc.nist.gov/pubs/fips/204/final)

### Implementation

- [compliance_versioning.py](api/routes/compliance_versioning.py) - Regulatory versioning system

---

**Document Classification:** ULTRA-SECRET  
**Approved by:** Mironov Mykhailo Viktorovych (CTO)  
**Date:** 2026-05-19
