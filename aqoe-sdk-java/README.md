# AQOE Java SDK v1.0

Java client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

No external runtime dependencies — uses only the Java standard library (`java.net`, `java.util.regex`).
Injectable `HttpTransport` interface for testing and custom HTTP backends.

**Requires Java 11+ · Maven 3.6+ for build**

## Quick start

```java
import com.aqoe.sdk.AqoeClient;

AqoeClient client = AqoeClient.create(
    "https://your-aqoe-instance.com",
    "aqoe_live_your_key"
);

AqoeClient.ComputeResult r = client.compute(1000, 1.0);
System.out.println(r.probability + " " + r.engine);  // 0.9375  rust_native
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
| `compute(int qubits, double target)` | O(1) amplitude computation → `ComputeResult` |
| `screen(List<String> compounds, String protein, int topHits)` | Molecular screening → `ScreenResult` |
| `admet(String smiles)` | ADMET property prediction |
| `optimize(String problemJson, String module)` | Multi-module optimization |
| `health()` | Service health check |
| `credits()` | Credit balance → `CreditsResult` |
| `benchmark()` | Quick benchmark → `BenchmarkResult` |

### Developer API

| Method | Description |
|--------|-------------|
| `developerCreateKey(name, tier, environment)` | Create API key → `DevKeyResult` |
| `developerListKeys()` | List all keys |
| `developerRevokeKey(String keyId)` | Revoke a key (DELETE) |
| `developerKeyUsage(String keyId)` | Usage statistics |
| `developerTiers()` | Available tiers |
| `developerWebhookStats()` | Webhook delivery stats |
| `developerWebhookEvents(int limit)` | Webhook event log |

### Utility

| Method | Description |
|--------|-------------|
| `cite()` | `CiteResult` with APA + BibTeX strings |

## Error handling

All methods throw `AqoeClient.AqoeException` on non-success HTTP status:

```java
try {
    var r = client.compute(100, 1.0);
} catch (AqoeClient.AqoeException e) {
    switch (e.status) {
        case 401 -> // invalid key
        case 429 -> // rate limited
        case 402 -> // quota exceeded
    }
}
```

## Injectable HTTP transport

```java
AqoeClient.HttpTransport mock = (method, url, headers, body) ->
    new AqoeClient.HttpResponse(200, "{\"probability\":0.9375,\"engine\":\"rust_native\"}");

AqoeClient client = new AqoeClient("http://localhost:8000", "aqoe_test_key", mock);
```

## Testing

```bash
# Native JUnit 5 tests
mvn test

# Structural validation (requires Python + pytest, no JDK needed)
pytest tests/test_aqoe_java.py -v
```
