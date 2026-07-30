# AQOE R SDK v1.0

R client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

Pure base-R, no mandatory dependencies. The HTTP transport is injectable —
works without `httr` when a custom `http_fn` is supplied.

## Quick start

```r
source("R/aqoe.R")

client <- aqoe_new_client(
    base_url = "https://your-aqoe-instance.com",
    api_key  = "aqoe_live_your_key"   # or legacy license key
)

r <- aqoe_compute(client, qubits = 1000L, target = 1.0)
cat(r$probability, r$engine)   # 0.9375  rust_native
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
| `aqoe_compute(client, qubits, target = 1.0)` | O(1) amplitude computation |
| `aqoe_screen(client, compounds, target_protein, top_hits = 10L)` | Molecular screening |
| `aqoe_admet(client, smiles)` | ADMET property prediction |
| `aqoe_optimize(client, problem_json, module = "logistics")` | Multi-module optimization |
| `aqoe_health(client)` | Service health check |
| `aqoe_credits(client)` | Credit balance |
| `aqoe_benchmark(client)` | Quick throughput benchmark |

### Developer API

| Function | Description |
|----------|-------------|
| `aqoe_developer_create_key(client, name, tier, environment)` | Create API key |
| `aqoe_developer_list_keys(client)` | List all keys |
| `aqoe_developer_revoke_key(client, key_id)` | Revoke a key (DELETE) |
| `aqoe_developer_key_usage(client, key_id)` | Usage statistics |
| `aqoe_developer_tiers(client)` | Available tiers |
| `aqoe_developer_webhook_stats(client)` | Webhook delivery stats |
| `aqoe_developer_webhook_events(client, limit = 20L)` | Webhook event log |

### Utility

| Function | Description |
|----------|-------------|
| `aqoe_cite(client)` | Named list with `apa` and `bibtex` citation strings |

## Return values

All functions return a named list:
- On success: fields specific to the endpoint; no `error` key.
- On HTTP error: `list(error = <integer status code>)`. Status `0L` = connection failure.

```r
r <- aqoe_compute(client, 100L)
if (!is.null(r$error)) {
    if (r$error == 429L) cat("rate limited\n")
    else if (r$error == 401L) cat("invalid key\n")
    else cat("error:", r$error, "\n")
} else {
    cat(r$probability, r$engine, r$computation_ms, "\n")
}
```

## Injectable HTTP transport

Pass `http_fn` to replace the default `httr`-based transport — useful for
testing or environments without `httr`:

```r
my_http <- function(method, url, headers, body) {
    # perform request using any mechanism
    list(status = 200L, body = '{"probability":0.9375}')
}

client <- aqoe_new_client(
    base_url = "http://localhost:8000",
    api_key  = "aqoe_test_key",
    http_fn  = my_http
)
```

## Module routing (`aqoe_optimize`)

```r
# logistics, finance, government, energy
r <- aqoe_optimize(client, '{"qubits":100}', module = "finance")
```

## Testing

```bash
# Native R tests (requires Rscript)
Rscript tests/test_aqoe.R

# Structural validation (requires Python + pytest, no R needed)
pytest tests/test_aqoe_r.py -v
```

## Default transport

The default transport uses [`httr`](https://httr.r-lib.org/). Install via CRAN:

```r
install.packages("httr")
```

For `httr2`-style usage, pass a custom `http_fn` wrapping `httr2::request()`.
