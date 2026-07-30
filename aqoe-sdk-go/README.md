# AQOE Go SDK v1.0

Go client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

No external dependencies — uses only the Go standard library (`encoding/json`, `net/http`).
Injectable `HTTPFunc` transport for testing and custom runtimes.

**Requires Go 1.21+**

## Quick start

```go
import "aqoe"

client := aqoe.New("https://your-aqoe-instance.com", "aqoe_live_your_key")

r, err := client.Compute(1000, 1.0)
if err != nil {
    log.Fatal(err)
}
fmt.Println(r.Probability, r.Engine)   // 0.9375  rust_native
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
| `Compute(qubits int, target float64) (*ComputeResult, error)` | O(1) amplitude computation |
| `Screen(compounds []string, protein string, topHits int) (*ScreenResult, error)` | Molecular screening |
| `Admet(smiles string) error` | ADMET property prediction |
| `Optimize(problemJSON, module string) error` | Multi-module optimization |
| `Health() error` | Service health check |
| `Credits() (*CreditsResult, error)` | Credit balance |
| `Benchmark() (*BenchmarkResult, error)` | Quick throughput benchmark |

### Developer API

| Method | Description |
|--------|-------------|
| `DeveloperCreateKey(name, tier, environment string) (*DevKeyResult, error)` | Create API key |
| `DeveloperListKeys() error` | List all keys |
| `DeveloperRevokeKey(keyID string) error` | Revoke a key (DELETE) |
| `DeveloperKeyUsage(keyID string) error` | Usage statistics |
| `DeveloperTiers() error` | Available tiers |
| `DeveloperWebhookStats() error` | Webhook delivery stats |
| `DeveloperWebhookEvents(limit int) error` | Webhook event log |

### Utility

| Method | Description |
|--------|-------------|
| `Cite() CiteResult` | APA + BibTeX citation |

## Error handling

Non-200 responses return `*AqoeError` with a `Status` field:

```go
r, err := client.Compute(100, 1.0)
if err != nil {
    var ae *aqoe.AqoeError
    if errors.As(err, &ae) {
        switch ae.Status {
        case 401: // invalid key
        case 429: // rate limited
        case 402: // quota exceeded
        }
    }
}
```

## Injectable HTTP transport

```go
fn := func(method, url string, headers map[string]string, body string) (int, string, error) {
    // custom implementation
    return 200, `{"probability":0.9375}`, nil
}
client := aqoe.NewWithTransport("http://localhost:8000", "aqoe_test_key", fn)
```

## Testing

```bash
# Native Go tests
go test ./...

# Structural validation (requires Python + pytest, no Go needed)
pytest tests/test_aqoe_go.py -v
```
