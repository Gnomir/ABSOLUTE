"""
Медичні тести A.B.S.O.L.U.T.E. — автоматизований запуск з очищенням Redis.
"""
import subprocess
import sys
import time

# Медичні/фармацевтичні тестові файли
PHARMA_TESTS = [
    "tests/unit/test_pharma.py",
    "tests/unit/test_pharma_discovery.py",
    "tests/unit/test_pharma_cascade.py",
    "tests/unit/test_pharma_chem.py",
    "tests/unit/test_pharma_chem_validate.py",
    "tests/unit/test_pharma_library.py",
    "tests/unit/test_pharma_sdf.py",
    "tests/unit/test_pharma_selectivity.py",
    "tests/unit/test_pharma_physicochemistry.py",
    "tests/unit/test_molecular_screening.py",
    "tests/unit/test_protein_folding_simple.py",
    "tests/unit/test_precognition_sampling.py",
    "tests/unit/test_target_reference_screening.py",
    "tests/unit/test_aqua_toxicity_predictor.py",
    "tests/unit/test_cns_penetration_predictor.py",
    "tests/unit/test_dili_herg_predictor.py",
    "tests/unit/test_conformational_amplitude_engine.py",
]


def clear_redis():
    """Очищення Redis для усунення блокування швидкості."""
    try:
        result = subprocess.run(
            ["docker", "exec", "absolute-redis", "redis-cli", "flushall"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            print("[INFO] Redis успішно очищено")
            return True
        else:
            print(f"[WARN] Не вдалося очистити Redis: {result.stderr}")
            return False
    except Exception as e:
        print(f"[ERROR] Помилка очищення Redis: {e}")
        return False


def run_test_file(test_file):
    """Запуск одного файла тестів з попереднім очищенням Redis."""
    print(f"\n{'='*60}")
    print(f"Запуск тестів: {test_file}")
    print(f"{'='*60}")

    clear_redis()
    time.sleep(1)

    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", test_file, "-v", "--tb=short", "--timeout=60"],
            capture_output=True, text=True, timeout=300
        )

        output = result.stdout + result.stderr
        lines = output.split('\n')

        # Шукаємо результати
        passed = 0
        failed = 0
        errors = 0
        skipped = 0

        for line in lines:
            if "passed" in line and "failed" not in line:
                # Parse summary line like "43 passed, 9 skipped"
                import re
                match = re.search(r'(\d+) passed', line)
                if match:
                    passed = int(match.group(1))
                match = re.search(r'(\d+) failed', line)
                if match:
                    failed = int(match.group(1))
                match = re.search(r'(\d+) skipped', line)
                if match:
                    skipped = int(match.group(1))
                match = re.search(r'(\d+) error', line)
                if match:
                    errors = int(match.group(1))

        status = "✅ ТРИМ" if (failed == 0 and errors == 0) else "❌ ПРОВАЛ"
        print(f"{status} {test_file}: {passed} passed, {failed} failed, {errors} errors, {skipped} skipped")

        return passed, failed, errors, skipped

    except subprocess.TimeoutExpired:
        print(f"[TIMEOUT] Тест {test_file} перевищив час очікування")
        return 0, 0, 1, 0
    except Exception as e:
        print(f"[ERROR] Помилка запуску {test_file}: {e}")
        return 0, 0, 1, 0


def main():
    print("=" * 60)
    print("  МЕДИЧНІ ТЕСТИ A.B.S.O.L.U.T.E.")
    print("=" * 60)

    total_passed = 0
    total_failed = 0
    total_errors = 0
    total_skipped = 0

    for test_file in PHARMA_TESTS:
        passed, failed, errors, skipped = run_test_file(test_file)
        total_passed += passed
        total_failed += failed
        total_errors += errors
        total_skipped += skipped

    print(f"\n{'='*60}")
    print("  ПІДСУМОК")
    print(f"{'='*60}")
    print(f" Усього пройдено:  {total_passed}")
    print(f" Усього провалено: {total_failed}")
    print(f" Усього помилок:   {total_errors}")
    print(f" Усього пропущено: {total_skipped}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
