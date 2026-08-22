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
