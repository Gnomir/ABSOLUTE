import sys
import json

# Add project root to path
sys.path.insert(0, 'e:/A.B.S.O.L.U.T.E')

try:
    from core.redis_cache import get_cache
    print("✓ Successfully imported get_cache from core.redis_cache")

    cache = get_cache()
    print(f"✓ Got cache object: {cache}")
    print(f"  - Fallback enabled: {cache._fallback_enabled}")

    health = cache.health_check()
    print(f"✓ Health check result:")
    print(json.dumps(health, indent=2))

except Exception as e:
    print(f"✗ ERROR: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
