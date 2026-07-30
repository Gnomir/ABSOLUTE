"""Test AI Training API with PostgreSQL"""
import requests
import json

BASE_URL = "http://localhost:8003/api/v1"


def test_weight_optimization():
    """Test weight optimization with DB save"""
    print("\n🧪 Testing Weight Optimization (BERT - 110M params)...")

    response = requests.post(
        f"{BASE_URL}/ai/train/weights",
        json={
            "n_params": 110_000_000,
            "license_key": "DEMO-KEY"
        },
        headers={"X-License-Key": "DEMO-KEY"}
    )

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Success!")
        print(f"   Qubits: {data['qubits_used']}")
        print(f"   Engine: {data['engine']}")
        print(f"   Amplitude: {data['convergence_amplitude']}")
        print(f"   Time: {data['computation_time_ms']:.2f} ms")
        print(
            f"   Saved to PostgreSQL: {data.get('saved_to_postgresql', False)}")
        return True
    else:
        print(f"❌ Failed: {response.status_code}")
        print(f"   {response.text}")
        return False


def test_nas():
    """Test Neural Architecture Search"""
    print("\n🧪 Testing Neural Architecture Search (LLaMA-7B)...")

    response = requests.post(
        f"{BASE_URL}/ai/train/nas",
        json={
            "param_budget": 7_000_000_000,
            "task_type": "nlp",
            "license_key": "DEMO-KEY"
        },
        headers={"X-License-Key": "DEMO-KEY"}
    )

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Success!")
        print(f"   Qubits: {data['qubits_used']}")
        print(f"   Amplitude: {data['amplitude']}")
        print(f"   Time: {data['execution_time_ms']:.2f} ms")
        print(
            f"   Saved to PostgreSQL: {data.get('saved_to_postgresql', False)}")
        return True
    else:
        print(f"❌ Failed: {response.status_code}")
        print(f"   {response.text}")
        return False


def test_hyperopt():
    """Test Hyperparameter Optimization"""
    print("\n🧪 Testing Hyperparameter Optimization...")

    response = requests.post(
        f"{BASE_URL}/ai/train/hyperopt",
        json={
            "param_ranges": {
                "learning_rate": [1e-4, 1e-3, 1e-2],
                "batch_size": [32, 64, 128],
                "dropout": [0.1, 0.2]
            },
            "model_type": "transformer",
            "license_key": "DEMO-KEY"
        },
        headers={"X-License-Key": "DEMO-KEY"}
    )

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Success!")
        print(f"   Qubits: {data['qubits_used']}")
        print(f"   Confidence: {data['confidence']:.2%}")
        print(f"   Time: {data['execution_time_ms']:.2f} ms")
        print(
            f"   Saved to PostgreSQL: {data.get('saved_to_postgresql', False)}")
        return True
    else:
        print(f"❌ Failed: {response.status_code}")
        print(f"   {response.text}")
        return False


def test_statistics():
    """Test Admin Statistics"""
    print("\n📊 Testing Admin Statistics...")

    response = requests.get(f"{BASE_URL}/admin/ai/statistics")

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Success!")
        print(f"   Total jobs: {data['total_jobs']}")
        print(f"   Energy saved: {data['total_energy_saved_kwh']:.4f} kWh")
        print(f"   Cost saved: ${data['total_cost_saved_usd']:.2f}")
        print(f"   CO₂ saved: {data['total_co2_saved_kg']:.4f} kg")
        print(f"   Avg execution time: {data['avg_execution_time_ms']:.2f} ms")
        print(f"   Tasks by type: {data['tasks_by_type']}")
        return True
    else:
        print(f"❌ Failed: {response.status_code}")
        return False


def test_recent_jobs():
    """Test Recent Jobs"""
    print("\n📋 Testing Recent Jobs...")

    response = requests.get(f"{BASE_URL}/admin/ai/recent-jobs?limit=10")

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Success!")
        print(f"   Count: {data['count']}")
        if data['jobs']:
            job = data['jobs'][0]
            print(f"   Latest job: {job['model_name']} ({job['task_type']})")
            print(f"   Parameters: {job['parameters']:,}")
        return True
    else:
        print(f"❌ Failed: {response.status_code}")
        return False


if __name__ == "__main__":
    print("="*60)
    print("A.B.S.O.L.U.T.E. AI Training + PostgreSQL Integration Test")
    print("="*60)

    # Run training jobs
    test_weight_optimization()
    test_nas()
    test_hyperopt()

    # Check statistics
    test_statistics()
    test_recent_jobs()

    print("\n" + "="*60)
    print("✅ ALL TESTS COMPLETED!")
    print("="*60)
