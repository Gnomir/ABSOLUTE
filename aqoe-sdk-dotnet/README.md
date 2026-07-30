# AQOE .NET SDK v1.0

C# client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

No external runtime dependencies — uses only `System.Net.Http` and `System.Text.RegularExpressions`.
Injectable `HttpFunc` delegate for testing and custom HTTP backends.

**Requires .NET 8+**

## Quick start

```csharp
using Aqoe.Sdk;

var client = new AqoeClient(
    "https://your-aqoe-instance.com",
    "aqoe_live_your_key"
);

var r = client.Compute(1000, 1.0);
Console.WriteLine($"{r.Probability} {r.Engine}");  // 0.9375  rust_native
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
| `Compute(int qubits, double target)` | O(1) amplitude computation → `ComputeResult` |
| `Screen(IEnumerable<string> compounds, string protein, int topHits)` | Molecular screening → `ScreenResult` |
| `Admet(string smiles)` | ADMET property prediction |
| `Optimize(string problemJson, string module)` | Multi-module optimization |
| `Health()` | Service health check |
| `Credits()` | Credit balance → `CreditsResult` |
| `Benchmark()` | Quick benchmark → `BenchmarkResult` |

### Developer API

| Method | Description |
|--------|-------------|
| `DeveloperCreateKey(name, tier, environment)` | Create API key → `DevKeyResult` |
| `DeveloperListKeys()` | List all keys |
| `DeveloperRevokeKey(string keyId)` | Revoke a key (DELETE) |
| `DeveloperKeyUsage(string keyId)` | Usage statistics |
| `DeveloperTiers()` | Available tiers |
| `DeveloperWebhookStats()` | Webhook delivery stats |
| `DeveloperWebhookEvents(int limit)` | Webhook event log |

### Utility

| Method | Description |
|--------|-------------|
| `Cite()` | `CiteResult` with `Apa` and `Bibtex` citation strings |

## Error handling

All methods throw `AqoeClient.AqoeException` on non-success HTTP status:

```csharp
try
{
    var r = client.Compute(100, 1.0);
}
catch (AqoeClient.AqoeException ex)
{
    Console.WriteLine(ex.Status); // 401, 429, 402, etc.
}
```

## Injectable HTTP transport

```csharp
AqoeClient.HttpFunc mock = (method, url, headers, body) =>
    new AqoeClient.HttpResponse(200,
        "{\"probability\":0.9375,\"engine\":\"rust_native\",\"computation_ms\":1.2}");

var client = new AqoeClient("http://localhost:8000", "aqoe_test_key", mock);
```

## Testing

```bash
# Native xUnit tests
dotnet test test/AqoeTests.csproj

# Structural validation (requires Python + pytest, no .NET needed)
pytest tests/test_aqoe_dotnet.py -v
```
