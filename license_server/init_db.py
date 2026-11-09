"""
A.B.S.O.L.U.T.E. License Server - Database Initialization
Creates all tables, indexes, and initial data

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Production-ready database schema
"""

import asyncio
import asyncpg
import os


async def initialize_database():
    """
    Initialize PostgreSQL database with complete schema
    
    Creates:
    - All tables (licenses, validation_logs, threats, 2fa_codes, etc.)
    - Indexes for performance
    - Constraints for data integrity
    - Initial admin user
    - Sample licenses (for testing)
    """
    
    # Get database URL from environment
    # MOD-02 FIX (2026-08-04 audit): never fall back to a built-in default
    # credential pair — fail loudly instead.
    database_url = os.getenv("DATABASE_URL", "")
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL environment variable not set.\n\n"
            "Generate a secure PostgreSQL connection string:\n"
            "  postgresql://username:SECURE_PASSWORD@host:5432/database\n\n"
            "Add to your .env file:\n"
            "  DATABASE_URL=postgresql://absolute_user:"
            "your_secure_password@127.0.0.1:5432/absolute_licenses"
        )

    print("=" * 60)
    print("A.B.S.O.L.U.T.E. Database Initialization")
    print("=" * 60)
    
    # Connect to database
    print("\n[1/7] Connecting to database...")
    conn = await asyncpg.connect(database_url)
    print("✓ Connected successfully")
    
    try:
        # ============================================
        # TABLE 1: LICENSES
        # ============================================
        print("\n[2/7] Creating licenses table...")
        
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS licenses (
                id SERIAL PRIMARY KEY,
                license_key VARCHAR(64) UNIQUE NOT NULL,
                tier VARCHAR(32) NOT NULL CHECK (tier IN (
                    'starter', 'professional', 'enterprise', 'unlimited'
                )),
                status VARCHAR(32) NOT NULL DEFAULT 'active' CHECK (status IN (
                    'active', 'expired', 'suspended', 'cancelled', 'fraud_detected'
                )),
                customer_name VARCHAR(255) NOT NULL,
                customer_email VARCHAR(255) NOT NULL,
                company_name VARCHAR(255),
                hardware_id VARCHAR(64),
                hardware_tolerance_score INTEGER DEFAULT 0,
                fraud_score DECIMAL(5, 4) DEFAULT 0.0,
                suspension_reason TEXT,

                -- License validity
                issued_at TIMESTAMP NOT NULL DEFAULT NOW(),
                expires_at TIMESTAMP NOT NULL,

                -- Usage tracking (added 2026-08-04 audit — auth.py's
                -- validate_license_key()/_increment_validation_count()
                -- and models.LicenseKey have always required these;
                -- they were missing from the production schema)
                last_validated_at TIMESTAMP,
                validation_count INTEGER DEFAULT 0,
                max_validations_per_month INTEGER,

                -- Features
                max_qubits INTEGER NOT NULL,
                modules JSONB DEFAULT '[]',
                concurrent_sessions INTEGER DEFAULT 1,
                
                -- Blockchain
                blockchain_tx_hash VARCHAR(128),
                blockchain_registered BOOLEAN DEFAULT FALSE,
                
                -- Metadata
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
                notes TEXT
            )
        """)
        
        # Indexes for licenses
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_licenses_key 
            ON licenses(license_key)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_licenses_status 
            ON licenses(status)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_licenses_tier 
            ON licenses(tier)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_licenses_expires_at 
            ON licenses(expires_at)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_licenses_hardware_id 
            ON licenses(hardware_id)
        """)
        
        print("✓ Licenses table created with indexes")
        
        # ============================================
        # TABLE 2: VALIDATION LOGS
        # ============================================
        print("\n[3/7] Creating validation_logs table...")
        
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS validation_logs (
                id BIGSERIAL PRIMARY KEY,
                license_key VARCHAR(64) NOT NULL,
                hardware_id VARCHAR(64) NOT NULL,
                ip_address INET NOT NULL,
                user_agent TEXT,
                geographic_location JSONB,
                
                -- Validation result
                validation_result VARCHAR(32) NOT NULL CHECK (
                    validation_result IN (
                        'success', 'failed', 'challenge', 'blocked'
                    )
                ),
                failure_reason VARCHAR(255),
                
                -- Threat detection
                threat_level VARCHAR(32) DEFAULT 'none' CHECK (
                    threat_level IN ('none', 'low', 'medium', 'high', 'critical')
                ),
                threat_indicators JSONB DEFAULT '[]',
                
                -- Session
                session_token VARCHAR(512),
                session_expires_at TIMESTAMP,
                
                -- Timestamp
                validated_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
        """)
        
        # Indexes for validation_logs
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_validation_logs_license 
            ON validation_logs(license_key, validated_at DESC)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_validation_logs_hardware 
            ON validation_logs(hardware_id)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_validation_logs_ip 
            ON validation_logs(ip_address)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_validation_logs_timestamp 
            ON validation_logs(validated_at DESC)
        """)
        
        print("✓ Validation logs table created with indexes")
        
        # ============================================
        # TABLE 3: THREAT RECORDS
        # ============================================
        print("\n[4/7] Creating threat_records table...")
        
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS threat_records (
                id BIGSERIAL PRIMARY KEY,
                license_key VARCHAR(64),
                ip_address INET NOT NULL,
                threat_type VARCHAR(64) NOT NULL,
                severity VARCHAR(32) NOT NULL CHECK (
                    severity IN ('low', 'medium', 'high', 'critical')
                ),
                description TEXT,
                indicators JSONB DEFAULT '{}',
                
                -- Action taken
                action_taken VARCHAR(32) NOT NULL CHECK (
                    action_taken IN ('allow', 'challenge', 'block', 'investigate')
                ),
                
                -- Status
                status VARCHAR(32) DEFAULT 'open' CHECK (
                    status IN ('open', 'investigating', 'resolved', 'false_positive')
                ),
                resolved_by VARCHAR(64),
                resolved_at TIMESTAMP,
                
                -- Timestamp
                detected_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
        """)
        
        # Indexes for threat_records
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_threats_license 
            ON threat_records(license_key)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_threats_ip 
            ON threat_records(ip_address)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_threats_severity 
            ON threat_records(severity, status)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_threats_detected_at 
            ON threat_records(detected_at DESC)
        """)
        
        print("✓ Threat records table created with indexes")
        
        # ============================================
        # TABLE 4: HARDWARE CHANGES
        # ============================================
        print("\n[5/7] Creating hardware_changes table...")
        
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS hardware_changes (
                id BIGSERIAL PRIMARY KEY,
                license_key VARCHAR(64) NOT NULL,
                old_hardware_id VARCHAR(64),
                new_hardware_id VARCHAR(64) NOT NULL,
                change_score INTEGER NOT NULL CHECK (
                    change_score >= 0 AND change_score <= 100
                ),
                changed_components JSONB DEFAULT '[]',
                legitimacy_assessment VARCHAR(32) CHECK (
                    legitimacy_assessment IN ('allow', 'challenge', 'deny')
                ),
                ip_address INET,
                approved_by VARCHAR(64),
                approved_at TIMESTAMP,
                changed_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_hardware_changes_license 
            ON hardware_changes(license_key, changed_at DESC)
        """)
        
        print("✓ Hardware changes table created")
        
        # ============================================
        # TABLE 5: USAGE ANALYTICS
        # ============================================
        print("\n[6/7] Creating usage_analytics table...")
        
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS usage_analytics (
                id BIGSERIAL PRIMARY KEY,
                license_key VARCHAR(64) NOT NULL,
                session_id VARCHAR(64),
                
                -- Usage metrics
                session_duration_seconds INTEGER,
                qubits_processed INTEGER,
                computations_executed INTEGER,
                data_volume_mb DECIMAL(10, 2),
                api_calls_count INTEGER,
                error_count INTEGER DEFAULT 0,
                
                -- Engine used
                engine_type VARCHAR(32) CHECK (
                    engine_type IN (
                        'traditional_simd',
                        'log_tensor',
                        'unlimited_sovereign'
                    )
                ),
                
                -- Timestamp
                started_at TIMESTAMP NOT NULL DEFAULT NOW(),
                completed_at TIMESTAMP
            )
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_usage_analytics_license 
            ON usage_analytics(license_key, started_at DESC)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_usage_analytics_engine 
            ON usage_analytics(engine_type)
        """)
        
        print("✓ Usage analytics table created")
        
        # ============================================
        # TABLE 6: SUBSCRIPTIONS
        # ============================================
        print("\n[7/7] Creating subscriptions table...")
        
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS subscriptions (
                id SERIAL PRIMARY KEY,
                license_key VARCHAR(64) UNIQUE NOT NULL,
                stripe_customer_id VARCHAR(128),
                stripe_subscription_id VARCHAR(128),
                
                -- Subscription details
                plan_tier VARCHAR(32) NOT NULL,
                billing_cycle VARCHAR(32) DEFAULT 'monthly' CHECK (
                    billing_cycle IN ('monthly', 'annual')
                ),
                amount_cents INTEGER NOT NULL,
                currency VARCHAR(3) DEFAULT 'USD',
                
                -- Status
                status VARCHAR(32) DEFAULT 'active' CHECK (
                    status IN (
                        'active', 'past_due', 'cancelled', 'expired'
                    )
                ),
                
                -- Billing
                current_period_start TIMESTAMP,
                current_period_end TIMESTAMP,
                last_payment_at TIMESTAMP,
                last_payment_status VARCHAR(32),
                
                -- Timestamp
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMP NOT NULL DEFAULT NOW()
            )
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_subscriptions_license 
            ON subscriptions(license_key)
        """)
        
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_subscriptions_stripe 
            ON subscriptions(stripe_customer_id)
        """)
        
        print("✓ Subscriptions table created")

        # ============================================
        # TABLE 7: API KEYS (admin API authentication)
        # ============================================
        # Added 2026-08-04 audit: routes/admin.py depends on this table
        # (X-API-Key header lookup) but it was never in the production
        # schema — every admin endpoint was unreachable against real
        # PostgreSQL. Column names match the SQLite dev schema
        # (setup_local_db.py) for parity between backends.
        print("\n[8/10] Creating api_keys table...")

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                id SERIAL PRIMARY KEY,
                key VARCHAR(128) UNIQUE NOT NULL,
                owner_email VARCHAR(255) NOT NULL,
                role VARCHAR(32) NOT NULL CHECK (
                    role IN ('user', 'admin', 'super_admin')
                ),
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                expires_at TIMESTAMP,
                is_active BOOLEAN DEFAULT TRUE,
                last_used_at TIMESTAMP,
                usage_count INTEGER DEFAULT 0
            )
        """)

        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_api_keys_key
            ON api_keys(key)
        """)

        print("✓ API keys table created")

        # ============================================
        # CREATE FUNCTIONS
        # ============================================
        print("\n[9/10] Creating database functions...")
        
        # Function to update updated_at timestamp
        await conn.execute("""
            CREATE OR REPLACE FUNCTION update_updated_at_column()
            RETURNS TRIGGER AS $$
            BEGIN
                NEW.updated_at = NOW();
                RETURN NEW;
            END;
            $$ language 'plpgsql'
        """)
        
        # Create triggers
        await conn.execute("""
            DROP TRIGGER IF EXISTS update_licenses_updated_at 
            ON licenses
        """)
        
        await conn.execute("""
            CREATE TRIGGER update_licenses_updated_at
                BEFORE UPDATE ON licenses
                FOR EACH ROW
                EXECUTE FUNCTION update_updated_at_column()
        """)
        
        await conn.execute("""
            DROP TRIGGER IF EXISTS update_subscriptions_updated_at 
            ON subscriptions
        """)
        
        await conn.execute("""
            CREATE TRIGGER update_subscriptions_updated_at
                BEFORE UPDATE ON subscriptions
                FOR EACH ROW
                EXECUTE FUNCTION update_updated_at_column()
        """)
        
        print("✓ Database functions and triggers created")
        
        # ============================================
        # INSERT SAMPLE DATA
        # ============================================
        print("\n[9/9] Inserting sample data...")
        
        # Check if sample data exists
        existing = await conn.fetchval(
            "SELECT COUNT(*) FROM licenses"
        )
        
        if existing == 0:
            # Insert sample licenses
            await conn.execute("""
                INSERT INTO licenses (
                    license_key, tier, status, customer_name,
                    customer_email, company_name, hardware_id,
                    issued_at, expires_at, max_qubits,
                    modules, concurrent_sessions
                ) VALUES
                (
                    'ABS-STR-2026-TEST001',
                    'starter',
                    'active',
                    'Test User',
                    'test@example.com',
                    'Test Company',
                    'test_hardware_id_1',
                    NOW(),
                    NOW() + INTERVAL '30 days',
                    1023,
                    '["basic_optimization"]',
                    1
                ),
                (
                    'ABS-PRO-2026-TEST002',
                    'professional',
                    'active',
                    'Professional User',
                    'pro@example.com',
                    'Professional Corp',
                    'test_hardware_id_2',
                    NOW(),
                    NOW() + INTERVAL '365 days',
                    5000000000,
                    '["finance", "logistics"]',
                    3
                ),
                (
                    'ABS-ENT-2026-TEST003',
                    'enterprise',
                    'active',
                    'Enterprise Admin',
                    'admin@enterprise.com',
                    'Enterprise Inc',
                    'test_hardware_id_3',
                    NOW(),
                    NOW() + INTERVAL '365 days',
                    5000000000,
                    '["finance", "logistics", "pharma", "government"]',
                    10
                )
            """)
            
            print("✓ Sample licenses inserted (3)")
        else:
            print(f"✓ Database already contains {existing} licenses")
        
        # ============================================
        # GRANT PERMISSIONS
        # ============================================
        print("\n[10/10] Setting up permissions...")
        
        # Grant usage on sequences
        await conn.execute("""
            GRANT USAGE ON ALL SEQUENCES IN SCHEMA public 
            TO CURRENT_USER
        """)
        
        # Grant all on tables
        await conn.execute("""
            GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public 
            TO CURRENT_USER
        """)
        
        print("✓ Permissions configured")
        
        # ============================================
        # FINAL STATISTICS
        # ============================================
        print("\n" + "=" * 60)
        print("DATABASE INITIALIZATION COMPLETE")
        print("=" * 60)
        
        # Get table count
        table_count = await conn.fetchval("""
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_type = 'BASE TABLE'
        """)
        
        # Get license count
        license_count = await conn.fetchval(
            "SELECT COUNT(*) FROM licenses"
        )
        
        print(f"\nTables created: {table_count}")
        print(f"Licenses in database: {license_count}")
        print(f"Database URL: {database_url.split('@')[-1]}")
        
        print("\n[PASS] Database is ready for production!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n[FAIL] Database initialization failed: {e}")
        raise
    finally:
        await conn.close()


async def reset_database():
    """
    Reset database (drop all tables and recreate)
    
    WARNING: This will delete ALL data!
    """
    # MOD-02 FIX (2026-08-04 audit): never fall back to a built-in default
    # credential pair — fail loudly instead.
    database_url = os.getenv("DATABASE_URL", "")
    if not database_url:
        raise RuntimeError("DATABASE_URL environment variable not set.")

    print("[WARN]  WARNING: This will delete ALL data!")
    print("Continuing in 5 seconds... (Ctrl+C to cancel)")
    
    import time
    time.sleep(5)
    
    conn = await asyncpg.connect(database_url)
    
    try:
        # Drop all tables
        await conn.execute("""
            DROP TABLE IF EXISTS subscriptions CASCADE
        """)
        await conn.execute("""
            DROP TABLE IF EXISTS usage_analytics CASCADE
        """)
        await conn.execute("""
            DROP TABLE IF EXISTS hardware_changes CASCADE
        """)
        await conn.execute("""
            DROP TABLE IF EXISTS threat_records CASCADE
        """)
        await conn.execute("""
            DROP TABLE IF EXISTS validation_logs CASCADE
        """)
        await conn.execute("""
            DROP TABLE IF EXISTS licenses CASCADE
        """)
        
        print("✓ All tables dropped")
        
        # Recreate
        await initialize_database()
        
    finally:
        await conn.close()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--reset":
        asyncio.run(reset_database())
    else:
        asyncio.run(initialize_database())
