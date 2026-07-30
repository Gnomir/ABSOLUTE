"""
Quick validation test for JSONResponse fix (TestClient only, no server required).

Validates that the /health endpoint returns complete JSON with all required keys.
"""

import sys
import json

# Add parent directory to path
sys.path.insert(0, 'e:/A.B.S.O.L.U.T.E')

from fastapi.testclient import TestClient
from api.gateway import app


def main():
    print("=" * 70)
    print("JSONResponse Fix - Quick Validation")
    print("=" * 70)
    
    client = TestClient(app)
    response = client.get("/health")
    
    print(f"\n✅ Response Status: {response.status_code}")
    print(f"✅ Content-Type: {response.headers.get('content-type')}")
    print(f"✅ Response Size: {len(response.content)} bytes")
    print(f"✅ Cache-Control: {response.headers.get('cache-control')}")
    
    data = response.json()
    
    # Check required keys
    required_keys = ['status', 'version', 'engine', 'kernel', 
                     'websocket_connections', 'timestamp', 'redis']
    
    print(f"\n📋 Required Keys Check:")
    all_present = True
    for key in required_keys:
        present = key in data
        status = "✅" if present else "❌"
        print(f"  {status} {key}")
        if not present:
            all_present = False
    
    # Check Redis status
    if 'redis' in data:
        redis_data = data['redis']
        print(f"\n🔴 Redis Status Details:")
        print(f"  Status: {redis_data.get('status')}")
        print(f"  Mode: {redis_data.get('mode')}")
        print(f"  Fallback Enabled: {redis_data.get('fallback_enabled')}")
        
        if redis_data.get('status') == 'healthy':
            print(f"  Connected Clients: {redis_data.get('connected_clients')}")
            print(f"  Used Memory: {redis_data.get('used_memory')}")
            print(f"  Total Keys: {redis_data.get('total_keys')}")
    
    print(f"\n{'='*70}")
    if all_present:
        print("✅ SUCCESS: All required keys present in response!")
        print("✅ JSONResponse fix is working correctly!")
        return 0
    else:
        print("❌ FAIL: Some required keys are missing!")
        return 1


if __name__ == "__main__":
    sys.exit(main())
