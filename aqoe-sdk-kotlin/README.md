# AQOE Kotlin SDK v1.0

Kotlin client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

No external dependencies — uses only `java.net.HttpURLConnection`.
Injectable `HttpFunc` SAM interface for testing and custom HTTP backends.

**Requires Kotlin 1.9+ · Gradle · JVM 17+**

## Quick start

```kotlin
import com.aqoe.sdk.AqoeClient

val client = AqoeClient(
    baseUrl = "https://your-aqoe-instance.com",
    apiKey  = "aqoe_live_your_key"
)

val r = client.compute(qubits = 1000)
println("${r.probability}  ${r.engine}")   // 0.9375  rust_native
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
| `compute(qubits, target)` | O(1) amplitude computation → `ComputeResult` |
| `screen(compounds, targetProtein, topHits)` | Molecular screening → `ScreenResult` |
| `admet(smiles)` | ADMET property prediction |
| `optimize(problemJson, module)` | Multi-module optimization |
| `health()` | Service health check |
| `credits()` | Credit balance → `CreditsResult` |
| `benchmark()` | Quick benchmark → `BenchmarkResult` |

### Developer API

| Method | Description |
|--------|-------------|
| `developerCreateKey(name, tier, environment)` | Create API key → `DevKeyResult` |
| `developerListKeys()` | List all keys |
| `developerRevokeKey(keyId)` | Revoke a key (DELETE) |
| `developerKeyUsage(keyId)` | Usage statistics |
| `developerTiers()` | Available tiers |
| `developerWebhookStats()` | Webhook delivery stats |
| `developerWebhookEvents(limit)` | Webhook event log |

### Utility

| Method | Description |
|--------|-------------|
| `cite()` | `CiteResult` with `apa` and `bibtex` citation strings |

## Error handling

All methods throw `AqoeException` on non-success HTTP status:

```kotlin
try {
    val r = client.compute(qubits = 100)
} catch (e: AqoeException) {
    when (e.status) {
        401 -> { /* invalid key */ }
        429 -> { /* rate limited */ }
        402 -> { /* quota exceeded */ }
    }
}
```

## Injectable HTTP transport

```kotlin
val mock = HttpFunc { method, url, headers, body ->
    Pair(200, """{"probability":0.9375,"engine":"rust_native","computation_ms":1.2}""")
}

val client = AqoeClient(
    baseUrl = "http://localhost:8000",
    apiKey  = "aqoe_test_key",
    http    = mock
)
```

## Testing

```bash
# Native Kotlin/JVM tests
./gradlew test

# Structural validation (requires Python + pytest, no Kotlin needed)
pytest tests/test_aqoe_kotlin.py -v
```
