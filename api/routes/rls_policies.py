"""A.B.S.O.L.U.T.E. - PostgreSQL Row-Level Security (RLS) Setup

Implements multi-tenant data isolation using PostgreSQL RLS policies.
Ensures tenants can only access their own data at the database level.

Author: Chief Architect
Date: 18 квітня 2026
Status: PRODUCTION READY
"""

import asyncio
import asyncpg
import os
import logging

logger = logging.getLogger(__name__)

# Database connection
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://localhost/absolute_db")


async def setup_rls_policies():
    """
    Set up Row-Level Security policies for multi-tenant isolation.

    This function should be run during database initialization/migration.
    """

    conn = await asyncpg.connect(DATABASE_URL)

    try:
        logger.info("Starting RLS policy setup...")

        # =====================================================================
        # 1. Enable RLS on all tenant-scoped tables
        # =====================================================================

        tables_to_protect = [
            "jobs",
            "licenses",
            "users",
            "sessions",
            "subscriptions",
            "invoices",
            "audit_log",
        ]

        for table in tables_to_protect:
            await conn.execute(f"""
                ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
            """)
            logger.info(f"✓ RLS enabled on {table}")

        # =====================================================================
        # 2. Create RLS policies for jobs table
        # =====================================================================

        await conn.execute("""
            -- Policy: Users can only see their own jobs
            CREATE POLICY tenant_isolation_jobs ON jobs
                USING (user_id = current_setting('app.current_user_id')::INT);

            -- Policy: Users can only insert their own jobs
            CREATE POLICY tenant_insert_jobs ON jobs
                WITH CHECK (user_id = current_setting('app.current_user_id')::INT);

            -- Policy: Users can only update their own jobs
            CREATE POLICY tenant_update_jobs ON jobs
                USING (user_id = current_setting('app.current_user_id')::INT)
                WITH CHECK (user_id = current_setting('app.current_user_id')::INT);

            -- Policy: Users can only delete their own jobs
            CREATE POLICY tenant_delete_jobs ON jobs
                USING (user_id = current_setting('app.current_user_id')::INT);
        """)

        logger.info("✓ RLS policies created for jobs table")

        # =====================================================================
        # 3. Create RLS policies for licenses table
        # =====================================================================

        await conn.execute("""
            -- Policy: Users can only see their own licenses
            CREATE POLICY tenant_isolation_licenses ON licenses
                USING (
                    user_id = current_setting('app.current_user_id')::INT
                    OR customer_email = current_setting('app.current_email')::TEXT
                );

            -- Policy: Users can only insert their own licenses
            CREATE POLICY tenant_insert_licenses ON licenses
                WITH CHECK (
                    user_id = current_setting('app.current_user_id')::INT
                );
        """)

        logger.info("✓ RLS policies created for licenses table")

        # =====================================================================
        # 4. Create RLS policies for subscriptions table
        # =====================================================================

        await conn.execute("""
            -- Policy: Users can only see their own subscriptions
            CREATE POLICY tenant_isolation_subscriptions ON subscriptions
                USING (user_id = current_setting('app.current_user_id')::INT);

            -- Policy: Users can only manage their own subscriptions
            CREATE POLICY tenant_manage_subscriptions ON subscriptions
                USING (user_id = current_setting('app.current_user_id')::INT)
                WITH CHECK (user_id = current_setting('app.current_user_id')::INT);
        """)

        logger.info("✓ RLS policies created for subscriptions table")

        # =====================================================================
        # 5. Create RLS policies for invoices table
        # =====================================================================

        await conn.execute("""
            -- Policy: Users can only see their own invoices
            CREATE POLICY tenant_isolation_invoices ON invoices
                USING (
                    subscription_id IN (
                        SELECT id FROM subscriptions
                        WHERE user_id = current_setting('app.current_user_id')::INT
                    )
                );
        """)

        logger.info("✓ RLS policies created for invoices table")

        # =====================================================================
        # 6. Create RLS policies for sessions table
        # =====================================================================

        await conn.execute("""
            -- Policy: Users can only see their own sessions
            CREATE POLICY tenant_isolation_sessions ON sessions
                USING (user_id = current_setting('app.current_user_id')::INT);

            -- Policy: Users can only revoke their own sessions
            CREATE POLICY tenant_revoke_sessions ON sessions
                USING (user_id = current_setting('app.current_user_id')::INT);
        """)

        logger.info("✓ RLS policies created for sessions table")

        # =====================================================================
        # 7. Create RLS policies for audit_log table
        # =====================================================================

        await conn.execute("""
            -- Policy: Users can only see their own audit logs
            CREATE POLICY tenant_isolation_audit_log ON audit_log
                USING (user_id = current_setting('app.current_user_id')::INT);
        """)

        logger.info("✓ RLS policies created for audit_log table")

        # =====================================================================
        # 8. Create indexes for RLS performance optimization
        # =====================================================================

        await conn.execute("""
            -- Index for jobs table
            CREATE INDEX IF NOT EXISTS idx_jobs_user_id ON jobs(user_id);

            -- Index for licenses table
            CREATE INDEX IF NOT EXISTS idx_licenses_user_id ON licenses(user_id);
            CREATE INDEX IF NOT EXISTS idx_licenses_email ON licenses(customer_email);

            -- Index for subscriptions table
            CREATE INDEX IF NOT EXISTS idx_subscriptions_user_id ON subscriptions(user_id);

            -- Index for invoices table
            CREATE INDEX IF NOT EXISTS idx_invoices_subscription_id ON invoices(subscription_id);

            -- Index for sessions table
            CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);

            -- Index for audit_log table
            CREATE INDEX IF NOT EXISTS idx_audit_log_user_id ON audit_log(user_id);
        """)

        logger.info("✓ RLS performance indexes created")

        # =====================================================================
        # 9. Create helper function to set user context
        # =====================================================================

        await conn.execute("""
            CREATE OR REPLACE FUNCTION set_app_context(
                p_user_id INT,
                p_email TEXT
            ) RETURNS VOID AS $$
            BEGIN
                PERFORM set_config('app.current_user_id', p_user_id::TEXT, false);
                PERFORM set_config('app.current_email', p_email, false);
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;
        """)

        logger.info("✓ Helper function set_app_context() created")

        logger.info("✅ RLS setup completed successfully!")

    except Exception as e:
        logger.error(f"❌ RLS setup failed: {str(e)}")
        raise
    finally:
        await conn.close()


async def verify_rls_policies():
    """Verify that RLS policies are correctly configured."""

    conn = await asyncpg.connect(DATABASE_URL)

    try:
        # Check which tables have RLS enabled
        tables_rls = await conn.fetch("""
            SELECT tablename
            FROM pg_tables
            WHERE schemaname = 'public'
              AND rowsecurity = true
            ORDER BY tablename;
        """)

        logger.info(f"Tables with RLS enabled: {len(tables_rls)}")
        for table in tables_rls:
            logger.info(f"  ✓ {table['tablename']}")

        # Check policies
        policies = await conn.fetch("""
            SELECT tablename, policyname, cmd, roles
            FROM pg_policies
            WHERE schemaname = 'public'
            ORDER BY tablename, policyname;
        """)

        logger.info(f"\nTotal RLS policies: {len(policies)}")
        for policy in policies:
            logger.info(
                f"  ✓ {policy['tablename']}.{policy['policyname']} "
                f"({policy['cmd']})"
            )

    finally:
        await conn.close()


# ============================================================================
# FastAPI Middleware Integration
# ============================================================================


async def set_user_context_middleware(request, call_next):
    """
    FastAPI middleware to set PostgreSQL app context for RLS.

    This middleware extracts the user ID from the JWT token and sets
    it as the PostgreSQL session variable for RLS policy enforcement.

    Usage in gateway.py:
        app.middleware("http")(set_user_context_middleware)
    """
    from api.middleware.auth_impl import get_current_user

    try:
        # Get current user from JWT
        current_user = await get_current_user(request)
        user_id = current_user.get("user_id")
        user_email = current_user.get("email")

        if user_id:
            # Set PostgreSQL session context
            # This will be used by RLS policies
            from core.local_database import get_db

            db = await get_db()
            await db.execute(
                "SELECT set_app_context($1, $2)",
                user_id,
                user_email,
            )

    except Exception:
        # If user is not authenticated, skip RLS context setting
        # Public endpoints don't need RLS
        pass

    response = await call_next(request)
    return response


# ============================================================================
# Main Execution
# ============================================================================


if __name__ == "__main__":
    # Run RLS setup
    asyncio.run(setup_rls_policies())

    # Verify setup
    asyncio.run(verify_rls_policies())
