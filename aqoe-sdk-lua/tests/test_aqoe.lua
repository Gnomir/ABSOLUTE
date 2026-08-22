-- AQOE Lua SDK — Test Suite
-- 20 tests / 39 assertions
-- Run: lua tests/test_aqoe.lua  (from aqoe-sdk-lua/)
-- Requires: aqoe.lua in parent directory

package.path = "../?.lua;" .. package.path

local aqoe = require("aqoe")

-- ─── Mock infrastructure ─────────────────────────────────────────────────────

local mock_q_status = {}
local mock_q_body   = {}
local last = {}

local function push_mock(status, body)
    mock_q_status[#mock_q_status + 1] = status
    mock_q_body[#mock_q_body + 1]     = body
end

local function mock_http(method, url, headers, body)
    last.method = method
    last.url    = url
    last.auth   = headers["Authorization"] or headers["X-License-Key"] or ""
    last.body   = body
    local s = table.remove(mock_q_status, 1) or 200
    local b = table.remove(mock_q_body,   1) or "{}"
    return s, b
end

-- ─── Assertion helpers ───────────────────────────────────────────────────────

local passed = 0
local failed = 0

local function assert_eq(a, b, msg)
    if a == b then
        passed = passed + 1
    else
        failed = failed + 1
        io.write(("FAIL [eq]:  %s\n  expected: %s\n       got: %s\n")
            :format(msg, tostring(b), tostring(a)))
    end
end

local function assert_contains(s, sub, msg)
    if s and tostring(s):find(sub, 1, true) then
        passed = passed + 1
    else
        failed = failed + 1
        io.write(("FAIL [contains]: %s\n  %q not in %q\n"):format(msg, sub, tostring(s)))
    end
end

local function run(name, fn)
    local ok, err = pcall(fn)
    if not ok then
        failed = failed + 1
        io.write(("ERROR: %s\n  %s\n"):format(name, tostring(err)))
    end
end

-- ─── Client under test ───────────────────────────────────────────────────────

local c = aqoe.new_client {
    base_url = "http://localhost:8000",
    api_key  = "aqoe_test_key",
    http_fn  = mock_http,
}

-- ─── Tests ───────────────────────────────────────────────────────────────────

-- 1. compute — happy path
run("compute_happy_path", function()
    push_mock(200, '{"probability":0.9375,"engine":"rust_native","computation_ms":0.05}')
    local r, err = aqoe.compute(c, 100, 1.0)
    assert_eq(err, nil,           "compute: no error")
    assert_eq(r.engine, "rust_native", "compute: engine")
    assert_eq(last.method, "POST",    "compute: POST method")
    assert_contains(last.url, "/api/v1/optimize", "compute: URL path")
    assert_contains(last.auth, "Bearer aqoe_test_key", "compute: Bearer auth")
end)

-- 2. compute — 401 unauthorised
run("compute_unauthorized", function()
    push_mock(401, '{"detail":"unauthorized"}')
    local r, err = aqoe.compute(c, 100)
    assert_eq(r,   nil, "compute: nil result on 401")
    assert_eq(err, 401, "compute: error code 401")
end)

-- 3. License-key routing (non-aqoe_ prefix)
run("license_key_auth", function()
    local lc = aqoe.new_client {
        base_url = "http://localhost:8000",
        api_key  = "STARTER-TEST-KEY",
        http_fn  = mock_http,
    }
    push_mock(200, '{"probability":0.9,"engine":"wasm","computation_ms":1.0}')
    aqoe.compute(lc, 10)
    assert_eq(last.auth, "STARTER-TEST-KEY", "license: X-License-Key header value")
end)

-- 4. screen — happy path
-- 2026-08-22 fix: this mock used to fake "hits" as a bare integer
-- ('{"hits":5,...}') and the test never even asserted on r.hits/r.hit_count
-- at all -- both hid the real bug: "hits" is really an array of compound
-- objects (including nested sub-objects like pains_alert), not a number,
-- so _num(r.body, "hits") always returned nil for every real call.
run("screen_happy_path", function()
    push_mock(200, '{"hits":[' ..
        '{"id":"c0","smiles":"CC(=O)O","candidate_score":0.58,"pains_alert":{"type":"NONE","count":0}},' ..
        '{"id":"c1","smiles":"c1ccccc1","candidate_score":0.31,"pains_alert":{"type":"NONE","count":0}}' ..
        ']}')
    local r, err = aqoe.screen(c, {"CC(=O)O", "c1ccccc1"}, "ACE2", 5)
    assert_eq(err, nil,   "screen: no error")
    assert_eq(r.hit_count, 2, "screen: hit_count")
    assert_contains(r.hits_json, '"candidate_score":0.58', "screen: hits_json has real fields")
    assert_eq(last.method, "POST", "screen: POST method")
    assert_contains(last.url,  "/pharma/screen-smiles", "screen: URL")
    assert_contains(last.body, "ACE2",                  "screen: target in body")
end)

-- 5. admet — happy path
run("admet_happy_path", function()
    push_mock(200, '{"admet":{"hba":2}}')
    local r, err = aqoe.admet(c, "CC(=O)O")
    assert_eq(err, nil,   "admet: no error")
    assert_contains(last.body, "CC(=O)O", "admet: SMILES in body")
end)

-- 6. health — uses direct /health URL (no /api/v1 prefix)
run("health_no_prefix", function()
    push_mock(200, '{"status":"ok"}')
    local r, err = aqoe.health(c)
    assert_eq(err, nil, "health: no error")
    assert_eq(last.url, "http://localhost:8000/health", "health: direct URL, no /api/v1")
end)

-- 7. credits
run("credits_happy_path", function()
    push_mock(200, '{"balance":100.0,"currency":"AQOE"}')
    local r, err = aqoe.credits(c)
    assert_eq(err, nil, "credits: no error")
    assert_contains(last.url, "/developer/credits", "credits: URL")
end)

-- 8. benchmark
run("benchmark_happy_path", function()
    push_mock(200, '{"throughput_ops_sec":197000000}')
    local r, err = aqoe.benchmark(c)
    assert_eq(err, nil, "benchmark: no error")
    assert_contains(last.url, "/benchmark/quick", "benchmark: URL")
end)

-- 9. developer_create_key
run("developer_create_key", function()
    push_mock(201, '{"key_id":"k1","key":"aqoe_live_xxx"}')
    local r, err = aqoe.developer_create_key(c, "MyKey", "starter", "live")
    assert_eq(err,      nil,  "create_key: no error")
    assert_eq(r.key_id, "k1", "create_key: key_id parsed")
    assert_eq(last.method, "POST", "create_key: POST method")
    assert_contains(last.url, "/developer/keys", "create_key: URL")
end)

-- 10. developer_list_keys
run("developer_list_keys", function()
    push_mock(200, '{"keys":[]}')
    local r, err = aqoe.developer_list_keys(c)
    assert_eq(err, nil,   "list_keys: no error")
    assert_eq(last.method, "GET", "list_keys: GET method")
end)

-- 11. developer_revoke_key
run("developer_revoke_key", function()
    push_mock(200, '{"status":"revoked"}')
    local r, err = aqoe.developer_revoke_key(c, "k1")
    assert_eq(err, nil,      "revoke_key: no error")
    assert_eq(last.method, "DELETE", "revoke_key: DELETE method")
    assert_contains(last.url, "/developer/keys/k1", "revoke_key: URL has key_id")
end)

-- 12. developer_key_usage
run("developer_key_usage", function()
    push_mock(200, '{"calls":42}')
    local r, err = aqoe.developer_key_usage(c, "k1")
    assert_eq(err, nil, "key_usage: no error")
    assert_contains(last.url, "/developer/keys/k1/usage", "key_usage: URL")
end)

-- 13. developer_tiers
run("developer_tiers", function()
    push_mock(200, '{"tiers":["starter","professional"]}')
    local r, err = aqoe.developer_tiers(c)
    assert_eq(err, nil, "tiers: no error")
    assert_contains(last.url, "/developer/tiers", "tiers: URL")
end)

-- 14. developer_webhook_stats
run("developer_webhook_stats", function()
    push_mock(200, '{"total":10,"delivered":9}')
    local r, err = aqoe.developer_webhook_stats(c)
    assert_eq(err, nil, "webhook_stats: no error")
    assert_contains(last.url, "/developer/webhooks/stats", "webhook_stats: URL")
end)

-- 15. developer_webhook_events
run("developer_webhook_events", function()
    push_mock(200, '{"events":[]}')
    local r, err = aqoe.developer_webhook_events(c, 5)
    assert_eq(err, nil, "webhook_events: no error")
    assert_contains(last.url, "/developer/webhooks/events", "webhook_events: URL")
end)

-- 16. optimize — logistics module routing
run("optimize_logistics", function()
    push_mock(200, '{"result":"ok"}')
    local r, err = aqoe.optimize(c, '{"items":1}', "logistics")
    assert_eq(err, nil, "optimize: no error")
    assert_contains(last.url, "/logistics/optimize", "optimize: module in URL")
end)

-- 17. 429 rate-limit
run("rate_limit_429", function()
    push_mock(429, '{"detail":"rate limit exceeded"}')
    local r, err = aqoe.compute(c, 10)
    assert_eq(r,   nil, "429: nil result")
    assert_eq(err, 429, "429: error code 429")
end)

-- 18. Connection error (status 0)
run("connection_error_0", function()
    push_mock(0, "")
    local r, err = aqoe.compute(c, 10)
    assert_eq(r,   nil, "conn_error: nil result")
    assert_eq(err, 0,   "conn_error: code 0")
end)

-- 19. cite — APA and BibTeX present
run("cite_apa_bibtex", function()
    local cit = aqoe.cite(c)
    assert_contains(cit.apa,    "Mironov",           "cite: APA has author")
    assert_contains(cit.apa,    "2026",              "cite: APA has year")
    assert_contains(cit.bibtex, "mironov2026absolute","cite: BibTeX entry key")
end)

-- 20. Module version constant
run("version_constant", function()
    assert_contains(aqoe._VERSION, "1.", "version: starts with 1.")
end)

-- 21. compliance_assess — sends system_id/domain, omits unset description
run("compliance_assess", function()
    push_mock(200, '{"assessment_id":"a-1"}')
    local r, err = aqoe.compliance_assess(c, "sys-1", "pharma")
    assert_eq(err, nil, "compliance_assess: no error")
    assert_contains(last.url, "/compliance/article9/assess", "compliance_assess: URL")
    assert_contains(last.body, '"system_id":"sys-1"', "compliance_assess: system_id")
    assert_contains(last.body, '"domain":"pharma"', "compliance_assess: domain")
    if last.body:find("description", 1, true) then
        failed = failed + 1
        io.write("FAIL: compliance_assess should omit unset description\n")
    else
        passed = passed + 1
    end
end)

-- 22. compliance_report / compliance_gap_analysis — use assessment_id
run("compliance_report_and_gap_analysis", function()
    push_mock(200, '{"status":"ok"}')
    aqoe.compliance_report(c, "assess-1")
    assert_contains(last.url, "/compliance/article9/report/assess-1", "compliance_report: URL")
    push_mock(200, '{"status":"ok"}')
    aqoe.compliance_gap_analysis(c, "assess-1")
    assert_contains(last.url, "/compliance/article9/gap-analysis/assess-1", "compliance_gap_analysis: URL")
end)

-- 23. compliance_data_provenance_check — requires domain, merges extra fields
run("compliance_data_provenance_check", function()
    push_mock(200, '{"status":"ok"}')
    aqoe.compliance_data_provenance_check(c, "ds-1", "pharma",
        '{"design_choices":"a real, sufficiently long design rationale","quality_attestation":true}')
    assert_contains(last.body, '"dataset_id":"ds-1"', "data_provenance: dataset_id")
    assert_contains(last.body, '"domain":"pharma"', "data_provenance: domain")
    assert_contains(last.body, '"quality_attestation":true', "data_provenance: merged extra field")
end)

-- 24. compliance_human_oversight_check — defaults biometric flag false
run("compliance_human_oversight_check", function()
    push_mock(200, '{"status":"ok"}')
    aqoe.compliance_human_oversight_check(c, "sys-1", "pharma", nil,
        '{"monitoring_and_anomaly_detection":"real-time drift monitor"}')
    assert_contains(last.body, '"involves_biometric_identification":false', "human_oversight: biometric false")
    assert_contains(last.body, '"monitoring_and_anomaly_detection":"real-time drift monitor"', "human_oversight: merged field")
end)

-- 25. compliance_engine_consensus_check — sends n_qubits
run("compliance_engine_consensus_check", function()
    push_mock(200, '{"consensus":true}')
    aqoe.compliance_engine_consensus_check(c, 53)
    assert_contains(last.url, "/compliance/engine-consensus/check", "engine_consensus: URL")
    assert_contains(last.body, '"n_qubits":53', "engine_consensus: n_qubits")
end)

-- ─── Summary ─────────────────────────────────────────────────────────────────

io.write(("\n%d passed, %d failed\n"):format(passed, failed))
if failed > 0 then os.exit(1) end
