# AQOE Julia SDK v1.0

Julia client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

No mandatory external dependencies — uses only Julia's standard library (`Base.match`, `Base.Regex`).
Injectable `http_fn` transport for testing and custom HTTP backends.
HTTP.jl is used as the default transport when available (lazy-loaded via `Base.require`).

**Requires Julia 1.9+**

## Quick start

```julia
using Aqoe

client = new_client("https://your-aqoe-instance.com", "aqoe_live_your_key")

r = compute(client, 1000, 1.0)
println(r[:probability], " ", r[:engine])   # 0.9375  rust_native
```

## Authentication

| Key format | Header sent |
|------------|-------------|
| `aqoe_*`   | `Authorization: Bearer <key>` |
| Any other  | `X-License-Key: <key>` |

## API reference

### Core

| Function | Description |
|----------|-------------|
| `compute(client, qubits, target)` | O(1) amplitude computation → `Dict{Symbol,Any}` |
| `screen(client, compounds, protein, top_hits)` | Molecular screening → `Dict{Symbol,Any}` |
| `admet(client, smiles)` | ADMET property prediction |
| `optimize(client, problem_json, mod)` | Multi-module optimization |
| `health(client)` | Service health check |
| `credits(client)` | Credit balance → `Dict{Symbol,Any}` |
| `benchmark(client)` | Quick benchmark → `Dict{Symbol,Any}` |

### Developer API

| Function | Description |
|----------|-------------|
| `developer_create_key(client, name, tier, environment)` | Create API key → `Dict{Symbol,Any}` |
| `developer_list_keys(client)` | List all keys |
| `developer_revoke_key(client, key_id)` | Revoke a key (DELETE) |
| `developer_key_usage(client, key_id)` | Usage statistics |
| `developer_tiers(client)` | Available tiers |
| `developer_webhook_stats(client)` | Webhook delivery stats |
| `developer_webhook_events(client, limit)` | Webhook event log |

### Utility

| Function | Description |
|----------|-------------|
| `cite(client)` | `NamedTuple` with `apa` and `bibtex` citation strings |

## Error handling

All functions throw `AqoeError` on non-success HTTP status:

```julia
try
    r = compute(client, 100, 1.0)
catch e
    if e isa AqoeError
        if e.status == 401  # invalid key
        elseif e.status == 429  # rate limited
        elseif e.status == 402  # quota exceeded
        end
    end
end
```

## Injectable HTTP transport

```julia
mock_fn = (method, url, headers, body) ->
    (200, """{"probability":0.9375,"engine":"rust_native","computation_ms":1.5}""")

client = new_client("http://localhost:8000", "aqoe_test_key"; http_fn = mock_fn)
```

## Testing

```bash
# Native Julia tests
julia --project=. test/test_aqoe.jl

# Structural validation (requires Python + pytest, no Julia needed)
pytest tests/test_aqoe_julia.py -v
```
