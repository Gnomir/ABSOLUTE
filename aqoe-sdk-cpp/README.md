# aqoe-sdk-cpp

Official C++17 SDK for the [AQOE Developer API](https://app.realityforge.io/developer).  
O(1) Analytical Amplitude Amplification — no quantum hardware required.  
Header-only (`aqoe.hpp`) — zero build steps, zero runtime dependencies.

## Integration

Copy `aqoe.hpp` into your project and `#include` it:

```cpp
#include "aqoe.hpp"
```

Compile with `-std=c++17`. No libraries to link.

## Quick start

```cpp
#include "aqoe.hpp"
#include <curl/curl.h>   // or any HTTP lib — see "HTTP callback" below

aqoe::HttpFn make_curl_http();   // your implementation

int main() {
    aqoe::AqoeClient client{{
        .api_key  = "aqoe_test_your_key",
        .http_fn  = make_curl_http(),
    }};

    // Core compute
    auto r = client.compute(1024, 0.5);
    printf("P = %.6f  engine = %s\n", r.probability(), r.engine().c_str());
    printf("%s\n", r.cite().c_str());   // APA citation

    // Drug screening
    auto hits = client.screen({"CCO", "CC(=O)O", "c1ccccc1"}, "ACE2");

    // ADMET
    auto admet = client.admet("CC(=O)Nc1ccc(O)cc1");

    // Industry optimization
    auto route  = client.optimize(R"({"items":500})", "logistics");
    auto energy = client.optimize(R"({"grid":10000})", "energy");

    // Health check (no auth)
    auto health = client.health();
}
```

## Authentication

Keys starting with `aqoe_` send `Authorization: Bearer <key>`.  
All other keys (enterprise/OEM) send `X-License-Key: <key>`.

```cpp
// Bearer (standard developer key)
aqoe::AqoeClient c{{ .api_key = "aqoe_live_abc123", .http_fn = http }};

// X-License-Key (enterprise key)
aqoe::AqoeClient c{{ .api_key = "ENTERPRISE-XYZ-789", .http_fn = http }};
```

## HTTP callback

The SDK makes no network calls itself. You provide an `aqoe::HttpFn`:

```cpp
using HttpFn = std::function<HttpResponse(const HttpRequest&)>;
```

`HttpRequest` has `method`, `url`, `headers` (vector of key-value pairs), `body`.  
Return `resp.status = 0` to signal a connection error.

## Error handling

All errors derive from `aqoe::AqoeError` (itself a `std::runtime_error`):

```cpp
try {
    auto r = client.compute(4096);
} catch (const aqoe::RateLimitError& e) {
    printf("retry in %ds\n", e.retry_after);
} catch (const aqoe::AuthError& e)        { /* 401 */ }
  catch (const aqoe::QuotaError& e)       { /* 402 */ }
  catch (const aqoe::InputError& e)       { /* bad args */ }
  catch (const aqoe::ConnectionError& e)  { /* network */ }
  catch (const aqoe::ApiError& e)         { /* other HTTP error, e.status */ }
```

## Custom HTTP / testing

```cpp
aqoe::AqoeClient client{{
    .api_key = "test",
    .base_url = "http://localhost:8080",
    .http_fn = [](const aqoe::HttpRequest& req) -> aqoe::HttpResponse {
        // libcurl, Boost.Beast, cpp-httplib, custom mock...
        return {200, 0, R"({"probability":0.99,"engine":"rust_native"})"};
    },
}};
```

## Developer key management

```cpp
auto key    = client.developer.create_key("my-app", "free", "test");
// full_key in key.raw() — parse JSON and store immediately

auto list   = client.developer.list_keys();
auto usage  = client.developer.key_usage("k_abc123");
client.developer.revoke_key("k_abc123");

auto tiers  = client.developer.tiers();
auto stats  = client.developer.webhook_stats();
auto events = client.developer.webhook_events(20);
```

## Modules: `optimize()`

| `module_name` | Endpoint |
|---|---|
| `""` / `"logistics"` | `/api/v1/logistics/route` |
| `"finance"` | `/api/v1/finance/portfolio` |
| `"government"` | `/api/v1/government/budget` |
| `"energy"` | `/api/v1/energy/optimize` |

## Building the tests

```bash
g++ -Wall -Wextra -std=c++17 tests/test_aqoe.cpp -o tests/test_aqoe.exe
./tests/test_aqoe.exe
# 33 assertions, 20 tests — all passing
```

The test suite uses a mock `HttpFn` — no real network required.

## Requirements

- C++17 compiler (GCC ≥ 7, Clang ≥ 5, MSVC ≥ 2017)
- No external dependencies — just include `aqoe.hpp`

## Architecture

`AqoeClient` and `DeveloperKeysModule` share a `std::shared_ptr<detail::Transport>` so both call the same injected `HttpFn` without any `this`-capture issues. Moving or copying an `AqoeClient` is safe — the shared transport keeps working correctly.

## License

MIT — Author: Mironov Mykhailo Viktorovych  
60 % of all revenue → Come Back Alive Foundation (Ukrainian Armed Forces)
