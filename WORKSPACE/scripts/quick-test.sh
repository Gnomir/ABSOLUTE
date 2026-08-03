#!/bin/bash
# Quick Test Runner for A.B.S.O.L.U.T.E.
# Usage:
#   quick-test.sh core        — run core subset (~205 tests)
#   quick-test.sh perf        — run performance tests
#   quick-test.sh military    — run military-sovereign suite (~862 tests)
#   quick-test.sh aqoe        — run AQOE integration tests
#   quick-test.sh all         — run full suite
#   quick-test.sh <pattern>   — run tests matching pattern

set -e
cd /e/A.B.S.O.L.U.T.E

export PYTHONIOENCODING=utf-8
export PYTHONUTF8=1

SUITE="${1:-core}"

case "$SUITE" in
  core)
    echo "=== Running CORE subset ==="
    python -m pytest tests/ -k "not performance and not wasm" -x -q --tb=short 2>&1 | tail -20
    ;;
  perf)
    echo "=== Running PERFORMANCE tests ==="
    python -m pytest tests/performance/ -q --tb=short 2>&1 | tail -20
    ;;
  military)
    echo "=== Running MILITARY-SOVEREIGN suite ==="
    python -m pytest tests/military/tests/ -q --tb=line 2>&1 | tail -20
    ;;
  aqoe)
    echo "=== Running AQOE integration ==="
    python -m pytest tests/ -k "aqoe or aqinn or aqua" -q --tb=short 2>&1 | tail -20
    ;;
  all)
    echo "=== Running FULL suite ==="
    python -m pytest tests/ -q --tb=line 2>&1 | tail -30
    ;;
  *)
    echo "=== Running tests matching: $SUITE ==="
    python -m pytest tests/ -k "$SUITE" -q --tb=short 2>&1 | tail -20
    ;;
esac

echo ""
echo "[DONE] Suite: $SUITE"
