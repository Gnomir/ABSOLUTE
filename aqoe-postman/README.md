# aqoe-postman

Official Postman Collection for the [AQOE Developer API](https://app.realityforge.io/developer).  
O(1) Analytical Amplitude Amplification — no quantum hardware required.

## Import

1. Open Postman → **Import**
2. Import `aqoe.postman_collection.json`
3. Import `aqoe.postman_environment.json`
4. Select the **AQOE Developer API** environment
5. Set `api_key` to your key from [app.realityforge.io/developer](https://app.realityforge.io/developer)

## Quick start

```
GET  {{base_url}}/health                          → system status (no auth)
POST {{base_url}}/api/v1/optimize                → core compute (qubits + target)
GET  {{base_url}}/api/v1/billing/credits/balance → credit balance
GET  {{base_url}}/api/v1/benchmark/quick         → engine benchmark
```

## Authentication

Keys starting with `aqoe_` use `Authorization: Bearer <key>`.  
All other keys (enterprise/OEM) use `X-License-Key: <key>`.

The collection-level pre-request script handles routing automatically — just set
`api_key` in the environment and every request uses the correct header.

## Folders

| Folder | Requests |
|--------|----------|
| **Core** | Compute, Health, Credits Balance, Benchmark |
| **Pharma** | Screen SMILES, ADMET SMILES |
| **Optimize** | Logistics Route, Finance Portfolio, Government Budget, Energy Optimize |
| **Developer Keys** | Create Key, List Keys, Key Usage, Revoke Key |
| **Developer Info** | Tiers, Webhook Stats, Webhook Events |

## Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `base_url` | API base URL | `https://api.realityforge.io` |
| `api_key` | Your developer key | `aqoe_test_your_key` |
| `key_id` | Auto-set by **Create Key** response | _(empty)_ |

`key_id` is populated automatically when you run **Create Key** — subsequent
**Key Usage** and **Revoke Key** requests use it without manual copy-paste.

## Test scripts

Every request includes Postman test scripts (`pm.test(...)`) that verify:

- HTTP 200/201 status code
- Required response fields are present
- Data types are correct (e.g. `probability` is a number between 0 and 1)

Run the full collection with **Collection Runner** to validate your API key and endpoint availability.

## Running the structural tests

```bash
pip install pytest
pytest tests/test_collection.py -v
# 42 passed, 0 failed
```

The test suite validates collection structure, schema version, auth configuration,
all 17 endpoint paths, request bodies, test event presence, and environment file format.

## Requirements

- Postman 10+ (or Newman CLI for automated runs)
- An AQOE Developer API key from [app.realityforge.io/developer](https://app.realityforge.io/developer)

## Newman (CLI)

```bash
npm install -g newman
newman run aqoe.postman_collection.json \
  --environment aqoe.postman_environment.json \
  --env-var "api_key=aqoe_live_your_key"
```

## License

MIT — Author: Mironov Mykhailo Viktorovych  
60 % of all revenue → Come Back Alive Foundation (Ukrainian Armed Forces)
