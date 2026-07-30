import asyncio
import os
from sqlalchemy import text
from api.db.database import test_connection, engine


async def main():
    print("Testing database connection...")

    # Test connection
    success = await test_connection()
    print(f"Database connection test: {'SUCCESS' if success else 'FAILED'}")

    if success:
        print("\nTesting table existence...")
        async with engine.connect() as conn:
            # Get list of tables
            result = await conn.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"))
            tables = [row[0] for row in result.fetchall()]
            print(f"Available tables: {tables}")

            # Check specific tables
            required_tables = [
                'users', 'identity_certificates', 'synergy_certificates']
            for table in required_tables:
                if table in tables:
                    print(f"✓ {table} table exists")
                else:
                    print(f"✗ {table} table missing")

if __name__ == "__main__":
    asyncio.run(main())
