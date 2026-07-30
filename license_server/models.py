"""
A.B.S.O.L.U.T.E. License Server - Data Models
Production-ready database models for license management

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

from enum import Enum
from typing import Optional, List
from datetime import datetime
from dataclasses import dataclass, field
import hashlib
import secrets


class LicenseTier(str, Enum):
    """License tiers with feature sets"""
    STARTER = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"
    UNLIMITED = "unlimited"


class LicenseStatus(str, Enum):
    """License lifecycle states"""
    ACTIVE = "active"
    EXPIRED = "expired"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"
    FRAUD_DETECTED = "fraud_detected"


@dataclass
class LicenseKey:
    """
    License key structure
    
    Format: ABS-{TIER}-{YEAR}-{UNIQUE_ID}
    Example: ABS-ENT-2026-A7F3C9E2
    """
    license_key: str
    tier: LicenseTier
    status: LicenseStatus
    
    # Customer information
    customer_email: str
    customer_name: str
    company_name: Optional[str] = None
    
    # Hardware binding
    hardware_id: Optional[str] = None
    hardware_tolerance_score: int = 0  # 0-100, higher = more changes allowed
    
    # Temporal
    created_at: datetime = field(default_factory=datetime.utcnow)
    expires_at: datetime = None
    last_validated_at: Optional[datetime] = None
    
    # Usage tracking
    validation_count: int = 0
    max_validations_per_month: Optional[int] = None
    
    # Modules enabled
    modules: List[str] = field(default_factory=list)
    
    # Blockchain
    blockchain_tx_hash: Optional[str] = None
    blockchain_registered: bool = False
    
    # Security
    fraud_score: float = 0.0  # 0.0-1.0
    suspension_reason: Optional[str] = None
    
    def __post_init__(self):
        """Set default expiry based on tier"""
        if self.expires_at is None:
            if self.tier == LicenseTier.STARTER:
                self.expires_at = self.created_at.replace(
                    year=self.created_at.year + 1
                )
            elif self.tier == LicenseTier.PROFESSIONAL:
                self.expires_at = self.created_at.replace(
                    year=self.created_at.year + 1
                )
            elif self.tier == LicenseTier.ENTERPRISE:
                self.expires_at = self.created_at.replace(
                    year=self.created_at.year + 2
                )
            elif self.tier == LicenseTier.UNLIMITED:
                # Unlimited = 10 years
                self.expires_at = self.created_at.replace(
                    year=self.created_at.year + 10
                )
    
    def is_valid(self) -> bool:
        """Check if license is currently valid"""
        now = datetime.utcnow()
        
        return (
            self.status == LicenseStatus.ACTIVE and
            self.expires_at > now and
            self.fraud_score < 0.8  # High fraud = invalid
        )
    
    def requires_2fa(self, new_hardware_id: str) -> bool:
        """Determine if 2FA required for this validation"""
        risk_factors = 0
        
        # New hardware
        if self.hardware_id and self.hardware_id != new_hardware_id:
            risk_factors += 1
        
        # High fraud score
        if self.fraud_score > 0.5:
            risk_factors += 1
        
        # Enterprise/unlimited (higher value = more protection)
        if self.tier in [LicenseTier.ENTERPRISE, LicenseTier.UNLIMITED]:
            risk_factors += 1
        
        # Near expiry
        days_until_expiry = (self.expires_at - datetime.utcnow()).days
        if days_until_expiry < 30:
            risk_factors += 1
        
        return risk_factors >= 2


@dataclass
class ValidationRequest:
    """License validation request"""
    license_key: str
    hardware_fingerprint: str
    
    # System information
    ip_address: str
    user_agent: str
    geographic_location: dict  # {lat, lon, country, city}
    
    # Timestamp
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class ValidationResponse:
    """License validation response"""
    valid: bool
    license_key: Optional[str] = None
    tier: Optional[LicenseTier] = None
    expires_at: Optional[datetime] = None
    modules: Optional[List[str]] = None
    
    # Session token (if valid)
    session_token: Optional[str] = None
    token_expires_in: Optional[int] = None  # seconds
    
    # Error information (if invalid)
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    
    # Security challenges
    requires_2fa: bool = False
    challenge_id: Optional[str] = None


@dataclass
class HardwareFingerprintData:
    """
    Comprehensive hardware fingerprint (10+ factors)
    
    Collected from client system for binding
    """
    # Core identifiers
    cpu_id: str = ""
    cpu_cores: int = 0
    system_uuid: str = ""  # Motherboard
    bios_version: str = ""
    
    # Network
    mac_address: str = ""
    
    # Storage
    disk_serial: str = ""
    
    # Graphics
    gpu_id: Optional[str] = None
    
    # Memory
    ram_amount_mb: int = 0
    
    # Operating system
    os_version: str = ""
    os_architecture: str = ""
    
    # Security hardware
    tpm_public_key: Optional[str] = None
    tpm_version: Optional[str] = None
    
    def generate_fingerprint(self) -> str:
        """
        Generate SHA-256 hardware fingerprint
        
        Returns: 64-character hex string
        """
        components = [
            self.cpu_id,
            str(self.cpu_cores),
            self.system_uuid,
            self.bios_version,
            self.mac_address,
            self.disk_serial,
            self.gpu_id or "",
            str(self.ram_amount_mb),
            self.os_version,
            self.os_architecture,
            self.tpm_public_key or "",
        ]
        
        # Normalize
        normalized = [comp.strip().lower() for comp in components]
        
        # Generate fingerprint
        fingerprint_input = "|".join(normalized)
        fingerprint = hashlib.sha256(fingerprint_input.encode()).hexdigest()
        
        return fingerprint


# ── Client Lab ────────────────────────────────────────────────────────────────

class LabStatus(str, Enum):
    """Lifecycle of a client's isolated development lab."""
    ACTIVE     = "active"
    SUSPENDED  = "suspended"
    TERMINATED = "terminated"
    PENDING    = "pending"     # awaiting activation after purchase


class ModuleStatus(str, Enum):
    """Certification stage of a client module."""
    DRAFT      = "draft"       # in development, not validated
    CERTIFIED  = "certified"   # passed automated checks + signed
    PUBLISHED  = "published"   # available to the lab's runtime
    REVOKED    = "revoked"     # pulled due to security issue


@dataclass
class ClientLab:
    """
    Isolated development environment for one client organisation.

    Each organisation (bank, hospital, research institute …) gets
    exactly ONE lab bound to their license.  Modules built inside
    a lab cannot be accessed by any other lab.

    Namespace → used as Docker network name / Kubernetes namespace
    so the isolation is enforced at the infrastructure level, not
    just at the application level.
    """
    lab_id: str                          # UUID
    organization_name: str
    license_key: str                     # FK → licenses.license_key
    isolation_namespace: str             # e.g. "lab-a3f9c2e1"
    allowed_qubit_limit: int             # from tier (1023 / 5B / unlimited)
    sdk_version: str                     # MDK version client must use
    lab_status: LabStatus = LabStatus.PENDING
    allowed_modules: List[str] = field(default_factory=list)  # module names
    created_at: datetime = field(default_factory=datetime.utcnow)
    activated_at: Optional[datetime] = None
    contact_email: str = ""              # technical contact (not stored in core)

    def is_active(self) -> bool:
        return self.lab_status == LabStatus.ACTIVE


@dataclass
class ClientModule:
    """
    A domain-specific module developed by a client inside their Lab.

    IP ownership is proven by Ed25519 signature over (lab_id +
    module_name + checksum_sha256).  The signature is stored here
    and can be verified independently without contacting the server.

    We store ONLY metadata — no client data, no module source code.
    """
    module_id: str                       # UUID
    lab_id: str                          # FK → client_labs.lab_id
    module_name: str                     # unique within lab
    module_version: str                  # semver e.g. "1.2.0"
    checksum_sha256: str                 # SHA-256 of the module package
    signature: str                       # Ed25519 signature (IP proof)
    module_status: ModuleStatus = ModuleStatus.DRAFT
    description: str = ""
    published_at: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    revoked_at: Optional[datetime] = None
    revoke_reason: Optional[str] = None

    def is_usable(self) -> bool:
        return self.module_status in (
            ModuleStatus.CERTIFIED, ModuleStatus.PUBLISHED
        )


@dataclass
class UpdatePackage:
    """
    An update published by A.B.S.O.L.U.T.E. for distribution to clients.

    Priority levels:
      critical  — security patch, clients must apply within 24 h
      security  — hardening, apply within 7 days
      feature   — new capabilities, optional
    """
    update_id: str                       # UUID
    version: str                         # semver
    priority: str                        # critical / security / feature
    title: str
    description: str
    checksum_sha256: str                 # integrity of the update package
    signature: str                       # Ed25519 signature by A.B.S.O.L.U.T.E.
    min_sdk_version: str                 # minimum MDK version required
    target_tiers: List[str] = field(default_factory=list)  # [] = all tiers
    published_at: datetime = field(default_factory=datetime.utcnow)
    changelog_url: str = ""


# ── DB schema additions ───────────────────────────────────────────────────────

CLIENT_LAB_SCHEMA = """
CREATE TABLE IF NOT EXISTS client_labs (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lab_id               VARCHAR(64) UNIQUE NOT NULL,
    organization_name    VARCHAR(255) NOT NULL,
    license_key          VARCHAR(64) NOT NULL REFERENCES licenses(license_key),
    isolation_namespace  VARCHAR(64) UNIQUE NOT NULL,
    allowed_qubit_limit  BIGINT NOT NULL DEFAULT 1023,
    sdk_version          VARCHAR(32) NOT NULL DEFAULT '1.0.0',
    lab_status           VARCHAR(32) NOT NULL DEFAULT 'pending',
    allowed_modules      JSONB DEFAULT '[]',
    created_at           TIMESTAMP DEFAULT NOW(),
    activated_at         TIMESTAMP,
    contact_email        VARCHAR(255)
);

CREATE INDEX IF NOT EXISTS idx_lab_license ON client_labs(license_key);
CREATE INDEX IF NOT EXISTS idx_lab_status  ON client_labs(lab_status);

CREATE TABLE IF NOT EXISTS client_modules (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    module_id         VARCHAR(64) UNIQUE NOT NULL,
    lab_id            VARCHAR(64) NOT NULL REFERENCES client_labs(lab_id),
    module_name       VARCHAR(128) NOT NULL,
    module_version    VARCHAR(32) NOT NULL,
    checksum_sha256   VARCHAR(64) NOT NULL,
    signature         TEXT NOT NULL,
    module_status     VARCHAR(32) NOT NULL DEFAULT 'draft',
    description       TEXT DEFAULT '',
    published_at      TIMESTAMP,
    created_at        TIMESTAMP DEFAULT NOW(),
    revoked_at        TIMESTAMP,
    revoke_reason     TEXT,
    UNIQUE (lab_id, module_name, module_version)
);

CREATE INDEX IF NOT EXISTS idx_module_lab    ON client_modules(lab_id);
CREATE INDEX IF NOT EXISTS idx_module_status ON client_modules(module_status);

CREATE TABLE IF NOT EXISTS update_packages (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    update_id        VARCHAR(64) UNIQUE NOT NULL,
    version          VARCHAR(32) NOT NULL,
    priority         VARCHAR(32) NOT NULL,
    title            VARCHAR(255) NOT NULL,
    description      TEXT,
    checksum_sha256  VARCHAR(64) NOT NULL,
    signature        TEXT NOT NULL,
    min_sdk_version  VARCHAR(32) NOT NULL DEFAULT '1.0.0',
    target_tiers     JSONB DEFAULT '[]',
    published_at     TIMESTAMP DEFAULT NOW(),
    changelog_url    TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS client_update_status (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lab_id       VARCHAR(64) NOT NULL REFERENCES client_labs(lab_id),
    update_id    VARCHAR(64) NOT NULL REFERENCES update_packages(update_id),
    acknowledged BOOLEAN DEFAULT FALSE,
    applied_at   TIMESTAMP,
    UNIQUE (lab_id, update_id)
);
"""


def generate_license_key(tier: LicenseTier) -> str:
    """
    Generate unique license key
    
    Format: ABS-{TIER}-{YEAR}-{UNIQUE_ID}
    
    Args:
        tier: License tier
        
    Returns:
        License key string
    """
    # Tier codes
    tier_codes = {
        LicenseTier.STARTER: "STR",
        LicenseTier.PROFESSIONAL: "PRO",
        LicenseTier.ENTERPRISE: "ENT",
        LicenseTier.UNLIMITED: "ULT"
    }
    
    # Generate unique ID (8 hex characters)
    unique_id = secrets.token_hex(4).upper()
    
    # Current year
    year = datetime.utcnow().year
    
    # Assemble key
    license_key = f"ABS-{tier_codes[tier]}-{year}-{unique_id}"
    
    return license_key


# Database schema (for reference)
DATABASE_SCHEMA = """
-- Licenses table
CREATE TABLE licenses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    license_key VARCHAR(64) UNIQUE NOT NULL,
    tier VARCHAR(50) NOT NULL CHECK (tier IN ('starter', 'professional', 'enterprise', 'unlimited')),
    status VARCHAR(50) NOT NULL CHECK (status IN ('active', 'expired', 'suspended', 'cancelled', 'fraud_detected')),
    
    -- Customer information
    customer_email VARCHAR(255) NOT NULL,
    customer_name VARCHAR(255) NOT NULL,
    company_name VARCHAR(255),
    
    -- Hardware binding
    hardware_id VARCHAR(64),
    hardware_tolerance_score INTEGER DEFAULT 0,
    
    -- Temporal
    created_at TIMESTAMP DEFAULT NOW(),
    expires_at TIMESTAMP NOT NULL,
    last_validated_at TIMESTAMP,
    
    -- Usage tracking
    validation_count INTEGER DEFAULT 0,
    max_validations_per_month INTEGER,
    
    -- Modules enabled
    modules JSONB DEFAULT '[]',
    
    -- Blockchain
    blockchain_tx_hash VARCHAR(66),
    blockchain_registered BOOLEAN DEFAULT FALSE,
    
    -- Security
    fraud_score DECIMAL(3,2) DEFAULT 0.0,
    suspension_reason TEXT
);

-- Create indexes
CREATE INDEX idx_license_key ON licenses(license_key);
CREATE INDEX idx_customer_email ON licenses(customer_email);
CREATE INDEX idx_hardware_id ON licenses(hardware_id);
CREATE INDEX idx_status ON licenses(status);
CREATE INDEX idx_expires_at ON licenses(expires_at);

-- Validation logs table
CREATE TABLE validation_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    license_id UUID REFERENCES licenses(id),
    validation_timestamp TIMESTAMP DEFAULT NOW(),
    ip_address INET NOT NULL,
    hardware_id VARCHAR(64),
    user_agent TEXT,
    geographic_location JSONB,
    validation_result VARCHAR(50),
    threat_score DECIMAL(3,2),
    response_time_ms INTEGER
);

-- Create indexes
CREATE INDEX idx_validation_license ON validation_logs(license_id);
CREATE INDEX idx_validation_timestamp ON validation_logs(validation_timestamp);
CREATE INDEX idx_validation_ip ON validation_logs(ip_address);
"""
