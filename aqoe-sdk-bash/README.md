# aqoe-sdk-bash

Official Bash SDK for the [AQOE Developer API](https://app.realityforge.io/developer).  
O(1) Analytical Amplitude Amplification — no quantum hardware required.  
Zero external dependencies beyond `bash 4+`, `curl`, and `python`.

## Integration

Source `aqoe.sh` in any bash script:

```bash
. ./aqoe.sh
```

## Quick start

```bash
. ./aqoe.sh

client=$(aqoe_new_client "aqoe_test_your_key")

# Core compute — result in AQOE_* globals after the call
aqoe_compute "$client" 1024 0.5
printf "P = %s  engine = %s\n" "$AQOE_PROBABILITY" "$AQOE_ENGINE"
printf "%s\n" "$(aqoe_cite)"

# Drug screening
aqoe_screen "$client" "ACE2" 50 "CCO" "CC(=O)O" "c1ccccc1"

# ADMET
aqoe_admet "$client" "CC(=O)Nc1ccc(O)cc1"

# Industry optimization
aqoe_optimize "$client" '{"items":500}'            "logistics"
aqoe_optimize "$client" '{"grid":10000}'           "energy"
aqoe_optimize "$client" '{"budget":1000000}'       "government"
aqoe_optimize "$client" '{"portfolio_size":100}'   "finance"

# Health check (no auth)
aqoe_health "$client"
```

## Authentication

Keys starting with `aqoe_` send `Authorization: Bearer <key>`.  
All other keys (enterprise/OEM) send `X-License-Key: <key>`.

```bash
# Bearer (standard developer key)
c=$(aqoe_new_client "aqoe_live_abc123")

# X-License-Key (enterprise key)
c=$(aqoe_new_client "ENTERPRISE-XYZ-789")
```

## Result globals

After any successful `aqoe_*` call, these globals are set:

| Variable | Description |
|---|---|
| `AQOE_PROBABILITY` | Amplitude probability (0.0–1.0) |
| `AQOE_ENGINE` | Engine used (`rust`, `wasm`, etc.) |
| `AQOE_COMPUTATION_MS` | Computation time in ms |
| `AQOE_ENDPOINT` | Endpoint name (used by `aqoe_cite`) |
| `AQOE_RAW_JSON` | Full raw JSON response |

## Error handling

Functions write to stderr and return non-zero on error:

```bash
if ! aqoe_compute "$client" 4096 0.5; then
    echo "Compute failed" >&2
    exit 1
fi

# Or capture the error message:
if ! aqoe_compute "$client" 4096 0.5 2>err.txt; then
    cat err.txt   # e.g. "AuthError: invalid key"
fi
```

Error message prefixes: `AuthError:` (401), `RateLimitError:` (429),
`QuotaError:` (402), `ConnectionError:` (network), `ApiError[N]:` (other HTTP).

## Custom HTTP / testing

Override `AQOE_HTTP_FN` with a function that sets `_AQOE_HTTP_STATUS` and `_AQOE_HTTP_BODY`:

```bash
_my_mock() {
    local method="$1" url="$2" auth="$3" body="$4"
    _AQOE_HTTP_STATUS=200
    _AQOE_HTTP_BODY='{"probability":0.99,"engine":"mock"}'
}
AQOE_HTTP_FN="_my_mock"
```

**Important:** call `aqoe_*` functions directly (not via `$(...)`) so that the mock queue modifications and result globals stay in the current shell scope.

## Developer key management

```bash
aqoe_developer_create_key "$c" "my-app"           # tier=free env=test (defaults)
aqoe_developer_create_key "$c" "prod-app" "scale" "live"
aqoe_developer_list_keys  "$c"
aqoe_developer_revoke_key "$c" "k_abc123"
aqoe_developer_key_usage  "$c" "k_abc123"
aqoe_developer_tiers      "$c"
aqoe_developer_webhook_stats  "$c"
aqoe_developer_webhook_events "$c" 20
```

## Modules: `aqoe_optimize`

| `module` | Endpoint |
|---|---|
| `logistics` (default) | `/api/v1/logistics/route` |
| `finance` | `/api/v1/finance/portfolio` |
| `government` | `/api/v1/government/budget` |
| `energy` | `/api/v1/energy/optimize` |

## Python override

By default, the SDK uses `python` for JSON parsing. Override with:

```bash
AQOE_PYTHON=python3 . ./aqoe.sh
```

## Running the tests

```bash
bash tests/test_aqoe.sh
# 39 passed, 0 failed — 20 tests
```

The test suite overrides `AQOE_HTTP_FN` with an in-memory mock — no real network required.

## Requirements

- bash 4.3+ (nameref support)
- curl
- python or python3

## License

MIT — Author: Mironov Mykhailo Viktorovych  
60 % of all revenue → Come Back Alive Foundation (Ukrainian Armed Forces)
