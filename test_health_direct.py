"""Direct test of health_check endpoint function."""
import sys
import asyncio
import json

sys.path.insert(0, 'e:/A.B.S.O.L.U.T.E')


async def test_health():
    # Import the actual endpoint function
    from api.gateway import health_check

    print("Calling health_check() directly...")
    result = await health_check()

    print(f"\nResult type: {type(result)}")
    print(
        f"\nResult keys: {list(result.keys()) if hasattr(result, 'keys') else 'N/A'}")
    print(f"\nFull result:")
    print(json.dumps(result, indent=2))

    if 'redis' in result:
        print("\n✓ REDIS KEY IS PRESENT!")
    else:
        print("\n✗ REDIS KEY IS MISSING!")

if __name__ == "__main__":
    asyncio.run(test_health())
