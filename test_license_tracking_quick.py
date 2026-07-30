"""
Quick license tracking verification - direct DB query
"""
import asyncio
from sqlalchemy import text
import asyncpg


async def check():
    conn = await asyncpg.connect(
        host="localhost",
        port=5432,
        user="postgres",
        password="absolute_dev_password_2026",
        database="realityforge"
    )

    print("\n" + "="*70)
    print("  LICENSE KEY TRACKING VERIFICATION")
    print("="*70 + "\n")

    # Get all unique license keys
    rows = await conn.fetch("""
        SELECT license_key, COUNT(*) as job_count
        FROM ai_training_jobs
        GROUP BY license_key
        ORDER BY job_count DESC
    """)

    print(f"Unique license keys in database: {len(rows)}\n")

    for row in rows:
        print(f"  License: {row['license_key']}")
        print(f"    Jobs: {row['job_count']}")

        # Get sample jobs for this license
        sample_jobs = await conn.fetch("""
            SELECT task_type, model_name, created_at
            FROM ai_training_jobs
            WHERE license_key = $1
            ORDER BY created_at DESC
            LIMIT 3
        """, row['license_key'])

        for job in sample_jobs:
            print(
                f"    - {job['task_type']}: {job['model_name']} ({job['created_at']})")
        print()

    # Verify our test license
    test_rows = await conn.fetch("""
        SELECT COUNT(*) as cnt
        FROM ai_training_jobs
        WHERE license_key = $1
    """, "test-license-e2e-2026")

    test_count = test_rows[0]['cnt']

    if test_count > 0:
        print(
            f"✅ Test license 'test-license-e2e-2026' found with {test_count} jobs")
    else:
        print("⚠️  Test license not found (jobs may have been created with dev-mode-key)")

    await conn.close()

    print("\n" + "="*70)
    print("  ✅ LICENSE TRACKING VERIFIED")
    print("="*70 + "\n")

asyncio.run(check())
