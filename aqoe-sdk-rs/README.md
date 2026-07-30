# aqoe-sdk-rs

Official Rust SDK for the [AQOE Developer API](https://app.realityforge.io/developer).  
O(1) Analytical Amplitude Amplification — no quantum hardware required.

```toml
[dependencies]
aqoe = { path = "aqoe-sdk-rs" }   # local
# or once published:
# aqoe = "1"
```

## Quick start

```rust
use aqoe::{AqoeClient, AqoeClientOptions, UreqClient};
use std::sync::Arc;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let http = Arc::new(UreqClient::default());
    let client = AqoeClient::new(AqoeClientOptions {
        api_key:  "aqoe_test_your_key".into(),
        base_url: None,
        http:     Some(http),
    });

    // Core compute
    let result = client.compute(1024, Some(0.5))?;
    println!("{:.6}", result.probability());   // 0.999847
    println!("{}", result.engine());           // rust_native
    println!("{}", result.cite());             // APA citation

    // Drug screening
    let hits = client.screen(&["CCO", "CC(=O)O"], None, 0)?;

    // ADMET
    let admet = client.admet("CC(=O)Nc1ccc(O)cc1")?;

    // Industry
    let route  = client.optimize(r#"{"items":500}"#, None)?;
    let energy = client.optimize(r#"{"grid":10000}"#, Some("energy"))?;

    // Health (no auth required)
    let health = client.health()?;

    Ok(())
}
```

## Authentication

Keys starting with `aqoe_` send `Authorization: Bearer <key>`.  
All other keys (enterprise/OEM) send `X-License-Key: <key>`.

```rust
// Bearer (standard developer key)
let client = AqoeClient::new(AqoeClientOptions {
    api_key: "aqoe_live_abc123".into(), ..Default::default()
});

// X-License-Key (enterprise key)
let client = AqoeClient::new(AqoeClientOptions {
    api_key: "ENTERPRISE-XYZ-789".into(), ..Default::default()
});
```

## Developer key management

```rust
let key = client.developer.create_key("my-app", None, None)?;
println!("{}", key["full_key"]);   // shown once — store it immediately

let keys  = client.developer.list_keys()?;
let usage = client.developer.key_usage("k_abc123")?;
client.developer.revoke_key("k_abc123")?;

let tiers  = client.developer.tiers()?;
let stats  = client.developer.webhook_stats()?;
let events = client.developer.webhook_events(20)?;
```

## Error handling

```rust
use aqoe::AqoeError;

match client.compute(4096, None) {
    Err(AqoeError::RateLimit { retry_after }) =>
        println!("retry in {}s", retry_after),
    Err(AqoeError::Auth)        => println!("invalid key"),
    Err(AqoeError::Quota)       => println!("buy more credits"),
    Err(AqoeError::Input(msg))  => println!("bad input: {}", msg),
    Err(AqoeError::Connection(msg)) => println!("network: {}", msg),
    Ok(r) => println!("{:.6}", r.probability()),
}
```

## Custom HTTP client / testing

```rust
use aqoe::{HttpClient, HttpRequest, HttpResponse};

struct MockClient;
impl HttpClient for MockClient {
    fn execute(&self, _req: HttpRequest) -> Result<HttpResponse, String> {
        Ok(HttpResponse {
            status: 200,
            retry_after: None,
            body: r#"{"probability":0.99,"engine":"rust_native"}"#.into(),
        })
    }
}

let client = AqoeClient::new(AqoeClientOptions {
    api_key: "test".into(),
    http:    Some(Arc::new(MockClient)),
    ..Default::default()
});
```

## Modules: `optimize()`

| `module` | Endpoint |
|---|---|
| `None` / `"logistics"` | `/api/v1/logistics/route` |
| `"finance"` | `/api/v1/finance/portfolio` |
| `"government"` | `/api/v1/government/budget` |
| `"energy"` | `/api/v1/energy/optimize` |

## Requirements

- Rust 2021 edition (rustc ≥ 1.65)
- Dependencies: `serde_json = "1"`, `ureq = "2"` (HTTP transport only)

## Testing

```bash
cargo test
# 32 tests: 18 client + 14 developer — all passing
```

## License

MIT — Author: Mironov Mykhailo Viktorovych  
60 % of all revenue → Come Back Alive Foundation (Ukrainian Armed Forces)
