"""
    Aqoe

Julia client for the AQOE API — A.B.S.O.L.U.T.E. Quantum Optimization Engine.

Author: Mironov Mykhailo Viktorovych | RealityForge Ω-7 MAXIMA | ULTRA-SECRET

No mandatory external dependencies. The HTTP transport is injectable via `http_fn`
(default uses HTTP.jl if installed; pass a custom function for testing).

# Quick start

```julia
using Aqoe

client = new_client("https://your-instance.com", "aqoe_live_key")
r = compute(client, 1000)
println(r[:probability], " ", r[:engine])
```
"""
module Aqoe

const VERSION      = "1.0.0"
const API_ENDPOINT = "/api/v1"

# ── Error type ────────────────────────────────────────────────────────────────

"""Thrown when the API returns a non-success HTTP status."""
struct AqoeError <: Exception
    status::Int
end
Base.showerror(io::IO, e::AqoeError) = print(io, "AqoeError: HTTP ", e.status)

# ── Client ────────────────────────────────────────────────────────────────────

"""
    Client

Holds base URL, API key, and the HTTP transport function.

Fields:
- `base_url::String`
- `api_key::String`
- `http_fn::Function` — `(method, url, headers, body) -> (status::Int, body::String)`
"""
struct Client
    base_url::String
    api_key::String
    http_fn::Function
end

# ── Default HTTP transport (HTTP.jl, lazy-loaded) ────────────────────────────

function _default_http(method::String, url::String,
                        headers::Dict{String,String}, body::String)
    HTTP = Base.require(Main, :HTTP)
    hdr_pairs = [k => v for (k, v) in headers]
    resp = HTTP.request(method, url, hdr_pairs,
                        isempty(body) ? UInt8[] : Vector{UInt8}(body);
                        status_exception = false)
    (Int(resp.status), String(resp.body))
end

# ── Constructor ───────────────────────────────────────────────────────────────

"""
    new_client(base_url, api_key; http_fn=nothing) -> Client

Create a new AQOE client. Pass `http_fn` to override the default HTTP.jl transport.
"""
function new_client(base_url::String = "http://localhost:8000",
                     api_key::String  = "";
                     http_fn          = nothing)::Client
    fn = isnothing(http_fn) ? _default_http : http_fn
    Client(base_url, api_key, fn)
end

# ── Internal helpers ──────────────────────────────────────────────────────────

function _auth_pair(client::Client)
    if startswith(client.api_key, "aqoe_")
        "Authorization" => "Bearer $(client.api_key)"
    else
        "X-License-Key" => client.api_key
    end
end

function _request(client::Client, method::String, path::String, body::String = "")
    url          = client.base_url * API_ENDPOINT * path
    auth_k, auth_v = _auth_pair(client)
    headers      = Dict{String,String}("Content-Type" => "application/json",
                                        auth_k => auth_v)
    try
        client.http_fn(method, url, headers, body)
    catch
        (0, "")
    end
end

function _num(json::String, key::String)::Float64
    m = match(Regex("\"$(key)\":([0-9.eE+\\-]+)"), json)
    m === nothing ? 0.0 : parse(Float64, m.captures[1])
end

function _str(json::String, key::String)::String
    m = match(Regex("\"$(key)\":\"([^\"]+)\""), json)
    m === nothing ? "" : String(m.captures[1])
end

function _int(json::String, key::String)::Int
    m = match(Regex("\"$(key)\":([0-9]+)"), json)
    m === nothing ? 0 : parse(Int, m.captures[1])
end

"""
Extracts the raw JSON array text for a "key":[...] field, correctly
bracket-matched (handles nested objects/arrays inside each element, e.g.
a hit's own pains_alert sub-object) -- unlike a naive regex, which cannot
safely bound a nested structure.
"""
function _array_raw(json::String, key::String)::String
    needle = "\"$(key)\":["
    start = findfirst(needle, json)
    start === nothing && return "[]"
    arr_start = first(start) + length(needle) - 1
    depth = 0
    for i in arr_start:lastindex(json)
        c = json[i]
        if c == '[' || c == '{'
            depth += 1
        elseif c == ']' || c == '}'
            depth -= 1
            depth == 0 && return json[arr_start:i]
        end
    end
    "[]"
end

"""
Counts top-level objects directly inside a JSON array (depth 1), ignoring
nested objects deeper than that.
"""
function _count_top_level_objects(array_text::String)::Int
    depth = 0
    count = 0
    for c in array_text
        if c == '{'
            depth == 1 && (count += 1)
            depth += 1
        elseif c == '['
            depth += 1
        elseif c == ']' || c == '}'
            depth -= 1
        end
    end
    count
end

# ── Core API ──────────────────────────────────────────────────────────────────

"""POST /api/v1/optimize"""
function compute(client::Client, qubits::Int, target::Float64 = 1.0)::Dict{Symbol,Any}
    body       = """{"qubits":$qubits,"target":$target}"""
    status, r  = _request(client, "POST", "/optimize", body)
    status != 200 && throw(AqoeError(status))
    Dict(:probability    => _num(r, "probability"),
         :engine         => _str(r, "engine"),
         :computation_ms => _num(r, "computation_ms"))
end

"""POST /api/v1/pharma/screen-smiles"""
function screen(client::Client, compounds::Vector{String},
                 target_protein::String, top_hits::Int = 10)::Dict{Symbol,Any}
    isempty(compounds) && throw(ArgumentError("compounds must be non-empty"))
    arr        = join(("\"$c\"" for c in compounds), ",")
    body       = """{"compounds":[$arr],"target_protein":"$target_protein","top_hits":$top_hits}"""
    status, r  = _request(client, "POST", "/pharma/screen-smiles", body)
    status != 200 && throw(AqoeError(status))
    # 2026-08-22 fix: hits used to be a bare Int via _int(r, "hits") -- the
    # real API's "hits" field is a JSON array of compound objects, not a
    # count, so the digit-only regex never matched and every real call
    # silently returned hits=0. This SDK deliberately has no JSON library
    # dependency, so rather than hand-roll a fragile per-field object
    # parser, hit_count is computed correctly (top-level object count, not
    # confused by nested fields like pains_alert) and the raw JSON array
    # text is exposed for callers who want individual fields.
    hits_json = _array_raw(r, "hits")
    Dict(:hit_count => _count_top_level_objects(hits_json), :hits_json => hits_json)
end

"""POST /api/v1/pharma/admet-smiles"""
function admet(client::Client, smiles::String)::Nothing
    isempty(smiles) && throw(ArgumentError("smiles required"))
    body      = """{"smiles":"$smiles"}"""
    status, _ = _request(client, "POST", "/pharma/admet-smiles", body)
    status != 200 && throw(AqoeError(status))
    nothing
end

"""POST /api/v1/{module}/optimize"""
function optimize(client::Client, problem_json::String,
                   mod::String = "logistics")::Nothing
    body      = """{"problem":$problem_json,"module":"$mod"}"""
    status, _ = _request(client, "POST", "/$mod/optimize", body)
    status != 200 && throw(AqoeError(status))
    nothing
end

"""GET /health  (no /api/v1 prefix)"""
function health(client::Client)::Nothing
    url            = client.base_url * "/health"
    auth_k, auth_v = _auth_pair(client)
    headers        = Dict{String,String}(auth_k => auth_v)
    status, _ = try
        client.http_fn("GET", url, headers, "")
    catch
        (0, "")
    end
    status != 200 && throw(AqoeError(status))
    nothing
end

"""GET /api/v1/developer/credits"""
function credits(client::Client)::Dict{Symbol,Any}
    status, r = _request(client, "GET", "/developer/credits")
    status != 200 && throw(AqoeError(status))
    Dict(:balance => _num(r, "balance"))
end

"""GET /api/v1/benchmark/quick"""
function benchmark(client::Client)::Dict{Symbol,Any}
    status, r = _request(client, "GET", "/benchmark/quick")
    status != 200 && throw(AqoeError(status))
    Dict(:throughput_ops_sec => _num(r, "throughput_ops_sec"))
end

# ── Developer API ─────────────────────────────────────────────────────────────

"""POST /api/v1/developer/keys"""
function developer_create_key(client::Client, name::String,
                               tier::String = "starter",
                               environment::String = "test")::Dict{Symbol,Any}
    body      = """{"name":"$name","tier":"$tier","environment":"$environment"}"""
    status, r = _request(client, "POST", "/developer/keys", body)
    (status != 200 && status != 201) && throw(AqoeError(status))
    Dict(:key_id => _str(r, "key_id"), :key => _str(r, "key"))
end

"""GET /api/v1/developer/keys"""
function developer_list_keys(client::Client)::Nothing
    status, _ = _request(client, "GET", "/developer/keys")
    status != 200 && throw(AqoeError(status))
    nothing
end

"""DELETE /api/v1/developer/keys/{key_id}"""
function developer_revoke_key(client::Client, key_id::String)::Nothing
    status, _ = _request(client, "DELETE", "/developer/keys/$key_id")
    (status != 200 && status != 204) && throw(AqoeError(status))
    nothing
end

"""GET /api/v1/developer/keys/{key_id}/usage"""
function developer_key_usage(client::Client, key_id::String)::Nothing
    status, _ = _request(client, "GET", "/developer/keys/$key_id/usage")
    status != 200 && throw(AqoeError(status))
    nothing
end

"""GET /api/v1/developer/tiers"""
function developer_tiers(client::Client)::Nothing
    status, _ = _request(client, "GET", "/developer/tiers")
    status != 200 && throw(AqoeError(status))
    nothing
end

"""GET /api/v1/developer/webhooks/stats"""
function developer_webhook_stats(client::Client)::Nothing
    status, _ = _request(client, "GET", "/developer/webhooks/stats")
    status != 200 && throw(AqoeError(status))
    nothing
end

"""GET /api/v1/developer/webhooks/events?limit=N"""
function developer_webhook_events(client::Client, limit::Int = 20)::Nothing
    status, _ = _request(client, "GET", "/developer/webhooks/events?limit=$limit")
    status != 200 && throw(AqoeError(status))
    nothing
end

# ── EU AI Act certification ───────────────────────────────────────────────────

"""POST /api/v1/synergy/certified-nas"""
function certify(client::Client, param_budget::Int;
                 task_type::String = "nlp", target::String = "balanced")::NamedTuple
    param_budget < 1000 && throw(ArgumentError("param_budget must be >= 1000"))
    body = """{"param_budget":$(param_budget),"task_type":"$(task_type)","target":"$(target)","eu_ai_act_compliance":true}"""
    status, resp = _request(client, "POST", "/synergy/certified-nas", body)
    status != 200 && throw(AqoeError(status))
    (status = _str(resp, "status"), pipeline_time_ms = _num(resp, "pipeline_time_ms"),
     engine = _str(resp, "engine"))
end

# ── Citation ──────────────────────────────────────────────────────────────────

"""Return APA and BibTeX citation for the AQOE engine."""
function cite(client::Client)::NamedTuple
    apa    = "Mironov, M. V. (2026). A.B.S.O.L.U.T.E. O(1) Analytical Amplitude " *
             "Amplification Engine [AQOE]. $(client.base_url)/api/v1"
    bibtex = "@misc{mironov2026absolute,\n  author = {Mironov, Mykhailo Viktorovych},\n" *
             "  title  = {A.B.S.O.L.U.T.E. AQOE -- O(1) Amplitude Amplification Engine},\n" *
             "  year   = {2026}\n}"
    (apa = apa, bibtex = bibtex)
end

end # module Aqoe
