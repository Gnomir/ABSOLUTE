/**
 * @file  aqpu_sdk.c
 * @brief AQPU SDK v1.1 — Implementation (SHA-256, HMAC, PUF, IFF, COLLAPSE)
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET — Not for distribution
 *
 * Compile with:
 *   arm-none-eabi-gcc -O2 -mthumb -mcpu=cortex-m7 -mfpu=fpv5-d16 -mfloat-abi=hard
 *   -DUSE_HAL_DRIVER -DSTM32H743xx aqpu_sdk.c -c -o aqpu_sdk.o
 *
 * No dynamic allocation. No external libraries. No OS dependencies.
 * SHA-256 is a self-contained FIPS 180-4 implementation (~1.5 KB).
 */

#include "aqpu_sdk.h"
#include <string.h>   /* memcpy, memset, memcmp */
#include <stdint.h>

/* ── Global state definitions ───────────────────────────────────────────── */

uint8_t           g_aqpu_puf_seed[AQPU_PUF_SEED_BYTES] = {0};
volatile bool     g_aqpu_puf_ready                      = false;
volatile uint32_t g_aqpu_iff_counter                    = 0u;
volatile uint32_t g_aqpu_collapse_counter               = 0u;

/* ── Software SHA-256 (FIPS 180-4) ─────────────────────────────────────── */

static const uint32_t _K[64] = {
    0x428A2F98UL, 0x71374491UL, 0xB5C0FBCFUL, 0xE9B5DBA5UL,
    0x3956C25BUL, 0x59F111F1UL, 0x923F82A4UL, 0xAB1C5ED5UL,
    0xD807AA98UL, 0x12835B01UL, 0x243185BEUL, 0x550C7DC3UL,
    0x72BE5D74UL, 0x80DEB1FEUL, 0x9BDC06A7UL, 0xC19BF174UL,
    0xE49B69C1UL, 0xEFBE4786UL, 0x0FC19DC6UL, 0x240CA1CCUL,
    0x2DE92C6FUL, 0x4A7484AAUL, 0x5CB0A9DCUL, 0x76F988DAUL,
    0x983E5152UL, 0xA831C66DUL, 0xB00327C8UL, 0xBF597FC7UL,
    0xC6E00BF3UL, 0xD5A79147UL, 0x06CA6351UL, 0x14292967UL,
    0x27B70A85UL, 0x2E1B2138UL, 0x4D2C6DFCUL, 0x53380D13UL,
    0x650A7354UL, 0x766A0ABBUL, 0x81C2C92EUL, 0x92722C85UL,
    0xA2BFE8A1UL, 0xA81A664BUL, 0xC24B8B70UL, 0xC76C51A3UL,
    0xD192E819UL, 0xD6990624UL, 0xF40E3585UL, 0x106AA070UL,
    0x19A4C116UL, 0x1E376C08UL, 0x2748774CUL, 0x34B0BCB5UL,
    0x391C0CB3UL, 0x4ED8AA4AUL, 0x5B9CCA4FUL, 0x682E6FF3UL,
    0x748F82EEUL, 0x78A5636FUL, 0x84C87814UL, 0x8CC70208UL,
    0x90BEFFFAUL, 0xA4506CEBUL, 0xBEF9A3F7UL, 0xC67178F2UL,
};

#define ROTR32(x, n)  (((x) >> (n)) | ((x) << (32u - (n))))
#define CH(x,y,z)     (((x) & (y)) ^ (~(x) & (z)))
#define MAJ(x,y,z)    (((x) & (y)) ^ ((x) & (z)) ^ ((y) & (z)))
#define EP0(x)        (ROTR32(x,2)  ^ ROTR32(x,13) ^ ROTR32(x,22))
#define EP1(x)        (ROTR32(x,6)  ^ ROTR32(x,11) ^ ROTR32(x,25))
#define SIG0(x)       (ROTR32(x,7)  ^ ROTR32(x,18) ^ ((x) >> 3u))
#define SIG1(x)       (ROTR32(x,17) ^ ROTR32(x,19) ^ ((x) >> 10u))

typedef struct {
    uint32_t state[8];
    uint64_t bit_count;
    uint8_t  buf[64];
    uint32_t buf_len;
} _SHA256_Ctx;

static void _sha256_init(_SHA256_Ctx *ctx)
{
    ctx->state[0] = 0x6A09E667UL;
    ctx->state[1] = 0xBB67AE85UL;
    ctx->state[2] = 0x3C6EF372UL;
    ctx->state[3] = 0xA54FF53AUL;
    ctx->state[4] = 0x510E527FUL;
    ctx->state[5] = 0x9B05688CUL;
    ctx->state[6] = 0x1F83D9ABUL;
    ctx->state[7] = 0x5BE0CD19UL;
    ctx->bit_count = 0u;
    ctx->buf_len   = 0u;
}

static void _sha256_block(_SHA256_Ctx *ctx, const uint8_t *data)
{
    uint32_t W[64];
    for (uint32_t i = 0u; i < 16u; i++) {
        W[i] = ((uint32_t)data[i*4u]   << 24u) |
               ((uint32_t)data[i*4u+1u]<< 16u) |
               ((uint32_t)data[i*4u+2u]<<  8u) |
               ((uint32_t)data[i*4u+3u]);
    }
    for (uint32_t i = 16u; i < 64u; i++) {
        W[i] = SIG1(W[i-2u]) + W[i-7u] + SIG0(W[i-15u]) + W[i-16u];
    }

    uint32_t a = ctx->state[0], b = ctx->state[1],
             c = ctx->state[2], d = ctx->state[3],
             e = ctx->state[4], f = ctx->state[5],
             g = ctx->state[6], h = ctx->state[7];

    for (uint32_t i = 0u; i < 64u; i++) {
        uint32_t t1 = h + EP1(e) + CH(e,f,g) + _K[i] + W[i];
        uint32_t t2 = EP0(a) + MAJ(a,b,c);
        h = g; g = f; f = e; e = d + t1;
        d = c; c = b; b = a; a = t1 + t2;
    }

    ctx->state[0] += a; ctx->state[1] += b;
    ctx->state[2] += c; ctx->state[3] += d;
    ctx->state[4] += e; ctx->state[5] += f;
    ctx->state[6] += g; ctx->state[7] += h;
}

static void _sha256_update(_SHA256_Ctx *ctx, const uint8_t *data, uint32_t len)
{
    ctx->bit_count += (uint64_t)len * 8u;
    while (len > 0u) {
        uint32_t room = 64u - ctx->buf_len;
        uint32_t take = (len < room) ? len : room;
        memcpy(ctx->buf + ctx->buf_len, data, take);
        ctx->buf_len += take;
        data += take;
        len  -= take;
        if (ctx->buf_len == 64u) {
            _sha256_block(ctx, ctx->buf);
            ctx->buf_len = 0u;
        }
    }
}

static void _sha256_final(_SHA256_Ctx *ctx, uint8_t out[32])
{
    uint64_t bits = ctx->bit_count;
    uint8_t  pad  = 0x80u;
    _sha256_update(ctx, &pad, 1u);
    pad = 0x00u;
    while (ctx->buf_len != 56u) {
        _sha256_update(ctx, &pad, 1u);
    }
    uint8_t be[8];
    for (int i = 7; i >= 0; i--) {
        be[i] = (uint8_t)(bits & 0xFFu);
        bits >>= 8u;
    }
    _sha256_update(ctx, be, 8u);
    for (uint32_t i = 0u; i < 8u; i++) {
        out[i*4u]   = (uint8_t)(ctx->state[i] >> 24u);
        out[i*4u+1u]= (uint8_t)(ctx->state[i] >> 16u);
        out[i*4u+2u]= (uint8_t)(ctx->state[i] >>  8u);
        out[i*4u+3u]= (uint8_t)(ctx->state[i]);
    }
}

static void _sha256(const uint8_t *data, uint32_t len, uint8_t out[32])
{
    _SHA256_Ctx ctx;
    _sha256_init(&ctx);
    _sha256_update(&ctx, data, len);
    _sha256_final(&ctx, out);
}

/* ── HMAC-SHA256 ─────────────────────────────────────────────────────────── */

static void _hmac_sha256(const uint8_t *key,  uint32_t key_len,
                          const uint8_t *msg,  uint32_t msg_len,
                          uint8_t        out[32])
{
    uint8_t k_pad[64];
    uint8_t inner[32];
    _SHA256_Ctx ctx;

    /* If key longer than block, hash it first */
    if (key_len > 64u) {
        _sha256(key, key_len, k_pad);
        memset(k_pad + 32u, 0, 32u);
    } else {
        memcpy(k_pad, key, key_len);
        memset(k_pad + key_len, 0, 64u - key_len);
    }

    /* Inner: H((K XOR ipad) ‖ msg) */
    _sha256_init(&ctx);
    uint8_t ipad[64];
    for (uint32_t i = 0u; i < 64u; i++) { ipad[i] = k_pad[i] ^ 0x36u; }
    _sha256_update(&ctx, ipad, 64u);
    _sha256_update(&ctx, msg, msg_len);
    _sha256_final(&ctx, inner);

    /* Outer: H((K XOR opad) ‖ inner) */
    _sha256_init(&ctx);
    uint8_t opad[64];
    for (uint32_t i = 0u; i < 64u; i++) { opad[i] = k_pad[i] ^ 0x5Cu; }
    _sha256_update(&ctx, opad, 64u);
    _sha256_update(&ctx, inner, 32u);
    _sha256_final(&ctx, out);
}

/* ── Constant-time compare (HMAC tag verification) ──────────────────────── */

static bool _ct_equal(const uint8_t *a, const uint8_t *b, uint32_t len)
{
    uint8_t diff = 0u;
    for (uint32_t i = 0u; i < len; i++) { diff |= a[i] ^ b[i]; }
    return (diff == 0u);
}

/* ── MED-02 FIX: Atomic counter increment ────────────────────────────────── */

/*
 * On Cortex-M7, `volatile uint32_t` pre-increment (++v) compiles to three
 * instructions: LDR → ADD → STR.  An IRQ firing between LDR and STR causes a
 * lost update: both the ISR and the interrupted context see the same old value,
 * increment independently, and one write is silently discarded.
 *
 * Effect on security: corrupted g_aqpu_iff_counter / g_aqpu_collapse_counter
 * causes subsequent AQPU_VerifyIFFPassport / AQPU_VerifyResponse to return
 * AQPU_SEC_REPLAY / AQPU_VER_HMAC_FAIL on valid responses, or worse — accept
 * a replayed response whose counter matches the corrupted in-memory value.
 *
 * Fix: ARMv7 Load-Exclusive / Store-Exclusive (LDREX/STREX) — hardware-
 * guaranteed atomic RMW.  If an IRQ fires mid-sequence, __STREXW returns 1
 * (exclusive monitor cleared) and we retry.  __DMB() ensures the updated
 * counter is globally visible before the HMAC that binds it is computed.
 *
 * __LDREXW / __STREXW / __DMB are CMSIS intrinsics (cmsis_gcc.h, pulled in
 * via stm32h7xx.h → aqpu_sdk.h on target).  The #else branch covers host and
 * simulation builds where CMSIS is not available; those builds are single-
 * threaded with no IRQ preemption, so plain increment is safe.
 */
#if defined(__ARM_ARCH) && (__ARM_ARCH >= 6)
static uint32_t _atomic_inc(volatile uint32_t *v)
{
    uint32_t val, upd;
    do {
        val = __LDREXW(v);
        upd = val + 1u;
    } while (__STREXW(upd, v) != 0u);
    __DMB();   /* counter visible to HMAC computation that follows */
    return upd;
}
#else
static inline uint32_t _atomic_inc(volatile uint32_t *v)
{
    return ++(*v);   /* host/simulation — no IRQ, plain increment is safe */
}
#endif /* __ARM_ARCH >= 6 */


/* ── DWT nonce helper ────────────────────────────────────────────────────── */

/* Simple nonce from DWT + monotonic counter; replace with TRNG if available */
static void _fill_nonce(uint8_t nonce[16], uint32_t extra)
{
    static uint32_t _nc = 0u;
    uint32_t cyc = 0u;
#if defined(__ARM_ARCH) && defined(DWT)
    cyc = DWT->CYCCNT;
#endif
    uint32_t a = cyc ^ extra ^ (_nc++);
    uint32_t b = a * 0x9E3779B9UL;
    uint32_t c = b ^ (b >> 16u);
    uint32_t d = c * 0x85EBCA77UL;
    for (uint32_t i = 0u; i < 4u; i++) {
        nonce[i]      = (uint8_t)(a >> (i*8u));
        nonce[i+4u]   = (uint8_t)(b >> (i*8u));
        nonce[i+8u]   = (uint8_t)(c >> (i*8u));
        nonce[i+12u]  = (uint8_t)(d >> (i*8u));
    }
}

/* ── PUF capture (function form) ────────────────────────────────────────── */

void AQPU_PUF_CaptureEntropy(const void *sram_base, uint32_t len_bytes)
{
    const volatile uint8_t *src = (const volatile uint8_t *)sram_base;
    uint32_t n = (len_bytes < AQPU_PUF_SEED_BYTES) ? len_bytes : AQPU_PUF_SEED_BYTES;
    for (uint32_t i = 0u; i < n; i++) {
        g_aqpu_puf_seed[i] = src[i];
    }
    g_aqpu_puf_ready = true;
}

/* ── IFF Passport ────────────────────────────────────────────────────────── */

AQPU_Sec_Status_t AQPU_GetIFFPassport(uint32_t mission_id, AQPU_IFF_Passport_t *out)
{
    if (!g_aqpu_puf_ready) { return AQPU_SEC_PUF_MISSING; }
    if (out == (AQPU_IFF_Passport_t *)0) { return AQPU_SEC_ERROR; }

    /* Generate nonce */
    _fill_nonce(out->nonce, mission_id);

    out->mission_id = mission_id;
    out->counter    = _atomic_inc(&g_aqpu_iff_counter);  /* MED-02: atomic RMW */

    /* hash = SHA-256(puf_seed ‖ mission_id_le ‖ nonce) */
    uint8_t buf[AQPU_PUF_SEED_BYTES + 4u + AQPU_NONCE_BYTES];
    memcpy(buf, g_aqpu_puf_seed, AQPU_PUF_SEED_BYTES);
    buf[64u] = (uint8_t)(mission_id);
    buf[65u] = (uint8_t)(mission_id >> 8u);
    buf[66u] = (uint8_t)(mission_id >> 16u);
    buf[67u] = (uint8_t)(mission_id >> 24u);
    memcpy(buf + 68u, out->nonce, AQPU_NONCE_BYTES);
    _sha256(buf, sizeof(buf), out->hash);

    /* hmac = HMAC-SHA256(puf_seed, hash ‖ counter_le) */
    uint8_t hmac_msg[AQPU_HASH_BYTES + 4u];
    memcpy(hmac_msg, out->hash, AQPU_HASH_BYTES);
    hmac_msg[32u] = (uint8_t)(out->counter);
    hmac_msg[33u] = (uint8_t)(out->counter >> 8u);
    hmac_msg[34u] = (uint8_t)(out->counter >> 16u);
    hmac_msg[35u] = (uint8_t)(out->counter >> 24u);
    _hmac_sha256(g_aqpu_puf_seed, AQPU_PUF_SEED_BYTES,
                 hmac_msg, sizeof(hmac_msg), out->hmac);

    return AQPU_SEC_OK;
}

AQPU_Sec_Status_t AQPU_VerifyIFFPassport(const AQPU_IFF_Passport_t *passport,
                                           uint32_t                   expected_mission,
                                           uint32_t                  *last_counter)
{
    if (!g_aqpu_puf_ready)    { return AQPU_SEC_PUF_MISSING; }
    if (!passport || !last_counter) { return AQPU_SEC_ERROR; }

    /* Re-compute HMAC */
    uint8_t hmac_msg[AQPU_HASH_BYTES + 4u];
    memcpy(hmac_msg, passport->hash, AQPU_HASH_BYTES);
    hmac_msg[32u] = (uint8_t)(passport->counter);
    hmac_msg[33u] = (uint8_t)(passport->counter >> 8u);
    hmac_msg[34u] = (uint8_t)(passport->counter >> 16u);
    hmac_msg[35u] = (uint8_t)(passport->counter >> 24u);
    uint8_t expected_hmac[AQPU_HMAC_BYTES];
    _hmac_sha256(g_aqpu_puf_seed, AQPU_PUF_SEED_BYTES,
                 hmac_msg, sizeof(hmac_msg), expected_hmac);

    if (!_ct_equal(passport->hmac, expected_hmac, AQPU_HMAC_BYTES)) {
        return AQPU_SEC_HMAC_FAIL;
    }
    if (passport->mission_id != expected_mission) {
        return AQPU_SEC_MISSION_FAIL;
    }
    if (passport->counter <= *last_counter) {
        return AQPU_SEC_REPLAY;
    }
    *last_counter = passport->counter;
    return AQPU_SEC_OK;
}

/* ── AQPU_COLLAPSE v2 ────────────────────────────────────────────────────── */

AQPU_Ver_Status_t AQPU_ProcessChallenge(const AQPU_Challenge_t *challenge,
                                          AQPU_Response_t        *response)
{
    if (!challenge || !response) { return AQPU_VER_ERROR; }
    if (!g_aqpu_puf_ready)       { return AQPU_VER_PUF_MISSING; }
    if (challenge->version != AQPU_COLLAPSE_VERSION) { return AQPU_VER_BAD_VERSION; }
    if (challenge->N < AQPU_N_MIN || challenge->N > AQPU_N_MAX_CHALLENGE) {
        return AQPU_VER_BAD_N;
    }

    /* Verify challenge HMAC (pre-auth: 16-byte prefix) */
    uint8_t ch_msg[4u + 16u + 4u];  /* N ‖ nonce ‖ mission_id */
    ch_msg[0u] = (uint8_t)(challenge->N);
    ch_msg[1u] = (uint8_t)(challenge->N >> 8u);
    ch_msg[2u] = (uint8_t)(challenge->N >> 16u);
    ch_msg[3u] = (uint8_t)(challenge->N >> 24u);
    memcpy(ch_msg + 4u, challenge->nonce, 16u);
    ch_msg[20u] = (uint8_t)(challenge->mission_id);
    ch_msg[21u] = (uint8_t)(challenge->mission_id >> 8u);
    ch_msg[22u] = (uint8_t)(challenge->mission_id >> 16u);
    ch_msg[23u] = (uint8_t)(challenge->mission_id >> 24u);

    uint8_t ch_hmac_full[32u];
    _hmac_sha256(g_aqpu_puf_seed, AQPU_PUF_SEED_BYTES,
                 ch_msg, sizeof(ch_msg), ch_hmac_full);

    if (!_ct_equal(ch_hmac_full, challenge->hmac_challenge, 16u)) {
        return AQPU_VER_HMAC_FAIL;
    }

    /* Compute probability — measure latency */
    uint32_t t_start = 0u;
#if defined(__ARM_ARCH) && defined(DWT)
    t_start = DWT->CYCCNT;
#endif

    float P = AQPU_EvaluateProbability((uint64_t)challenge->N);

    uint32_t t_end = 0u;
#if defined(__ARM_ARCH) && defined(DWT)
    t_end = DWT->CYCCNT;
#endif
    uint32_t cycles_elapsed = t_end - t_start;  /* wraps safely */
    uint32_t latency_us = 0u;
#if defined(SYSTEM_CLOCK_FREQ)
    latency_us = cycles_elapsed / (SYSTEM_CLOCK_FREQ / 1000000u);
#else
    latency_us = cycles_elapsed / 480u;  /* assume 480 MHz default */
#endif

    if (challenge->max_latency_us > 0u && latency_us > challenge->max_latency_us) {
        return AQPU_VER_LATENCY_FAIL;
    }

    /* Build response */
    response->version    = AQPU_COLLAPSE_VERSION;
    response->N          = challenge->N;
    response->P          = P;
    memcpy(response->nonce, challenge->nonce, 16u);
    response->mission_id = challenge->mission_id;
    response->latency_us = latency_us;
    response->counter    = _atomic_inc(&g_aqpu_collapse_counter);  /* MED-02: atomic RMW */

    /* HMAC = HMAC-SHA256(puf_seed, P_raw ‖ nonce ‖ counter ‖ "AQPU_COLLAPSE_V2") */
    uint8_t  hmac_msg[4u + 16u + 4u + AQPU_COLLAPSE_TAG_LEN];
    memcpy(hmac_msg, &P, 4u);                          /* IEEE 754 float LE */
    memcpy(hmac_msg + 4u, response->nonce, 16u);
    hmac_msg[20u] = (uint8_t)(response->counter);
    hmac_msg[21u] = (uint8_t)(response->counter >> 8u);
    hmac_msg[22u] = (uint8_t)(response->counter >> 16u);
    hmac_msg[23u] = (uint8_t)(response->counter >> 24u);
    memcpy(hmac_msg + 24u, AQPU_COLLAPSE_TAG, AQPU_COLLAPSE_TAG_LEN);

    _hmac_sha256(g_aqpu_puf_seed, AQPU_PUF_SEED_BYTES,
                 hmac_msg, sizeof(hmac_msg), response->hmac_response);

    return AQPU_VER_OK;
}

AQPU_Ver_Status_t AQPU_VerifyResponse(const AQPU_Response_t   *response,
                                        const AQPU_Challenge_t  *challenge,
                                        const uint8_t           *node_puf_seed,
                                        uint32_t                 seed_len,
                                        uint32_t                *last_counter,
                                        float                    p_tolerance)
{
    if (!response || !challenge || !node_puf_seed || !last_counter) {
        return AQPU_VER_ERROR;
    }

    /* Nonce + N must echo challenge */
    if (response->N != challenge->N) { return AQPU_VER_BAD_N; }
    if (memcmp(response->nonce, challenge->nonce, 16u) != 0) {
        return AQPU_VER_NONCE_FAIL;   /* SEC-02: distinct from HMAC fail */
    }

    /* Counter must advance (anti-replay) */
    if (response->counter <= *last_counter) {
        return AQPU_VER_COUNTER_FAIL; /* SEC-02: distinct from HMAC fail */
    }

    /* Latency check */
    if (challenge->max_latency_us > 0u &&
        response->latency_us > challenge->max_latency_us) {
        return AQPU_VER_LATENCY_FAIL;
    }

    /* Recompute HMAC */
    uint8_t hmac_msg[4u + 16u + 4u + AQPU_COLLAPSE_TAG_LEN];
    float   P = response->P;
    memcpy(hmac_msg, &P, 4u);
    memcpy(hmac_msg + 4u, response->nonce, 16u);
    hmac_msg[20u] = (uint8_t)(response->counter);
    hmac_msg[21u] = (uint8_t)(response->counter >> 8u);
    hmac_msg[22u] = (uint8_t)(response->counter >> 16u);
    hmac_msg[23u] = (uint8_t)(response->counter >> 24u);
    memcpy(hmac_msg + 24u, AQPU_COLLAPSE_TAG, AQPU_COLLAPSE_TAG_LEN);

    uint8_t expected_hmac[32u];
    uint32_t key_len = (seed_len < AQPU_PUF_SEED_BYTES) ? seed_len : AQPU_PUF_SEED_BYTES;
    _hmac_sha256(node_puf_seed, key_len,
                 hmac_msg, sizeof(hmac_msg), expected_hmac);

    if (!_ct_equal(response->hmac_response, expected_hmac, 32u)) {
        return AQPU_VER_HMAC_FAIL;
    }

    /* Mathematical correctness check */
    float P_expected = AQPU_EvaluateProbability((uint64_t)response->N);
    float diff = response->P - P_expected;
    if (diff < 0.0f) { diff = -diff; }
    if (diff > p_tolerance) { return AQPU_VER_BAD_N; }

    *last_counter = response->counter;
    return AQPU_VER_OK;
}

void AQPU_BuildChallenge(AQPU_Challenge_t *out,
                          uint32_t          N,
                          uint32_t          mission_id,
                          const uint8_t    *puf_key,
                          uint32_t          key_len,
                          uint32_t          timestamp,
                          uint32_t          max_lat_us)
{
    if (!out || !puf_key) { return; }
    out->version       = AQPU_COLLAPSE_VERSION;
    out->N             = N;
    out->mission_id    = mission_id;
    out->timestamp     = timestamp;
    out->max_latency_us = (max_lat_us > 0u) ? max_lat_us : AQPU_LATENCY_BUDGET_US;

    _fill_nonce(out->nonce, N ^ mission_id);

    /* hmac_challenge = first 16 bytes of HMAC(puf_key, N‖nonce‖mission_id) */
    uint8_t ch_msg[4u + 16u + 4u];
    ch_msg[0u] = (uint8_t)(N);
    ch_msg[1u] = (uint8_t)(N >> 8u);
    ch_msg[2u] = (uint8_t)(N >> 16u);
    ch_msg[3u] = (uint8_t)(N >> 24u);
    memcpy(ch_msg + 4u, out->nonce, 16u);
    ch_msg[20u] = (uint8_t)(mission_id);
    ch_msg[21u] = (uint8_t)(mission_id >> 8u);
    ch_msg[22u] = (uint8_t)(mission_id >> 16u);
    ch_msg[23u] = (uint8_t)(mission_id >> 24u);

    uint8_t full_hmac[32u];
    uint32_t kl = (key_len < AQPU_PUF_SEED_BYTES) ? key_len : AQPU_PUF_SEED_BYTES;
    _hmac_sha256(puf_key, kl, ch_msg, sizeof(ch_msg), full_hmac);
    memcpy(out->hmac_challenge, full_hmac, 16u);
}
