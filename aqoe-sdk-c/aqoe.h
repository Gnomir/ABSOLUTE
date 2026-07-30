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

/* ── Utilities ───────────────────────────────────────────────────────────── */

void aqoe_result_str(const aqoe_result_t *r, char *out, int out_len);
void aqoe_cite(const aqoe_result_t *r, char *out, int out_len);

#ifdef __cplusplus
}
#endif
#endif /* AQOE_H */
