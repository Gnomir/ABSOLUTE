# AQOE TypeScript SDK

Official TypeScript/JavaScript SDK for the [AQOE Developer API](https://app.realityforge.io/developer).  
O(1) Analytical Amplitude Amplification — no quantum hardware required.

```
npm install aqoe-sdk
```

## Quick start

```typescript
import { AqoeClient } from 'aqoe-sdk';

const client = new AqoeClient({ apiKey: 'aqoe_test_your_key' });

// Core compute
const result = await client.compute(1024, 0.5);
console.log(result.probability);   // 0.9998...
console.log(result.engine);        // "rust_native"
console.log(result.cite());        // APA citation string

// Drug screening
const hits = await client.screen(['CCO', 'CC(=O)O', 'c1ccccc1'], 'ACE2');

// ADMET prediction
const admet = await client.admet('CC(=O)Nc1ccc(O)cc1');

// Industry optimization
const logistics = await client.optimize('{"items":500,"vehicles":12}');
const energy    = await client.optimize('{"grid_nodes":10000}', 'energy');

// Health check (no auth required)
const health = await client.health();
```

## Authentication

Keys starting with `aqoe_` send `Authorization: Bearer <key>`.  
All other keys (enterprise/OEM) send `X-License-Key: <key>`.

```typescript
// Bearer (standard developer key)
const client = new AqoeClient({ apiKey: 'aqoe_live_abc123' });

// X-License-Key (enterprise key)
const enterprise = new AqoeClient({ apiKey: 'ENTERPRISE-XYZ-789' });
```

## Developer key management

```typescript
const key = await client.developer.createKey('my-app', 'free', 'test');
console.log(key.full_key);   // shown once — store it immediately

const keys = await client.developer.listKeys();
await client.developer.revokeKey(key.key_id);

const tiers  = await client.developer.tiers();
const stats  = await client.developer.webhookStats();
const events = await client.developer.webhookEvents(20);
```

## Error handling

```typescript
import {
  AuthenticationError,
  RateLimitError,
  QuotaExceededError,
  InvalidInputError,
  AqoeConnectionError,
} from 'aqoe-sdk';

try {
  const result = await client.compute(4096);
} catch (e) {
  if (e instanceof RateLimitError)   console.log(`retry in ${e.retryAfter}s`);
  if (e instanceof AuthenticationError) console.log('invalid key');
  if (e instanceof QuotaExceededError)  console.log('buy more credits');
}
```

## Custom fetch / testing

```typescript
import { AqoeClient, type FetchFn } from 'aqoe-sdk';

const mockFetch: FetchFn = async (url, init) => new Response(
  JSON.stringify({ probability: 0.99, engine: 'rust_native' }),
  { status: 200 }
);

const client = new AqoeClient({ apiKey: 'test', fetch: mockFetch });
```

## Modules: `optimize()`

| `module` value | Endpoint |
|---|---|
| `"logistics"` (default) | `/api/v1/logistics/route` |
| `"finance"` | `/api/v1/finance/portfolio` |
| `"government"` | `/api/v1/government/budget` |
| `"energy"` | `/api/v1/energy/optimize` |

## Requirements

- Node.js ≥ 18 (native `fetch` required)
- TypeScript ≥ 5.0 (optional — plain JS works too)
- Zero production dependencies

## License

MIT — Author: Mironov Mykhailo Viktorovych  
60 % of all revenue → Come Back Alive Foundation (Ukrainian Armed Forces)
