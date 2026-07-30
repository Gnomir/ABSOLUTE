#!/usr/bin/env python3
"""
Quick fix: Run SQL directly to create missing business tables
"""

from sqlalchemy import create_engine, text

DB_URL = (
    'postgresql://absolute:absolute_dev_password_2026'
    '@127.0.0.1:5432/absolute'
)

engine = create_engine(DB_URL)

print("Creating business tables directly...")

with engine.connect() as conn:
    # Drop alembic_version to start fresh
    conn.execute(text('DROP TABLE IF EXISTS alembic_version CASCADE'))
    conn.commit()
    print("✅ Dropped alembic_version")

    # Create charity_allocations
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS charity_allocations (
            id SERIAL PRIMARY KEY,
            total_revenue FLOAT NOT NULL,
            charity_amount FLOAT NOT NULL,
            charity_percent FLOAT DEFAULT 0.60,
            charity_fund VARCHAR(255) DEFAULT 'Come Back Alive Foundation',
            allocation_date TIMESTAMP WITH TIME ZONE DEFAULT NOW()
        )
    """))
    conn.commit()
    print("✅ Created charity_allocations")

    # Create customers
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS customers (
            id SERIAL PRIMARY KEY,
            customer_id VARCHAR(255) UNIQUE NOT NULL,
            company_name VARCHAR(255) NOT NULL,
            contact_email VARCHAR(255) NOT NULL,
            plan_type VARCHAR(50) DEFAULT 'beta',
            monthly_revenue FLOAT DEFAULT 0.0,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
            status VARCHAR(50) DEFAULT 'active'
        )
    """))
    conn.commit()
    print("✅ Created customers")

    # Create usage_logs
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS usage_logs (
            id SERIAL PRIMARY KEY,
            customer_id VARCHAR(255) NOT NULL REFERENCES customers(customer_id),
            endpoint VARCHAR(255) NOT NULL,
            qubit_count INTEGER NOT NULL,
            computation_time FLOAT NOT NULL,
            timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW()
        )
    """))
    conn.commit()
    print("✅ Created usage_logs")

    # Create billing
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS billing (
            id SERIAL PRIMARY KEY,
            customer_id VARCHAR(255) NOT NULL REFERENCES customers(customer_id),
            amount FLOAT NOT NULL,
            currency VARCHAR(10) DEFAULT 'USD',
            billing_period VARCHAR(50) NOT NULL,
            paid BOOLEAN DEFAULT false,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
        )
    """))
    conn.commit()
    print("✅ Created billing")

    # Create missions
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS missions (
            id SERIAL PRIMARY KEY,
            mission_id VARCHAR(255) UNIQUE NOT NULL,
            qubits INTEGER NOT NULL,
            target_count INTEGER NOT NULL,
            timestamp VARCHAR(50) NOT NULL,
            status VARCHAR(50) DEFAULT 'running'
        )
    """))
    conn.commit()
    print("✅ Created missions")

    # Create verification_logs
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS verification_logs (
            id SERIAL PRIMARY KEY,
            mission_id VARCHAR(255) NOT NULL REFERENCES missions(mission_id),
            verified BOOLEAN NOT NULL,
            verification_time FLOAT NOT NULL,
            timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW()
        )
    """))
    conn.commit()
    print("✅ Created verification_logs")

    # Create indexes
    indexes = [
        ("idx_charity_allocation_date", "charity_allocations", "allocation_date"),
        ("idx_usage_customer", "usage_logs", "customer_id"),
        ("idx_usage_timestamp", "usage_logs", "timestamp"),
        ("idx_billing_customer", "billing", "customer_id"),
        ("idx_mission", "verification_logs", "mission_id"),
        ("idx_verification_timestamp", "verification_logs", "timestamp"),
    ]

    for idx_name, table, column in indexes:
        try:
            conn.execute(text(f"""
                CREATE INDEX IF NOT EXISTS {idx_name}
                ON {table} ({column})
            """))
            conn.commit()
            print(f"✅ Created index {idx_name}")
        except Exception as e:
            print(f"⚠️  Index {idx_name} may already exist: {e}")

    # Stamp alembic version
    conn.execute(text("""
        INSERT INTO alembic_version (version_num)
        VALUES ('business_001_initial')
    """))
    conn.commit()
    print("\n✅ Stamped Alembic version: business_001_initial")

    # Verify
    result = conn.execute(text("""
        SELECT tablename FROM pg_tables
        WHERE schemaname = 'public'
        ORDER BY tablename
    """))
    tables = [r[0] for r in result.fetchall()]
    print(f"\n✅ Total tables in database: {len(tables)}")
    for t in tables:
        print(f"   - {t}")

print("\n✅ Migration complete!")
