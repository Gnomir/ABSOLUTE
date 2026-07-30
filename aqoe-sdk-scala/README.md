# AQOE Scala SDK v1.0

Scala client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

No external dependencies — uses only `java.net.HttpURLConnection` and Scala stdlib.
Injectable `HttpFunc` type alias for testing and custom HTTP backends.

**Requires Scala 2.13+ · sbt 1.9+**

## Quick start

```scala
import com.aqoe.sdk.AqoeClient

val client = new AqoeClient(
  baseUrl = "https://your-aqoe-instance.com",
  apiKey  = "aqoe_live_your_key"
)

val r = client.compute(qubits = 1000)
println(s"${r.probability}  ${r.engine}")   // 0.9375  rust_native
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

```scala
try {
  val r = client.compute(qubits = 100)
} catch {
  case e: AqoeException => e.status match {
    case 401 => // invalid key
    case 429 => // rate limited
    case 402 => // quota exceeded
    case _   =>
  }
}
```

## Injectable HTTP transport

```scala
val mock: AqoeClient.HttpFunc = (method, url, headers, body) =>
  (200, """{"probability":0.9375,"engine":"rust_native","computation_ms":1.2}""")

val client = new AqoeClient(
  baseUrl = "http://localhost:8000",
  apiKey  = "aqoe_test_key",
  http    = mock
)
```

## Testing

```bash
# Native ScalaTest tests
sbt test

# Structural validation (requires Python + pytest, no Scala needed)
pytest tests/test_aqoe_scala.py -v
```
