/*
 * aqoe.h — AQOE Developer Platform SDK for C
 * Version 1.0.0 | Author: Mironov Mykhailo Viktorovych
 * Zero dependencies. Injectable HTTP callback for testability.
 */
#ifndef AQOE_H
#define AQOE_H

#ifdef __cplusplus
extern "C" {
#endif

/* ── Error codes ─────────────────────────────────────────────────────────── */

typedef enum {
    AQOE_OK              = 0,
    AQOE_ERR_AUTH        = 1,   /* HTTP 401 */
    AQOE_ERR_RATE_LIMIT  = 2,   /* HTTP 429 */
    AQOE_ERR_QUOTA       = 3,   /* HTTP 402 */
    AQOE_ERR_CONNECTION  = 4,   /* Network failure (status == 0) */
    AQOE_ERR_INPUT       = 5,   /* Invalid arguments */
    AQOE_ERR_API         = 6,   /* Other HTTP error */
} aqoe_error_t;

/* ── HTTP transport (user-provided) ─────────────────────────────────────── */

typedef struct {
    int         status;       /* HTTP status; 0 = connection error */
    int         retry_after;  /* Retry-After header value, or 0 */
    const char *body;         /* Response body (null-terminated) */
} aqoe_http_response_t;

typedef aqoe_http_response_t (*aqoe_http_fn_t)(
    const char  *method,
    const char  *url,
    const char **header_keys,
    const char **header_values,
    int          header_count,
    const char  *body,         /* NULL for GET/DELETE */
    void        *userdata
);

/* ── Client config ───────────────────────────────────────────────────────── */

typedef struct {
    const char    *api_key;      /* aqoe_* → Bearer; others → X-License-Key */
    const char    *base_url;     /* NULL = https://api.realityforge.io */
    int            timeout_ms;   /* 0 = 30 000 ms */
    aqoe_http_fn_t http_fn;      /* Required */
    void          *http_userdata;
} aqoe_client_t;

/* ── Result ──────────────────────────────────────────────────────────────── */

#define AQOE_RAW_JSON_SIZE  65536
#define AQOE_ENGINE_SIZE       64
#define AQOE_ENDPOINT_SIZE    128
#define AQOE_ERROR_MSG_SIZE   512

typedef struct {
    aqoe_error_t error;
    char         error_msg[AQOE_ERROR_MSG_SIZE];
    int          retry_after;
    char         raw_json[AQOE_RAW_JSON_SIZE];
    double       probability;
    char         engine[AQOE_ENGINE_SIZE];
    long         computation_ms;
    char         endpoint[AQOE_ENDPOINT_SIZE];
} aqoe_result_t;

/* ── Core API ────────────────────────────────────────────────────────────── */

aqoe_result_t aqoe_compute(
    const aqoe_client_t *c,
    long qubits,
    double target          /* 0.0 = use default 0.5 */
);

aqoe_result_t aqoe_screen(
    const aqoe_client_t *c,
    const char **compounds,
    int n_compounds,
    const char *target,    /* NULL = "unknown" */
    int top_hits           /* 0 = 50 */
);

aqoe_result_t aqoe_admet(const aqoe_client_t *c, const char *smiles);

aqoe_result_t aqoe_optimize(
    const aqoe_client_t *c,
    const char *problem_json,
    const char *module     /* NULL/"logistics"/"finance"/"government"/"energy" */
);

aqoe_result_t aqoe_health(const aqoe_client_t *c);
aqoe_result_t aqoe_credits(const aqoe_client_t *c);
aqoe_result_t aqoe_benchmark(const aqoe_client_t *c);

/* EU AI Act certified NAS — param_budget must be >= 1000 */
aqoe_result_t aqoe_certify(
    const aqoe_client_t *c,
    long param_budget,
    const char *task_type  /* NULL = "nlp" */
);

/* ── Developer API ───────────────────────────────────────────────────────── */

aqoe_result_t aqoe_developer_create_key(
    const aqoe_client_t *c,
    const char *name,
    const char *tier,        /* NULL = "free" */
    const char *environment  /* NULL = "test" */
);

aqoe_result_t aqoe_developer_list_keys(const aqoe_client_t *c);
aqoe_result_t aqoe_developer_revoke_key(const aqoe_client_t *c, const char *key_id);
aqoe_result_t aqoe_developer_key_usage(const aqoe_client_t *c, const char *key_id);
aqoe_result_t aqoe_developer_tiers(const aqoe_client_t *c);
aqoe_result_t aqoe_developer_webhook_stats(const aqoe_client_t *c);
aqoe_result_t aqoe_developer_webhook_events(const aqoe_client_t *c, int limit);

/* ── Compliance: EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit ──────
 * Mirrors api/routes/compliance.py 1:1 (added 2026-08-23 -- see
 * audit/findings/K.md K-87). Result is the same bounded aqoe_result_t
 * struct used everywhere else -- ->raw_json carries the full response;
 * ->probability/->engine/->computation_ms are not populated by these
 * endpoints (they don't apply here) and stay at their zero values.
 * Free-text parameters (descriptions, provenance/oversight prose) are
 * JSON-escaped via json_escape() in aqoe.c rather than the naive %s
 * interpolation used elsewhere in this file for SMILES/name values,
 * since they are far more likely to contain quotes.
 */

aqoe_result_t aqoe_compliance_assess(
    const aqoe_client_t *c,
    const char *system_id,
    const char *domain,
    long qubits,               /* 0 = default 1023 */
    int has_logging,           /* -1 = default true; 0 = false; 1 = true */
    int has_human_oversight,   /* -1 = default true; 0 = false; 1 = true */
    double energy_kwh,         /* 0.0 = default 0.0001 */
    const char *description    /* NULL = omit */
);

aqoe_result_t aqoe_compliance_report(const aqoe_client_t *c, const char *assessment_id);
aqoe_result_t aqoe_compliance_gap_analysis(const aqoe_client_t *c, const char *assessment_id);

aqoe_result_t aqoe_compliance_certify(
    const aqoe_client_t *c,
    const char *system_id,
    const char *assessment_id,
    int include_evidence_package,      /* 0/1 */
    int include_ai_components,         /* 0/1 */
    int include_declaration_template   /* 0/1 */
);

aqoe_result_t aqoe_compliance_full_package(
    const aqoe_client_t *c,
    const char *system_id,
    const char *domain,
    long qubits,
    int has_logging,
    int has_human_oversight,
    double energy_kwh,
    const char *description,
    int include_ai_components
);

aqoe_result_t aqoe_compliance_standards(const aqoe_client_t *c);
aqoe_result_t aqoe_compliance_domains(const aqoe_client_t *c);

aqoe_result_t aqoe_compliance_pipeline_drift_scan(
    const aqoe_client_t *c,
    const char *source_code,
    const char *filename   /* NULL = "client_pipeline" */
);

/* extra_fields_json: NULL, or a raw JSON object fragment/full object,
 * e.g. "{\"design_choices\":\"...\",\"quality_attestation\":true}",
 * merged into the request body -- same "raw JSON passthrough" idiom
 * aqoe_optimize() already uses for its problem_json parameter. */
aqoe_result_t aqoe_compliance_data_provenance_check(
    const aqoe_client_t *c,
    const char *dataset_id,
    const char *domain,
    const char *extra_fields_json
);

aqoe_result_t aqoe_compliance_human_oversight_check(
    const aqoe_client_t *c,
    const char *system_id,
    const char *domain,
    int involves_biometric_identification,  /* 0/1 */
    const char *extra_fields_json
);

aqoe_result_t aqoe_compliance_data_bias_check(
    const aqoe_client_t *c,
    const char *dataset_id,
    const char **smiles,
    int n_smiles
);

aqoe_result_t aqoe_compliance_uncertainty_quantification_check(
    const aqoe_client_t *c,
    const char *smiles,
    const char *model
);

/* sample_records_json: raw JSON array string, e.g.
 * "[{\"timestamp\":\"...\",\"user_id\":\"u1\"}]" */
aqoe_result_t aqoe_compliance_audit_trail_check(
    const aqoe_client_t *c,
    const char *sample_records_json
);

aqoe_result_t aqoe_compliance_genomic_sanitizer_check(const aqoe_client_t *c, const char *text);

aqoe_result_t aqoe_compliance_representation_robustness_check(
    const aqoe_client_t *c,
    const char *smiles,
    const char *model,
    int n_variants   /* 0 = default 10 */
);

aqoe_result_t aqoe_compliance_feature_attribution_check(
    const aqoe_client_t *c,
    const char *smiles,
    const char *model,
    int top_k   /* 0 = default 10 */
);

aqoe_result_t aqoe_compliance_engine_consensus_check(const aqoe_client_t *c, long n_qubits);

/* ── Utilities ───────────────────────────────────────────────────────────── */

void aqoe_result_str(const aqoe_result_t *r, char *out, int out_len);
void aqoe_cite(const aqoe_result_t *r, char *out, int out_len);

#ifdef __cplusplus
}
#endif
#endif /* AQOE_H */
