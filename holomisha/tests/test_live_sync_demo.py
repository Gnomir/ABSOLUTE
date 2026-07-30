"""
DEMONSTRATION: LIVE ARCHITECTURE SYNCHRONIZATION
Proves that Admin Panel toggles change the Website structure in real-time.
Standard: Windows UTF-8 | Chief Architect: RealityForge
"""

import asyncio
import aiohttp
import sys
import os

async def run_sync_demo():
    url_base = "http://127.0.0.1:8000"
    url_admin_api = f"{url_base}/admin/api/unified-configuration"
    
    print("\n" + "="*80)
    print(" 🚀 REALITYFORGE: LIVE SYNC DEMONSTRATION ".center(80))
    print("="*80)

    async with aiohttp.ClientSession() as session:
        # 1. Initial State
        print("\n[STEP 1] Checking initial Website state...")
        async with session.get(url_base) as resp:
            html = await resp.text()
            has_archive = "HACKER ARCHIVE" in html
            print(f"    - Hacker Archive present: {has_archive}")

        # 2. Toggle ON
        print("\n[STEP 2] Admin toggles HACKER_ARCHIVE to ON...")
        payload = {
            "microBlocks": {
                "HOME_HERO": True,
                "HACKER_ARCHIVE": True,
                "SPECNAZ_MONITOR": True
            }
        }
        async with session.put(url_admin_api, json=payload) as resp:
            if resp.status == 200:
                print("    - [OK] Admin State Synchronized via Linear Coordinator.")
            else:
                print(f"    - [FAIL] Admin API error {resp.status}")

        # 3. Final Verification
        print("\n[STEP 3] Verifying Website reconstruction...")
        async with session.get(url_base) as resp:
            html = await resp.text()
            has_archive = "HACKER ARCHIVE" in html
            print(f"    - Hacker Archive present: {has_archive}")
            
            if has_archive:
                print("\n" + " ✅ DEMO SUCCESS: ARCHITECTURE DYNAMICALLY REBUILT! ".center(80))
            else:
                print("\n" + " ❌ DEMO FAILED! ".center(80))

    print("="*80)

if __name__ == "__main__":
    asyncio.run(run_sync_demo())
