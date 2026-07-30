-- Initialization script for Nova Proof PostgreSQL database
-- Creates all necessary tables for the RealityForge system

-- Create clients table
CREATE TABLE IF NOT EXISTS clients (
    id SERIAL PRIMARY KEY,
    client_uuid VARCHAR(255) UNIQUE NOT NULL,
    company_name VARCHAR(255) NOT NULL,
    contact_person VARCHAR(255),
    email VARCHAR(255) NOT NULL,
    api_key VARCHAR(255) UNIQUE NOT NULL,
    max_concurrent_agents INTEGER DEFAULT 12,
    subscription_type VARCHAR(50) DEFAULT 'basic',
    subscription_start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    subscription_end_date TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_license_check TIMESTAMP,
    integrity_checksum VARCHAR(255),
    threat_detection_enabled BOOLEAN DEFAULT true,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP
);

-- Create agents table
CREATE TABLE IF NOT EXISTS agents (
    id SERIAL PRIMARY KEY,
    client_id INTEGER,
    agent_uuid VARCHAR(255) UNIQUE NOT NULL,
    agent_name VARCHAR(255) NOT NULL,
    status VARCHAR(50) DEFAULT 'idle',
    ip_address VARCHAR(255),
    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_verification TIMESTAMP,
    verification_results TEXT,
    threat_level INTEGER DEFAULT 0,
    is_compromised BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    integrity_monitored BOOLEAN DEFAULT true,
    self_protection_enabled BOOLEAN DEFAULT true,
    last_self_check TIMESTAMP,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP,
    FOREIGN KEY (client_id) REFERENCES clients (id)
);

-- Create verification_results table
CREATE TABLE IF NOT EXISTS verification_results (
    id SERIAL PRIMARY KEY,
    agent_id INTEGER,
    client_id INTEGER,
    project_hash VARCHAR(255) NOT NULL,
    verification_status VARCHAR(50) NOT NULL,
    proof_metadata TEXT,
    complexity_units REAL,
    verification_duration_ms INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    anomaly_score REAL DEFAULT 0.0000,
    threat_indicators TEXT,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP,
    FOREIGN KEY (agent_id) REFERENCES agents (id),
    FOREIGN KEY (client_id) REFERENCES clients (id)
);

-- Create security_events table
CREATE TABLE IF NOT EXISTS security_events (
    id SERIAL PRIMARY KEY,
    agent_id INTEGER,
    client_id INTEGER,
    event_type VARCHAR(255) NOT NULL,
    severity VARCHAR(50) NOT NULL,
    description TEXT,
    event_data TEXT,
    resolved BOOLEAN DEFAULT false,
    resolution_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP,
    FOREIGN KEY (agent_id) REFERENCES agents (id),
    FOREIGN KEY (client_id) REFERENCES clients (id)
);

-- Create system_users table
CREATE TABLE IF NOT EXISTS system_users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(255) UNIQUE NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'user',
    status VARCHAR(50) NOT NULL DEFAULT 'active',
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP,
    two_factor_enabled BOOLEAN DEFAULT false,
    password_reset_token VARCHAR(255),
    password_reset_expires TIMESTAMP,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP
);

-- Create system_config table
CREATE TABLE IF NOT EXISTS system_config (
    id SERIAL PRIMARY KEY,
    config_key VARCHAR(255) UNIQUE NOT NULL,
    config_value TEXT,
    config_type VARCHAR(50) DEFAULT 'string',
    description TEXT,
    category VARCHAR(255) DEFAULT 'general',
    is_sensitive BOOLEAN DEFAULT false,
    is_dynamic BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP
);

-- Create website_settings table
CREATE TABLE IF NOT EXISTS website_settings (
    id SERIAL PRIMARY KEY,
    setting_key VARCHAR(255) NOT NULL,
    setting_value TEXT,
    setting_type VARCHAR(50) DEFAULT 'string',
    description TEXT,
    client_id INTEGER,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP,
    FOREIGN KEY (client_id) REFERENCES clients (id),
    UNIQUE(setting_key, client_id)
);

-- Create repositories table
CREATE TABLE IF NOT EXISTS repositories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    type VARCHAR(255) NOT NULL,
    status VARCHAR(50) DEFAULT 'active',
    description TEXT,
    client_id INTEGER,
    last_commit_hash VARCHAR(255),
    last_commit_timestamp TIMESTAMP,
    branch VARCHAR(255) DEFAULT 'main',
    url VARCHAR(255),
    is_public BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP,
    FOREIGN KEY (client_id) REFERENCES clients (id)
);

-- Create digital_specnaz_agents table
CREATE TABLE IF NOT EXISTS digital_specnaz_agents (
    id SERIAL PRIMARY KEY,
    agent_type VARCHAR(255) UNIQUE NOT NULL,
    specialty VARCHAR(255) NOT NULL,
    description TEXT,
    is_core BOOLEAN DEFAULT true,
    status VARCHAR(50) DEFAULT 'standby',
    tasks_completed INTEGER DEFAULT 0,
    efficiency REAL DEFAULT 1.0000,
    linear_math_certainty REAL DEFAULT 1.0000,
    last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP
);

-- Create linear_math_operations table
CREATE TABLE IF NOT EXISTS linear_math_operations (
    id SERIAL PRIMARY KEY,
    operation_type VARCHAR(255) NOT NULL,
    complexity_theoretical VARCHAR(50) DEFAULT 'O(sqrt(N))',
    complexity_actual REAL,
    duration_ms REAL,
    success BOOLEAN DEFAULT true,
    mathematical_certainty REAL DEFAULT 1.0000,
    client_id INTEGER,
    agent_id INTEGER,
    metadata TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP
);

-- Create website_content table
CREATE TABLE IF NOT EXISTS website_content (
    id SERIAL PRIMARY KEY,
    content_type VARCHAR(255) NOT NULL,
    content_key VARCHAR(255) NOT NULL,
    title VARCHAR(255),
    content TEXT,
    metadata TEXT,
    is_published BOOLEAN DEFAULT true,
    published_at TIMESTAMP,
    author_id INTEGER,
    client_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP,
    UNIQUE(content_key, client_id)
);

-- Create security_hardening table
CREATE TABLE IF NOT EXISTS security_hardening (
    id SERIAL PRIMARY KEY,
    temper_level INTEGER NOT NULL,
    parameter_name VARCHAR(255) NOT NULL,
    parameter_value TEXT,
    description TEXT,
    is_active BOOLEAN DEFAULT true,
    compliance_standard VARCHAR(255),
    pqc_compliant BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP
);

-- Create security_audit table
CREATE TABLE IF NOT EXISTS security_audit (
    id SERIAL PRIMARY KEY,
    audit_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    temper_level INTEGER,
    pqc_compliant BOOLEAN DEFAULT false,
    vulnerabilities_found INTEGER DEFAULT 0,
    security_score INTEGER DEFAULT 100,
    audit_results TEXT,
    auditor_user_id INTEGER,
    findings_description TEXT,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP
);

-- Create system_metrics table
CREATE TABLE IF NOT EXISTS system_metrics (
    id SERIAL PRIMARY KEY,
    metric_type VARCHAR(255) NOT NULL,
    metric_value REAL NOT NULL,
    unit VARCHAR(50),
    client_id INTEGER,
    agent_id INTEGER,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sync_status VARCHAR(50) DEFAULT 'pending',
    last_sync TIMESTAMP
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_clients_api_key ON clients(api_key);
CREATE INDEX IF NOT EXISTS idx_agents_client_id ON agents(client_id);
CREATE INDEX IF NOT EXISTS idx_agents_status ON agents(status);
CREATE INDEX IF NOT EXISTS idx_verification_results_client_id ON verification_results(client_id);
CREATE INDEX IF NOT EXISTS idx_security_events_client_id ON security_events(client_id);
CREATE INDEX IF NOT EXISTS idx_system_users_username ON system_users(username);
CREATE INDEX IF NOT EXISTS idx_system_config_category ON system_config(category);
CREATE INDEX IF NOT EXISTS idx_system_config_is_dynamic ON system_config(is_dynamic);
CREATE INDEX IF NOT EXISTS idx_website_settings_client_id ON website_settings(client_id);
CREATE INDEX IF NOT EXISTS idx_repositories_client_id ON repositories(client_id);
CREATE INDEX IF NOT EXISTS idx_repositories_status ON repositories(status);
CREATE INDEX IF NOT EXISTS idx_linear_math_operations_client_id ON linear_math_operations(client_id);
CREATE INDEX IF NOT EXISTS idx_linear_math_operations_created_at ON linear_math_operations(created_at);
CREATE INDEX IF NOT EXISTS idx_system_metrics_client_id ON system_metrics(client_id);
CREATE INDEX IF NOT EXISTS idx_system_metrics_metric_type ON system_metrics(metric_type);
CREATE INDEX IF NOT EXISTS idx_system_metrics_recorded_at ON system_metrics(recorded_at);
CREATE INDEX IF NOT EXISTS idx_website_content_client_id ON website_content(client_id);
CREATE INDEX IF NOT EXISTS idx_website_content_content_type ON website_content(content_type);
CREATE INDEX IF NOT EXISTS idx_security_events_event_type ON security_events(event_type);

-- Populate system_config with default values
INSERT INTO system_config (config_key, config_value, config_type, description, category, is_sensitive, is_dynamic) VALUES 
('ENVIRONMENT', 'containerized', 'string', 'Configuration parameter: ENVIRONMENT', 'environment', false, true) ON CONFLICT (config_key) DO NOTHING,
('DEBUG_MODE', 'false', 'boolean', 'Configuration parameter: DEBUG_MODE', 'general', false, true) ON CONFLICT (config_key) DO NOTHING,
('DUAL_CORE_ENABLED', 'true', 'boolean', 'Configuration parameter: DUAL_CORE_ENABLED', 'dual_core', false, true) ON CONFLICT (config_key) DO NOTHING,
('LINEAR_QUANTUM_MATH_ENABLED', 'true', 'boolean', 'Configuration parameter: LINEAR_QUANTUM_MATH_ENABLED', 'linear_mathematics', false, true) ON CONFLICT (config_key) DO NOTHING,
('ASYMPTOTIC_COMPLEXITY_TARGET', 'O(sqrt(N))', 'string', 'Configuration parameter: ASYMPTOTIC_COMPLEXITY_TARGET', 'linear_mathematics', false, true) ON CONFLICT (config_key) DO NOTHING,
('DETERMINISTIC_MEASUREMENT', 'true', 'boolean', 'Configuration parameter: DETERMINISTIC_MEASUREMENT', 'general', false, true) ON CONFLICT (config_key) DO NOTHING,
('MATHEMATICAL_CERTAINTY_REQUIRED', 'true', 'boolean', 'Configuration parameter: MATHEMATICAL_CERTAINTY_REQUIRED', 'linear_mathematics', false, true) ON CONFLICT (config_key) DO NOTHING,
('LINEAR_MATHEMATICS_ENGINE_ENABLED', 'true', 'boolean', 'Configuration parameter: LINEAR_MATHEMATICS_ENGINE_ENABLED', 'linear_mathematics', false, true) ON CONFLICT (config_key) DO NOTHING,
('LINEAR_MATHEMATICS_CERTAINTY_THRESHOLD', '0.99', 'float', 'Configuration parameter: LINEAR_MATHEMATICS_CERTAINTY_THRESHOLD', 'linear_mathematics', false, true) ON CONFLICT (config_key) DO NOTHING,
('SECURITY_TEMPER_LEVELS', '7', 'integer', 'Configuration parameter: SECURITY_TEMPER_LEVELS', 'security', false, true) ON CONFLICT (config_key) DO NOTHING,
('NIST_PQC_FIPS_203_204_205_ENABLED', 'true', 'boolean', 'Configuration parameter: NIST_PQC_FIPS_203_204_205_ENABLED', 'security', false, true) ON CONFLICT (config_key) DO NOTHING,
('FORGE_MIND_COORDINATION_ENABLED', 'true', 'boolean', 'Configuration parameter: FORGE_MIND_COORDINATION_ENABLED', 'general', false, true) ON CONFLICT (config_key) DO NOTHING,
('DB_FALLBACK_ENABLED', 'true', 'boolean', 'Configuration parameter: DB_FALLBACK_ENABLED', 'database', false, true) ON CONFLICT (config_key) DO NOTHING,
('DB_MONITORING_INTERVAL', '5', 'integer', 'Configuration parameter: DB_MONITORING_INTERVAL', 'database', false, true) ON CONFLICT (config_key) DO NOTHING,
('DB_SYNC_INTERVAL', '30', 'integer', 'Configuration parameter: DB_SYNC_INTERVAL', 'database', false, true) ON CONFLICT (config_key) DO NOTHING,
('LOG_LEVEL', 'INFO', 'string', 'Configuration parameter: LOG_LEVEL', 'logging', false, true) ON CONFLICT (config_key) DO NOTHING;
