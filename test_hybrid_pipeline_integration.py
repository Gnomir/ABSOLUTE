"""
Quick test script to verify Hybrid Pipeline API integration.

This script tests the API without running pytest.
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from fastapi.testclient import TestClient
from api.gateway import app

def test_integration():
    """Test Hybrid Pipeline API integration"""
    
    print("=" * 80)
    print("TESTING HYBRID PIPELINE API INTEGRATION")
    print("=" * 80)
    
    client = TestClient(app)
    
    # Test 1: Health Check
    print("\n[Test 1] Health Check...")
    response = client.get("/api/v1/hybrid-pipeline/health")
    
    if response.status_code == 200:
        data = response.json()
        print(f"  ✅ Status: {data['status']}")
        print(f"  ✅ CPU Cores: {data['cpu_cores']}")
        print(f"  ✅ Memory: {data['memory_available_gb']:.2f} GB")
    else:
        print(f"  ❌ Failed: {response.status_code}")
        return False
    
    # Test 2: Create Training Job
    print("\n[Test 2] Create Training Job...")
    config = {
        "monolith_epochs": 10,
        "monolith_K": 4,
        "target_symmetry": 0.85,
        "training_epochs": 10,
        "n_samples": 100,
        "n_features": 16
    }
    
    response = client.post("/api/v1/hybrid-pipeline/train", json=config)
    
    if response.status_code == 200:
        data = response.json()
        job_id = data["job_id"]
        print(f"  ✅ Job ID: {job_id}")
        print(f"  ✅ Status: {data['status']}")
        print(f"  ✅ Estimated Time: {data['estimated_time_seconds']:.1f}s")
    else:
        print(f"  ❌ Failed: {response.status_code}")
        print(f"  ❌ Error: {response.text}")
        return False
    
    # Test 3: List Jobs
    print("\n[Test 3] List Jobs...")
    response = client.get("/api/v1/hybrid-pipeline/jobs")
    
    if response.status_code == 200:
        data = response.json()
        print(f"  ✅ Total Jobs: {data['total']}")
        print(f"  ✅ Jobs Listed: {len(data['jobs'])}")
    else:
        print(f"  ❌ Failed: {response.status_code}")
        return False
    
    # Test 4: Get Job Status
    print("\n[Test 4] Get Job Status...")
    response = client.get(f"/api/v1/hybrid-pipeline/jobs/{job_id}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"  ✅ Job ID: {data['job_id']}")
        print(f"  ✅ Status: {data['status']}")
        print(f"  ✅ Progress: {data['progress']*100:.1f}%")
    else:
        print(f"  ❌ Failed: {response.status_code}")
        return False
    
    # Test 5: Validation Error
    print("\n[Test 5] Input Validation...")
    invalid_config = {
        "monolith_epochs": 5,  # Too small (min 10)
        "monolith_K": 4,
        "target_symmetry": 0.85,
        "training_epochs": 10,
        "n_samples": 100,
        "n_features": 16
    }
    
    response = client.post("/api/v1/hybrid-pipeline/train", json=invalid_config)
    
    if response.status_code == 422:
        print(f"  ✅ Validation Error Caught: 422")
    else:
        print(f"  ❌ Expected 422, got {response.status_code}")
        return False
    
    # Test 6: Non-existent Job
    print("\n[Test 6] Non-existent Job...")
    response = client.get("/api/v1/hybrid-pipeline/jobs/nonexistent")
    
    if response.status_code == 404:
        print(f"  ✅ 404 Error Caught")
    else:
        print(f"  ❌ Expected 404, got {response.status_code}")
        return False
    
    print("\n" + "=" * 80)
    print("✅ ALL INTEGRATION TESTS PASSED!")
    print("=" * 80)
    
    print("\n📊 SUMMARY:")
    print("  ✅ Health Check: Working")
    print("  ✅ Job Creation: Working")
    print("  ✅ Job Listing: Working")
    print("  ✅ Status Monitoring: Working")
    print("  ✅ Input Validation: Working")
    print("  ✅ Error Handling: Working")
    
    print("\n🎉 Hybrid Pipeline API successfully integrated into A.B.S.O.L.U.T.E.!")
    
    return True


if __name__ == "__main__":
    try:
        success = test_integration()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ Test failed with exception: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
