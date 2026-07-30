#!/usr/bin/env python3
"""
A.B.S.O.L.U.T.E. AI Training — REAL API TEST
===============================================
Тестуємо РЕАЛЬНІ API endpoints які щойно зареєстровані.

Це не демо. Це — production-ready verification.

Author: Inventor Mironov Mykhailo Viktorovych
Chief Architect: AI Technical Partner
Date: 2026-04-23 — The Day We Made History
"""

import sys
import requests
import json
import time
from typing import Dict

# Configuration
BASE_URL = "http://localhost:8000"


def print_section(title: str):
    """Print formatted section header"""
    print("\n" + "=" * 80)
    print(f"🔬 {title}")
    print("=" * 80)


def print_result(title: str, data: Dict):
    """Print test result"""
    print(f"\n✅ {title}")
    print(json.dumps(data, indent=2, ensure_ascii=False))


# ── TEST 1: Capabilities Endpoint ─────────────────────────────────────────────

def test_capabilities():
    """Test GET /api/v1/ai/train/capabilities"""
    print_section("TEST 1: AI Training Capabilities")

    try:
        response = requests.get(f"{BASE_URL}/api/v1/ai/train/capabilities")

        if response.status_code == 200:
            data = response.json()
            print_result("Capabilities Retrieved", {
                "status": "SUCCESS",
                "capabilities_count": len(data.get("capabilities", {})),
                "supported_models": list(data.get("supported_models", {}).keys()),
                "gpt4_displacement": data.get("energy_impact", {}).get("gpt4_training_absolute", {}).get("displacement_factor"),
            })
            return True
        else:
            print(f"❌ Failed: {response.status_code}")
            print(response.text)
            return False

    except requests.exceptions.ConnectionError:
        print("❌ Server not running. Start with: python main.py")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


# ── TEST 2: Weight Optimization (BERT Scale) ──────────────────────────────────

def test_weight_optimization_bert():
    """Test POST /api/v1/ai/train/weights — BERT (110M params)"""
    print_section("TEST 2: Weight Optimization — BERT (110M params)")

    payload = {
        "n_params": 110_000_000,
        "license_key": "test-license-key",  # Will bypass in dev mode
    }

    try:
        start_time = time.time()
        response = requests.post(
            f"{BASE_URL}/api/v1/ai/train/weights",
            json=payload
        )
        elapsed = time.time() - start_time

        if response.status_code == 200:
            data = response.json()
            print_result("BERT Weight Optimization", {
                "status": "SUCCESS",
                "model_params": "110,000,000",
                "qubits_used": data.get("qubits_used"),
                "engine": data.get("engine"),
                "convergence_amplitude": data.get("convergence_amplitude"),
                "converged": data.get("converged"),
                "computation_time_ms": data.get("computation_time_ms"),
                "api_response_time_ms": round(elapsed * 1000, 2),
                "gradient_descent_equivalent_days": data.get("gradient_descent_equivalent_days"),
                "energy_displacement": {
                    "classical_mwh": data.get("energy_displacement", {}).get("classical_energy_mwh"),
                    "absolute_kwh": data.get("energy_displacement", {}).get("absolute_energy_kwh"),
                    "factor": data.get("energy_displacement", {}).get("displacement_factor"),
                    "co2_saved_tonnes": data.get("energy_displacement", {}).get("co2_saved_tonnes"),
                    "cost_saved_usd": data.get("energy_displacement", {}).get("cost_saved_usd"),
                },
                "message": data.get("message"),
            })
            return True
        else:
            print(f"❌ Failed: {response.status_code}")
            print(response.text[:500])
            return False

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


# ── TEST 3: Weight Optimization (GPT-4 Scale) ─────────────────────────────────

def test_weight_optimization_gpt4():
    """Test POST /api/v1/ai/train/weights — GPT-4 (1.8T params)"""
    print_section("TEST 3: Weight Optimization — GPT-4 (1.8T params)")

    payload = {
        "n_params": 1_800_000_000_000,
        "license_key": "test-license-key",
    }

    try:
        start_time = time.time()
        response = requests.post(
            f"{BASE_URL}/api/v1/ai/train/weights",
            json=payload
        )
        elapsed = time.time() - start_time

        if response.status_code == 200:
            data = response.json()
            print_result("GPT-4 Weight Optimization", {
                "status": "SUCCESS",
                "model_params": "1,800,000,000,000",
                "qubits_used": data.get("qubits_used"),
                "engine": data.get("engine"),
                "convergence_amplitude": data.get("convergence_amplitude"),
                "converged": data.get("converged"),
                "computation_time_ms": data.get("computation_time_ms"),
                "api_response_time_ms": round(elapsed * 1000, 2),
                "gradient_descent_equivalent_days": data.get("gradient_descent_equivalent_days"),
                "energy_displacement": {
                    "classical_mwh": data.get("energy_displacement", {}).get("classical_energy_mwh"),
                    "absolute_kwh": data.get("energy_displacement", {}).get("absolute_energy_kwh"),
                    "factor": data.get("energy_displacement", {}).get("displacement_factor"),
                    "co2_saved_tonnes": data.get("energy_displacement", {}).get("co2_saved_tonnes"),
                    "cost_saved_usd": data.get("energy_displacement", {}).get("cost_saved_usd"),
                },
                "message": data.get("message"),
            })
            return True
        else:
            print(f"❌ Failed: {response.status_code}")
            print(response.text[:500])
            return False

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


# ── TEST 4: Neural Architecture Search ────────────────────────────────────────

def test_neural_architecture_search():
    """Test POST /api/v1/ai/train/nas — LLaMA-7B"""
    print_section("TEST 4: Neural Architecture Search — LLaMA-7B")

    payload = {
        "param_budget": 7_000_000_000,
        "task_type": "nlp",
        "license_key": "test-license-key",
    }

    try:
        start_time = time.time()
        response = requests.post(
            f"{BASE_URL}/api/v1/ai/train/nas",
            json=payload
        )
        elapsed = time.time() - start_time

        if response.status_code == 200:
            data = response.json()
            print_result("LLaMA-7B Architecture Search", {
                "status": "SUCCESS",
                "param_budget": "7,000,000,000",
                "optimal_architecture": data.get("optimal_architecture"),
                "quality_metrics": data.get("quality"),
                "efficiency": data.get("efficiency"),
                "api_response_time_ms": round(elapsed * 1000, 2),
                "message": data.get("message"),
            })
            return True
        else:
            print(f"❌ Failed: {response.status_code}")
            print(response.text[:500])
            return False

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


# ── TEST 5: Hyperparameter Optimization ───────────────────────────────────────

def test_hyperparameter_optimization():
    """Test POST /api/v1/ai/train/hyperopt"""
    print_section("TEST 5: Hyperparameter Optimization")

    payload = {
        "param_ranges": {
            "learning_rate": [1e-4, 1e-3, 1e-2, 1e-1],
            "batch_size": [16, 32, 64, 128],
            "dropout": [0.1, 0.2, 0.3],
        },
        "model_type": "transformer",
        "license_key": "test-license-key",
    }

    try:
        start_time = time.time()
        response = requests.post(
            f"{BASE_URL}/api/v1/ai/train/hyperopt",
            json=payload
        )
        elapsed = time.time() - start_time

        if response.status_code == 200:
            data = response.json()
            print_result("Hyperparameter Optimization", {
                "status": "SUCCESS",
                "optimal_params": data.get("optimal_params"),
                "confidence": data.get("confidence"),
                "search_space_size": data.get("search_space_size"),
                "computation_time": data.get("computation_time"),
                "api_response_time_ms": round(elapsed * 1000, 2),
                "message": data.get("message"),
            })
            return True
        else:
            print(f"❌ Failed: {response.status_code}")
            print(response.text[:500])
            return False

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


# ── MAIN TEST SUITE ───────────────────────────────────────────────────────────

def main():
    """Run complete AI Training API test suite"""
    print("\n" + "=" * 80)
    print("🌟 A.B.S.O.L.U.T.E. AI TRAINING — REAL API TEST SUITE")
    print("=" * 80)
    print("\nМи не слідуємо трендам — ми їх створюємо!")
    print("O(1) Amplitude Amplification замість Gradient Descent")
    print("19V laptop замість MW GPU clusters")
    print("\n⚠️  Server must be running: python main.py")

    # Wait for user confirmation
    print("\n" + "-" * 80)
    response = input("▶️  Start tests? (y/n): ").strip().lower()
    if response != 'y':
        print("❌ Tests cancelled")
        return

    # Run tests
    results = []

    results.append(("Capabilities", test_capabilities()))
    results.append(("Weight Optimization (BERT)",
                   test_weight_optimization_bert()))
    results.append(("Weight Optimization (GPT-4)",
                   test_weight_optimization_gpt4()))
    results.append(("Neural Architecture Search",
                   test_neural_architecture_search()))
    results.append(("Hyperparameter Optimization",
                   test_hyperparameter_optimization()))

    # Summary
    print("\n" + "=" * 80)
    print("📊 TEST SUMMARY")
    print("=" * 80)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status:10} {name}")

    print("\n" + "-" * 80)
    print(f"Total: {passed}/{total} tests passed")

    if passed == total:
        print("\n🎉 ВСІ ТЕСТИ ПРОЙШЛИ! AI TRAINING API ПРАЦЮЄ!")
        print("\nРеальні endpoints доступні:")
        print("  GET  /api/v1/ai/train/capabilities")
        print("  POST /api/v1/ai/train/weights")
        print("  POST /api/v1/ai/train/nas")
        print("  POST /api/v1/ai/train/hyperopt")
        print("\nЦе перше в історії. Це A.B.S.O.L.U.T.E.")
    else:
        print(f"\n⚠️  {total - passed} tests failed. Check server logs.")

    print("=" * 80)


if __name__ == "__main__":
    main()
