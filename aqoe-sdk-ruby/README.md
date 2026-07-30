# AQOE Ruby SDK v1.0

Ruby client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

No external runtime dependencies — uses only Ruby's standard library (`net/http`, `uri`).
Injectable `http_fn:` lambda for testing and custom HTTP backends.

**Requires Ruby 2.7+**

## Quick start

```ruby
require_relative "lib/aqoe"

client = Aqoe.new_client(
  base_url: "https://your-aqoe-instance.com",
  api_key:  "aqoe_live_your_key"
)

r = client.compute(1000, 1.0)
puts "#{r[:probability]}  #{r[:engine]}"   # 0.9375  rust_native
```

## Authentication

| Key format | Header sent |
|------------|-------------|
| `aqoe_*`   | `Authorization: Bearer <key>` |
| Any other  | `X-License-Key: <key>` |

## API reference

### Core

| Method | Description |
|--------|-------------|
| `compute(qubits, target)` | O(1) amplitude computation → `Hash` |
| `screen(compounds, target_protein, top_hits)` | Molecular screening → `Hash` |
| `admet(smiles)` | ADMET property prediction |
| `optimize(problem_json, mod)` | Multi-module optimization |
| `health` | Service health check |
| `credits` | Credit balance → `Hash` |
| `benchmark` | Quick benchmark → `Hash` |

### Developer API

| Method | Description |
|--------|-------------|
| `developer_create_key(name, tier:, environment:)` | Create API key → `Hash` |
| `developer_list_keys` | List all keys |
| `developer_revoke_key(key_id)` | Revoke a key (DELETE) |
| `developer_key_usage(key_id)` | Usage statistics |
| `developer_tiers` | Available tiers |
| `developer_webhook_stats` | Webhook delivery stats |
| `developer_webhook_events(limit)` | Webhook event log |

### Utility

| Method | Description |
|--------|-------------|
| `cite` | `Hash` with `:apa` and `:bibtex` citation strings |

## Error handling

All methods raise `Aqoe::AqoeError` on non-success HTTP status:

```ruby
begin
  r = client.compute(100, 1.0)
rescue Aqoe::AqoeError => e
  case e.status
  when 401 then # invalid key
  when 429 then # rate limited
  when 402 then # quota exceeded
  end
end
```

## Injectable HTTP transport

```ruby
mock = ->(method, url, headers, body) do
  [200, '{"probability":0.9375,"engine":"rust_native","computation_ms":1.2}']
end

client = Aqoe.new_client(base_url: "http://localhost:8000",
                          api_key:  "aqoe_test_key",
                          http_fn:  mock)
```

## Testing

```bash
# Native minitest tests
ruby test/test_aqoe.rb

# Structural validation (requires Python + pytest, no Ruby needed)
pytest tests/test_aqoe_ruby.py -v
```
