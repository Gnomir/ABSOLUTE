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
