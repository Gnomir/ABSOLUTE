"""Test AI training DB integration"""
import asyncio
import sys


async def test():
    try:
        from api.db.database import get_db_context
        import sqlalchemy as sa

        async with get_db_context() as session:
            # Check table exists
            result = await session.execute(sa.text("SELECT COUNT(*) FROM ai_training_jobs"))
            count = result.scalar()
            print(f"✅ ai_training_jobs table exists with {count} records")

            # Show columns
            result = await session.execute(sa.text("""
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_name = 'ai_training_jobs'
                ORDER BY ordinal_position
            """))
            columns = result.fetchall()
            print(f"\n📊 Table columns ({len(columns)}):")
            for col_name, col_type in columns:
                print(f"  - {col_name}: {col_type}")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(test())
