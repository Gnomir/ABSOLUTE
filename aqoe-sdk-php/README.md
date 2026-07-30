# AQOE PHP SDK v1.0

PHP client for the **AQOE API** (A.B.S.O.L.U.T.E. Quantum Optimization Engine).

No external runtime dependencies — uses only `ext-curl` (standard PHP extension).
Injectable callable for testing and custom HTTP backends.

**Requires PHP 8.1+ · Composer**

## Quick start

```php
use Aqoe\Sdk\AqoeClient;

$client = new AqoeClient(
    baseUrl: 'https://your-aqoe-instance.com',
    apiKey:  'aqoe_live_your_key',
);

$r = $client->compute(qubits: 1000);
echo "{$r->probability}  {$r->engine}";   // 0.9375  rust_native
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
| `compute(int $qubits, float $target)` | O(1) amplitude computation → `ComputeResult` |
| `screen(array $compounds, string $targetProtein, int $topHits)` | Molecular screening → `ScreenResult` |
| `admet(string $smiles)` | ADMET property prediction |
| `optimize(string $problemJson, string $module)` | Multi-module optimization |
| `health()` | Service health check |
| `credits()` | Credit balance → `CreditsResult` |
| `benchmark()` | Quick benchmark → `BenchmarkResult` |

### Developer API

| Method | Description |
|--------|-------------|
| `developerCreateKey(string $name, string $tier, string $environment)` | Create API key → `DevKeyResult` |
| `developerListKeys()` | List all keys |
| `developerRevokeKey(string $keyId)` | Revoke a key (DELETE) |
| `developerKeyUsage(string $keyId)` | Usage statistics |
| `developerTiers()` | Available tiers |
| `developerWebhookStats()` | Webhook delivery stats |
| `developerWebhookEvents(int $limit)` | Webhook event log |

### Utility

| Method | Description |
|--------|-------------|
| `cite()` | `CiteResult` with `apa` and `bibtex` citation strings |

## Error handling

All methods throw `AqoeException` on non-success HTTP status:

```php
try {
    $r = $client->compute(qubits: 100);
} catch (\Aqoe\Sdk\AqoeException $e) {
    match ($e->status) {
        401 => /* invalid key */,
        429 => /* rate limited */,
        402 => /* quota exceeded */,
        default => /* other error */,
    };
}
```

## Injectable HTTP transport

```php
$mock = static function (string $method, string $url, array $headers, string $body): array {
    return [200, '{"probability":0.9375,"engine":"rust_native","computation_ms":1.2}'];
};

$client = new AqoeClient(
    baseUrl: 'http://localhost:8000',
    apiKey:  'aqoe_test_key',
    http:    $mock,
);
```

## Testing

```bash
# Native PHPUnit tests
composer install
./vendor/bin/phpunit test/

# Structural validation (requires Python + pytest, no PHP needed)
pytest tests/test_aqoe_php.py -v
```
