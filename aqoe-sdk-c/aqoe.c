#include "aqoe.h"
#include <stdio.h>
#include <string.h>

#define AQOE_DEFAULT_BASE_URL "https://api.realityforge.io"
#define AQOE_SDK_VERSION      "1.0.0"
#define AQOE_MAX_HEADERS      8

/* ── Minimal JSON field extractors ───────────────────────────────────────── */

static int json_get_double(const char *json, const char *key, double *out) {
    char pat[256];
    snprintf(pat, sizeof(pat), "\"%s\":", key);
    const char *p = strstr(json, pat);
    if (!p) return 0;
    p += strlen(pat);
    while (*p == ' ') p++;
    return sscanf(p, "%lf", out) == 1;
}

static int json_get_string(const char *json, const char *key, char *out, int out_len) {
    char pat[256];
    snprintf(pat, sizeof(pat), "\"%s\":\"", key);
    const char *p = strstr(json, pat);
    if (!p) return 0;
    p += strlen(pat);
    const char *end = strchr(p, '"');
    if (!end) return 0;
    int len = (int)(end - p);
    if (len >= out_len) len = out_len - 1;
    memcpy(out, p, (size_t)len);
    out[len] = '\0';
    return 1;
}

static int json_get_long(const char *json, const char *key, long *out) {
    char pat[256];
    snprintf(pat, sizeof(pat), "\"%s\":", key);
    const char *p = strstr(json, pat);
    if (!p) return 0;
    p += strlen(pat);
    while (*p == ' ') p++;
    return sscanf(p, "%ld", out) == 1;
}

static void json_error_detail(const char *json, char *out, int out_len) {
    if (json_get_string(json, "detail",  out, out_len)) return;
    if (json_get_string(json, "message", out, out_len)) return;
    strncpy(out, json, (size_t)(out_len - 1));
    out[out_len - 1] = '\0';
}

/* ── Whitespace trim ─────────────────────────────────────────────────────── */

static void trim_copy(const char *s, char *out, int out_len) {
    while (*s == ' ' || *s == '\t' || *s == '\r' || *s == '\n') s++;
    int len = (int)strlen(s);
    while (len > 0 && (s[len-1] == ' ' || s[len-1] == '\t' ||
                       s[len-1] == '\r' || s[len-1] == '\n')) len--;
    if (len >= out_len) len = out_len - 1;
    memcpy(out, s, (size_t)len);
    out[len] = '\0';
}

/* ── Core request dispatch ───────────────────────────────────────────────── */

static aqoe_result_t aqoe_do_request(
    const aqoe_client_t *c,
    const char *method,
    const char *path,
    const char *body_json,
    const char *endpoint,
    int use_api_prefix
) {
    aqoe_result_t r;
    memset(&r, 0, sizeof(r));
    strncpy(r.endpoint, endpoint, sizeof(r.endpoint) - 1);

    if (!c->http_fn) {
        r.error = AQOE_ERR_CONNECTION;
        strncpy(r.error_msg, "No HTTP function provided", sizeof(r.error_msg) - 1);
        return r;
    }

    /* Build URL */
    const char *base = c->base_url ? c->base_url : AQOE_DEFAULT_BASE_URL;
    int base_len = (int)strlen(base);
    while (base_len > 0 && base[base_len - 1] == '/') base_len--;

    char url[2048];
    if (use_api_prefix)
        snprintf(url, sizeof(url), "%.*s/api/v1%s", base_len, base, path);
    else
        snprintf(url, sizeof(url), "%.*s%s", base_len, base, path);

    /* Build headers */
    const char *hkeys[AQOE_MAX_HEADERS];
    const char *hvals[AQOE_MAX_HEADERS];
    int nhdr = 0;
    hkeys[nhdr] = "Content-Type"; hvals[nhdr++] = "application/json";
    hkeys[nhdr] = "Accept";       hvals[nhdr++] = "application/json";
    static char ua[64];
    snprintf(ua, sizeof(ua), "aqoe-sdk-c/%s", AQOE_SDK_VERSION);
    hkeys[nhdr] = "User-Agent"; hvals[nhdr++] = ua;

    static char auth_buf[256];
    if (c->api_key) {
        if (strncmp(c->api_key, "aqoe_", 5) == 0) {
            snprintf(auth_buf, sizeof(auth_buf), "Bearer %s", c->api_key);
            hkeys[nhdr] = "Authorization"; hvals[nhdr++] = auth_buf;
        } else {
            hkeys[nhdr] = "X-License-Key"; hvals[nhdr++] = c->api_key;
        }
    }

    /* Call user callback */
    aqoe_http_response_t resp = c->http_fn(
        method, url, hkeys, hvals, nhdr, body_json, c->http_userdata
    );

    /* Connection error */
    if (resp.status == 0) {
        r.error = AQOE_ERR_CONNECTION;
        if (resp.body)
            strncpy(r.error_msg, resp.body, sizeof(r.error_msg) - 1);
        else
            strncpy(r.error_msg, "Connection failed", sizeof(r.error_msg) - 1);
        return r;
    }

    /* Copy raw body */
    if (resp.body)
        strncpy(r.raw_json, resp.body, sizeof(r.raw_json) - 1);

    /* Success */
    if (resp.status >= 200 && resp.status < 300) {
        r.error = AQOE_OK;
        if (!json_get_double(r.raw_json, "probability", &r.probability))
            json_get_double(r.raw_json, "amplitude", &r.probability);
        json_get_string(r.raw_json, "engine", r.engine, sizeof(r.engine));
        json_get_long(r.raw_json, "computation_ms", &r.computation_ms);
        return r;
    }

    /* Error */
    json_error_detail(r.raw_json, r.error_msg, sizeof(r.error_msg));
    r.retry_after = resp.retry_after;

    switch (resp.status) {
    case 401: r.error = AQOE_ERR_AUTH;       break;
    case 429:
        r.error = AQOE_ERR_RATE_LIMIT;
        if (!r.retry_after) r.retry_after = 60;
        break;
    case 402: r.error = AQOE_ERR_QUOTA;      break;
    default:  r.error = AQOE_ERR_API;        break;
    }
    return r;
}

/* ── Core methods ────────────────────────────────────────────────────────── */

aqoe_result_t aqoe_compute(const aqoe_client_t *c, long qubits, double target) {
    char body[128];
    snprintf(body, sizeof(body),
        "{\"qubits\":%ld,\"target\":%.6f}", qubits, target != 0.0 ? target : 0.5);
    return aqoe_do_request(c, "POST", "/optimize", body, "optimize", 1);
}

aqoe_result_t aqoe_screen(
    const aqoe_client_t *c,
    const char **compounds, int n_compounds,
    const char *target, int top_hits
) {
    if (!compounds || n_compounds <= 0) {
        aqoe_result_t r; memset(&r, 0, sizeof(r));
        r.error = AQOE_ERR_INPUT;
        strncpy(r.error_msg, "compounds must be a non-empty array", sizeof(r.error_msg) - 1);
        return r;
    }
    char body[65536];
    int pos = snprintf(body, sizeof(body), "{\"compounds\":[");
    for (int i = 0; i < n_compounds && pos < (int)sizeof(body) - 2; i++) {
        if (i > 0) pos += snprintf(body + pos, sizeof(body) - (size_t)pos, ",");
        pos += snprintf(body + pos, sizeof(body) - (size_t)pos, "\"%s\"", compounds[i]);
    }
    snprintf(body + pos, sizeof(body) - (size_t)pos,
        "],\"target_protein\":\"%s\",\"top_hits\":%d,\"apply_lipinski_filter\":true}",
        target ? target : "unknown", top_hits > 0 ? top_hits : 50);
    return aqoe_do_request(c, "POST", "/pharma/screen-smiles", body, "pharma/screen", 1);
}

aqoe_result_t aqoe_admet(const aqoe_client_t *c, const char *smiles) {
    char trimmed[1024];
    if (smiles) trim_copy(smiles, trimmed, sizeof(trimmed));
    else        trimmed[0] = '\0';
    if (!trimmed[0]) {
        aqoe_result_t r; memset(&r, 0, sizeof(r));
        r.error = AQOE_ERR_INPUT;
        strncpy(r.error_msg, "smiles must be a non-empty string", sizeof(r.error_msg) - 1);
        return r;
    }
    char body[1536];
    snprintf(body, sizeof(body), "{\"smiles\":\"%s\",\"name\":\"compound\"}", trimmed);
    return aqoe_do_request(c, "POST", "/pharma/admet-smiles", body, "pharma/admet", 1);
}

aqoe_result_t aqoe_optimize(
    const aqoe_client_t *c,
    const char *problem_json,
    const char *module
) {
    const char *m = module ? module : "logistics";
    const char *path;
    if      (strcmp(m, "logistics")  == 0) path = "/logistics/route";
    else if (strcmp(m, "finance")    == 0) path = "/finance/portfolio";
    else if (strcmp(m, "government") == 0) path = "/government/budget";
    else if (strcmp(m, "energy")     == 0) path = "/energy/optimize";
    else {
        aqoe_result_t r; memset(&r, 0, sizeof(r));
        r.error = AQOE_ERR_INPUT;
        snprintf(r.error_msg, sizeof(r.error_msg), "Unknown module: %s", m);
        return r;
    }
    char ep[64];
    snprintf(ep, sizeof(ep), "%s/optimize", m);
    return aqoe_do_request(c, "POST", path, problem_json, ep, 1);
}

aqoe_result_t aqoe_health(const aqoe_client_t *c) {
    return aqoe_do_request(c, "GET", "/health", NULL, "health", 0);
}

aqoe_result_t aqoe_credits(const aqoe_client_t *c) {
    return aqoe_do_request(c, "GET", "/billing/credits/balance", NULL, "credits", 1);
}

aqoe_result_t aqoe_benchmark(const aqoe_client_t *c) {
    return aqoe_do_request(c, "GET", "/benchmark/quick", NULL, "benchmark", 1);
}

/* ── EU AI Act certification ─────────────────────────────────────────────── */

aqoe_result_t aqoe_certify(const aqoe_client_t *c, long param_budget, const char *task_type) {
    if (param_budget < 1000) {
        aqoe_result_t r; memset(&r, 0, sizeof(r));
        r.error = AQOE_ERR_INPUT;
        strncpy(r.error_msg, "param_budget must be >= 1000", sizeof(r.error_msg) - 1);
        strncpy(r.endpoint, "synergy/certify", sizeof(r.endpoint) - 1);
        return r;
    }
    if (!task_type) task_type = "nlp";
    char body[256];
    snprintf(body, sizeof(body),
        "{\"param_budget\":%ld,\"task_type\":\"%s\",\"target\":\"balanced\",\"eu_ai_act_compliance\":true}",
        param_budget, task_type);
    return aqoe_do_request(c, "POST", "/synergy/certified-nas", body, "synergy/certify", 1);
}

/* ── Developer methods ───────────────────────────────────────────────────── */

static int valid_tier(const char *t) {
    static const char *V[] = {"free","developer","startup","scale","enterprise",NULL};
    for (int i = 0; V[i]; i++) if (strcmp(t, V[i]) == 0) return 1;
    return 0;
}

aqoe_result_t aqoe_developer_create_key(
    const aqoe_client_t *c,
    const char *name,
    const char *tier,
    const char *environment
) {
    const char *t = tier        ? tier        : "free";
    const char *e = environment ? environment : "test";

    if (!valid_tier(t)) {
        aqoe_result_t r; memset(&r, 0, sizeof(r));
        r.error = AQOE_ERR_INPUT;
        strncpy(r.error_msg,
            "tier must be one of: free, developer, startup, scale, enterprise",
            sizeof(r.error_msg) - 1);
        return r;
    }
    if (strcmp(e, "test") != 0 && strcmp(e, "live") != 0) {
        aqoe_result_t r; memset(&r, 0, sizeof(r));
        r.error = AQOE_ERR_INPUT;
        strncpy(r.error_msg, "environment must be one of: test, live",
                sizeof(r.error_msg) - 1);
        return r;
    }
    char body[512];
    snprintf(body, sizeof(body),
        "{\"name\":\"%s\",\"tier\":\"%s\",\"environment\":\"%s\"}", name, t, e);
    return aqoe_do_request(c, "POST", "/developer/keys", body, "developer/keys", 1);
}

aqoe_result_t aqoe_developer_list_keys(const aqoe_client_t *c) {
    return aqoe_do_request(c, "GET", "/developer/keys", NULL, "developer/keys", 1);
}

aqoe_result_t aqoe_developer_revoke_key(const aqoe_client_t *c, const char *key_id) {
    char path[256];
    snprintf(path, sizeof(path), "/developer/keys/%s", key_id);
    return aqoe_do_request(c, "DELETE", path, NULL, "developer/keys/revoke", 1);
}

aqoe_result_t aqoe_developer_key_usage(const aqoe_client_t *c, const char *key_id) {
    char path[256];
    snprintf(path, sizeof(path), "/developer/keys/%s/usage", key_id);
    return aqoe_do_request(c, "GET", path, NULL, "developer/key_usage", 1);
}

aqoe_result_t aqoe_developer_tiers(const aqoe_client_t *c) {
    return aqoe_do_request(c, "GET", "/developer/tiers", NULL, "developer/tiers", 1);
}

aqoe_result_t aqoe_developer_webhook_stats(const aqoe_client_t *c) {
    return aqoe_do_request(c, "GET", "/developer/webhooks/stats", NULL, "developer/webhooks/stats", 1);
}

aqoe_result_t aqoe_developer_webhook_events(const aqoe_client_t *c, int limit) {
    char path[128];
    snprintf(path, sizeof(path), "/developer/webhooks/events?limit=%d", limit);
    return aqoe_do_request(c, "GET", path, NULL, "developer/webhooks/events", 1);
}

/* ── Compliance: EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit ────── */

/* JSON-escapes `in` into `out` (quoted), safely truncated at out_len. */
static void json_escape(const char *in, char *out, int out_len) {
    int pos = 0;
    if (out_len < 2) { if (out_len == 1) out[0] = '\0'; return; }
    out[pos++] = '"';
    for (const char *p = in; *p && pos < out_len - 2; p++) {
        switch (*p) {
        case '\\': case '"':
            if (pos < out_len - 3) { out[pos++] = '\\'; out[pos++] = *p; }
            break;
        case '\n': if (pos < out_len - 3) { out[pos++] = '\\'; out[pos++] = 'n'; } break;
        case '\r': if (pos < out_len - 3) { out[pos++] = '\\'; out[pos++] = 'r'; } break;
        case '\t': if (pos < out_len - 3) { out[pos++] = '\\'; out[pos++] = 't'; } break;
        default:   out[pos++] = *p; break;
        }
    }
    out[pos++] = '"';
    out[pos] = '\0';
}

aqoe_result_t aqoe_compliance_assess(
    const aqoe_client_t *c, const char *system_id, const char *domain,
    long qubits, int has_logging, int has_human_oversight,
    double energy_kwh, const char *description
) {
    char sid[512], dom[256], desc[4096];
    json_escape(system_id, sid, sizeof(sid));
    json_escape(domain, dom, sizeof(dom));
    char body[8192];
    int pos = snprintf(body, sizeof(body),
        "{\"system_id\":%s,\"domain\":%s,\"qubits\":%ld,\"has_logging\":%s,"
        "\"has_human_oversight\":%s,\"energy_kwh\":%.6f",
        sid, dom, qubits > 0 ? qubits : 1023,
        has_logging == 0 ? "false" : "true",
        has_human_oversight == 0 ? "false" : "true",
        energy_kwh != 0.0 ? energy_kwh : 0.0001);
    if (description) {
        json_escape(description, desc, sizeof(desc));
        pos += snprintf(body + pos, sizeof(body) - (size_t)pos, ",\"description\":%s", desc);
    }
    snprintf(body + pos, sizeof(body) - (size_t)pos, "}");
    return aqoe_do_request(c, "POST", "/compliance/article9/assess", body, "compliance/assess", 1);
}

aqoe_result_t aqoe_compliance_report(const aqoe_client_t *c, const char *assessment_id) {
    char path[512];
    snprintf(path, sizeof(path), "/compliance/article9/report/%s", assessment_id);
    return aqoe_do_request(c, "GET", path, NULL, "compliance/report", 1);
}

aqoe_result_t aqoe_compliance_gap_analysis(const aqoe_client_t *c, const char *assessment_id) {
    char path[512];
    snprintf(path, sizeof(path), "/compliance/article9/gap-analysis/%s", assessment_id);
    return aqoe_do_request(c, "GET", path, NULL, "compliance/gap-analysis", 1);
}

aqoe_result_t aqoe_compliance_certify(
    const aqoe_client_t *c, const char *system_id, const char *assessment_id,
    int include_evidence_package, int include_ai_components, int include_declaration_template
) {
    char sid[512], aid[512];
    json_escape(system_id, sid, sizeof(sid));
    json_escape(assessment_id, aid, sizeof(aid));
    char body[2048];
    snprintf(body, sizeof(body),
        "{\"system_id\":%s,\"assessment_id\":%s,\"include_evidence_package\":%s,"
        "\"include_ai_components\":%s,\"include_declaration_template\":%s}",
        sid, aid,
        include_evidence_package ? "true" : "false",
        include_ai_components ? "true" : "false",
        include_declaration_template ? "true" : "false");
    return aqoe_do_request(c, "POST", "/compliance/article9/certify", body, "compliance/certify", 1);
}

aqoe_result_t aqoe_compliance_full_package(
    const aqoe_client_t *c, const char *system_id, const char *domain,
    long qubits, int has_logging, int has_human_oversight,
    double energy_kwh, const char *description, int include_ai_components
) {
    char sid[512], dom[256], desc[4096];
    json_escape(system_id, sid, sizeof(sid));
    json_escape(domain, dom, sizeof(dom));
    char body[8192];
    int pos = snprintf(body, sizeof(body),
        "{\"system_id\":%s,\"domain\":%s,\"qubits\":%ld,\"has_logging\":%s,"
        "\"has_human_oversight\":%s,\"energy_kwh\":%.6f,\"include_ai_components\":%s",
        sid, dom, qubits > 0 ? qubits : 1023,
        has_logging == 0 ? "false" : "true",
        has_human_oversight == 0 ? "false" : "true",
        energy_kwh != 0.0 ? energy_kwh : 0.0001,
        include_ai_components ? "true" : "false");
    if (description) {
        json_escape(description, desc, sizeof(desc));
        pos += snprintf(body + pos, sizeof(body) - (size_t)pos, ",\"description\":%s", desc);
    }
    snprintf(body + pos, sizeof(body) - (size_t)pos, "}");
    return aqoe_do_request(c, "POST", "/compliance/article9/full-package", body, "compliance/full-package", 1);
}

aqoe_result_t aqoe_compliance_standards(const aqoe_client_t *c) {
    return aqoe_do_request(c, "GET", "/compliance/standards", NULL, "compliance/standards", 1);
}

aqoe_result_t aqoe_compliance_domains(const aqoe_client_t *c) {
    return aqoe_do_request(c, "GET", "/compliance/domains", NULL, "compliance/domains", 1);
}

aqoe_result_t aqoe_compliance_pipeline_drift_scan(
    const aqoe_client_t *c, const char *source_code, const char *filename
) {
    char src[16384], fn[256];
    json_escape(source_code, src, sizeof(src));
    json_escape(filename ? filename : "client_pipeline", fn, sizeof(fn));
    char body[16384 + 256 + 64];
    snprintf(body, sizeof(body), "{\"source_code\":%s,\"filename\":%s}", src, fn);
    return aqoe_do_request(c, "POST", "/compliance/pipeline-drift/scan", body, "compliance/pipeline-drift", 1);
}

aqoe_result_t aqoe_compliance_data_provenance_check(
    const aqoe_client_t *c, const char *dataset_id, const char *domain,
    const char *extra_fields_json
) {
    char did[256], dom[256];
    json_escape(dataset_id, did, sizeof(did));
    json_escape(domain, dom, sizeof(dom));
    char body[8192];
    int pos = snprintf(body, sizeof(body), "{\"dataset_id\":%s,\"domain\":%s", did, dom);
    if (extra_fields_json && extra_fields_json[0]) {
        const char *inner = strchr(extra_fields_json, '{');
        inner = inner ? inner + 1 : extra_fields_json;
        size_t inner_len = strlen(inner);
        const char *close = strrchr(inner, '}');
        if (close) inner_len = (size_t)(close - inner);
        if (inner_len > 0) {
            pos += snprintf(body + pos, sizeof(body) - (size_t)pos, ",%.*s", (int)inner_len, inner);
        }
    }
    snprintf(body + pos, sizeof(body) - (size_t)pos, "}");
    return aqoe_do_request(c, "POST", "/compliance/data-provenance/check", body, "compliance/data-provenance", 1);
}

aqoe_result_t aqoe_compliance_human_oversight_check(
    const aqoe_client_t *c, const char *system_id, const char *domain,
    int involves_biometric_identification, const char *extra_fields_json
) {
    char sid[256], dom[256];
    json_escape(system_id, sid, sizeof(sid));
    json_escape(domain, dom, sizeof(dom));
    char body[8192];
    int pos = snprintf(body, sizeof(body),
        "{\"system_id\":%s,\"domain\":%s,\"involves_biometric_identification\":%s",
        sid, dom, involves_biometric_identification ? "true" : "false");
    if (extra_fields_json && extra_fields_json[0]) {
        const char *inner = strchr(extra_fields_json, '{');
        inner = inner ? inner + 1 : extra_fields_json;
        size_t inner_len = strlen(inner);
        const char *close = strrchr(inner, '}');
        if (close) inner_len = (size_t)(close - inner);
        if (inner_len > 0) {
            pos += snprintf(body + pos, sizeof(body) - (size_t)pos, ",%.*s", (int)inner_len, inner);
        }
    }
    snprintf(body + pos, sizeof(body) - (size_t)pos, "}");
    return aqoe_do_request(c, "POST", "/compliance/human-oversight/check", body, "compliance/human-oversight", 1);
}

aqoe_result_t aqoe_compliance_data_bias_check(
    const aqoe_client_t *c, const char *dataset_id, const char **smiles, int n_smiles
) {
    char did[256];
    json_escape(dataset_id, did, sizeof(did));
    char body[65536];
    int pos = snprintf(body, sizeof(body), "{\"dataset_id\":%s,\"smiles\":[", did);
    for (int i = 0; i < n_smiles && pos < (int)sizeof(body) - 2; i++) {
        char esc[1024];
        json_escape(smiles[i], esc, sizeof(esc));
        if (i > 0) pos += snprintf(body + pos, sizeof(body) - (size_t)pos, ",");
        pos += snprintf(body + pos, sizeof(body) - (size_t)pos, "%s", esc);
    }
    snprintf(body + pos, sizeof(body) - (size_t)pos, "]}");
    return aqoe_do_request(c, "POST", "/compliance/data-bias/check", body, "compliance/data-bias", 1);
}

aqoe_result_t aqoe_compliance_uncertainty_quantification_check(
    const aqoe_client_t *c, const char *smiles, const char *model
) {
    char s[1024], m[256];
    json_escape(smiles, s, sizeof(s));
    json_escape(model, m, sizeof(m));
    char body[2048];
    snprintf(body, sizeof(body), "{\"smiles\":%s,\"model\":%s}", s, m);
    return aqoe_do_request(c, "POST", "/compliance/uncertainty-quantification/check", body,
                            "compliance/uncertainty-quantification", 1);
}

aqoe_result_t aqoe_compliance_audit_trail_check(
    const aqoe_client_t *c, const char *sample_records_json
) {
    char body[65536];
    snprintf(body, sizeof(body), "{\"sample_records\":%s}", sample_records_json);
    return aqoe_do_request(c, "POST", "/compliance/audit-trail/check", body, "compliance/audit-trail", 1);
}

aqoe_result_t aqoe_compliance_genomic_sanitizer_check(const aqoe_client_t *c, const char *text) {
    char t[16384];
    json_escape(text, t, sizeof(t));
    char body[16640];
    snprintf(body, sizeof(body), "{\"text\":%s}", t);
    return aqoe_do_request(c, "POST", "/compliance/genomic-sanitizer/check", body, "compliance/genomic-sanitizer", 1);
}

aqoe_result_t aqoe_compliance_representation_robustness_check(
    const aqoe_client_t *c, const char *smiles, const char *model, int n_variants
) {
    char s[1024], m[256];
    json_escape(smiles, s, sizeof(s));
    json_escape(model, m, sizeof(m));
    char body[2048];
    snprintf(body, sizeof(body), "{\"smiles\":%s,\"model\":%s,\"n_variants\":%d}",
             s, m, n_variants > 0 ? n_variants : 10);
    return aqoe_do_request(c, "POST", "/compliance/representation-robustness/check", body,
                            "compliance/representation-robustness", 1);
}

aqoe_result_t aqoe_compliance_feature_attribution_check(
    const aqoe_client_t *c, const char *smiles, const char *model, int top_k
) {
    char s[1024], m[256];
    json_escape(smiles, s, sizeof(s));
    json_escape(model, m, sizeof(m));
    char body[2048];
    snprintf(body, sizeof(body), "{\"smiles\":%s,\"model\":%s,\"top_k\":%d}",
             s, m, top_k > 0 ? top_k : 10);
    return aqoe_do_request(c, "POST", "/compliance/feature-attribution/check", body,
                            "compliance/feature-attribution", 1);
}

aqoe_result_t aqoe_compliance_engine_consensus_check(const aqoe_client_t *c, long n_qubits) {
    char body[128];
    snprintf(body, sizeof(body), "{\"n_qubits\":%ld}", n_qubits);
    return aqoe_do_request(c, "POST", "/compliance/engine-consensus/check", body,
                            "compliance/engine-consensus", 1);
}

/* ── Utilities ───────────────────────────────────────────────────────────── */

void aqoe_result_str(const aqoe_result_t *r, char *out, int out_len) {
    snprintf(out, (size_t)out_len,
        "AqoeResult(endpoint=%s, P=%.6f, engine=%s)",
        r->endpoint, r->probability, r->engine);
}

void aqoe_cite(const aqoe_result_t *r, char *out, int out_len) {
    snprintf(out, (size_t)out_len,
        "A.B.S.O.L.U.T.E. AQOE Platform \xe2\x80\x94 O(1) Analytical Amplitude Amplification. "
        "Mironov M.V. (2026). AQOE Developer API, endpoint: %s. "
        "https://api.realityforge.io",
        r->endpoint);
}
