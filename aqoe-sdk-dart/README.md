# AQOE Dart SDK v1.0

Dart client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

No external runtime dependencies — uses only `dart:io` and `dart:convert`.
Injectable `HttpFunc` typedef for testing and custom HTTP backends.

**Requires Dart 3.0+ · Flutter compatible**

## Quick start

```dart
import 'package:aqoe_sdk/aqoe_client.dart';

final client = AqoeClient(
  baseUrl: 'https://your-aqoe-instance.com',
  apiKey:  'aqoe_live_your_key',
);

final r = await client.compute(1000);
print('${r.probability}  ${r.engine}');   // 0.9375  rust_native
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
| `compute(int qubits, {double target})` | O(1) amplitude computation → `ComputeResult` |
| `screen(List<String> compounds, String targetProtein, {int topHits})` | Molecular screening → `ScreenResult` |
| `admet(String smiles)` | ADMET property prediction |
| `optimize(String problemJson, {String module})` | Multi-module optimization |
| `health()` | Service health check |
| `credits()` | Credit balance → `CreditsResult` |
| `benchmark()` | Quick benchmark → `BenchmarkResult` |

### Developer API

| Method | Description |
|--------|-------------|
| `developerCreateKey(String name, {String tier, String environment})` | Create API key → `DevKeyResult` |
| `developerListKeys()` | List all keys |
| `developerRevokeKey(String keyId)` | Revoke a key (DELETE) |
| `developerKeyUsage(String keyId)` | Usage statistics |
| `developerTiers()` | Available tiers |
| `developerWebhookStats()` | Webhook delivery stats |
| `developerWebhookEvents({int limit})` | Webhook event log |

### Utility

| Method | Description |
|--------|-------------|
| `cite()` | `CiteResult` with `apa` and `bibtex` citation strings (synchronous) |

## Error handling

All async methods throw `AqoeException` on non-success HTTP status:

```dart
try {
  final r = await client.compute(100);
} on AqoeException catch (e) {
  switch (e.status) {
    case 401: break; // invalid key
    case 429: break; // rate limited
    case 402: break; // quota exceeded
  }
}
```

## Injectable HTTP transport

```dart
Future<(int, String)> mockHttp(
    String method, String url, Map<String, String> headers, String body) async {
  return (200, '{"probability":0.9375,"engine":"rust_native","computation_ms":1.2}');
}

final client = AqoeClient(
  baseUrl: 'http://localhost:8000',
  apiKey:  'aqoe_test_key',
  http:    mockHttp,
);
```

## Testing

```bash
# Native Dart tests
dart test

# Structural validation (requires Python + pytest, no Dart needed)
pytest tests/test_aqoe_dart.py -v
```
