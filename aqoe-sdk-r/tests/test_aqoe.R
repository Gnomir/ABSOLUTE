# AQOE R SDK — Test Suite
# 25 tests / 60 assertions
# Run: Rscript tests/test_aqoe.R  (from aqoe-sdk-r/)
# Requires: R/aqoe.R in parent directory

source(file.path(dirname(sys.frame(1)$ofile), "..", "R", "aqoe.R"))

# ─── Mock infrastructure ─────────────────────────────────────────────────────

mock_q_status <- integer(0)
mock_q_body   <- character(0)
last_env      <- new.env(parent = emptyenv())

push_mock <- function(status, body) {
    mock_q_status <<- c(mock_q_status, as.integer(status))
    mock_q_body   <<- c(mock_q_body, as.character(body))
}

mock_http <- function(method, url, headers, body) {
    last_env$method  <- method
    last_env$url     <- url
    last_env$headers <- headers
    last_env$body    <- body
    s <- mock_q_status[[1]]; mock_q_status <<- mock_q_status[-1]
    b <- mock_q_body[[1]];   mock_q_body   <<- mock_q_body[-1]
    list(status = s, body = b)
}

# ─── Assertion helpers ────────────────────────────────────────────────────────

passed <- 0L; failed <- 0L

assert_eq <- function(a, b, msg) {
    if (identical(a, b)) {
        passed <<- passed + 1L
    } else {
        failed <<- failed + 1L
        cat(sprintf("FAIL [eq]:  %s\n  expected: %s\n       got: %s\n",
                    msg, deparse(b), deparse(a)))
    }
}

assert_contains <- function(s, sub, msg) {
    if (!is.null(s) && grepl(sub, s, fixed = TRUE)) {
        passed <<- passed + 1L
    } else {
        failed <<- failed + 1L
        cat(sprintf("FAIL [contains]: %s\n  %s not in %s\n", msg, deparse(sub), deparse(s)))
    }
}

run_test <- function(name, fn) {
    tryCatch(fn(), error = function(e) {
        failed <<- failed + 1L
        cat(sprintf("ERROR: %s\n  %s\n", name, conditionMessage(e)))
    })
}

# ─── Client under test ────────────────────────────────────────────────────────

c_ <- aqoe_new_client("http://localhost:8000", "aqoe_test_key", mock_http)

# ─── Tests ───────────────────────────────────────────────────────────────────

# 1. compute — happy path
run_test("compute_happy_path", function() {
    push_mock(200L, '{"probability":0.9375,"engine":"rust_native","computation_ms":0.05}')
    r <- aqoe_compute(c_, 100L, 1.0)
    assert_eq(is.null(r$error),   TRUE,          "compute: no error")
    assert_eq(r$engine,           "rust_native",  "compute: engine")
    assert_eq(last_env$method,    "POST",          "compute: POST method")
    assert_contains(last_env$url, "/api/v1/optimize", "compute: URL path")
    assert_contains(last_env$headers[["Authorization"]], "Bearer", "compute: Bearer auth")
})

# 2. compute — 401 unauthorised
run_test("compute_unauthorized", function() {
    push_mock(401L, '{"detail":"unauthorized"}')
    r <- aqoe_compute(c_, 100L)
    assert_eq(r$error, 401L, "compute: error code 401")
})

# 3. License-key routing
run_test("license_key_auth", function() {
    lc <- aqoe_new_client("http://localhost:8000", "STARTER-TEST-KEY", mock_http)
    push_mock(200L, '{"probability":0.9,"engine":"wasm","computation_ms":1.0}')
    aqoe_compute(lc, 10L)
    assert_eq(last_env$headers[["X-License-Key"]], "STARTER-TEST-KEY",
              "license: X-License-Key header value")
})

# 4. screen — happy path
# 2026-08-22 fix: this mock used to fake "hits" as a bare integer
# ('{"hits":5,...}') and the test never even asserted on r$hits/
# r$hit_count at all -- both hid the real bug: "hits" is really an array
# of compound objects (including nested sub-objects like pains_alert),
# not a number, so .aqoe_num(r$body, "hits") always returned NULL for
# every real call.
run_test("screen_happy_path", function() {
    push_mock(200L, paste0(
        '{"hits":[',
        '{"id":"c0","smiles":"CC(=O)O","candidate_score":0.58,"pains_alert":{"type":"NONE","count":0}},',
        '{"id":"c1","smiles":"c1ccccc1","candidate_score":0.31,"pains_alert":{"type":"NONE","count":0}}',
        ']}'
    ))
    r <- aqoe_screen(c_, c("CC(=O)O", "c1ccccc1"), "ACE2", 5L)
    assert_eq(is.null(r$error),    TRUE,   "screen: no error")
    assert_eq(r$hit_count, 2, "screen: hit_count")
    assert_contains(r$hits_json, '"candidate_score":0.58', "screen: hits_json has real fields")
    assert_eq(last_env$method,     "POST", "screen: POST method")
    assert_contains(last_env$url,  "/pharma/screen-smiles", "screen: URL")
    assert_contains(last_env$body, "ACE2", "screen: target in body")
})

# 5. admet — happy path
run_test("admet_happy_path", function() {
    push_mock(200L, '{"admet":{"hba":2}}')
    r <- aqoe_admet(c_, "CC(=O)O")
    assert_eq(is.null(r$error),    TRUE,       "admet: no error")
    assert_contains(last_env$body, "CC(=O)O",  "admet: SMILES in body")
})

# 6. health — direct /health (no /api/v1 prefix)
run_test("health_no_prefix", function() {
    push_mock(200L, '{"status":"ok"}')
    r <- aqoe_health(c_)
    assert_eq(is.null(r$error),  TRUE,                          "health: no error")
    assert_eq(last_env$url,      "http://localhost:8000/health", "health: direct URL")
})

# 7. credits
run_test("credits_happy_path", function() {
    push_mock(200L, '{"balance":100.0}')
    r <- aqoe_credits(c_)
    assert_eq(is.null(r$error),    TRUE,                  "credits: no error")
    assert_contains(last_env$url, "/developer/credits",   "credits: URL")
})

# 8. benchmark
run_test("benchmark_happy_path", function() {
    push_mock(200L, '{"throughput_ops_sec":197000000}')
    r <- aqoe_benchmark(c_)
    assert_eq(is.null(r$error),   TRUE,              "benchmark: no error")
    assert_contains(last_env$url, "/benchmark/quick", "benchmark: URL")
})

# 9. developer_create_key
run_test("developer_create_key", function() {
    push_mock(201L, '{"key_id":"k1","key":"aqoe_live_xxx"}')
    r <- aqoe_developer_create_key(c_, "MyKey", "starter", "live")
    assert_eq(is.null(r$error),   TRUE,   "create_key: no error")
    assert_eq(r$key_id,           "k1",   "create_key: key_id parsed")
    assert_eq(last_env$method,    "POST", "create_key: POST method")
    assert_contains(last_env$url, "/developer/keys", "create_key: URL")
})

# 10. developer_list_keys
run_test("developer_list_keys", function() {
    push_mock(200L, '{"keys":[]}')
    r <- aqoe_developer_list_keys(c_)
    assert_eq(is.null(r$error),  TRUE,  "list_keys: no error")
    assert_eq(last_env$method,   "GET", "list_keys: GET method")
})

# 11. developer_revoke_key
run_test("developer_revoke_key", function() {
    push_mock(200L, '{"status":"revoked"}')
    r <- aqoe_developer_revoke_key(c_, "k1")
    assert_eq(is.null(r$error),    TRUE,     "revoke_key: no error")
    assert_eq(last_env$method,     "DELETE", "revoke_key: DELETE method")
    assert_contains(last_env$url, "/developer/keys/k1", "revoke_key: URL has key_id")
})

# 12. developer_key_usage
run_test("developer_key_usage", function() {
    push_mock(200L, '{"calls":42}')
    r <- aqoe_developer_key_usage(c_, "k1")
    assert_eq(is.null(r$error),   TRUE, "key_usage: no error")
    assert_contains(last_env$url, "/developer/keys/k1/usage", "key_usage: URL")
})

# 13. developer_tiers
run_test("developer_tiers", function() {
    push_mock(200L, '{"tiers":["starter","professional"]}')
    r <- aqoe_developer_tiers(c_)
    assert_eq(is.null(r$error),   TRUE,                 "tiers: no error")
    assert_contains(last_env$url, "/developer/tiers",   "tiers: URL")
})

# 14. developer_webhook_stats
run_test("developer_webhook_stats", function() {
    push_mock(200L, '{"total":10,"delivered":9}')
    r <- aqoe_developer_webhook_stats(c_)
    assert_eq(is.null(r$error),   TRUE,                        "webhook_stats: no error")
    assert_contains(last_env$url, "/developer/webhooks/stats", "webhook_stats: URL")
})

# 15. developer_webhook_events
run_test("developer_webhook_events", function() {
    push_mock(200L, '{"events":[]}')
    r <- aqoe_developer_webhook_events(c_, 5L)
    assert_eq(is.null(r$error),   TRUE,                          "webhook_events: no error")
    assert_contains(last_env$url, "/developer/webhooks/events",  "webhook_events: URL")
})

# 16. optimize — logistics module routing
run_test("optimize_logistics", function() {
    push_mock(200L, '{"result":"ok"}')
    r <- aqoe_optimize(c_, '{"items":1}', "logistics")
    assert_eq(is.null(r$error),   TRUE,                  "optimize: no error")
    assert_contains(last_env$url, "/logistics/optimize", "optimize: module in URL")
})

# 17. 429 rate-limit
run_test("rate_limit_429", function() {
    push_mock(429L, '{"detail":"rate limit exceeded"}')
    r <- aqoe_compute(c_, 10L)
    assert_eq(r$error, 429L, "429: error code 429")
})

# 18. Connection error (status 0)
run_test("connection_error_0", function() {
    push_mock(0L, "")
    r <- aqoe_compute(c_, 10L)
    assert_eq(r$error, 0L, "conn_error: code 0")
})

# 19. cite — APA and BibTeX
run_test("cite_apa_bibtex", function() {
    cit <- aqoe_cite(c_)
    assert_contains(cit$apa,    "Mironov",            "cite: APA has author")
    assert_contains(cit$apa,    "2026",               "cite: APA has year")
    assert_contains(cit$bibtex, "mironov2026absolute", "cite: BibTeX entry key")
})

# 20. Version constant
run_test("version_constant", function() {
    assert_contains(.AQOE_VERSION, "1.", "version: starts with 1.")
})

# 21. compliance_assess — sends system_id/domain, omits unset description
run_test("compliance_assess", function() {
    push_mock(200L, '{"assessment_id":"a-1"}')
    r <- aqoe_compliance_assess(c_, "sys-1", "pharma")
    assert_eq(is.null(r$error), TRUE, "compliance_assess: no error")
    assert_contains(last_env$url,  "/compliance/article9/assess", "compliance_assess: URL")
    assert_contains(last_env$body, '"system_id":"sys-1"',         "compliance_assess: system_id")
    assert_contains(last_env$body, '"domain":"pharma"',           "compliance_assess: domain")
    assert_eq(grepl("description", last_env$body, fixed = TRUE), FALSE, "compliance_assess: omits unset description")
})

# 22. compliance_report / compliance_gap_analysis — use assessment_id
run_test("compliance_report_and_gap_analysis", function() {
    push_mock(200L, '{"status":"ok"}')
    aqoe_compliance_report(c_, "assess-1")
    assert_contains(last_env$url, "/compliance/article9/report/assess-1", "compliance_report: URL")
    push_mock(200L, '{"status":"ok"}')
    aqoe_compliance_gap_analysis(c_, "assess-1")
    assert_contains(last_env$url, "/compliance/article9/gap-analysis/assess-1", "compliance_gap_analysis: URL")
})

# 23. compliance_data_provenance_check — requires domain, merges extra fields
run_test("compliance_data_provenance_check", function() {
    push_mock(200L, '{"status":"ok"}')
    aqoe_compliance_data_provenance_check(c_, "ds-1", "pharma",
        '{"design_choices":"a real, sufficiently long design rationale","quality_attestation":true}')
    assert_contains(last_env$body, '"dataset_id":"ds-1"',       "data_provenance: dataset_id")
    assert_contains(last_env$body, '"domain":"pharma"',          "data_provenance: domain")
    assert_contains(last_env$body, '"quality_attestation":true', "data_provenance: merged extra field")
})

# 24. compliance_human_oversight_check — defaults biometric flag false
run_test("compliance_human_oversight_check", function() {
    push_mock(200L, '{"status":"ok"}')
    aqoe_compliance_human_oversight_check(c_, "sys-1", "pharma", FALSE,
        '{"monitoring_and_anomaly_detection":"real-time drift monitor"}')
    assert_contains(last_env$body, '"involves_biometric_identification":false',            "human_oversight: biometric false")
    assert_contains(last_env$body, '"monitoring_and_anomaly_detection":"real-time drift monitor"', "human_oversight: merged field")
})

# 25. compliance_engine_consensus_check — sends n_qubits
run_test("compliance_engine_consensus_check", function() {
    push_mock(200L, '{"consensus":true}')
    aqoe_compliance_engine_consensus_check(c_, 53L)
    assert_contains(last_env$url,  "/compliance/engine-consensus/check", "engine_consensus: URL")
    assert_contains(last_env$body, '"n_qubits":53',                     "engine_consensus: n_qubits")
})

# ─── Summary ──────────────────────────────────────────────────────────────────

cat(sprintf("\n%d passed, %d failed\n", passed, failed))
if (failed > 0L) quit(status = 1L)
