#!/usr/bin/env bash
# aqoe.sh — AQOE Bash SDK v1.0
# Source this file: . ./aqoe.sh
# Requires: bash 4+, curl, python (or python3)
# SPDX-License-Identifier: MIT
# Author: Mironov Mykhailo Viktorovych

AQOE_SDK_VERSION="1.0.0"
AQOE_DEFAULT_BASE_URL="https://api.realityforge.io"

# Override to replace HTTP implementation (e.g. for testing).
# Signature: AQOE_HTTP_FN method url auth_header body
# Must set _AQOE_HTTP_STATUS (int) and _AQOE_HTTP_BODY (string).
AQOE_HTTP_FN="_aqoe_do_curl"

# Python command (override if needed: AQOE_PYTHON=python3)
AQOE_PYTHON="${AQOE_PYTHON:-python}"

# ── Result globals (set on every successful request) ─────────────────────
AQOE_PROBABILITY=""
AQOE_ENGINE=""
AQOE_COMPUTATION_MS=""
AQOE_ENDPOINT=""
AQOE_RAW_JSON=""

# ── Internal HTTP state ───────────────────────────────────────────────────
_AQOE_HTTP_STATUS=""
_AQOE_HTTP_BODY=""

# ── Internal helpers ──────────────────────────────────────────────────────

# Extract string field from JSON.
_aqoe_json_str() {
    local json="$1" key="$2"
    "$AQOE_PYTHON" -c \
        "import json,sys; d=json.loads(sys.argv[1]); v=d.get(sys.argv[2],''); print('' if v is None else str(v),end='')" \
        "$json" "$key" 2>/dev/null
}

# Extract numeric field from JSON.
_aqoe_json_num() {
    local json="$1" key="$2"
    "$AQOE_PYTHON" -c \
        "import json,sys; d=json.loads(sys.argv[1]); v=d.get(sys.argv[2]); print('' if v is None else str(v),end='')" \
        "$json" "$key" 2>/dev/null
}

# Default HTTP implementation via curl.
# Sets _AQOE_HTTP_STATUS and _AQOE_HTTP_BODY.
_aqoe_do_curl() {
    local method="$1" url="$2" auth_header="$3" body="$4"
    local tmpfile status
    tmpfile=$(mktemp 2>/dev/null) || tmpfile="/tmp/aqoe_resp_$$"
    local curl_args=(-s -w "%{http_code}" -o "$tmpfile"
        -X "$method" "$url"
        -H "Content-Type: application/json"
        -H "Accept: application/json"
        -H "User-Agent: aqoe-sdk-bash/$AQOE_SDK_VERSION"
        -H "$auth_header")
    [[ -n "$body" ]] && curl_args+=(-d "$body")
    status=$(curl "${curl_args[@]}" 2>/dev/null)
    if [[ $? -ne 0 || -z "$status" ]]; then
        _AQOE_HTTP_STATUS=0
        _AQOE_HTTP_BODY="connection failed"
    else
        _AQOE_HTTP_STATUS="$status"
        _AQOE_HTTP_BODY=$(cat "$tmpfile" 2>/dev/null)
    fi
    rm -f "$tmpfile"
}

# Parse error detail from error response JSON.
_aqoe_error_detail() {
    local json="$1"
    local d
    d=$(_aqoe_json_str "$json" "detail")
    [[ -n "$d" ]] && { printf '%s' "$d"; return; }
    d=$(_aqoe_json_str "$json" "message")
    [[ -n "$d" ]] && { printf '%s' "$d"; return; }
    printf '%s' "$json"
}

# Core request dispatcher.
# Args: client method path body endpoint use_api_prefix
# On success: sets AQOE_* globals, returns 0.
# On error: writes to stderr, returns error code.
_aqoe_request() {
    local client="$1" method="$2" path="$3" body="$4" endpoint="$5" use_prefix="${6:-1}"
    local key url full_url auth
    key="${client%%|*}"
    url="${client#*|}"
    if [[ "$use_prefix" == "1" ]]; then
        full_url="${url}/api/v1${path}"
    else
        full_url="${url}${path}"
    fi
    if [[ "$key" == aqoe_* ]]; then
        auth="Authorization: Bearer ${key}"
    else
        auth="X-License-Key: ${key}"
    fi

    "$AQOE_HTTP_FN" "$method" "$full_url" "$auth" "$body"
    local status="$_AQOE_HTTP_STATUS"
    local resp_body="$_AQOE_HTTP_BODY"

    if [[ "$status" == "0" ]]; then
        local msg="${resp_body:-connection failed}"
        printf 'ConnectionError: %s\n' "$msg" >&2
        return 1
    fi

    if [[ "$status" -ge 200 && "$status" -lt 300 ]]; then
        AQOE_RAW_JSON="$resp_body"
        AQOE_ENDPOINT="$endpoint"
        AQOE_PROBABILITY=$(_aqoe_json_num "$resp_body" "probability")
        if [[ -z "$AQOE_PROBABILITY" ]]; then
            AQOE_PROBABILITY=$(_aqoe_json_num "$resp_body" "amplitude")
        fi
        AQOE_ENGINE=$(_aqoe_json_str "$resp_body" "engine")
        AQOE_COMPUTATION_MS=$(_aqoe_json_num "$resp_body" "computation_ms")
        return 0
    fi

    local detail
    detail=$(_aqoe_error_detail "$resp_body")
    case "$status" in
        401) printf 'AuthError: %s\n' "$detail" >&2;      return 1 ;;
        429) printf 'RateLimitError: %s\n' "$detail" >&2; return 1 ;;
        402) printf 'QuotaError: %s\n' "$detail" >&2;     return 1 ;;
        *)   printf 'ApiError[%s]: %s\n' "$status" "$detail" >&2; return 1 ;;
    esac
}

# ── Client factory ────────────────────────────────────────────────────────

# aqoe_new_client api_key [base_url] → prints "key|url" client handle
aqoe_new_client() {
    local key="${1:?api_key required}"
    local url="${2:-$AQOE_DEFAULT_BASE_URL}"
    url="${url%/}"
    printf '%s|%s' "$key" "$url"
}

# ── Public API ────────────────────────────────────────────────────────────

aqoe_compute() {
    local client="${1:?client required}" qubits="${2:?qubits required}" target="${3:-0.5}"
    [[ "$target" == "0" || "$target" == "0.0" ]] && target="0.5"
    _aqoe_request "$client" POST "/optimize" \
        "{\"qubits\":${qubits},\"target\":${target}}" "optimize" 1
}

aqoe_screen() {
    local client="${1:?client required}" target_protein="${2:-unknown}" top_hits="${3:-50}"
    shift 3
    local compounds=("$@")
    if [[ ${#compounds[@]} -eq 0 ]]; then
        printf 'InputError: compounds must be a non-empty array\n' >&2
        return 1
    fi
    local items="" c
    for c in "${compounds[@]}"; do
        [[ -n "$items" ]] && items="${items},"
        items="${items}\"${c}\""
    done
    local body="{\"compounds\":[${items}],\"target_protein\":\"${target_protein}\",\"top_hits\":${top_hits},\"apply_lipinski_filter\":true}"
    _aqoe_request "$client" POST "/pharma/screen-smiles" "$body" "pharma/screen" 1
}

aqoe_admet() {
    local client="${1:?client required}" smiles="${2:?smiles required}"
    # trim whitespace
    smiles="${smiles#"${smiles%%[! $'\t']*}"}"
    smiles="${smiles%"${smiles##*[! $'\t']}"}"
    if [[ -z "$smiles" ]]; then
        printf 'InputError: smiles must be a non-empty string\n' >&2
        return 1
    fi
    _aqoe_request "$client" POST "/pharma/admet-smiles" \
        "{\"smiles\":\"${smiles}\",\"name\":\"compound\"}" "pharma/admet" 1
}

aqoe_optimize() {
    local client="${1:?client required}" problem_json="${2:?problem_json required}" module="${3:-logistics}"
    local path
    case "$module" in
        logistics)  path="/logistics/route" ;;
        finance)    path="/finance/portfolio" ;;
        government) path="/government/budget" ;;
        energy)     path="/energy/optimize" ;;
        *)          printf 'InputError: Unknown module: %s\n' "$module" >&2; return 1 ;;
    esac
    _aqoe_request "$client" POST "$path" "$problem_json" "${module}/optimize" 1
}

aqoe_health() {
    _aqoe_request "${1:?client required}" GET "/health" "" "health" 0
}

aqoe_credits() {
    _aqoe_request "${1:?client required}" GET "/billing/credits/balance" "" "credits" 1
}

aqoe_benchmark() {
    _aqoe_request "${1:?client required}" GET "/benchmark/quick" "" "benchmark" 1
}

# ── Developer key management ──────────────────────────────────────────────

aqoe_developer_create_key() {
    local client="${1:?client required}" name="${2:?name required}" tier="${3:-free}" env="${4:-test}"
    case "$tier" in
        free|developer|startup|scale|enterprise) ;;
        *) printf 'InputError: tier must be one of: free, developer, startup, scale, enterprise\n' >&2; return 1 ;;
    esac
    case "$env" in
        test|live) ;;
        *) printf 'InputError: environment must be one of: test, live\n' >&2; return 1 ;;
    esac
    local body="{\"name\":\"${name}\",\"tier\":\"${tier}\",\"environment\":\"${env}\"}"
    _aqoe_request "$client" POST "/developer/keys" "$body" "developer/keys" 1
}

aqoe_developer_list_keys() {
    _aqoe_request "${1:?client required}" GET "/developer/keys" "" "developer/keys" 1
}

aqoe_developer_revoke_key() {
    local client="${1:?client required}" key_id="${2:?key_id required}"
    _aqoe_request "$client" DELETE "/developer/keys/${key_id}" "" "developer/keys/revoke" 1
}

aqoe_developer_key_usage() {
    local client="${1:?client required}" key_id="${2:?key_id required}"
    _aqoe_request "$client" GET "/developer/keys/${key_id}/usage" "" "developer/key_usage" 1
}

aqoe_developer_tiers() {
    _aqoe_request "${1:?client required}" GET "/developer/tiers" "" "developer/tiers" 1
}

aqoe_developer_webhook_stats() {
    _aqoe_request "${1:?client required}" GET "/developer/webhooks/stats" "" "developer/webhooks/stats" 1
}

aqoe_developer_webhook_events() {
    local client="${1:?client required}" limit="${2:-50}"
    _aqoe_request "$client" GET "/developer/webhooks/events?limit=${limit}" "" "developer/webhooks/events" 1
}

# ── EU AI Act certification ───────────────────────────────────────────────

# POST /api/v1/synergy/certified-nas
# Usage: aqoe_certify <client> <param_budget> [task_type]
aqoe_certify() {
    local client="${1:?client required}" param_budget="${2:?param_budget required}"
    local task_type="${3:-nlp}"
    if [[ "$param_budget" -lt 1000 ]]; then
        echo "aqoe error: param_budget must be >= 1000" >&2
        return 1
    fi
    local body="{\"param_budget\":${param_budget},\"task_type\":\"${task_type}\",\"target\":\"balanced\",\"eu_ai_act_compliance\":true}"
    _aqoe_request "$client" POST "/synergy/certified-nas" "$body" "synergy/certify" 1
}

# ── Citation ──────────────────────────────────────────────────────────────

aqoe_cite() {
    printf 'A.B.S.O.L.U.T.E. AQOE Platform — O(1) Analytical Amplitude Amplification. Mironov M.V. (2026). AQOE Developer API, endpoint: %s. https://api.realityforge.io' \
        "${AQOE_ENDPOINT}"
}
