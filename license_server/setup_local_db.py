"""
A.B.S.O.L.U.T.E. License Server - Local Database Setup (SQLite)

Creates all required tables, indexes, and test data
for local development and testing.
"""
import sqlite3
import os
from datetime import datetime, timedelta
import uuid

# Database path
DB_PATH = os.path.join(
    os.path.dirname(__file__),
    '..',
    'data',
    'license_server.db'
)


def create_database():
    """Create SQLite database with all tables and indexes"""
    
    print("=" * 70)
    print("  A.B.S.O.L.U.T.E. LICENSE SERVER - LOCAL DATABASE SETUP")
    print("=" * 70)
    
    # Ensure data directory exists
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    # Connect to SQLite
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Enable WAL mode for better performance
    cursor.execute("PRAGMA journal_mode=WAL")
    
    print("\n✅ Database created:", DB_PATH)
    
    return conn, cursor


def create_tables(cursor):
    """Create all required tables"""
    
    print("\n--- Creating Tables ---")
    
    # Table 1: Licenses
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS licenses (
            id TEXT PRIMARY KEY,
            license_key TEXT UNIQUE NOT NULL,
            tier TEXT NOT NULL CHECK (
                tier IN ('starter', 'professional', 'enterprise', 'unlimited')
            ),
            status TEXT NOT NULL CHECK (
                status IN ('active', 'expired', 'suspended', 'cancelled', 'fraud_detected')
            ),
            customer_email TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            company_name TEXT,
            hardware_id TEXT,
            hardware_tolerance_score INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            expires_at TEXT NOT NULL,
            last_validated_at TEXT,
            validation_count INTEGER DEFAULT 0,
            max_validations_per_month INTEGER,
            modules TEXT DEFAULT '[]',
            blockchain_tx_hash TEXT,
            blockchain_registered INTEGER DEFAULT 0,
            fraud_score REAL DEFAULT 0.0,
            suspension_reason TEXT
        )
    """)
    print("✅ Table: licenses")
    
    # Table 2: Validation Logs
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS validation_logs (
            id TEXT PRIMARY KEY,
            license_id TEXT REFERENCES licenses(id),
            validation_timestamp TEXT DEFAULT (datetime('now')),
            ip_address TEXT NOT NULL,
            hardware_id TEXT,
            user_agent TEXT,
            geographic_location TEXT,
            validation_result TEXT,
            threat_score REAL,
            response_time_ms INTEGER
        )
    """)
    print("✅ Table: validation_logs")
    
    # Table 3: Hardware Fingerprints
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS hardware_fingerprints (
            id TEXT PRIMARY KEY,
            license_id TEXT REFERENCES licenses(id),
            fingerprint_hash TEXT UNIQUE NOT NULL,
            cpu_id TEXT,
            cpu_cores INTEGER,
            system_uuid TEXT,
            bios_version TEXT,
            mac_address TEXT,
            disk_serial TEXT,
            gpu_id TEXT,
            ram_amount_mb INTEGER,
            os_version TEXT,
            os_architecture TEXT,
            tpm_public_key TEXT,
            tpm_version TEXT,
            first_seen TEXT DEFAULT (datetime('now')),
            last_seen TEXT DEFAULT (datetime('now')),
            validation_count INTEGER DEFAULT 0,
            is_trusted INTEGER DEFAULT 1
        )
    """)
    print("✅ Table: hardware_fingerprints")
    
    # Table 4: Threat Events
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS threat_events (
            id TEXT PRIMARY KEY,
            license_id TEXT REFERENCES licenses(id),
            threat_type TEXT NOT NULL,
            threat_level TEXT NOT NULL CHECK (
                threat_level IN ('low', 'medium', 'high', 'critical')
            ),
            ip_address TEXT,
            hardware_id TEXT,
            details TEXT,
            detected_at TEXT DEFAULT (datetime('now')),
            action_taken TEXT,
            resolved INTEGER DEFAULT 0
        )
    """)
    print("✅ Table: threat_events")
    
    # Table 5: Blockchain Transactions
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS blockchain_transactions (
            id TEXT PRIMARY KEY,
            license_id TEXT REFERENCES licenses(id),
            transaction_hash TEXT UNIQUE NOT NULL,
            block_number INTEGER,
            network TEXT DEFAULT 'polygon',
            status TEXT NOT NULL CHECK (
                status IN ('pending', 'confirmed', 'failed')
            ),
            confirmations INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            confirmed_at TEXT
        )
    """)
    print("✅ Table: blockchain_transactions")
    
    # Table 6: Sessions
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            license_id TEXT REFERENCES licenses(id),
            session_token TEXT UNIQUE NOT NULL,
            hardware_id TEXT,
            ip_address TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            expires_at TEXT NOT NULL,
            is_active INTEGER DEFAULT 1
        )
    """)
    print("✅ Table: sessions")
    
    # Table 7: API Keys
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS api_keys (
            id TEXT PRIMARY KEY,
            key TEXT UNIQUE NOT NULL,
            owner_email TEXT NOT NULL,
            role TEXT NOT NULL CHECK (
                role IN ('user', 'admin', 'super_admin')
            ),
            created_at TEXT DEFAULT (datetime('now')),
            expires_at TEXT,
            is_active INTEGER DEFAULT 1,
            last_used_at TEXT,
            usage_count INTEGER DEFAULT 0
        )
    """)
    print("✅ Table: api_keys")

    # Table 8: Client Labs (isolated dev environments)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS client_labs (
            id TEXT PRIMARY KEY,
            lab_id TEXT UNIQUE NOT NULL,
            organization_name TEXT NOT NULL,
            license_key TEXT NOT NULL REFERENCES licenses(license_key),
            isolation_namespace TEXT UNIQUE NOT NULL,
            allowed_qubit_limit INTEGER NOT NULL DEFAULT 1023,
            sdk_version TEXT NOT NULL DEFAULT '1.0.0',
            lab_status TEXT NOT NULL DEFAULT 'pending' CHECK (
                lab_status IN ('pending', 'active', 'suspended', 'terminated')
            ),
            allowed_modules TEXT DEFAULT '[]',
            created_at TEXT DEFAULT (datetime('now')),
            activated_at TEXT,
            contact_email TEXT
        )
    """)
    print("✅ Table: client_labs")

    # Table 9: Client Modules (modules built by clients in their Lab)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS client_modules (
            id TEXT PRIMARY KEY,
            module_id TEXT UNIQUE NOT NULL,
            lab_id TEXT NOT NULL REFERENCES client_labs(lab_id),
            module_name TEXT NOT NULL,
            module_version TEXT NOT NULL,
            checksum_sha256 TEXT NOT NULL,
            signature TEXT NOT NULL,
            module_status TEXT NOT NULL DEFAULT 'draft' CHECK (
                module_status IN ('draft', 'certified', 'published', 'revoked')
            ),
            description TEXT DEFAULT '',
            published_at TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            revoked_at TEXT,
            revoke_reason TEXT,
            UNIQUE (lab_id, module_name, module_version)
        )
    """)
    print("✅ Table: client_modules")

    # Table 10: Update Packages (A.B.S.O.L.U.T.E. → clients)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS update_packages (
            id TEXT PRIMARY KEY,
            update_id TEXT UNIQUE NOT NULL,
            version TEXT NOT NULL,
            priority TEXT NOT NULL CHECK (
                priority IN ('critical', 'security', 'feature')
            ),
            title TEXT NOT NULL,
            description TEXT,
            checksum_sha256 TEXT NOT NULL,
            signature TEXT NOT NULL,
            min_sdk_version TEXT NOT NULL DEFAULT '1.0.0',
            target_tiers TEXT DEFAULT '[]',
            published_at TEXT DEFAULT (datetime('now')),
            changelog_url TEXT DEFAULT ''
        )
    """)
    print("✅ Table: update_packages")

    # Table 11: Client Update Status (tracks which clients applied which updates)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS client_update_status (
            id TEXT PRIMARY KEY,
            lab_id TEXT NOT NULL REFERENCES client_labs(lab_id),
            update_id TEXT NOT NULL REFERENCES update_packages(update_id),
            acknowledged INTEGER DEFAULT 0,
            applied_at TEXT,
            UNIQUE (lab_id, update_id)
        )
    """)
    print("✅ Table: client_update_status")


def create_indexes(cursor):
    """Create indexes for performance"""
    
    print("\n--- Creating Indexes ---")
    
    indexes = [
        ("idx_license_key", "licenses", "license_key"),
        ("idx_customer_email", "licenses", "customer_email"),
        ("idx_hardware_id", "licenses", "hardware_id"),
        ("idx_status", "licenses", "status"),
        ("idx_expires_at", "licenses", "expires_at"),
        ("idx_validation_license", "validation_logs", "license_id"),
        ("idx_validation_timestamp", "validation_logs", "validation_timestamp"),
        ("idx_fingerprint_hash", "hardware_fingerprints", "fingerprint_hash"),
        ("idx_threat_license", "threat_events", "license_id"),
        ("idx_threat_type", "threat_events", "threat_type"),
        ("idx_session_token", "sessions", "session_token"),
        ("idx_api_key",          "api_keys",             "key"),
        ("idx_lab_license",      "client_labs",          "license_key"),
        ("idx_lab_status",       "client_labs",          "lab_status"),
        ("idx_module_lab",       "client_modules",       "lab_id"),
        ("idx_module_status",    "client_modules",       "module_status"),
        ("idx_update_priority",  "update_packages",      "priority"),
        ("idx_update_status_lab","client_update_status", "lab_id"),
    ]
    
    for idx_name, table, column in indexes:
        cursor.execute(
            f"CREATE INDEX IF NOT EXISTS {idx_name} ON {table}({column})"
        )
        print(f"✅ Index: {idx_name}")


def insert_test_data(cursor):
    """Insert test data for development"""
    
    print("\n--- Inserting Test Data ---")
    
    # Test License 1: ENTERPRISE (active)
    license_id_1 = str(uuid.uuid4())
    expires_1 = (datetime.now() + timedelta(days=365)).isoformat()
    
    cursor.execute("""
        INSERT OR IGNORE INTO licenses (
            id, license_key, tier, status, customer_email,
            customer_name, company_name, hardware_id,
            expires_at, max_validations_per_month, modules,
            fraud_score
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        license_id_1,
        "ABS-ENT-2026-TEST0001",
        "enterprise",
        "active",
        "test@absolute.com",
        "Test User",
        "Test Company",
        "test_hw_001",
        expires_1,
        10000,
        '["chemistry", "optimization", "amplitude", "blockchain"]',
        0.0
    ))
    print("✅ Test License: ABS-ENT-2026-TEST0001 (Enterprise)")
    
    # Test License 2: PROFESSIONAL (active)
    license_id_2 = str(uuid.uuid4())
    expires_2 = (datetime.now() + timedelta(days=180)).isoformat()
    
    cursor.execute("""
        INSERT OR IGNORE INTO licenses (
            id, license_key, tier, status, customer_email,
            customer_name, hardware_id, expires_at,
            max_validations_per_month, modules
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        license_id_2,
        "ABS-PRO-2026-TEST0002",
        "professional",
        "active",
        "pro@absolute.com",
        "Pro User",
        "test_hw_002",
        expires_2,
        5000,
        '["chemistry", "optimization"]'
    ))
    print("✅ Test License: ABS-PRO-2026-TEST0002 (Professional)")
    
    # Test License 3: STARTER (active)
    license_id_3 = str(uuid.uuid4())
    expires_3 = (datetime.now() + timedelta(days=30)).isoformat()
    
    cursor.execute("""
        INSERT OR IGNORE INTO licenses (
            id, license_key, tier, status, customer_email,
            customer_name, hardware_id, expires_at,
            max_validations_per_month, modules
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        license_id_3,
        "ABS-STR-2026-TEST0003",
        "starter",
        "active",
        "starter@absolute.com",
        "Starter User",
        "test_hw_003",
        expires_3,
        1000,
        '["chemistry"]'
    ))
    print("✅ Test License: ABS-STR-2026-TEST0003 (Starter)")
    
    # Test Hardware Fingerprint
    fp_id = str(uuid.uuid4())
    cursor.execute("""
        INSERT OR IGNORE INTO hardware_fingerprints (
            id, license_id, fingerprint_hash, cpu_id,
            cpu_cores, mac_address, ram_amount_mb,
            os_version, os_architecture, is_trusted
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        fp_id,
        license_id_1,
        "a7f3c9e2d8b4f1a6c5e9d3b7f2a8c4e1d6b9f3a7c2e8d4b1f6a9c3e7d2b8f4a1",
        "test_cpu_001",
        8,
        "00:11:22:33:44:55",
        16384,
        "Windows 11",
        "x86_64",
        1
    ))
    print("✅ Test Hardware Fingerprint")
    
    # Test API Keys
    api_key_1 = str(uuid.uuid4())
    cursor.execute("""
        INSERT OR IGNORE INTO api_keys (
            id, key, owner_email, role, expires_at, is_active
        ) VALUES (?, ?, ?, ?, ?, ?)
    """, (
        str(uuid.uuid4()),
        f"sk_test_{api_key_1}",
        "admin@absolute.com",
        "super_admin",
        None,
        1
    ))
    print("✅ Test API Key (super_admin)")
    
    # Test Session
    session_id = str(uuid.uuid4())
    session_expires = (datetime.now() + timedelta(hours=24)).isoformat()
    
    cursor.execute("""
        INSERT OR IGNORE INTO sessions (
            id, license_id, session_token, hardware_id,
            ip_address, expires_at, is_active
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        session_id,
        license_id_1,
        f"session_token_{session_id}",
        "test_hw_001",
        "127.0.0.1",
        session_expires,
        1
    ))
    print("✅ Test Session")


def verify_database(cursor):
    """Verify database setup"""
    
    print("\n--- Verification ---")
    
    # Count tables
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name NOT LIKE 'sqlite_%'
    """)
    tables = cursor.fetchall()
    print(f"✅ Tables created: {len(tables)}")
    for table in tables:
        print(f"   - {table[0]}")
    
    # Count indexes
    cursor.execute("SELECT name FROM sqlite_master WHERE type='index'")
    indexes = cursor.fetchall()
    print(f"✅ Indexes created: {len(indexes)}")
    
    # Count test licenses
    cursor.execute("SELECT COUNT(*) FROM licenses")
    license_count = cursor.fetchone()[0]
    print(f"✅ Test licenses: {license_count}")
    
    # Count test API keys
    cursor.execute("SELECT COUNT(*) FROM api_keys")
    api_key_count = cursor.fetchone()[0]
    print(f"✅ Test API keys: {api_key_count}")


def main():
    """Main setup function"""
    
    # Create database
    conn, cursor = create_database()
    
    try:
        # Create tables
        create_tables(cursor)
        
        # Create indexes
        create_indexes(cursor)
        
        # Insert test data
        insert_test_data(cursor)
        
        # Verify
        verify_database(cursor)
        
        # Commit
        conn.commit()
        
        print("\n" + "=" * 70)
        print("  ✅ DATABASE SETUP COMPLETE")
        print("=" * 70)
        print(f"\n📁 Database file: {DB_PATH}")
        print(f"📊 Tables: 11  (+ client_labs, client_modules, update_packages, client_update_status)")
        print(f"🔑 Indexes: 19")
        print(f"🧪 Test licenses: 3 (Enterprise, Pro, Starter)")
        print(f"🔐 Test API keys: 1 (super_admin)")
        print("\n🚀 Ready for testing!")
        print("=" * 70)
        
    except Exception as e:
        conn.rollback()
        print(f"\n❌ Database setup failed: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
