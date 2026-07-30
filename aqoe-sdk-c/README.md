# aqoe-sdk-c

Official C99 SDK for the [AQOE Developer API](https://app.realityforge.io/developer).  
O(1) Analytical Amplitude Amplification — no quantum hardware required.  
Zero heap allocation — all results live on the stack.

## Files

```
aqoe.h          Public API header — include this in your project
aqoe.c          Implementation — compile alongside your code
```

## Quick start

```c
#include "aqoe.h"
#include <curl/curl.h>   /* or any HTTP lib — see "HTTP callback" below */

/* Compile: gcc main.c aqoe.c -lcurl -lm -o main */

static aqoe_http_response_t my_http(
    const char *method, const char *url,
    const char **hkeys, const char **hvals, int nhdr,
    const char *body, void *userdata
) {
    /* wire up libcurl/libhttp/etc. here */
}

int main(void) {
    aqoe_client_t c = {0};
    c.api_key  = "aqoe_test_your_key";
    c.http_fn  = my_http;

    /* Core compute */
    aqoe_result_t r = aqoe_compute(&c, 1024, 0.5);
    if (r.error == AQOE_OK)
        printf("P = %.6f  engine = %s\n", r.probability, r.engine);

    /* Drug screening */
    const char *cpds[] = {"CCO", "CC(=O)O", "c1ccccc1"};
    aqoe_result_t s = aqoe_screen(&c, cpds, 3, "ACE2", 50);

    /* ADMET */
    aqoe_result_t a = aqoe_admet(&c, "CC(=O)Nc1ccc(O)cc1");

    /* Industry optimization */
    aqoe_result_t lo = aqoe_optimize(&c, "{\"items\":500}", NULL);       /* logistics */
    aqoe_result_t en = aqoe_optimize(&c, "{\"grid\":10000}", "energy");

    /* Health check (no auth required) */
    aqoe_result_t h = aqoe_health(&c);

    /* Citation */
    char cite[512];
    aqoe_cite(&r, cite, sizeof(cite));
    puts(cite);

    return 0;
}
```

## Authentication

Keys starting with `aqoe_` send `Authorization: Bearer <key>`.  
All other keys (enterprise/OEM) send `X-License-Key: <key>`.

```c
c.api_key = "aqoe_live_abc123";      /* → Authorization: Bearer ... */
c.api_key = "ENTERPRISE-XYZ-789";   /* → X-License-Key: ...        */
```

## HTTP callback

The SDK makes **no** network calls itself.  You provide an `aqoe_http_fn_t`:

```c
typedef aqoe_http_response_t (*aqoe_http_fn_t)(
    const char *method,          /* "GET" / "POST" / "DELETE" */
    const char *url,             /* full URL */
    const char **header_keys,    /* parallel arrays of header names... */
    const char **header_values,  /* ...and values */
    int         header_count,
    const char *body,            /* JSON body (may be NULL for GET/DELETE) */
    void       *userdata         /* c.http_userdata — any pointer you want */
);
```

Return `resp.status = 0` to signal a connection error.

## Error codes

| Code | Meaning |
|---|---|
| `AQOE_OK` | Success |
| `AQOE_ERR_AUTH` | 401 — invalid key |
| `AQOE_ERR_RATE_LIMIT` | 429 — too many requests (`r.retry_after` seconds) |
| `AQOE_ERR_QUOTA` | 402 — credit balance exhausted |
| `AQOE_ERR_CONNECTION` | Network error (status == 0) |
| `AQOE_ERR_INPUT` | Bad arguments (empty array, blank SMILES, etc.) |
| `AQOE_ERR_API` | Other 4xx/5xx from the server |

## Developer key management

```c
/* Create key */
aqoe_result_t k = aqoe_developer_create_key(&c, "my-app", "free", "test");
/* full_key is in k.raw_json — parse it and store immediately */

/* List, revoke, usage */
aqoe_result_t list  = aqoe_developer_list_keys(&c);
aqoe_result_t usage = aqoe_developer_key_usage(&c, "k_abc123");
aqoe_developer_revoke_key(&c, "k_abc123");

/* Tiers and webhooks */
aqoe_developer_tiers(&c);
aqoe_developer_webhook_stats(&c);
aqoe_developer_webhook_events(&c, 20);
```

## Modules: `aqoe_optimize()`

| `module` | Endpoint |
|---|---|
| `NULL` / `"logistics"` | `/api/v1/logistics/route` |
| `"finance"` | `/api/v1/finance/portfolio` |
| `"government"` | `/api/v1/government/budget` |
| `"energy"` | `/api/v1/energy/optimize` |

## Building the tests

```bash
make test
# gcc -Wall -Wextra -std=c99 tests/test_aqoe.c aqoe.c -o tests/test_aqoe.exe -lm
# 39 assertions, 20 tests — all passing
```

The test suite uses a mock HTTP callback — no real network required.

## Requirements

- C99-compliant compiler (gcc, clang, MSVC)
- `-lm` for `<math.h>` (used in tests only)
- No other dependencies — the SDK itself is just two files

## License

MIT — Author: Mironov Mykhailo Viktorovych  
60 % of all revenue → Come Back Alive Foundation (Ukrainian Armed Forces)
