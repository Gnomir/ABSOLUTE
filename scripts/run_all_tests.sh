#!/usr/bin/env bash
# run_all_tests.sh — Unified CI/CD test runner (3 venv + Rust)
# RealityForge Ω-7 MAXIMA | Author: Mironov Mykhailo Viktorovych
#
# Runs ALL test suites in the correct virtual environment:
#   Suite 1 — A.B.S.O.L.U.T.E. core (859 tests, main venv)
#   Suite 2 — holomisha Ψ server (47 tests, .venv_new)
#   Suite 3 — up-cli O.M.N.I. Compiler (161 tests, main venv)
#   Suite 4 — AQPU Kernel Rust (15 tests, cargo)
#
# Usage:
#   bash scripts/run_all_tests.sh           # full run
#   bash scripts/run_all_tests.sh --fast    # skip Rust build
#   bash scripts/run_all_tests.sh --suite 1 # single suite only

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOLOMISHA_VENV="$REPO_ROOT/holomisha/.venv_new/Scripts/activate"
AQPU_KERNEL_DIR="$REPO_ROOT/up-cli/aqpu_kernel"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

FAST=false
SUITE=""
for arg in "$@"; do
    case "$arg" in
        --fast)  FAST=true ;;
        --suite) SUITE="${2:-}" ;;
        [0-9])   SUITE="$arg" ;;
    esac
done

pass=0
fail=0
total_tests=0
declare -a results

run_suite() {
    local num="$1" name="$2" cmd="$3" expected="$4"
    if [[ -n "$SUITE" && "$SUITE" != "$num" ]]; then return; fi

    echo ""
    echo -e "${CYAN}${BOLD}━━━ Suite $num: $name ━━━${NC}"
    local start=$SECONDS
    if eval "$cmd"; then
        local elapsed=$((SECONDS - start))
        echo -e "${GREEN}✅ Suite $num PASSED${NC} (${elapsed}s, ~${expected} tests)"
        results+=("✅ Suite $num: $name (~${expected} tests)")
        ((pass++)) || true
    else
        local elapsed=$((SECONDS - start))
        echo -e "${RED}❌ Suite $num FAILED${NC} (${elapsed}s)"
        results+=("❌ Suite $num: $name — FAILED")
        ((fail++)) || true
    fi
}

cd "$REPO_ROOT"

echo -e "${BOLD}RealityForge Ω-7 MAXIMA — Unified Test Runner${NC}"
echo -e "Repository: $REPO_ROOT"
echo -e "Date: $(date '+%Y-%m-%d %H:%M:%S')"
echo ""

# ── Suite 0: OpenAPI spec drift gate (aqoe-openapi/openapi.yaml vs live schema) ──
SUITE0_CMD="PYTHONPATH=\"$REPO_ROOT\" TEST_MODE=true PYTHONIOENCODING=utf-8 python \
  scripts/generate_openapi_spec.py --check"

run_suite "0" "OpenAPI spec drift gate" "$SUITE0_CMD" "1 check"

# ── Suite 1: A.B.S.O.L.U.T.E. core (main venv) ───────────────────────────────
SUITE1_CMD="TEST_MODE=true PYTHONIOENCODING=utf-8 python -m pytest \
  tests/unit/test_wasm_bridge.py \
  tests/performance/test_speed.py \
  tests/unit/test_industry_modules.py \
  tests/unit/test_government_module.py \
  tests/unit/test_admin_module.py \
  tests/unit/test_compute_api.py \
  tests/unit/test_billing_phase5.py \
  tests/unit/test_auth_endpoints.py \
  tests/unit/test_license_endpoints.py \
  tests/unit/test_roi_endpoints.py \
  tests/unit/test_benchmark.py \
  tests/unit/test_batch_endpoints.py \
  tests/unit/test_engine_shared.py \
  tests/unit/test_optimize_endpoints.py \
  tests/unit/test_demo_endpoints.py \
  tests/unit/test_synergy_bridge.py \
  tests/unit/test_adjoint_state.py \
  tests/unit/test_ai_training.py \
  tests/unit/test_math_bridge.py \
  tests/unit/test_service_auth.py \
  tests/unit/test_holomisha_client.py \
  tests/unit/test_license_v2.py \
  tests/unit/test_synergy_cert_db.py \
  tests/unit/test_grover_approx.py \
  --tb=short -q"

run_suite "1" "A.B.S.O.L.U.T.E. core" "$SUITE1_CMD" "859"

# ── Suite 2: holomisha Ψ (separate .venv_new) ────────────────────────────────
SUITE2_CMD="source \"$HOLOMISHA_VENV\" && \
  cd \"$REPO_ROOT/holomisha/server\" && \
  PYTHONIOENCODING=utf-8 python -m pytest \
    test_digital_specnaz.py \
    tests/test_linear_coordinator.py \
    tests/test_enhanced_coordinator.py \
    tests/test_enhanced_agents.py \
    tests/test_enhanced_dual_core_engine.py \
    --tb=short -q && \
  cd \"$REPO_ROOT\""

run_suite "2" "holomisha Ψ Digital Specnaz" "$SUITE2_CMD" "47"

# ── Suite 3: up-cli O.M.N.I. Compiler + SPI Ring ────────────────────────────
SUITE3_CMD="PYTHONIOENCODING=utf-8 python -m pytest up-cli/tests/ --tb=short -q"

run_suite "3" "up-cli O.M.N.I. + SPI Ring" "$SUITE3_CMD" "161"

# ── Suite 4: AQPU Kernel Rust (cargo) ────────────────────────────────────────
if [[ "$FAST" == "false" ]]; then
    SUITE4_CMD="cd \"$AQPU_KERNEL_DIR\" && cargo test --release --quiet && cd \"$REPO_ROOT\""
    run_suite "4" "AQPU Kernel Rust no_std" "$SUITE4_CMD" "15"
else
    echo -e "${YELLOW}⏭  Suite 4 skipped (--fast)${NC}"
fi

# ── Summary ───────────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BOLD}RESULTS SUMMARY${NC}"
echo -e "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
for r in "${results[@]}"; do
    echo -e "  $r"
done
echo ""
if [[ $fail -eq 0 ]]; then
    echo -e "${GREEN}${BOLD}ALL $pass SUITE(S) PASSED${NC} — A.B.S.O.L.U.T.E. platform is GREEN"
    exit 0
else
    echo -e "${RED}${BOLD}$fail SUITE(S) FAILED${NC} (${pass} passed)"
    exit 1
fi
