-- aqpu_arith.h analog in Lua
-- AQOE Lua SDK v1.0
-- Author: Mironov Mykhailo Viktorovych
-- RealityForge Ω-7 MAXIMA | ULTRA-SECRET
--
-- Pure Lua (5.1 / 5.3 / 5.4 / LuaJIT) — no mandatory dependencies.
-- Injectable HTTP transport: pass http_fn to aqoe.new_client{}.
-- Default transport: luasocket (socket.http) if installed.
--
-- API surface mirrors all other AQOE SDKs:
--   Core  : compute, screen, admet, optimize, health, credits, benchmark
--   DevAPI: developer_create_key, developer_list_keys, developer_revoke_key,
--           developer_key_usage, developer_tiers,
--           developer_webhook_stats, developer_webhook_events
--   Util  : cite

local M = {}

M._VERSION  = "1.0.0"
M._ENDPOINT = "/api/v1"

-- ─── Default HTTP transport (luasocket) ─────────────────────────────────────

local function _default_http(method, url, headers, body)
    local ok, http = pcall(require, "socket.http")
    if not ok then
        error("No HTTP transport: pass http_fn to aqoe.new_client{} or install luasocket")
    end
    local ltn12 = require("ltn12")
    local resp_body = {}
    local hdr_list = {}
    for k, v in pairs(headers) do
        hdr_list[k:lower()] = v
    end
    local _, code = http.request({
        method  = method,
        url     = url,
        headers = hdr_list,
        source  = body ~= "" and ltn12.source.string(body) or nil,
        sink    = ltn12.sink.table(resp_body),
    })
    return code or 0, table.concat(resp_body)
end

-- ─── Client constructor ──────────────────────────────────────────────────────

--- Create a new AQOE client.
-- @param opts table: { base_url, api_key, http_fn }
-- @return client table
function M.new_client(opts)
    opts = opts or {}
    return {
        base_url = opts.base_url or "http://localhost:8000",
        api_key  = opts.api_key  or "",
        http_fn  = opts.http_fn  or _default_http,
    }
end

-- ─── Internal helpers ────────────────────────────────────────────────────────

local function _auth(client)
    -- Bearer for aqoe_* keys; X-License-Key for legacy keys
    if client.api_key:sub(1, 5) == "aqoe_" then
        return "Authorization", "Bearer " .. client.api_key
    else
        return "X-License-Key", client.api_key
    end
end

local function _request(client, method, path, body)
    local url = client.base_url .. M._ENDPOINT .. path
    local hk, hv = _auth(client)
    local headers = { ["Content-Type"] = "application/json", [hk] = hv }
    local status, resp = client.http_fn(method, url, headers, body or "")
    return { status = status, body = resp or "" }
end

local function _num(s, key)
    if not s then return nil end
    local m = s:match('"' .. key .. '":([%d%.%+%-%e]+)')
    return m and tonumber(m) or nil
end

local function _str(s, key)
    if not s then return nil end
    return s:match('"' .. key .. '":"([^"]+)"')
end

-- Extracts the raw JSON array text for a "key":[...] field, correctly
-- bracket-matched (handles nested objects/arrays inside each element, e.g.
-- a hit's own pains_alert sub-object) -- unlike a naive pattern match,
-- which cannot safely bound a nested structure.
local function _array_raw(s, key)
    if not s then return "[]" end
    local needle = '"' .. key .. '":['
    local start_pos = s:find(needle, 1, true)
    if not start_pos then return "[]" end
    local arr_start = start_pos + #needle - 1
    local depth = 0
    for i = arr_start, #s do
        local c = s:sub(i, i)
        if c == "[" or c == "{" then
            depth = depth + 1
        elseif c == "]" or c == "}" then
            depth = depth - 1
            if depth == 0 then
                return s:sub(arr_start, i)
            end
        end
    end
    return "[]"
end

-- Counts top-level objects directly inside a JSON array (depth 1),
-- ignoring nested objects deeper than that.
local function _count_top_level_objects(array_text)
    local depth = 0
    local count = 0
    for i = 1, #array_text do
        local c = array_text:sub(i, i)
        if c == "{" then
            if depth == 1 then count = count + 1 end
            depth = depth + 1
        elseif c == "[" then
            depth = depth + 1
        elseif c == "]" or c == "}" then
            depth = depth - 1
        end
    end
    return count
end

-- ─── Core API ────────────────────────────────────────────────────────────────

--- POST /api/v1/optimize
function M.compute(client, qubits, target)
    target = target or 1.0
    local body = ('{"qubits":%d,"target":%s}'):format(qubits, tostring(target))
    local r = _request(client, "POST", "/optimize", body)
    if r.status ~= 200 then return nil, r.status end
    return {
        probability    = _num(r.body, "probability"),
        engine         = _str(r.body, "engine"),
        computation_ms = _num(r.body, "computation_ms"),
    }, nil
end

--- POST /api/v1/pharma/screen-smiles
function M.screen(client, compounds, target_protein, top_hits)
    top_hits = top_hits or 10
    if not compounds or #compounds == 0 then
        return nil, "compounds must be non-empty"
    end
    local parts = {}
    for i, c in ipairs(compounds) do parts[i] = '"' .. c .. '"' end
    local body = ('{"compounds":[%s],"target_protein":"%s","top_hits":%d}')
        :format(table.concat(parts, ","), target_protein, top_hits)
    local r = _request(client, "POST", "/pharma/screen-smiles", body)
    if r.status ~= 200 then return nil, r.status end
    -- 2026-08-22 fix: hits used to be extracted via _num(r.body, "hits")
    -- -- the real API's "hits" field is a JSON array of compound objects,
    -- not a number, so the digit-only pattern never matched and every
    -- real call silently returned hits=nil. This SDK deliberately has no
    -- JSON library dependency, so rather than hand-roll a fragile
    -- per-field object parser, hit_count is computed correctly (top-level
    -- object count, not confused by nested fields like pains_alert) and
    -- the raw JSON array text is exposed for callers who want individual
    -- fields.
    local hits_json = _array_raw(r.body, "hits")
    return { hit_count = _count_top_level_objects(hits_json), hits_json = hits_json }, nil
end

--- POST /api/v1/pharma/admet-smiles
function M.admet(client, smiles)
    if not smiles or smiles == "" then return nil, "smiles required" end
    local body = ('{"smiles":"%s"}'):format(smiles)
    local r = _request(client, "POST", "/pharma/admet-smiles", body)
    if r.status ~= 200 then return nil, r.status end
    return { ok = true }, nil
end

--- POST /api/v1/{module}/optimize
function M.optimize(client, problem_json, module_name)
    module_name = module_name or "logistics"
    local body = ('{"problem":%s,"module":"%s"}'):format(problem_json, module_name)
    local r = _request(client, "POST", "/" .. module_name .. "/optimize", body)
    if r.status ~= 200 then return nil, r.status end
    return { ok = true }, nil
end

--- GET /health  (no /api/v1 prefix)
function M.health(client)
    local url = client.base_url .. "/health"
    local status, body = client.http_fn("GET", url, {}, "")
    if status ~= 200 then return nil, status end
    return { status = _str(body, "status") or "ok" }, nil
end

--- GET /api/v1/developer/credits
function M.credits(client)
    local r = _request(client, "GET", "/developer/credits", "")
    if r.status ~= 200 then return nil, r.status end
    return { balance = _num(r.body, "balance") }, nil
end

--- GET /api/v1/benchmark/quick
function M.benchmark(client)
    local r = _request(client, "GET", "/benchmark/quick", "")
    if r.status ~= 200 then return nil, r.status end
    return { throughput_ops_sec = _num(r.body, "throughput_ops_sec") }, nil
end

-- ─── Developer API ───────────────────────────────────────────────────────────

--- POST /api/v1/developer/keys
function M.developer_create_key(client, name, tier, environment)
    tier = tier or "starter"
    environment = environment or "test"
    local body = ('{"name":"%s","tier":"%s","environment":"%s"}')
        :format(name, tier, environment)
    local r = _request(client, "POST", "/developer/keys", body)
    if r.status ~= 200 and r.status ~= 201 then return nil, r.status end
    return { key_id = _str(r.body, "key_id"), key = _str(r.body, "key") }, nil
end

--- GET /api/v1/developer/keys
function M.developer_list_keys(client)
    local r = _request(client, "GET", "/developer/keys", "")
    if r.status ~= 200 then return nil, r.status end
    return { ok = true }, nil
end

--- DELETE /api/v1/developer/keys/{key_id}
function M.developer_revoke_key(client, key_id)
    local r = _request(client, "DELETE", "/developer/keys/" .. key_id, "")
    if r.status ~= 200 and r.status ~= 204 then return nil, r.status end
    return { ok = true }, nil
end

--- GET /api/v1/developer/keys/{key_id}/usage
function M.developer_key_usage(client, key_id)
    local r = _request(client, "GET", "/developer/keys/" .. key_id .. "/usage", "")
    if r.status ~= 200 then return nil, r.status end
    return { ok = true }, nil
end

--- GET /api/v1/developer/tiers
function M.developer_tiers(client)
    local r = _request(client, "GET", "/developer/tiers", "")
    if r.status ~= 200 then return nil, r.status end
    return { ok = true }, nil
end

--- GET /api/v1/developer/webhooks/stats
function M.developer_webhook_stats(client)
    local r = _request(client, "GET", "/developer/webhooks/stats", "")
    if r.status ~= 200 then return nil, r.status end
    return { ok = true }, nil
end

--- GET /api/v1/developer/webhooks/events?limit=N
function M.developer_webhook_events(client, limit)
    limit = limit or 20
    local path = "/developer/webhooks/events?limit=" .. tostring(limit)
    local r = _request(client, "GET", path, "")
    if r.status ~= 200 then return nil, r.status end
    return { ok = true }, nil
end

-- ─── EU AI Act certification ─────────────────────────────────────────────────

--- POST /api/v1/synergy/certified-nas
function M.certify(client, param_budget, task_type, target)
    task_type = task_type or "nlp"
    target    = target or "balanced"
    if param_budget < 1000 then
        error("param_budget must be >= 1000")
    end
    local body = string.format(
        '{"param_budget":%d,"task_type":"%s","target":"%s","eu_ai_act_compliance":true}',
        param_budget, task_type, target)
    local r = _request(client, "POST", "/synergy/certified-nas", body)
    if r.status ~= 200 then return nil, r.status end
    return {
        status           = _str(r.body, "status"),
        pipeline_time_ms = _num(r.body, "pipeline_time_ms"),
        engine           = _str(r.body, "engine"),
    }, nil
end

-- ─── Compliance: EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit ─────────
-- Mirrors api/routes/compliance.py 1:1 (added 2026-08-23 -- see
-- audit/findings/K.md K-87). Free-text fields are escaped via
-- _json_str() below rather than the naive %q-free string interpolation
-- used elsewhere in this file for simple SMILES/name values, since
-- these fields are far more likely to contain quotes. Responses are
-- returned as { raw_json = ... } -- same "expose raw text, don't
-- hand-roll a fragile per-field parser" philosophy as screen()'s hits
-- fix above, since these responses are deeply nested objects.

-- Encodes a Lua string as a JSON string literal (quotes included).
local function _json_str(s)
    local escaped = s:gsub('[\\"\n\r\t]', {
        ["\\"] = "\\\\", ['"'] = '\\"',
        ["\n"] = "\\n", ["\r"] = "\\r", ["\t"] = "\\t",
    })
    return '"' .. escaped .. '"'
end

local function _json_bool(b)
    return b and "true" or "false"
end

--- POST /api/v1/compliance/article9/assess
-- @param opts table: { qubits, has_logging, has_human_oversight, energy_kwh, description }
function M.compliance_assess(client, system_id, domain, opts)
    opts = opts or {}
    local qubits = opts.qubits or 1023
    local has_logging = opts.has_logging
    if has_logging == nil then has_logging = true end
    local has_human_oversight = opts.has_human_oversight
    if has_human_oversight == nil then has_human_oversight = true end
    local energy_kwh = opts.energy_kwh or 0.0001
    local parts = {
        '"system_id":' .. _json_str(system_id),
        '"domain":' .. _json_str(domain),
        '"qubits":' .. tostring(qubits),
        '"has_logging":' .. _json_bool(has_logging),
        '"has_human_oversight":' .. _json_bool(has_human_oversight),
        '"energy_kwh":' .. tostring(energy_kwh),
    }
    if opts.description then
        parts[#parts + 1] = '"description":' .. _json_str(opts.description)
    end
    local body = "{" .. table.concat(parts, ",") .. "}"
    local r = _request(client, "POST", "/compliance/article9/assess", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- GET /api/v1/compliance/article9/report/{assessment_id}
function M.compliance_report(client, assessment_id)
    local r = _request(client, "GET", "/compliance/article9/report/" .. assessment_id, "")
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- GET /api/v1/compliance/article9/gap-analysis/{assessment_id}
function M.compliance_gap_analysis(client, assessment_id)
    local r = _request(client, "GET", "/compliance/article9/gap-analysis/" .. assessment_id, "")
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/article9/certify
-- @param opts table: { include_evidence_package, include_ai_components, include_declaration_template }
function M.compliance_certify(client, system_id, assessment_id, opts)
    opts = opts or {}
    local body = "{" .. table.concat({
        '"system_id":' .. _json_str(system_id),
        '"assessment_id":' .. _json_str(assessment_id),
        '"include_evidence_package":' .. _json_bool(opts.include_evidence_package or false),
        '"include_ai_components":' .. _json_bool(opts.include_ai_components or false),
        '"include_declaration_template":' .. _json_bool(opts.include_declaration_template or false),
    }, ",") .. "}"
    local r = _request(client, "POST", "/compliance/article9/certify", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/article9/full-package
function M.compliance_full_package(client, system_id, domain, opts)
    opts = opts or {}
    local qubits = opts.qubits or 1023
    local has_logging = opts.has_logging
    if has_logging == nil then has_logging = true end
    local has_human_oversight = opts.has_human_oversight
    if has_human_oversight == nil then has_human_oversight = true end
    local energy_kwh = opts.energy_kwh or 0.0001
    local parts = {
        '"system_id":' .. _json_str(system_id),
        '"domain":' .. _json_str(domain),
        '"qubits":' .. tostring(qubits),
        '"has_logging":' .. _json_bool(has_logging),
        '"has_human_oversight":' .. _json_bool(has_human_oversight),
        '"energy_kwh":' .. tostring(energy_kwh),
        '"include_ai_components":' .. _json_bool(opts.include_ai_components or false),
    }
    if opts.description then
        parts[#parts + 1] = '"description":' .. _json_str(opts.description)
    end
    local body = "{" .. table.concat(parts, ",") .. "}"
    local r = _request(client, "POST", "/compliance/article9/full-package", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- GET /api/v1/compliance/standards
function M.compliance_standards(client)
    local r = _request(client, "GET", "/compliance/standards", "")
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- GET /api/v1/compliance/domains
function M.compliance_domains(client)
    local r = _request(client, "GET", "/compliance/domains", "")
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/pipeline-drift/scan
function M.compliance_pipeline_drift_scan(client, source_code, opts)
    opts = opts or {}
    local filename = opts.filename or "client_pipeline"
    local body = "{" .. table.concat({
        '"source_code":' .. _json_str(source_code),
        '"filename":' .. _json_str(filename),
    }, ",") .. "}"
    local r = _request(client, "POST", "/compliance/pipeline-drift/scan", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/data-provenance/check
-- @param extra_fields_json optional raw JSON object string, e.g.
--   '{"design_choices":"...","quality_attestation":true}'
function M.compliance_data_provenance_check(client, dataset_id, domain, extra_fields_json)
    local base = '"dataset_id":' .. _json_str(dataset_id) .. ',"domain":' .. _json_str(domain)
    local body
    if extra_fields_json and extra_fields_json ~= "" then
        local inner = extra_fields_json:match("^%s*{(.*)}%s*$") or ""
        body = "{" .. base .. (inner ~= "" and ("," .. inner) or "") .. "}"
    else
        body = "{" .. base .. "}"
    end
    local r = _request(client, "POST", "/compliance/data-provenance/check", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/human-oversight/check
-- @param extra_fields_json optional raw JSON object string, e.g.
--   '{"monitoring_and_anomaly_detection":"..."}'
function M.compliance_human_oversight_check(client, system_id, domain, involves_biometric, extra_fields_json)
    if involves_biometric == nil then involves_biometric = false end
    local base = '"system_id":' .. _json_str(system_id) .. ',"domain":' .. _json_str(domain)
        .. ',"involves_biometric_identification":' .. _json_bool(involves_biometric)
    local body
    if extra_fields_json and extra_fields_json ~= "" then
        local inner = extra_fields_json:match("^%s*{(.*)}%s*$") or ""
        body = "{" .. base .. (inner ~= "" and ("," .. inner) or "") .. "}"
    else
        body = "{" .. base .. "}"
    end
    local r = _request(client, "POST", "/compliance/human-oversight/check", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/data-bias/check
function M.compliance_data_bias_check(client, dataset_id, smiles)
    local parts = {}
    for i, s in ipairs(smiles) do parts[i] = _json_str(s) end
    local body = '{"dataset_id":' .. _json_str(dataset_id) .. ',"smiles":[' .. table.concat(parts, ",") .. "]}"
    local r = _request(client, "POST", "/compliance/data-bias/check", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/uncertainty-quantification/check
function M.compliance_uncertainty_quantification_check(client, smiles, model)
    local body = '{"smiles":' .. _json_str(smiles) .. ',"model":' .. _json_str(model) .. "}"
    local r = _request(client, "POST", "/compliance/uncertainty-quantification/check", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/audit-trail/check
-- @param sample_records_json raw JSON array string, e.g. '[{"timestamp":"...","user_id":"u1"}]'
function M.compliance_audit_trail_check(client, sample_records_json)
    local body = '{"sample_records":' .. sample_records_json .. "}"
    local r = _request(client, "POST", "/compliance/audit-trail/check", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/genomic-sanitizer/check
function M.compliance_genomic_sanitizer_check(client, text)
    local body = '{"text":' .. _json_str(text) .. "}"
    local r = _request(client, "POST", "/compliance/genomic-sanitizer/check", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/representation-robustness/check
function M.compliance_representation_robustness_check(client, smiles, model, n_variants)
    n_variants = n_variants or 10
    local body = '{"smiles":' .. _json_str(smiles) .. ',"model":' .. _json_str(model)
        .. ',"n_variants":' .. tostring(n_variants) .. "}"
    local r = _request(client, "POST", "/compliance/representation-robustness/check", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/feature-attribution/check
function M.compliance_feature_attribution_check(client, smiles, model, top_k)
    top_k = top_k or 10
    local body = '{"smiles":' .. _json_str(smiles) .. ',"model":' .. _json_str(model)
        .. ',"top_k":' .. tostring(top_k) .. "}"
    local r = _request(client, "POST", "/compliance/feature-attribution/check", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

--- POST /api/v1/compliance/engine-consensus/check
function M.compliance_engine_consensus_check(client, n_qubits)
    local body = '{"n_qubits":' .. tostring(n_qubits) .. "}"
    local r = _request(client, "POST", "/compliance/engine-consensus/check", body)
    if r.status ~= 200 then return nil, r.status end
    return { raw_json = r.body }, nil
end

-- ─── Citation ────────────────────────────────────────────────────────────────

function M.cite(client)
    return {
        apa = ("Mironov, M. V. (2026). A.B.S.O.L.U.T.E. O(1) Analytical Amplitude "
            .. "Amplification Engine [AQOE]. %s/api/v1"):format(client.base_url),
        bibtex = table.concat({
            "@misc{mironov2026absolute,",
            "  author = {Mironov, Mykhailo Viktorovych},",
            "  title  = {A.B.S.O.L.U.T.E. AQOE -- O(1) Amplitude Amplification Engine},",
            "  year   = {2026}",
            "}",
        }, "\n"),
    }
end

return M
