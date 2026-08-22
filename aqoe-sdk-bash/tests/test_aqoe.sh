#!/usr/bin/env bash
# test_aqoe.sh — AQOE Bash SDK test suite
# Run: bash tests/test_aqoe.sh

. "$(dirname "$0")/../aqoe.sh"

# ── Mock infrastructure ───────────────────────────────────────────────────

declare -a _MOCK_Q_STATUS=()
declare -a _MOCK_Q_BODY=()
MOCK_LAST_METHOD=""
MOCK_LAST_URL=""
MOCK_LAST_AUTH=""
MOCK_LAST_BODY=""

_mock_http() {
    local method="$1" url="$2" auth="$3" body="$4"
    MOCK_LAST_METHOD="$method"
    MOCK_LAST_URL="$url"
    MOCK_LAST_AUTH="$auth"
    MOCK_LAST_BODY="$body"
    if [[ ${#_MOCK_Q_STATUS[@]} -gt 0 ]]; then
        _AQOE_HTTP_STATUS="${_MOCK_Q_STATUS[0]}"
        _AQOE_HTTP_BODY="${_MOCK_Q_BODY[0]}"
        _MOCK_Q_STATUS=("${_MOCK_Q_STATUS[@]:1}")
        _MOCK_Q_BODY=("${_MOCK_Q_BODY[@]:1}")
    else
        _AQOE_HTTP_STATUS=200
        _AQOE_HTTP_BODY="{}"
    fi
}

push_mock() { _MOCK_Q_STATUS+=("$1"); _MOCK_Q_BODY+=("$2"); }

new_test_client() { aqoe_new_client "${1:-key}" "http://mock"; }

AQOE_HTTP_FN="_mock_http"

# ── Test framework ────────────────────────────────────────────────────────

PASS_COUNT=0
FAIL_COUNT=0

assert_eq() {
    local a="$1" b="$2" label="${3:-$a == $b}"
    if [[ "$a" == "$b" ]]; then ((PASS_COUNT++)); echo "  OK  $label"
    else ((FAIL_COUNT++)); echo "  FAIL '$a' != '$b'  [$label]"; fi
}
assert_contains() {
    local haystack="$1" needle="$2" label="$3"
    if [[ "$haystack" == *"$needle"* ]]; then ((PASS_COUNT++)); echo "  OK  $label"
    else ((FAIL_COUNT++)); echo "  FAIL '$haystack' does not contain '$needle'  [$label]"; fi
}
assert_not_contains() {
    local haystack="$1" needle="$2" label="$3"
    if [[ "$haystack" != *"$needle"* ]]; then ((PASS_COUNT++)); echo "  OK  $label"
    else ((FAIL_COUNT++)); echo "  FAIL '$haystack' unexpectedly contains '$needle'  [$label]"; fi
}
assert_fail() {
    local ec="$1" label="$2"
    if [[ "$ec" -ne 0 ]]; then ((PASS_COUNT++)); echo "  OK  $label (exit $ec)"
    else ((FAIL_COUNT++)); echo "  FAIL expected non-zero exit code  [$label]"; fi
}

# Run a command in the current shell, redirect stderr to a nameref variable.
# Bash subshells ($(...)) would isolate array modifications — this avoids that.
# Usage: capture_err VARNAME cmd [args...]
capture_err() {
    local -n _ce_out=$1; shift
    local _tf; _tf=$(mktemp)
    "$@" 2>"$_tf"
    local _ec=$?
    _ce_out=$(cat "$_tf")
    rm -f "$_tf"
    return $_ec
}

# ── Tests ─────────────────────────────────────────────────────────────────

test_compute_returns_ok() {
    echo '[compute_returns_ok]'
    push_mock 200 '{"probability":0.9,"engine":"rust","computation_ms":1}'
    local c; c=$(new_test_client 'aqoe_test')
    aqoe_compute "$c" 4 0.0
    assert_eq "$AQOE_PROBABILITY"    "0.9"  "probability = 0.9"
    assert_eq "$AQOE_ENGINE"         "rust"  "engine = rust"
    assert_eq "$AQOE_COMPUTATION_MS" "1"     "computation_ms = 1"
}

test_compute_url_path() {
    echo '[compute_url_path]'
    push_mock 200 '{}'
    local c; c=$(new_test_client 'key')
    aqoe_compute "$c" 2 0.8
    assert_contains "$MOCK_LAST_URL"    "/api/v1/optimize"  "URL has /api/v1/optimize"
    assert_eq       "$MOCK_LAST_METHOD" "POST"               "method is POST"
}

test_compute_bearer_for_aqoe_key() {
    echo '[compute_bearer_for_aqoe_key]'
    push_mock 200 '{}'
    local c; c=$(new_test_client 'aqoe_live_abc')
    aqoe_compute "$c" 1
    assert_contains     "$MOCK_LAST_AUTH" "Bearer aqoe_live_abc"  "auth has Bearer"
    assert_not_contains "$MOCK_LAST_AUTH" "X-License-Key"          "no X-License-Key"
}

test_compute_x_license_key() {
    echo '[compute_x_license_key]'
    push_mock 200 '{}'
    local c; c=$(new_test_client 'ENTERPRISE-KEY-123')
    aqoe_compute "$c" 1
    assert_contains     "$MOCK_LAST_AUTH" "X-License-Key"  "auth has X-License-Key"
    assert_not_contains "$MOCK_LAST_AUTH" "Bearer"          "no Bearer"
}

test_compute_error_401() {
    echo '[compute_error_401]'
    push_mock 401 '{"detail":"bad key"}'
    local c; c=$(new_test_client 'bad')
    local serr; capture_err serr aqoe_compute "$c" 1
    assert_fail $? "returns non-zero"
    assert_contains "$serr" "AuthError" "stderr contains AuthError"
}

test_compute_error_429() {
    echo '[compute_error_429]'
    push_mock 429 '{"detail":"slow down"}'
    local c; c=$(new_test_client 'key')
    local serr; capture_err serr aqoe_compute "$c" 1
    assert_fail $? "returns non-zero"
    assert_contains "$serr" "RateLimitError" "stderr contains RateLimitError"
}

test_compute_error_402() {
    echo '[compute_error_402]'
    push_mock 402 '{"detail":"quota"}'
    local c; c=$(new_test_client 'key')
    local serr; capture_err serr aqoe_compute "$c" 1
    assert_fail $? "returns non-zero"
    assert_contains "$serr" "QuotaError" "stderr contains QuotaError"
}

test_compute_connection_error() {
    echo '[compute_connection_error]'
    push_mock 0 'connection refused'
    local c; c=$(new_test_client 'key')
    local serr; capture_err serr aqoe_compute "$c" 1
    assert_fail $? "returns non-zero"
    assert_contains "$serr" "ConnectionError" "stderr contains ConnectionError"
}

test_screen_returns_ok() {
    echo '[screen_returns_ok]'
    push_mock 200 '{"hits":[],"engine":"wasm"}'
    local c; c=$(new_test_client 'key')
    aqoe_screen "$c" "ACE2" 50 "CCO" "CC(=O)O"
    assert_eq       "$AQOE_ENDPOINT" "pharma/screen"           "endpoint = pharma/screen"
    assert_contains "$MOCK_LAST_URL" "/pharma/screen-smiles"   "URL has /pharma/screen-smiles"
}

test_screen_empty_array_throws() {
    echo '[screen_empty_array_throws]'
    local c; c=$(new_test_client 'key')
    local serr; capture_err serr aqoe_screen "$c" "unknown" 50
    assert_fail $? "returns non-zero"
    assert_contains "$serr" "InputError" "stderr contains InputError"
}

test_admet_returns_ok() {
    echo '[admet_returns_ok]'
    push_mock 200 '{"logP":1.2}'
    local c; c=$(new_test_client 'key')
    aqoe_admet "$c" "CCO"
    assert_contains "$MOCK_LAST_URL" "/pharma/admet-smiles" "URL has /pharma/admet-smiles"
}

test_admet_blank_smiles_throws() {
    echo '[admet_blank_smiles_throws]'
    local c; c=$(new_test_client 'key')
    local serr; capture_err serr aqoe_admet "$c" "   "
    assert_fail $? "returns non-zero"
    assert_contains "$serr" "InputError" "stderr contains InputError"
}

test_optimize_routes_logistics() {
    echo '[optimize_routes_logistics]'
    push_mock 200 '{}'
    local c; c=$(new_test_client 'key')
    aqoe_optimize "$c" '{"items":5}'
    assert_contains "$MOCK_LAST_URL" "/logistics/route" "URL has /logistics/route"
}

test_optimize_routes_energy() {
    echo '[optimize_routes_energy]'
    push_mock 200 '{}'
    local c; c=$(new_test_client 'key')
    aqoe_optimize "$c" '{"grid":100}' "energy"
    assert_contains "$MOCK_LAST_URL" "/energy/optimize" "URL has /energy/optimize"
}

test_health_uses_direct_path() {
    echo '[health_uses_direct_path]'
    push_mock 200 '{"status":"ok"}'
    local c; c=$(new_test_client 'key')
    aqoe_health "$c"
    assert_not_contains "$MOCK_LAST_URL" "/api/v1"   "URL has no /api/v1"
    assert_contains     "$MOCK_LAST_URL" "/health"   "URL has /health"
}

test_developer_create_key_ok() {
    echo '[developer_create_key_ok]'
    push_mock 200 '{"key_id":"k1","full_key":"aqoe_t_abc"}'
    local c; c=$(new_test_client 'aqoe_mgmt')
    aqoe_developer_create_key "$c" "my-key"
    assert_contains "$MOCK_LAST_BODY" '"tier":"free"'         "body has tier:free"
    assert_contains "$MOCK_LAST_BODY" '"environment":"test"'  "body has environment:test"
}

test_developer_create_key_invalid_tier() {
    echo '[developer_create_key_invalid_tier]'
    local c; c=$(new_test_client 'key')
    local serr; capture_err serr aqoe_developer_create_key "$c" "x" "gold"
    assert_fail $? "returns non-zero"
    assert_contains "$serr" "InputError"           "stderr contains InputError"
    assert_contains "$serr" "tier must be one of"  "error message correct"
}

test_developer_list_keys_ok() {
    echo '[developer_list_keys_ok]'
    push_mock 200 '[{"key_id":"k1"},{"key_id":"k2"}]'
    local c; c=$(new_test_client 'key')
    aqoe_developer_list_keys "$c"
    assert_contains "$AQOE_RAW_JSON" "k1" "raw JSON has k1"
}

test_developer_revoke_sends_delete() {
    echo '[developer_revoke_sends_delete]'
    push_mock 200 '{}'
    local c; c=$(new_test_client 'key')
    aqoe_developer_revoke_key "$c" "key-123"
    assert_eq       "$MOCK_LAST_METHOD" "DELETE"                   "method is DELETE"
    assert_contains "$MOCK_LAST_URL"    "/developer/keys/key-123"  "URL has key-123"
}

test_result_citation() {
    echo '[result_citation]'
    push_mock 200 '{"probability":0.99,"engine":"rust"}'
    local c; c=$(new_test_client 'key')
    aqoe_compute "$c" 4
    local cite; cite=$(aqoe_cite)
    assert_contains "$cite" "AQOE"     "cite has AQOE"
    assert_contains "$cite" "Mironov"  "cite has Mironov"
    assert_contains "$cite" "optimize" "cite has endpoint"
}

test_compliance_assess_sends_system_id_and_domain() {
    echo '[compliance_assess_sends_system_id_and_domain]'
    push_mock 200 '{"assessment_id":"a-1"}'
    local c; c=$(new_test_client 'key')
    aqoe_compliance_assess "$c" "sys-1" "pharma"
    assert_eq       "$AQOE_ENDPOINT" "compliance/assess"                "endpoint = compliance/assess"
    assert_contains "$MOCK_LAST_URL" "/compliance/article9/assess"      "URL has /compliance/article9/assess"
    assert_contains "$MOCK_LAST_BODY" '"system_id":"sys-1"'             "body has system_id"
    assert_contains "$MOCK_LAST_BODY" '"domain":"pharma"'               "body has domain"
    assert_not_contains "$MOCK_LAST_BODY" '"description"'               "body omits unset description"
}

test_compliance_report_and_gap_analysis_use_assessment_id() {
    echo '[compliance_report_and_gap_analysis_use_assessment_id]'
    push_mock 200 '{"status":"ok"}'
    local c; c=$(new_test_client 'key')
    aqoe_compliance_report "$c" "assess-1"
    assert_contains "$MOCK_LAST_URL" "/compliance/article9/report/assess-1" "report URL correct"
    push_mock 200 '{"status":"ok"}'
    aqoe_compliance_gap_analysis "$c" "assess-1"
    assert_contains "$MOCK_LAST_URL" "/compliance/article9/gap-analysis/assess-1" "gap-analysis URL correct"
}

test_compliance_data_provenance_check_requires_domain() {
    echo '[compliance_data_provenance_check_requires_domain]'
    push_mock 200 '{"status":"ok"}'
    local c; c=$(new_test_client 'key')
    aqoe_compliance_data_provenance_check "$c" "ds-1" "pharma" '{"design_choices":"a real, sufficiently long design rationale","quality_attestation":true}'
    assert_contains "$MOCK_LAST_BODY" '"dataset_id":"ds-1"'  "body has dataset_id"
    assert_contains "$MOCK_LAST_BODY" '"domain":"pharma"'    "body has domain"
    assert_contains "$MOCK_LAST_BODY" '"quality_attestation":true' "body has merged extra field"
}

test_compliance_human_oversight_check_defaults_biometric_false() {
    echo '[compliance_human_oversight_check_defaults_biometric_false]'
    push_mock 200 '{"status":"ok"}'
    local c; c=$(new_test_client 'key')
    aqoe_compliance_human_oversight_check "$c" "sys-1" "pharma" false '{"monitoring_and_anomaly_detection":"real-time drift monitor"}'
    assert_contains "$MOCK_LAST_BODY" '"involves_biometric_identification":false' "biometric flag false"
    assert_contains "$MOCK_LAST_BODY" '"monitoring_and_anomaly_detection":"real-time drift monitor"' "merged extra field present"
}

test_compliance_engine_consensus_check_sends_n_qubits() {
    echo '[compliance_engine_consensus_check_sends_n_qubits]'
    push_mock 200 '{"consensus":true}'
    local c; c=$(new_test_client 'key')
    aqoe_compliance_engine_consensus_check "$c" 53
    assert_contains "$MOCK_LAST_URL" "/compliance/engine-consensus/check" "URL correct"
    assert_contains "$MOCK_LAST_BODY" '"n_qubits":53'                    "body has n_qubits"
}

# ── Run all tests ─────────────────────────────────────────────────────────

echo "=== AQOE Bash SDK Tests ==="
echo ""

test_compute_returns_ok
test_compute_url_path
test_compute_bearer_for_aqoe_key
test_compute_x_license_key
test_compute_error_401
test_compute_error_429
test_compute_error_402
test_compute_connection_error
test_screen_returns_ok
test_screen_empty_array_throws
test_admet_returns_ok
test_admet_blank_smiles_throws
test_optimize_routes_logistics
test_optimize_routes_energy
test_health_uses_direct_path
test_developer_create_key_ok
test_developer_create_key_invalid_tier
test_developer_list_keys_ok
test_developer_revoke_sends_delete
test_result_citation
test_compliance_assess_sends_system_id_and_domain
test_compliance_report_and_gap_analysis_use_assessment_id
test_compliance_data_provenance_check_requires_domain
test_compliance_human_oversight_check_defaults_biometric_false
test_compliance_engine_consensus_check_sends_n_qubits

echo ""
if [[ $FAIL_COUNT -eq 0 ]]; then
    echo "=== ${PASS_COUNT} passed, 0 failed ==="
else
    echo "=== ${PASS_COUNT} passed, ${FAIL_COUNT} failed ==="
fi
exit $FAIL_COUNT
