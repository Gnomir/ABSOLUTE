#include "../aqoe.hpp"
#include <cstdio>
#include <cmath>
#include <cstring>

// ── Mock HTTP infrastructure ──────────────────────────────────────────────

struct MockHttp {
    struct Resp { int status = 200; int retry_after = 0; std::string body; };
    std::vector<Resp> queue;

    struct {
        std::string method, url, body;
        std::string auth_hdr, license_hdr;
    } last = {};

    void push(int s, const std::string& b)          { queue.push_back({s, 0, b}); }
    void push_ra(int s, int ra, const std::string& b){ queue.push_back({s, ra, b}); }

    aqoe::HttpFn fn() {
        return [this](const aqoe::HttpRequest& req) -> aqoe::HttpResponse {
            last.method = req.method;
            last.url    = req.url;
            last.body   = req.body;
            last.auth_hdr = last.license_hdr = "";
            for (auto& [k, v] : req.headers) {
                if (k == "Authorization")  last.auth_hdr    = v;
                if (k == "X-License-Key") last.license_hdr = v;
            }
            if (queue.empty()) return {200, 0, "{}"};
            auto r = queue.front();
            queue.erase(queue.begin());
            return {r.status, r.retry_after, r.body};
        };
    }
};

static aqoe::AqoeClient make_client(const std::string& key, MockHttp& m) {
    return aqoe::AqoeClient{{key, "http://mock", m.fn()}};
}

// ── Test framework ────────────────────────────────────────────────────────

static int pass_count = 0, fail_count = 0;

#define ASSERT_TRUE(cond) do { \
    if (cond) { pass_count++; std::printf("  OK  %s\n", #cond); } \
    else { fail_count++; std::printf("  FAIL %s  [line %d]\n", #cond, __LINE__); } \
} while(0)

#define ASSERT_EQ_STR(a, b) do { \
    if ((a) == (b)) { pass_count++; std::printf("  OK  \"%s\" == \"%s\"\n", (a).c_str(), (b).c_str()); } \
    else { fail_count++; std::printf("  FAIL \"%s\" != \"%s\"  [line %d]\n", (a).c_str(), (b).c_str(), __LINE__); } \
} while(0)

#define ASSERT_EQ_INT(a, b) do { \
    if ((a) == (b)) { pass_count++; std::printf("  OK  %d == %d\n", (int)(a), (int)(b)); } \
    else { fail_count++; std::printf("  FAIL %d != %d  [line %d]\n", (int)(a), (int)(b), __LINE__); } \
} while(0)

#define ASSERT_THROWS(T, expr) do { \
    bool caught = false; \
    try { expr; } catch (const T&) { caught = true; } catch (...) {} \
    if (caught) { pass_count++; std::printf("  OK  throws " #T "\n"); } \
    else { fail_count++; std::printf("  FAIL did not throw " #T "  [line %d]\n", __LINE__); } \
} while(0)

// ── Tests ─────────────────────────────────────────────────────────────────

static void test_compute_returns_ok() {
    std::printf("[compute_returns_ok]\n");
    MockHttp mock;
    mock.push(200, R"({"probability":0.9,"engine":"rust","computation_ms":1})");
    auto c = make_client("aqoe_test", mock);
    auto r = c.compute(4, 0.0);
    ASSERT_TRUE(std::fabs(r.probability() - 0.9) < 1e-9);
    ASSERT_EQ_STR(r.engine(), std::string("rust"));
    ASSERT_EQ_INT(r.computation_ms(), 1L);
}

static void test_compute_url_path() {
    std::printf("[compute_url_path]\n");
    MockHttp mock;
    mock.push(200, "{}");
    auto c = make_client("key", mock);
    c.compute(2, 0.8);
    ASSERT_TRUE(mock.last.url.find("/api/v1/optimize") != std::string::npos);
    ASSERT_EQ_STR(mock.last.method, std::string("POST"));
}

static void test_compute_bearer_for_aqoe_key() {
    std::printf("[compute_bearer_for_aqoe_key]\n");
    MockHttp mock;
    mock.push(200, "{}");
    auto c = make_client("aqoe_live_abc", mock);
    c.compute(1);
    ASSERT_EQ_STR(mock.last.auth_hdr,    std::string("Bearer aqoe_live_abc"));
    ASSERT_TRUE(mock.last.license_hdr.empty());
}

static void test_compute_x_license_key() {
    std::printf("[compute_x_license_key]\n");
    MockHttp mock;
    mock.push(200, "{}");
    auto c = make_client("ENTERPRISE-KEY-123", mock);
    c.compute(1);
    ASSERT_EQ_STR(mock.last.license_hdr, std::string("ENTERPRISE-KEY-123"));
    ASSERT_TRUE(mock.last.auth_hdr.empty());
}

static void test_compute_error_401() {
    std::printf("[compute_error_401]\n");
    MockHttp mock;
    mock.push(401, R"({"detail":"bad key"})");
    auto c = make_client("bad", mock);
    ASSERT_THROWS(aqoe::AuthError, c.compute(1));
}

static void test_compute_error_429_with_retry_after() {
    std::printf("[compute_error_429]\n");
    MockHttp mock;
    mock.push_ra(429, 30, R"({"detail":"slow down"})");
    auto c = make_client("key", mock);
    try {
        c.compute(1);
        fail_count++;
        std::printf("  FAIL did not throw RateLimitError  [line %d]\n", __LINE__);
    } catch (const aqoe::RateLimitError& e) {
        pass_count++;
        std::printf("  OK  throws RateLimitError\n");
        ASSERT_EQ_INT(e.retry_after, 30);
    } catch (...) {
        fail_count++;
        std::printf("  FAIL wrong exception type  [line %d]\n", __LINE__);
    }
}

static void test_compute_error_402() {
    std::printf("[compute_error_402]\n");
    MockHttp mock;
    mock.push(402, R"({"detail":"quota"})");
    auto c = make_client("key", mock);
    ASSERT_THROWS(aqoe::QuotaError, c.compute(1));
}

static void test_compute_connection_error() {
    std::printf("[compute_connection_error]\n");
    MockHttp mock;
    mock.push(0, "connection refused");
    auto c = make_client("key", mock);
    ASSERT_THROWS(aqoe::ConnectionError, c.compute(1));
}

static void test_screen_returns_ok() {
    std::printf("[screen_returns_ok]\n");
    MockHttp mock;
    mock.push(200, R"({"hits":[],"engine":"wasm"})");
    auto c = make_client("key", mock);
    auto r = c.screen({"CCO", "CC(=O)O"});
    ASSERT_EQ_STR(r.endpoint(), std::string("pharma/screen"));
    ASSERT_TRUE(mock.last.url.find("/pharma/screen-smiles") != std::string::npos);
}

static void test_screen_empty_array_throws() {
    std::printf("[screen_empty_array_throws]\n");
    MockHttp mock;
    auto c = make_client("key", mock);
    ASSERT_THROWS(aqoe::InputError, c.screen({}));
}

static void test_admet_returns_ok() {
    std::printf("[admet_returns_ok]\n");
    MockHttp mock;
    mock.push(200, R"({"logP":1.2})");
    auto c = make_client("key", mock);
    c.admet("CCO");
    ASSERT_TRUE(mock.last.url.find("/pharma/admet-smiles") != std::string::npos);
}

static void test_admet_blank_smiles_throws() {
    std::printf("[admet_blank_smiles_throws]\n");
    MockHttp mock;
    auto c = make_client("key", mock);
    ASSERT_THROWS(aqoe::InputError, c.admet("   "));
}

static void test_optimize_routes_logistics() {
    std::printf("[optimize_routes_logistics]\n");
    MockHttp mock;
    mock.push(200, "{}");
    auto c = make_client("key", mock);
    c.optimize(R"({"items":5})");
    ASSERT_TRUE(mock.last.url.find("/logistics/route") != std::string::npos);
}

static void test_optimize_routes_energy() {
    std::printf("[optimize_routes_energy]\n");
    MockHttp mock;
    mock.push(200, "{}");
    auto c = make_client("key", mock);
    c.optimize(R"({"grid":100})", "energy");
    ASSERT_TRUE(mock.last.url.find("/energy/optimize") != std::string::npos);
}

static void test_health_uses_direct_path() {
    std::printf("[health_uses_direct_path]\n");
    MockHttp mock;
    mock.push(200, R"({"status":"ok"})");
    auto c = make_client("key", mock);
    auto r = c.health();
    ASSERT_TRUE(mock.last.url.find("/api/v1") == std::string::npos);
    ASSERT_TRUE(mock.last.url.find("/health") != std::string::npos);
}

static void test_developer_create_key_ok() {
    std::printf("[developer_create_key_ok]\n");
    MockHttp mock;
    mock.push(200, R"({"key_id":"k1","full_key":"aqoe_t_abc"})");
    auto c = make_client("aqoe_mgmt", mock);
    c.developer.create_key("my-key");
    ASSERT_TRUE(mock.last.body.find("\"tier\":\"free\"") != std::string::npos);
    ASSERT_TRUE(mock.last.body.find("\"environment\":\"test\"") != std::string::npos);
}

static void test_developer_create_key_invalid_tier() {
    std::printf("[developer_create_key_invalid_tier]\n");
    MockHttp mock;
    auto c = make_client("key", mock);
    bool caught = false;
    try {
        c.developer.create_key("x", "gold");
    } catch (const aqoe::InputError& e) {
        caught = true;
        ASSERT_TRUE(std::string(e.what()).find("tier must be one of") != std::string::npos);
    }
    ASSERT_TRUE(caught);
}

static void test_developer_list_keys_ok() {
    std::printf("[developer_list_keys_ok]\n");
    MockHttp mock;
    mock.push(200, R"([{"key_id":"k1"},{"key_id":"k2"}])");
    auto c = make_client("key", mock);
    auto r = c.developer.list_keys();
    ASSERT_TRUE(r.raw().find("k1") != std::string::npos);
}

static void test_developer_revoke_sends_delete() {
    std::printf("[developer_revoke_sends_delete]\n");
    MockHttp mock;
    mock.push(200, "{}");
    auto c = make_client("key", mock);
    c.developer.revoke_key("key-123");
    ASSERT_EQ_STR(mock.last.method, std::string("DELETE"));
    ASSERT_TRUE(mock.last.url.find("/developer/keys/key-123") != std::string::npos);
}

static void test_result_cite() {
    std::printf("[result_cite]\n");
    MockHttp mock;
    mock.push(200, R"({"probability":0.99,"engine":"rust"})");
    auto c = make_client("key", mock);
    auto r = c.compute(4);
    auto cite = r.cite();
    ASSERT_TRUE(cite.find("AQOE")     != std::string::npos);
    ASSERT_TRUE(cite.find("Mironov")  != std::string::npos);
    ASSERT_TRUE(cite.find("optimize") != std::string::npos);
}

// ── Compliance ────────────────────────────────────────────────────────────

static void test_compliance_assess_sends_system_id_and_domain() {
    std::printf("[compliance_assess_sends_system_id_and_domain]\n");
    MockHttp mock;
    mock.push(200, R"({"assessment_id":"a-1"})");
    auto c = make_client("key", mock);
    auto r = c.compliance.assess("sys-1", "pharma");
    ASSERT_TRUE(mock.last.url.find("/compliance/article9/assess") != std::string::npos);
    ASSERT_TRUE(mock.last.body.find("\"system_id\":\"sys-1\"") != std::string::npos);
    ASSERT_TRUE(mock.last.body.find("\"domain\":\"pharma\"") != std::string::npos);
    ASSERT_TRUE(mock.last.body.find("description") == std::string::npos);
    ASSERT_TRUE(r.raw().find("a-1") != std::string::npos);
}

static void test_compliance_report_and_gap_analysis_use_assessment_id() {
    std::printf("[compliance_report_and_gap_analysis_use_assessment_id]\n");
    MockHttp mock;
    mock.push(200, R"({"status":"ok"})");
    auto c = make_client("key", mock);
    c.compliance.report("assess-1");
    ASSERT_TRUE(mock.last.url.find("/compliance/article9/report/assess-1") != std::string::npos);
    mock.push(200, R"({"status":"ok"})");
    c.compliance.gap_analysis("assess-1");
    ASSERT_TRUE(mock.last.url.find("/compliance/article9/gap-analysis/assess-1") != std::string::npos);
}

static void test_compliance_data_provenance_check_requires_domain() {
    std::printf("[compliance_data_provenance_check_requires_domain]\n");
    MockHttp mock;
    mock.push(200, R"({"status":"ok"})");
    auto c = make_client("key", mock);
    c.compliance.data_provenance_check("ds-1", "pharma",
        R"({"design_choices":"a real, sufficiently long design rationale","quality_attestation":true})");
    ASSERT_TRUE(mock.last.body.find("\"dataset_id\":\"ds-1\"") != std::string::npos);
    ASSERT_TRUE(mock.last.body.find("\"domain\":\"pharma\"") != std::string::npos);
    ASSERT_TRUE(mock.last.body.find("\"quality_attestation\":true") != std::string::npos);
    ASSERT_TRUE(mock.last.body.find("collection_origin_and_purpose") == std::string::npos);
}

static void test_compliance_human_oversight_check_defaults_biometric_false() {
    std::printf("[compliance_human_oversight_check_defaults_biometric_false]\n");
    MockHttp mock;
    mock.push(200, R"({"status":"ok"})");
    auto c = make_client("key", mock);
    c.compliance.human_oversight_check("sys-1", "pharma", false,
        R"({"monitoring_and_anomaly_detection":"real-time drift monitor"})");
    ASSERT_TRUE(mock.last.body.find("\"involves_biometric_identification\":false") != std::string::npos);
    ASSERT_TRUE(mock.last.body.find("\"monitoring_and_anomaly_detection\":\"real-time drift monitor\"") != std::string::npos);
}

static void test_compliance_engine_consensus_check_sends_n_qubits() {
    std::printf("[compliance_engine_consensus_check_sends_n_qubits]\n");
    MockHttp mock;
    mock.push(200, R"({"consensus":true})");
    auto c = make_client("key", mock);
    c.compliance.engine_consensus_check(53);
    ASSERT_TRUE(mock.last.url.find("/compliance/engine-consensus/check") != std::string::npos);
    ASSERT_TRUE(mock.last.body.find("\"n_qubits\":53") != std::string::npos);
}

// ── Main ──────────────────────────────────────────────────────────────────

int main() {
    std::printf("=== AQOE C++ SDK Tests ===\n\n");

    test_compute_returns_ok();
    test_compute_url_path();
    test_compute_bearer_for_aqoe_key();
    test_compute_x_license_key();
    test_compute_error_401();
    test_compute_error_429_with_retry_after();
    test_compute_error_402();
    test_compute_connection_error();
    test_screen_returns_ok();
    test_screen_empty_array_throws();
    test_admet_returns_ok();
    test_admet_blank_smiles_throws();
    test_optimize_routes_logistics();
    test_optimize_routes_energy();
    test_health_uses_direct_path();
    test_developer_create_key_ok();
    test_developer_create_key_invalid_tier();
    test_developer_list_keys_ok();
    test_developer_revoke_sends_delete();
    test_result_cite();
    test_compliance_assess_sends_system_id_and_domain();
    test_compliance_report_and_gap_analysis_use_assessment_id();
    test_compliance_data_provenance_check_requires_domain();
    test_compliance_human_oversight_check_defaults_biometric_false();
    test_compliance_engine_consensus_check_sends_n_qubits();

    std::printf("\n=== %d passed, %d failed ===\n", pass_count, fail_count);
    return fail_count > 0 ? 1 : 0;
}
