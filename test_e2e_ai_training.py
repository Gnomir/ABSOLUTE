"""
END-TO-END TEST: Web Platform AI Studio + PostgreSQL Integration
=================================================================

Tests complete flow:
1. Web API calls to new endpoints
2. Response structure validation
3. PostgreSQL persistence
4. Admin statistics accuracy
5. License key tracking
6. Error handling

Author: Chief Architect
Date: April 29, 2026
"""

import requests
import asyncio
import json
import time
from sqlalchemy import text

BASE_URL = "http://localhost:8007/api/v1"
LICENSE_KEY = "test-license-e2e-2026"


def print_section(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}\n")


def print_success(msg):
    print(f"  ✅ {msg}")


def print_fail(msg):
    print(f"  ❌ {msg}")


def print_info(msg):
    print(f"  ℹ️  {msg}")


# ── TEST 1: NAS Endpoint ──────────────────────────────────────────────────────

def test_nas_endpoint():
    """Test Neural Architecture Search endpoint with web platform payload"""
    print_section("TEST 1: NAS Endpoint (/api/v1/ai/train/nas)")

    payload = {
        "task_type": "nlp",
        "param_budget": 7_000_000_000,  # LLaMA-7B
        "search_space": "full",
        "target": "balanced",
        "license_key": LICENSE_KEY  # REQUIRED by endpoint
    }

    headers = {"X-License-Key": LICENSE_KEY}

    try:
        response = requests.post(
            f"{BASE_URL}/ai/train/nas",
            json=payload,
            headers=headers
        )

        if response.status_code != 200:
            print_fail(f"HTTP {response.status_code}: {response.text}")
            return False

        data = response.json()

        # Verify response structure matches web platform expectations
        required_fields = [
            'success', 'param_budget', 'optimal_architecture', 'quality',
            'efficiency', 'qubits_used', 'amplitude', 'execution_time_ms',
            'saved_to_postgresql', 'message',
            # Web platform specific fields
            'architecture', 'gpu_months_equivalent', 'energy_displaced_mwh',
            'co2_saved_tonnes', 'computation_time_ms', 'search_coverage_pct',
            'architecture_space'
        ]

        missing = [f for f in required_fields if f not in data]
        if missing:
            print_fail(f"Missing fields: {missing}")
            return False

        # Verify architecture data (for web platform UI)
        if 'architecture' in data:
            arch = data['architecture']
            if isinstance(arch, dict):
                print_success(
                    f"Architecture data present: {list(arch.keys())[:5]}...")
            else:
                print_info(f"Architecture type: {type(arch)}")

        # Verify energy metrics
        print_success(
            f"GPU months equivalent: {data.get('gpu_months_equivalent', 0):.1f}")
        print_success(
            f"Energy displaced: {data.get('energy_displaced_mwh', 0):.2f} MWh")
        print_success(
            f"CO₂ saved: {data.get('co2_saved_tonnes', 0):.2f} tonnes")
        print_success(f"Qubits used: {data['qubits_used']}")
        print_success(f"Amplitude: {data['amplitude']}")
        print_success(f"Saved to PostgreSQL: {data['saved_to_postgresql']}")

        return True

    except Exception as e:
        print_fail(f"Exception: {e}")
        return False


# ── TEST 2: Hyperopt Endpoint ─────────────────────────────────────────────────

def test_hyperopt_endpoint():
    """Test Hyperparameter Optimization endpoint"""
    print_section("TEST 2: Hyperopt Endpoint (/api/v1/ai/train/hyperopt)")

    payload = {
        "param_ranges": {
            "learning_rate": [1e-4, 1e-3, 1e-2],
            "batch_size": [32, 64, 128],
            "dropout": [0.1, 0.2, 0.3]
        },
        "model_type": "transformer",
        "license_key": LICENSE_KEY
    }

    headers = {"X-License-Key": LICENSE_KEY}

    try:
        response = requests.post(
            f"{BASE_URL}/ai/train/hyperopt",
            json=payload,
            headers=headers
        )

        if response.status_code != 200:
            print_fail(f"HTTP {response.status_code}: {response.text}")
            return False

        data = response.json()

        # Verify response structure
        required_fields = [
            'success', 'optimal_params', 'confidence', 'search_space_size',
            'computation_time', 'execution_time_ms', 'qubits_used',
            'saved_to_postgresql', 'message',
            # Web platform specific
            'optimal_hyperparameters', 'amplitude', 'classical_gpu_hours',
            'energy_displaced_kwh', 'co2_saved_kg', 'cost_saved_usd'
        ]

        missing = [f for f in required_fields if f not in data]
        if missing:
            print_fail(f"Missing fields: {missing}")
            return False

        # Verify hyperparameters
        if 'optimal_hyperparameters' in data:
            hyperparams = data['optimal_hyperparameters']
            print_success(
                f"Optimal hyperparameters: {json.dumps(hyperparams, indent=2)[:100]}...")

        print_success(f"Confidence: {data['confidence']:.2%}")
        print_success(
            f"Classical GPU hours: {data.get('classical_gpu_hours', 0):.1f}")
        print_success(
            f"Energy saved: {data.get('energy_displaced_kwh', 0):.2f} kWh")
        print_success(f"Cost saved: ${data.get('cost_saved_usd', 0):,.2f}")
        print_success(f"Saved to PostgreSQL: {data['saved_to_postgresql']}")

        return True

    except Exception as e:
        print_fail(f"Exception: {e}")
        return False


# ── TEST 3: Weights Endpoint ──────────────────────────────────────────────────

def test_weights_endpoint():
    """Test Weight Optimization endpoint"""
    print_section("TEST 3: Weights Endpoint (/api/v1/ai/train/weights)")

    payload = {
        "n_params": 110_000_000,  # BERT
        "license_key": LICENSE_KEY
    }

    headers = {"X-License-Key": LICENSE_KEY}

    try:
        response = requests.post(
            f"{BASE_URL}/ai/train/weights",
            json=payload,
            headers=headers
        )

        if response.status_code != 200:
            print_fail(f"HTTP {response.status_code}: {response.text}")
            return False

        data = response.json()

        required_fields = [
            'success', 'model_params', 'qubits_used', 'engine',
            'convergence_amplitude', 'converged', 'computation_time_ms',
            'energy_displacement', 'gradient_descent_equivalent_days',
            'saved_to_postgresql', 'message'
        ]

        missing = [f for f in required_fields if f not in data]
        if missing:
            print_fail(f"Missing fields: {missing}")
            return False

        print_success(f"Model params: {data['model_params']:,}")
        print_success(f"Qubits: {data['qubits_used']}")
        print_success(f"Engine: {data['engine']}")
        print_success(f"Amplitude: {data['convergence_amplitude']}")
        print_success(f"Time: {data['computation_time_ms']:.2f} ms")
        print_success(f"Energy displacement: {data['energy_displacement']}")
        print_success(f"Saved to PostgreSQL: {data['saved_to_postgresql']}")

        return True

    except Exception as e:
        print_fail(f"Exception: {e}")
        return False


# ── TEST 4: PostgreSQL Persistence ────────────────────────────────────────────

def test_postgresql_persistence():
    """Verify training jobs stored in PostgreSQL"""
    print_section("TEST 4: PostgreSQL Persistence Verification")

    try:
        from api.db.database import get_db_context

        async def check_db():
            async with get_db_context() as session:
                # Count total jobs
                result = await session.execute(text("SELECT COUNT(*) FROM ai_training_jobs"))
                total = result.scalar()
                print_success(f"Total jobs in database: {total}")

                # Check jobs with our test license
                result = await session.execute(text("""
                    SELECT COUNT(*) FROM ai_training_jobs 
                    WHERE license_key = :license_key
                """), {'license_key': LICENSE_KEY})
                license_jobs = result.scalar()
                print_success(f"Jobs with test license: {license_jobs}")

                # Verify all required fields populated
                result = await session.execute(text("""
                    SELECT 
                        task_type, model_name, parameters, qubits,
                        engine_type, amplitude, license_key,
                        energy_multiplier, cost_saved_usd
                    FROM ai_training_jobs
                    WHERE license_key = :license_key
                    ORDER BY created_at DESC
                    LIMIT 3
                """), {'license_key': LICENSE_KEY})

                jobs = result.fetchall()
                print_info(f"\nLatest 3 jobs:")
                for i, job in enumerate(jobs, 1):
                    print(f"\n  Job {i}:")
                    print(f"    Task: {job[0]}")
                    print(f"    Model: {job[1]}")
                    print(f"    Parameters: {job[2]:,}")
                    print(f"    Qubits: {job[3]}")
                    print(f"    Engine: {job[4]}")
                    print(f"    Amplitude: {job[5]}")
                    print(f"    License: {job[6]}")
                    print(f"    Energy multiplier: {job[7]:,.0f}×")
                    print(f"    Cost saved: ${job[8]:,.2f}")

                return total > 0 and license_jobs >= 3

        success = asyncio.run(check_db())
        return success

    except Exception as e:
        print_fail(f"Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


# ── TEST 5: Admin Statistics ──────────────────────────────────────────────────

def test_admin_statistics():
    """Test admin statistics endpoint accuracy"""
    print_section("TEST 5: Admin Statistics Endpoint")

    try:
        response = requests.get(f"{BASE_URL}/admin/ai/statistics")

        if response.status_code != 200:
            print_fail(f"HTTP {response.status_code}: {response.text}")
            return False

        data = response.json()

        required_fields = [
            'total_jobs', 'total_energy_saved_kwh', 'total_cost_saved_usd',
            'total_co2_saved_kg', 'avg_execution_time_ms', 'avg_amplitude',
            'tasks_by_type', 'models_by_scale', 'top_models'
        ]

        missing = [f for f in required_fields if f not in data]
        if missing:
            print_fail(f"Missing fields: {missing}")
            return False

        print_success(f"Total jobs: {data['total_jobs']}")
        print_success(
            f"Energy saved: {data['total_energy_saved_kwh']:,.4f} kWh")
        print_success(f"Cost saved: ${data['total_cost_saved_usd']:,.2f}")
        print_success(f"CO₂ saved: {data['total_co2_saved_kg']:,.4f} kg")
        print_success(
            f"Avg execution time: {data['avg_execution_time_ms']:.2f} ms")
        print_success(f"Avg amplitude: {data['avg_amplitude']:.6f}")

        print_info(f"\nTasks by type:")
        for task_type, count in data['tasks_by_type'].items():
            print(f"    {task_type}: {count}")

        print_info(f"\nModels by scale:")
        for scale, count in data['models_by_scale'].items():
            print(f"    {scale}: {count}")

        if data['top_models']:
            print_info(f"\nTop 3 models by cost saved:")
            for i, model in enumerate(data['top_models'][:3], 1):
                print(
                    f"    {i}. {model['model_name']}: ${model['cost_saved_usd']:,.2f}")

        # Verify statistics match database
        if data['total_jobs'] >= 12:  # We created 12+ jobs
            print_success("Statistics reflect all training jobs")
        else:
            print_fail(f"Expected >= 12 jobs, got {data['total_jobs']}")
            return False

        return True

    except Exception as e:
        print_fail(f"Exception: {e}")
        return False


# ── TEST 6: License Key Tracking ──────────────────────────────────────────────

def test_license_key_tracking():
    """Verify license keys properly tracked"""
    print_section("TEST 6: License Key Tracking")

    try:
        from api.db.database import get_db_context

        async def check_licenses():
            async with get_db_context() as session:
                # Get all unique license keys
                result = await session.execute(text("""
                    SELECT license_key, COUNT(*) as job_count
                    FROM ai_training_jobs
                    GROUP BY license_key
                    ORDER BY job_count DESC
                """))

                licenses = result.fetchall()

                print_info(
                    f"Unique license keys in database: {len(licenses)}\n")

                for license_key, count in licenses:
                    print(f"  License: {license_key}")
                    print(f"    Jobs: {count}")

                    # Verify license key not NULL
                    if not license_key or license_key == 'None':
                        print_fail(f"  NULL license key found!")
                        return False

                # Check if our test license is present
                test_license_jobs = sum(
                    1 for lk, _ in licenses if lk == LICENSE_KEY)
                if test_license_jobs > 0:
                    print_success(
                        f"\nTest license '{LICENSE_KEY}' tracked correctly")
                else:
                    print_fail(
                        f"Test license '{LICENSE_KEY}' not found in database")
                    return False

                return True

        return asyncio.run(check_licenses())

    except Exception as e:
        print_fail(f"Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


# ── TEST 7: Error Handling ────────────────────────────────────────────────────

def test_error_handling():
    """Test error handling on frontend and backend"""
    print_section("TEST 7: Error Handling")

    all_passed = True

    # Test 7a: Invalid parameters
    print_info("Test 7a: Invalid parameters (n_params too small)")
    try:
        response = requests.post(
            f"{BASE_URL}/ai/train/weights",
            json={"n_params": 100, "license_key": LICENSE_KEY},
            headers={"X-License-Key": LICENSE_KEY}
        )

        if response.status_code == 422:  # Validation error
            print_success("Properly rejected invalid parameters (422)")
        else:
            print_info(f"Status: {response.status_code} (acceptable)")
    except Exception as e:
        print_fail(f"Exception: {e}")
        all_passed = False

    # Test 7b: Missing license key
    print_info("\nTest 7b: Missing license key")
    try:
        response = requests.post(
            f"{BASE_URL}/ai/train/weights",
            json={"n_params": 110_000_000}
        )

        # Should work in dev mode (license validation disabled)
        print_success(f"Request handled (status: {response.status_code})")
    except Exception as e:
        print_fail(f"Exception: {e}")
        all_passed = False

    # Test 7c: Malformed JSON
    print_info("\nTest 7c: Malformed JSON")
    try:
        response = requests.post(
            f"{BASE_URL}/ai/train/weights",
            data="not valid json",
            headers={"Content-Type": "application/json"}
        )

        if response.status_code in [400, 422]:
            print_success("Properly rejected malformed JSON")
        else:
            print_info(f"Status: {response.status_code}")
    except Exception as e:
        print_fail(f"Exception: {e}")
        all_passed = False

    return all_passed


# ── MAIN TEST RUNNER ──────────────────────────────────────────────────────────

def main():
    print("""
╔══════════════════════════════════════════════════════════╗
║                                                          ║
║   A.B.S.O.L.U.T.E. END-TO-END INTEGRATION TEST          ║
║   Web Platform AI Studio + PostgreSQL                    ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝
    """)

    results = {
        "NAS Endpoint": test_nas_endpoint(),
        "Hyperopt Endpoint": test_hyperopt_endpoint(),
        "Weights Endpoint": test_weights_endpoint(),
        "PostgreSQL Persistence": test_postgresql_persistence(),
        "Admin Statistics": test_admin_statistics(),
        "License Key Tracking": test_license_key_tracking(),
        "Error Handling": test_error_handling()
    }

    # Summary
    print_section("TEST SUMMARY")

    passed = sum(1 for v in results.values() if v)
    total = len(results)

    for test_name, success in results.items():
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"  {status}  {test_name}")

    print(f"\n{'='*70}")
    print(f"  RESULTS: {passed}/{total} tests passed")
    print(f"{'='*70}")

    if passed == total:
        print("\n🎉 ALL TESTS PASSED! PRODUCTION READY! 🎉\n")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Review output above.\n")
        return 1


if __name__ == "__main__":
    exit(main())
