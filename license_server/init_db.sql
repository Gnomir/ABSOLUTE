-- A.B.S.O.L.U.T.E. License Server — PostgreSQL Initialization
-- Executed automatically by docker-entrypoint-initdb.d on first start.
-- Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)

-- ── Core licenses table ───────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS licenses (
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

CREATE INDEX IF NOT EXISTS idx_license_key      ON licenses(license_key);
CREATE INDEX IF NOT EXISTS idx_customer_email   ON licenses(customer_email);
CREATE INDEX IF NOT EXISTS idx_hardware_id      ON licenses(hardware_id);
CREATE INDEX IF NOT EXISTS idx_status           ON licenses(status);
CREATE INDEX IF NOT EXISTS idx_expires_at       ON licenses(expires_at);

-- ── Validation audit log ──────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS validation_logs (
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

CREATE INDEX IF NOT EXISTS idx_validation_license   ON validation_logs(license_id);
CREATE INDEX IF NOT EXISTS idx_validation_timestamp ON validation_logs(validation_timestamp);
CREATE INDEX IF NOT EXISTS idx_validation_ip        ON validation_logs(ip_address);

-- ── Client Lab platform ───────────────────────────────────────────────────────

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
