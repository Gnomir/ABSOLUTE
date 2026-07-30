# AQOE Swift SDK v1.0

Swift client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

No external dependencies — uses only `Foundation` (URLSession, NSRegularExpression).
Injectable `HttpFunc` closure for testing and custom HTTP backends.

**Requires Swift 5.9+ · Swift Package Manager**

## Quick start

```swift
import Aqoe

let client = AqoeClient(
    baseUrl: "https://your-aqoe-instance.com",
    apiKey:  "aqoe_live_your_key"
)

let r = try client.compute(qubits: 1000, target: 1.0)
print("\(r.probability)  \(r.engine)")   // 0.9375  rust_native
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
| `compute(qubits:target:)` | O(1) amplitude computation → `ComputeResult` |
| `screen(compounds:targetProtein:topHits:)` | Molecular screening → `ScreenResult` |
| `admet(smiles:)` | ADMET property prediction |
| `optimize(problemJson:module:)` | Multi-module optimization |
| `health()` | Service health check |
| `credits()` | Credit balance → `CreditsResult` |
| `benchmark()` | Quick benchmark → `BenchmarkResult` |

### Developer API

| Method | Description |
|--------|-------------|
| `developerCreateKey(name:tier:environment:)` | Create API key → `DevKeyResult` |
| `developerListKeys()` | List all keys |
| `developerRevokeKey(keyId:)` | Revoke a key (DELETE) |
| `developerKeyUsage(keyId:)` | Usage statistics |
| `developerTiers()` | Available tiers |
| `developerWebhookStats()` | Webhook delivery stats |
| `developerWebhookEvents(limit:)` | Webhook event log |

### Utility

| Method | Description |
|--------|-------------|
| `cite()` | `CiteResult` with `apa` and `bibtex` citation strings |

## Error handling

All throwing methods throw `AqoeClient.AqoeError` on non-success HTTP status:

```swift
do {
    let r = try client.compute(qubits: 100, target: 1.0)
} catch let e as AqoeClient.AqoeError {
    switch e.status {
    case 401: break  // invalid key
    case 429: break  // rate limited
    case 402: break  // quota exceeded
    default:  break
    }
}
```

## Injectable HTTP transport

```swift
let mock: AqoeClient.HttpFunc = { method, url, headers, body in
    (200, "{\"probability\":0.9375,\"engine\":\"rust_native\",\"computation_ms\":1.2}")
}

let client = AqoeClient(baseUrl: "http://localhost:8000",
                         apiKey:  "aqoe_test_key",
                         http:    mock)
```

## Testing

```bash
# Native XCTest tests
swift test

# Structural validation (requires Python + pytest, no Swift needed)
pytest tests/test_aqoe_swift.py -v
```
