# AQOE Lua SDK v1.0

Lua client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

Compatible with Lua 5.1 / 5.3 / 5.4 / LuaJIT. No mandatory dependencies —
the HTTP transport is injectable for use without luasocket.

## Quick start

```lua
local aqoe = require("aqoe")

local client = aqoe.new_client {
    base_url = "https://your-aqoe-instance.com",
    api_key  = "aqoe_live_your_key",   -- or legacy license key
}

local result, err = aqoe.compute(client, 1000, 1.0)
if err then error(err) end
print(result.probability, result.engine)   -- 0.9375  rust_native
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
| `aqoe.compute(client, qubits, target?)` | O(1) amplitude computation |
| `aqoe.screen(client, compounds, protein, top_hits?)` | Molecular screening |
| `aqoe.admet(client, smiles)` | ADMET property prediction |
| `aqoe.optimize(client, problem_json, module?)` | Multi-module optimization |
| `aqoe.health(client)` | Service health check |
| `aqoe.credits(client)` | Credit balance |
| `aqoe.benchmark(client)` | Quick throughput benchmark |

### Developer API

| Function | Description |
|----------|-------------|
| `aqoe.developer_create_key(client, name, tier?, env?)` | Create API key |
| `aqoe.developer_list_keys(client)` | List all keys |
| `aqoe.developer_revoke_key(client, key_id)` | Revoke a key |
| `aqoe.developer_key_usage(client, key_id)` | Usage statistics |
| `aqoe.developer_tiers(client)` | Available tiers |
| `aqoe.developer_webhook_stats(client)` | Webhook delivery stats |
| `aqoe.developer_webhook_events(client, limit?)` | Webhook event log |

### Utility

| Function | Description |
|----------|-------------|
| `aqoe.cite(client)` | APA + BibTeX citation |

## Return values

All functions return `result, err`:
- On success: `result` is a table; `err` is `nil`.
- On HTTP error: `result` is `nil`; `err` is the integer status code (0 = connection failure).

```lua
local r, err = aqoe.compute(client, 100)
if err == 429 then
    -- rate limited
elseif err == 401 then
    -- invalid key
elseif err then
    -- other error
else
    print(r.probability, r.engine, r.computation_ms)
end
```

## Injectable HTTP transport

Pass `http_fn` to replace the default luasocket transport — useful for testing
or for environments with a custom HTTP library:

```lua
local function my_http(method, url, headers, body)
    -- perform the request
    return status_code, response_body_string
end

local client = aqoe.new_client {
    base_url = "http://localhost:8000",
    api_key  = "aqoe_test_key",
    http_fn  = my_http,
}
```

## Testing

```bash
# Native Lua tests (requires lua 5.1+)
cd aqoe-sdk-lua
lua tests/test_aqoe.lua

# Structural validation (requires Python + pytest, no Lua needed)
pytest tests/test_aqoe_lua.py -v
```

## Default transport

The default transport uses `socket.http` (luasocket). Install via LuaRocks:

```bash
luarocks install luasocket
```

Alternatively, pass a custom `http_fn` using any HTTP library (lua-resty-http,
copas, cqueues, etc.).
