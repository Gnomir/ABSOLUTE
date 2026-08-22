#include "../aqoe.h"
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include <math.h>

/* ── Mock HTTP infrastructure ────────────────────────────────────────────── */

#define MAX_MOCK 8

static struct {
    int         status;
    int         retry_after;
    const char *body;
} mock_q[MAX_MOCK];
static int mock_head = 0, mock_tail = 0;

static struct {
    char method[16];
    char url[2048];
    char auth_hdr[256];
    char license_hdr[256];
    char body[4096];
} last;

static void mock_push(int status, const char *body) {
    mock_q[mock_tail % MAX_MOCK].status      = status;
    mock_q[mock_tail % MAX_MOCK].retry_after = 0;
    mock_q[mock_tail % MAX_MOCK].body        = body;
    mock_tail++;
}

static void mock_push_ra(int status, int retry_after, const char *body) {
    mock_q[mock_tail % MAX_MOCK].status      = status;
    mock_q[mock_tail % MAX_MOCK].retry_after = retry_after;
    mock_q[mock_tail % MAX_MOCK].body        = body;
    mock_tail++;
}

static aqoe_http_response_t mock_http(
    const char *method, const char *url,
    const char **hkeys, const char **hvals, int nhdr,
    const char *body, void *userdata
) {
    (void)userdata;
    strncpy(last.method,      method, sizeof(last.method) - 1);
    strncpy(last.url,         url,    sizeof(last.url) - 1);
    last.auth_hdr[0] = last.license_hdr[0] = '\0';
    if (body) strncpy(last.body, body, sizeof(last.body) - 1);
    else      last.body[0] = '\0';

    for (int i = 0; i < nhdr; i++) {
        if (strcmp(hkeys[i], "Authorization") == 0)
            strncpy(last.auth_hdr, hvals[i], sizeof(last.auth_hdr) - 1);
        if (strcmp(hkeys[i], "X-License-Key") == 0)
            strncpy(last.license_hdr, hvals[i], sizeof(last.license_hdr) - 1);
    }

    aqoe_http_response_t resp = {0};
    if (mock_head < mock_tail) {
        resp.status      = mock_q[mock_head % MAX_MOCK].status;
        resp.retry_after = mock_q[mock_head % MAX_MOCK].retry_after;
        resp.body        = mock_q[mock_head % MAX_MOCK].body;
        mock_head++;
    } else {
        resp.status = 200;
        resp.body   = "{}";
    }
    return resp;
}

static aqoe_client_t make_client(const char *api_key) {
    aqoe_client_t c; memset(&c, 0, sizeof(c));
    c.api_key      = api_key;
    c.base_url     = "http://mock";
    c.http_fn      = mock_http;
    mock_head = mock_tail = 0;
    memset(&last, 0, sizeof(last));
    return c;
}

/* ── Test framework ──────────────────────────────────────────────────────── */

static int pass_count = 0, fail_count = 0;

#define TEST(name) static void name(void)
#define RUN(name)  do { name(); } while(0)

#define ASSERT_TRUE(cond) do { \
    if (cond) { pass_count++; printf("  OK  %s\n", #cond); } \
    else      { fail_count++; printf("  FAIL %s  [line %d]\n", #cond, __LINE__); } \
} while(0)

#define ASSERT_EQ_STR(a, b) do { \
    if (strcmp((a), (b)) == 0) { pass_count++; printf("  OK  \"%s\" == \"%s\"\n", (a), (b)); } \
    else { fail_count++; printf("  FAIL \"%s\" != \"%s\"  [line %d]\n", (a), (b), __LINE__); } \
} while(0)

#define ASSERT_EQ_INT(a, b) do { \
    if ((a) == (b)) { pass_count++; printf("  OK  %d == %d\n", (a), (b)); } \
    else { fail_count++; printf("  FAIL %d != %d  [line %d]\n", (a), (b), __LINE__); } \
} while(0)

/* ── Tests ───────────────────────────────────────────────────────────────── */

TEST(test_compute_returns_ok) {
    printf("[compute_returns_ok]\n");
    aqoe_client_t c = make_client("aqoe_test");
    mock_push(200, "{\"probability\":0.9,\"engine\":\"rust\",\"computation_ms\":1}");
    aqoe_result_t r = aqoe_compute(&c, 4, 0.0);
    ASSERT_EQ_INT(r.error, AQOE_OK);
    ASSERT_TRUE(fabs(r.probability - 0.9) < 1e-9);
    ASSERT_EQ_STR(r.engine, "rust");
    ASSERT_EQ_INT((int)r.computation_ms, 1);
}

TEST(test_compute_url_path) {
    printf("[compute_url_path]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{}");
    aqoe_compute(&c, 2, 0.8);
    ASSERT_TRUE(strstr(last.url, "/api/v1/optimize") != NULL);
    ASSERT_EQ_STR(last.method, "POST");
}

TEST(test_compute_bearer_for_aqoe_key) {
    printf("[compute_bearer_for_aqoe_key]\n");
    aqoe_client_t c = make_client("aqoe_live_abc");
    mock_push(200, "{}");
    aqoe_compute(&c, 1, 0.0);
    ASSERT_EQ_STR(last.auth_hdr, "Bearer aqoe_live_abc");
    ASSERT_TRUE(last.license_hdr[0] == '\0');
}

TEST(test_compute_x_license_key) {
    printf("[compute_x_license_key]\n");
    aqoe_client_t c = make_client("ENTERPRISE-KEY-123");
    mock_push(200, "{}");
    aqoe_compute(&c, 1, 0.0);
    ASSERT_EQ_STR(last.license_hdr, "ENTERPRISE-KEY-123");
    ASSERT_TRUE(last.auth_hdr[0] == '\0');
}

TEST(test_compute_error_401) {
    printf("[compute_error_401]\n");
    aqoe_client_t c = make_client("bad");
    mock_push(401, "{\"detail\":\"bad key\"}");
    aqoe_result_t r = aqoe_compute(&c, 1, 0.0);
    ASSERT_EQ_INT(r.error, AQOE_ERR_AUTH);
}

TEST(test_compute_error_429_with_retry_after) {
    printf("[compute_error_429]\n");
    aqoe_client_t c = make_client("key");
    mock_push_ra(429, 30, "{\"detail\":\"slow down\"}");
    aqoe_result_t r = aqoe_compute(&c, 1, 0.0);
    ASSERT_EQ_INT(r.error, AQOE_ERR_RATE_LIMIT);
    ASSERT_EQ_INT(r.retry_after, 30);
}

TEST(test_compute_error_402) {
    printf("[compute_error_402]\n");
    aqoe_client_t c = make_client("key");
    mock_push(402, "{\"detail\":\"quota\"}");
    aqoe_result_t r = aqoe_compute(&c, 1, 0.0);
    ASSERT_EQ_INT(r.error, AQOE_ERR_QUOTA);
}

TEST(test_compute_connection_error) {
    printf("[compute_connection_error]\n");
    aqoe_client_t c = make_client("key");
    mock_push(0, "connection refused");
    aqoe_result_t r = aqoe_compute(&c, 1, 0.0);
    ASSERT_EQ_INT(r.error, AQOE_ERR_CONNECTION);
}

TEST(test_screen_returns_ok) {
    printf("[screen_returns_ok]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{\"hits\":[],\"engine\":\"wasm\"}");
    const char *cpds[] = {"CCO", "CC(=O)O"};
    aqoe_result_t r = aqoe_screen(&c, cpds, 2, NULL, 0);
    ASSERT_EQ_INT(r.error, AQOE_OK);
    ASSERT_EQ_STR(r.endpoint, "pharma/screen");
    ASSERT_TRUE(strstr(last.url, "/pharma/screen-smiles") != NULL);
}

TEST(test_screen_empty_array_error) {
    printf("[screen_empty_array_error]\n");
    aqoe_client_t c = make_client("key");
    aqoe_result_t r = aqoe_screen(&c, NULL, 0, NULL, 0);
    ASSERT_EQ_INT(r.error, AQOE_ERR_INPUT);
}

TEST(test_admet_returns_ok) {
    printf("[admet_returns_ok]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{\"logP\":1.2}");
    aqoe_result_t r = aqoe_admet(&c, "CCO");
    ASSERT_EQ_INT(r.error, AQOE_OK);
    ASSERT_TRUE(strstr(last.url, "/pharma/admet-smiles") != NULL);
}

TEST(test_admet_blank_smiles_error) {
    printf("[admet_blank_smiles_error]\n");
    aqoe_client_t c = make_client("key");
    aqoe_result_t r = aqoe_admet(&c, "   ");
    ASSERT_EQ_INT(r.error, AQOE_ERR_INPUT);
}

TEST(test_optimize_routes_logistics) {
    printf("[optimize_routes_logistics]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{}");
    aqoe_optimize(&c, "{\"items\":5}", NULL);
    ASSERT_TRUE(strstr(last.url, "/logistics/route") != NULL);
}

TEST(test_optimize_routes_energy) {
    printf("[optimize_routes_energy]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{}");
    aqoe_optimize(&c, "{\"grid\":100}", "energy");
    ASSERT_TRUE(strstr(last.url, "/energy/optimize") != NULL);
}

TEST(test_health_uses_direct_path) {
    printf("[health_uses_direct_path]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{\"status\":\"ok\"}");
    aqoe_result_t r = aqoe_health(&c);
    ASSERT_EQ_INT(r.error, AQOE_OK);
    ASSERT_TRUE(strstr(last.url, "/api/v1") == NULL);
    ASSERT_TRUE(strstr(last.url, "/health") != NULL);
}

TEST(test_developer_create_key_ok) {
    printf("[developer_create_key_ok]\n");
    aqoe_client_t c = make_client("aqoe_mgmt");
    mock_push(200, "{\"key_id\":\"k1\",\"full_key\":\"aqoe_t_abc\"}");
    aqoe_result_t r = aqoe_developer_create_key(&c, "my-key", NULL, NULL);
    ASSERT_EQ_INT(r.error, AQOE_OK);
    ASSERT_TRUE(strstr(last.body, "\"tier\":\"free\"") != NULL);
    ASSERT_TRUE(strstr(last.body, "\"environment\":\"test\"") != NULL);
}

TEST(test_developer_create_key_invalid_tier) {
    printf("[developer_create_key_invalid_tier]\n");
    aqoe_client_t c = make_client("key");
    aqoe_result_t r = aqoe_developer_create_key(&c, "x", "gold", NULL);
    ASSERT_EQ_INT(r.error, AQOE_ERR_INPUT);
    ASSERT_TRUE(strstr(r.error_msg, "tier must be one of") != NULL);
}

TEST(test_developer_list_keys_ok) {
    printf("[developer_list_keys_ok]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "[{\"key_id\":\"k1\"},{\"key_id\":\"k2\"}]");
    aqoe_result_t r = aqoe_developer_list_keys(&c);
    ASSERT_EQ_INT(r.error, AQOE_OK);
    ASSERT_TRUE(strstr(r.raw_json, "k1") != NULL);
}

TEST(test_developer_revoke_sends_delete) {
    printf("[developer_revoke_sends_delete]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{}");
    aqoe_developer_revoke_key(&c, "key-123");
    ASSERT_EQ_STR(last.method, "DELETE");
    ASSERT_TRUE(strstr(last.url, "/developer/keys/key-123") != NULL);
}

TEST(test_result_cite) {
    printf("[result_cite]\n");
    aqoe_result_t r; memset(&r, 0, sizeof(r));
    strncpy(r.endpoint, "optimize", sizeof(r.endpoint) - 1);
    char buf[512];
    aqoe_cite(&r, buf, sizeof(buf));
    ASSERT_TRUE(strstr(buf, "AQOE") != NULL);
    ASSERT_TRUE(strstr(buf, "optimize") != NULL);
    ASSERT_TRUE(strstr(buf, "Mironov") != NULL);
}

/* ── Compliance ──────────────────────────────────────────────────────────── */

TEST(test_compliance_assess_sends_system_id_and_domain) {
    printf("[compliance_assess_sends_system_id_and_domain]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{\"assessment_id\":\"a-1\"}");
    aqoe_result_t r = aqoe_compliance_assess(&c, "sys-1", "pharma", 0, -1, -1, 0.0, NULL);
    ASSERT_EQ_INT(r.error, AQOE_OK);
    ASSERT_TRUE(strstr(last.url, "/compliance/article9/assess") != NULL);
    ASSERT_TRUE(strstr(last.body, "\"system_id\":\"sys-1\"") != NULL);
    ASSERT_TRUE(strstr(last.body, "\"domain\":\"pharma\"") != NULL);
    ASSERT_TRUE(strstr(last.body, "description") == NULL);
}

TEST(test_compliance_report_and_gap_analysis_use_assessment_id) {
    printf("[compliance_report_and_gap_analysis_use_assessment_id]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{\"status\":\"ok\"}");
    aqoe_compliance_report(&c, "assess-1");
    ASSERT_TRUE(strstr(last.url, "/compliance/article9/report/assess-1") != NULL);
    mock_push(200, "{\"status\":\"ok\"}");
    aqoe_compliance_gap_analysis(&c, "assess-1");
    ASSERT_TRUE(strstr(last.url, "/compliance/article9/gap-analysis/assess-1") != NULL);
}

TEST(test_compliance_data_provenance_check_requires_domain) {
    printf("[compliance_data_provenance_check_requires_domain]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{\"status\":\"ok\"}");
    aqoe_compliance_data_provenance_check(&c, "ds-1", "pharma",
        "{\"design_choices\":\"a real, sufficiently long design rationale\",\"quality_attestation\":true}");
    ASSERT_TRUE(strstr(last.body, "\"dataset_id\":\"ds-1\"") != NULL);
    ASSERT_TRUE(strstr(last.body, "\"domain\":\"pharma\"") != NULL);
    ASSERT_TRUE(strstr(last.body, "\"quality_attestation\":true") != NULL);
    ASSERT_TRUE(strstr(last.body, "collection_origin_and_purpose") == NULL);
}

TEST(test_compliance_human_oversight_check_defaults_biometric_false) {
    printf("[compliance_human_oversight_check_defaults_biometric_false]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{\"status\":\"ok\"}");
    aqoe_compliance_human_oversight_check(&c, "sys-1", "pharma", 0,
        "{\"monitoring_and_anomaly_detection\":\"real-time drift monitor\"}");
    ASSERT_TRUE(strstr(last.body, "\"involves_biometric_identification\":false") != NULL);
    ASSERT_TRUE(strstr(last.body, "\"monitoring_and_anomaly_detection\":\"real-time drift monitor\"") != NULL);
}

TEST(test_compliance_engine_consensus_check_sends_n_qubits) {
    printf("[compliance_engine_consensus_check_sends_n_qubits]\n");
    aqoe_client_t c = make_client("key");
    mock_push(200, "{\"consensus\":true}");
    aqoe_compliance_engine_consensus_check(&c, 53);
    ASSERT_TRUE(strstr(last.url, "/compliance/engine-consensus/check") != NULL);
    ASSERT_TRUE(strstr(last.body, "\"n_qubits\":53") != NULL);
}

/* ── Main ────────────────────────────────────────────────────────────────── */

int main(void) {
    printf("=== AQOE C SDK Tests ===\n\n");

    RUN(test_compute_returns_ok);
    RUN(test_compute_url_path);
    RUN(test_compute_bearer_for_aqoe_key);
    RUN(test_compute_x_license_key);
    RUN(test_compute_error_401);
    RUN(test_compute_error_429_with_retry_after);
    RUN(test_compute_error_402);
    RUN(test_compute_connection_error);
    RUN(test_screen_returns_ok);
    RUN(test_screen_empty_array_error);
    RUN(test_admet_returns_ok);
    RUN(test_admet_blank_smiles_error);
    RUN(test_optimize_routes_logistics);
    RUN(test_optimize_routes_energy);
    RUN(test_health_uses_direct_path);
    RUN(test_developer_create_key_ok);
    RUN(test_developer_create_key_invalid_tier);
    RUN(test_developer_list_keys_ok);
    RUN(test_developer_revoke_sends_delete);
    RUN(test_result_cite);
    RUN(test_compliance_assess_sends_system_id_and_domain);
    RUN(test_compliance_report_and_gap_analysis_use_assessment_id);
    RUN(test_compliance_data_provenance_check_requires_domain);
    RUN(test_compliance_human_oversight_check_defaults_biometric_false);
    RUN(test_compliance_engine_consensus_check_sends_n_qubits);

    printf("\n=== %d passed, %d failed ===\n", pass_count, fail_count);
    return fail_count > 0 ? 1 : 0;
}
