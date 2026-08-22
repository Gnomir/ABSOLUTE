# AQOE R SDK v1.0
# Author: Mironov Mykhailo Viktorovych
# RealityForge Ω-7 MAXIMA | ULTRA-SECRET
#
# Pure base-R, no mandatory dependencies.
# Injectable HTTP transport: pass http_fn to aqoe_new_client().
# Default transport: httr (optional, loaded lazily).
#
# API surface mirrors all other AQOE SDKs:
#   Core  : aqoe_compute, aqoe_screen, aqoe_admet, aqoe_optimize,
#            aqoe_health, aqoe_credits, aqoe_benchmark
#   DevAPI: aqoe_developer_create_key, aqoe_developer_list_keys,
#            aqoe_developer_revoke_key, aqoe_developer_key_usage,
#            aqoe_developer_tiers, aqoe_developer_webhook_stats,
#            aqoe_developer_webhook_events
#   Util  : aqoe_cite

.AQOE_VERSION  <- "1.0.0"
.AQOE_ENDPOINT <- "/api/v1"

# ── Default HTTP transport (httr) ─────────────────────────────────────────────

.aqoe_default_http <- function(method, url, headers, body) {
    if (!requireNamespace("httr", quietly = TRUE)) {
        stop("Install httr: install.packages('httr'), or pass http_fn to aqoe_new_client()")
    }
    resp <- httr::VERB(
        verb    = method,
        url     = url,
        config  = httr::add_headers(.headers = headers),
        body    = if (nchar(body) > 0) body else NULL,
        encode  = "raw"
    )
    list(
        status = httr::status_code(resp),
        body   = httr::content(resp, "text", encoding = "UTF-8")
    )
}

# ── Client constructor ────────────────────────────────────────────────────────

#' Create a new AQOE client.
#' @param base_url Character. API base URL.
#' @param api_key  Character. aqoe_* key (Bearer) or legacy license key.
#' @param http_fn  Function. Injectable HTTP transport; NULL uses httr default.
#' @return Named list (client handle).
aqoe_new_client <- function(base_url = "http://localhost:8000",
                             api_key  = "",
                             http_fn  = NULL) {
    if (is.null(http_fn)) http_fn <- .aqoe_default_http
    list(base_url = base_url, api_key = api_key, http_fn = http_fn)
}

# ── Internal helpers ──────────────────────────────────────────────────────────

.aqoe_auth_header <- function(client) {
    if (startsWith(client$api_key, "aqoe_")) {
        c(Authorization = paste("Bearer", client$api_key))
    } else {
        c(`X-License-Key` = client$api_key)
    }
}

.aqoe_request <- function(client, method, path, body = "") {
    url     <- paste0(client$base_url, .AQOE_ENDPOINT, path)
    headers <- c(`Content-Type` = "application/json", .aqoe_auth_header(client))
    tryCatch(
        client$http_fn(method, url, headers, body),
        error = function(e) list(status = 0L, body = "")
    )
}

.aqoe_num <- function(body, key) {
    m <- regmatches(body, regexpr(paste0('"', key, '":([0-9.+\\-e]+)'), body))
    if (length(m) == 0 || nchar(m) == 0) return(NULL)
    as.numeric(sub(paste0('"', key, '":'), "", m))
}

.aqoe_str <- function(body, key) {
    m <- regmatches(body, regexpr(paste0('"', key, '":"([^"]+)"'), body))
    if (length(m) == 0 || nchar(m) == 0) return(NULL)
    sub(paste0('"', key, '":"'), "", sub('"$', "", m))
}

# Extracts the raw JSON array text for a "key":[...] field, correctly
# bracket-matched (handles nested objects/arrays inside each element, e.g.
# a hit's own pains_alert sub-object) -- unlike a naive regex, which cannot
# safely bound a nested structure.
.aqoe_array_raw <- function(body, key) {
    needle <- paste0('"', key, '":[')
    start_pos <- regexpr(needle, body, fixed = TRUE)
    if (start_pos == -1) return("[]")
    arr_start <- start_pos + attr(start_pos, "match.length") - 1
    chars <- strsplit(substring(body, arr_start), "")[[1]]
    depth <- 0
    for (i in seq_along(chars)) {
        ch <- chars[i]
        if (ch == "[" || ch == "{") {
            depth <- depth + 1
        } else if (ch == "]" || ch == "}") {
            depth <- depth - 1
            if (depth == 0) {
                return(paste0(chars[1:i], collapse = ""))
            }
        }
    }
    "[]"
}

# Counts top-level objects directly inside a JSON array (depth 1), ignoring
# nested objects deeper than that.
.aqoe_count_top_level_objects <- function(array_text) {
    depth <- 0
    count <- 0
    chars <- strsplit(array_text, "")[[1]]
    for (ch in chars) {
        if (ch == "{") {
            if (depth == 1) count <- count + 1
            depth <- depth + 1
        } else if (ch == "[") {
            depth <- depth + 1
        } else if (ch == "]" || ch == "}") {
            depth <- depth - 1
        }
    }
    count
}

# ── Core API ──────────────────────────────────────────────────────────────────

#' POST /api/v1/optimize
aqoe_compute <- function(client, qubits, target = 1.0) {
    body <- sprintf('{"qubits":%d,"target":%s}', as.integer(qubits), format(target, nsmall = 1))
    r    <- .aqoe_request(client, "POST", "/optimize", body)
    if (r$status != 200L) return(list(error = r$status))
    list(
        probability    = .aqoe_num(r$body, "probability"),
        engine         = .aqoe_str(r$body, "engine"),
        computation_ms = .aqoe_num(r$body, "computation_ms")
    )
}

#' POST /api/v1/pharma/screen-smiles
aqoe_screen <- function(client, compounds, target_protein, top_hits = 10L) {
    if (length(compounds) == 0) return(list(error = "compounds must be non-empty"))
    compounds_json <- paste0('"', compounds, '"', collapse = ",")
    body <- sprintf('{"compounds":[%s],"target_protein":"%s","top_hits":%d}',
                    compounds_json, target_protein, as.integer(top_hits))
    r <- .aqoe_request(client, "POST", "/pharma/screen-smiles", body)
    if (r$status != 200L) return(list(error = r$status))
    # 2026-08-22 fix: hits used to be extracted via .aqoe_num(r$body,
    # "hits") -- the real API's "hits" field is a JSON array of compound
    # objects, not a number, so the digit-only regex never matched and
    # every real call silently returned hits=NULL. This SDK deliberately
    # has no JSON library dependency, so rather than hand-roll a fragile
    # per-field object parser, hit_count is computed correctly (top-level
    # object count, not confused by nested fields like pains_alert) and
    # the raw JSON array text is exposed for callers who want individual
    # fields.
    hits_json <- .aqoe_array_raw(r$body, "hits")
    list(hit_count = .aqoe_count_top_level_objects(hits_json), hits_json = hits_json)
}

#' POST /api/v1/pharma/admet-smiles
aqoe_admet <- function(client, smiles) {
    if (!nchar(smiles)) return(list(error = "smiles required"))
    body <- sprintf('{"smiles":"%s"}', smiles)
    r    <- .aqoe_request(client, "POST", "/pharma/admet-smiles", body)
    if (r$status != 200L) return(list(error = r$status))
    list(ok = TRUE)
}

#' POST /api/v1/{module}/optimize
aqoe_optimize <- function(client, problem_json, module = "logistics") {
    body <- sprintf('{"problem":%s,"module":"%s"}', problem_json, module)
    r    <- .aqoe_request(client, "POST", paste0("/", module, "/optimize"), body)
    if (r$status != 200L) return(list(error = r$status))
    list(ok = TRUE)
}

#' GET /health  (no /api/v1 prefix)
aqoe_health <- function(client) {
    url <- paste0(client$base_url, "/health")
    r   <- tryCatch(
        client$http_fn("GET", url, c(), ""),
        error = function(e) list(status = 0L, body = "")
    )
    if (r$status != 200L) return(list(error = r$status))
    list(status = .aqoe_str(r$body, "status") %||% "ok")
}

#' GET /api/v1/developer/credits
aqoe_credits <- function(client) {
    r <- .aqoe_request(client, "GET", "/developer/credits", "")
    if (r$status != 200L) return(list(error = r$status))
    list(balance = .aqoe_num(r$body, "balance"))
}

#' GET /api/v1/benchmark/quick
aqoe_benchmark <- function(client) {
    r <- .aqoe_request(client, "GET", "/benchmark/quick", "")
    if (r$status != 200L) return(list(error = r$status))
    list(throughput_ops_sec = .aqoe_num(r$body, "throughput_ops_sec"))
}

# ── Developer API ─────────────────────────────────────────────────────────────

#' POST /api/v1/developer/keys
aqoe_developer_create_key <- function(client, name, tier = "starter", environment = "test") {
    body <- sprintf('{"name":"%s","tier":"%s","environment":"%s"}', name, tier, environment)
    r    <- .aqoe_request(client, "POST", "/developer/keys", body)
    if (r$status != 200L && r$status != 201L) return(list(error = r$status))
    list(key_id = .aqoe_str(r$body, "key_id"), key = .aqoe_str(r$body, "key"))
}

#' GET /api/v1/developer/keys
aqoe_developer_list_keys <- function(client) {
    r <- .aqoe_request(client, "GET", "/developer/keys", "")
    if (r$status != 200L) return(list(error = r$status))
    list(ok = TRUE)
}

#' DELETE /api/v1/developer/keys/{key_id}
aqoe_developer_revoke_key <- function(client, key_id) {
    r <- .aqoe_request(client, "DELETE", paste0("/developer/keys/", key_id), "")
    if (r$status != 200L && r$status != 204L) return(list(error = r$status))
    list(ok = TRUE)
}

#' GET /api/v1/developer/keys/{key_id}/usage
aqoe_developer_key_usage <- function(client, key_id) {
    r <- .aqoe_request(client, "GET", paste0("/developer/keys/", key_id, "/usage"), "")
    if (r$status != 200L) return(list(error = r$status))
    list(ok = TRUE)
}

#' GET /api/v1/developer/tiers
aqoe_developer_tiers <- function(client) {
    r <- .aqoe_request(client, "GET", "/developer/tiers", "")
    if (r$status != 200L) return(list(error = r$status))
    list(ok = TRUE)
}

#' GET /api/v1/developer/webhooks/stats
aqoe_developer_webhook_stats <- function(client) {
    r <- .aqoe_request(client, "GET", "/developer/webhooks/stats", "")
    if (r$status != 200L) return(list(error = r$status))
    list(ok = TRUE)
}

#' GET /api/v1/developer/webhooks/events?limit=N
aqoe_developer_webhook_events <- function(client, limit = 20L) {
    path <- paste0("/developer/webhooks/events?limit=", as.integer(limit))
    r    <- .aqoe_request(client, "GET", path, "")
    if (r$status != 200L) return(list(error = r$status))
    list(ok = TRUE)
}

# ── EU AI Act certification ───────────────────────────────────────────────────

#' POST /api/v1/synergy/certified-nas
aqoe_certify <- function(client, param_budget, task_type = "nlp", target = "balanced") {
    if (param_budget < 1000L) stop("param_budget must be >= 1000")
    body <- sprintf(
        '{"param_budget":%d,"task_type":"%s","target":"%s","eu_ai_act_compliance":true}',
        as.integer(param_budget), task_type, target)
    r <- .aqoe_request(client, "POST", "/synergy/certified-nas", body)
    if (r$status != 200L) return(list(error = r$status))
    list(
        status           = .aqoe_str(r$body, "status"),
        pipeline_time_ms = .aqoe_num(r$body, "pipeline_time_ms"),
        engine           = .aqoe_str(r$body, "engine")
    )
}

# ── Compliance: EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit ──────────
# Mirrors api/routes/compliance.py 1:1 (added 2026-08-23 -- see
# audit/findings/K.md K-87). Free-text fields are escaped via
# .aqoe_json_str() below rather than the naive sprintf("%s") interpolation
# used elsewhere in this file for simple SMILES/name values, since these
# fields are far more likely to contain quotes. Responses are returned as
# list(raw_json = ...) -- same "expose raw text, don't hand-roll a
# fragile per-field parser" philosophy as aqoe_screen()'s hits fix above,
# since these responses are deeply nested objects.

.aqoe_json_str <- function(s) {
    s <- gsub("\\\\", "\\\\\\\\", s)
    s <- gsub('"', '\\\\"', s)
    s <- gsub("\n", "\\\\n", s)
    s <- gsub("\r", "\\\\r", s)
    s <- gsub("\t", "\\\\t", s)
    paste0('"', s, '"')
}

.aqoe_json_bool <- function(b) if (isTRUE(b)) "true" else "false"

#' POST /api/v1/compliance/article9/assess
aqoe_compliance_assess <- function(client, system_id, domain, qubits = 1023L,
                                    has_logging = TRUE, has_human_oversight = TRUE,
                                    energy_kwh = 0.0001, description = NULL) {
    parts <- c(
        paste0('"system_id":', .aqoe_json_str(system_id)),
        paste0('"domain":', .aqoe_json_str(domain)),
        paste0('"qubits":', as.integer(qubits)),
        paste0('"has_logging":', .aqoe_json_bool(has_logging)),
        paste0('"has_human_oversight":', .aqoe_json_bool(has_human_oversight)),
        paste0('"energy_kwh":', energy_kwh)
    )
    if (!is.null(description)) {
        parts <- c(parts, paste0('"description":', .aqoe_json_str(description)))
    }
    body <- paste0("{", paste(parts, collapse = ","), "}")
    r <- .aqoe_request(client, "POST", "/compliance/article9/assess", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' GET /api/v1/compliance/article9/report/{assessment_id}
aqoe_compliance_report <- function(client, assessment_id) {
    r <- .aqoe_request(client, "GET", paste0("/compliance/article9/report/", assessment_id), "")
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' GET /api/v1/compliance/article9/gap-analysis/{assessment_id}
aqoe_compliance_gap_analysis <- function(client, assessment_id) {
    r <- .aqoe_request(client, "GET", paste0("/compliance/article9/gap-analysis/", assessment_id), "")
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/article9/certify
aqoe_compliance_certify <- function(client, system_id, assessment_id,
                                     include_evidence_package = FALSE,
                                     include_ai_components = FALSE,
                                     include_declaration_template = FALSE) {
    body <- paste0("{",
        paste0('"system_id":', .aqoe_json_str(system_id)), ",",
        paste0('"assessment_id":', .aqoe_json_str(assessment_id)), ",",
        '"include_evidence_package":', .aqoe_json_bool(include_evidence_package), ",",
        '"include_ai_components":', .aqoe_json_bool(include_ai_components), ",",
        '"include_declaration_template":', .aqoe_json_bool(include_declaration_template),
    "}")
    r <- .aqoe_request(client, "POST", "/compliance/article9/certify", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/article9/full-package
aqoe_compliance_full_package <- function(client, system_id, domain, qubits = 1023L,
                                          has_logging = TRUE, has_human_oversight = TRUE,
                                          energy_kwh = 0.0001, description = NULL,
                                          include_ai_components = FALSE) {
    parts <- c(
        paste0('"system_id":', .aqoe_json_str(system_id)),
        paste0('"domain":', .aqoe_json_str(domain)),
        paste0('"qubits":', as.integer(qubits)),
        paste0('"has_logging":', .aqoe_json_bool(has_logging)),
        paste0('"has_human_oversight":', .aqoe_json_bool(has_human_oversight)),
        paste0('"energy_kwh":', energy_kwh),
        paste0('"include_ai_components":', .aqoe_json_bool(include_ai_components))
    )
    if (!is.null(description)) {
        parts <- c(parts, paste0('"description":', .aqoe_json_str(description)))
    }
    body <- paste0("{", paste(parts, collapse = ","), "}")
    r <- .aqoe_request(client, "POST", "/compliance/article9/full-package", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' GET /api/v1/compliance/standards
aqoe_compliance_standards <- function(client) {
    r <- .aqoe_request(client, "GET", "/compliance/standards", "")
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' GET /api/v1/compliance/domains
aqoe_compliance_domains <- function(client) {
    r <- .aqoe_request(client, "GET", "/compliance/domains", "")
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/pipeline-drift/scan
aqoe_compliance_pipeline_drift_scan <- function(client, source_code, filename = "client_pipeline") {
    body <- paste0("{",
        paste0('"source_code":', .aqoe_json_str(source_code)), ",",
        paste0('"filename":', .aqoe_json_str(filename)),
    "}")
    r <- .aqoe_request(client, "POST", "/compliance/pipeline-drift/scan", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/data-provenance/check
#' @param extra_fields_json Optional raw JSON object string, e.g.
#'   '{"design_choices":"...","quality_attestation":true}'
aqoe_compliance_data_provenance_check <- function(client, dataset_id, domain, extra_fields_json = NULL) {
    base <- paste0('"dataset_id":', .aqoe_json_str(dataset_id), ',"domain":', .aqoe_json_str(domain))
    if (!is.null(extra_fields_json) && nchar(extra_fields_json) > 0) {
        inner <- sub("^\\s*\\{(.*)\\}\\s*$", "\\1", extra_fields_json)
        body <- paste0("{", base, if (nchar(inner) > 0) paste0(",", inner) else "", "}")
    } else {
        body <- paste0("{", base, "}")
    }
    r <- .aqoe_request(client, "POST", "/compliance/data-provenance/check", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/human-oversight/check
#' @param extra_fields_json Optional raw JSON object string, e.g.
#'   '{"monitoring_and_anomaly_detection":"..."}'
aqoe_compliance_human_oversight_check <- function(client, system_id, domain,
                                                   involves_biometric_identification = FALSE,
                                                   extra_fields_json = NULL) {
    base <- paste0('"system_id":', .aqoe_json_str(system_id), ',"domain":', .aqoe_json_str(domain),
                   ',"involves_biometric_identification":', .aqoe_json_bool(involves_biometric_identification))
    if (!is.null(extra_fields_json) && nchar(extra_fields_json) > 0) {
        inner <- sub("^\\s*\\{(.*)\\}\\s*$", "\\1", extra_fields_json)
        body <- paste0("{", base, if (nchar(inner) > 0) paste0(",", inner) else "", "}")
    } else {
        body <- paste0("{", base, "}")
    }
    r <- .aqoe_request(client, "POST", "/compliance/human-oversight/check", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/data-bias/check
aqoe_compliance_data_bias_check <- function(client, dataset_id, smiles) {
    smiles_json <- paste(vapply(smiles, .aqoe_json_str, character(1)), collapse = ",")
    body <- paste0('{"dataset_id":', .aqoe_json_str(dataset_id), ',"smiles":[', smiles_json, "]}")
    r <- .aqoe_request(client, "POST", "/compliance/data-bias/check", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/uncertainty-quantification/check
aqoe_compliance_uncertainty_quantification_check <- function(client, smiles, model) {
    body <- paste0('{"smiles":', .aqoe_json_str(smiles), ',"model":', .aqoe_json_str(model), "}")
    r <- .aqoe_request(client, "POST", "/compliance/uncertainty-quantification/check", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/audit-trail/check
#' @param sample_records_json Raw JSON array string, e.g. '[{"timestamp":"...","user_id":"u1"}]'
aqoe_compliance_audit_trail_check <- function(client, sample_records_json) {
    body <- paste0('{"sample_records":', sample_records_json, "}")
    r <- .aqoe_request(client, "POST", "/compliance/audit-trail/check", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/genomic-sanitizer/check
aqoe_compliance_genomic_sanitizer_check <- function(client, text) {
    body <- paste0('{"text":', .aqoe_json_str(text), "}")
    r <- .aqoe_request(client, "POST", "/compliance/genomic-sanitizer/check", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/representation-robustness/check
aqoe_compliance_representation_robustness_check <- function(client, smiles, model, n_variants = 10L) {
    body <- paste0('{"smiles":', .aqoe_json_str(smiles), ',"model":', .aqoe_json_str(model),
                   ',"n_variants":', as.integer(n_variants), "}")
    r <- .aqoe_request(client, "POST", "/compliance/representation-robustness/check", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/feature-attribution/check
aqoe_compliance_feature_attribution_check <- function(client, smiles, model, top_k = 10L) {
    body <- paste0('{"smiles":', .aqoe_json_str(smiles), ',"model":', .aqoe_json_str(model),
                   ',"top_k":', as.integer(top_k), "}")
    r <- .aqoe_request(client, "POST", "/compliance/feature-attribution/check", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

#' POST /api/v1/compliance/engine-consensus/check
aqoe_compliance_engine_consensus_check <- function(client, n_qubits) {
    body <- paste0('{"n_qubits":', as.integer(n_qubits), "}")
    r <- .aqoe_request(client, "POST", "/compliance/engine-consensus/check", body)
    if (r$status != 200L) return(list(error = r$status))
    list(raw_json = r$body)
}

# ── Citation ──────────────────────────────────────────────────────────────────

#' Return APA + BibTeX citation for this SDK.
aqoe_cite <- function(client) {
    list(
        apa = sprintf(
            "Mironov, M. V. (2026). A.B.S.O.L.U.T.E. O(1) Analytical Amplitude Amplification Engine [AQOE]. %s/api/v1",
            client$base_url
        ),
        bibtex = paste(
            "@misc{mironov2026absolute,",
            "  author = {Mironov, Mykhailo Viktorovych},",
            "  title  = {A.B.S.O.L.U.T.E. AQOE -- O(1) Amplitude Amplification Engine},",
            "  year   = {2026}",
            "}",
            sep = "\n"
        )
    )
}

# ── Null-coalescing helper ────────────────────────────────────────────────────

`%||%` <- function(a, b) if (!is.null(a)) a else b
