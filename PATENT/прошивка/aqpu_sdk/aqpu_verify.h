/**
 * @file  aqpu_verify.h
 * @brief AQPU SDK v1.1 — AQPU_COLLAPSE challenge-response verification protocol
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET — Not for distribution
 *
 * AQPU_COLLAPSE v2 — firmware-side challenge handler:
 *
 * Challenge (from verifier, 52 bytes):
 *   [4 B]  version       = 0x00000002
 *   [4 B]  N             — qubit dimensionality [4..1023]
 *   [16 B] nonce         — 128-bit random (anti-replay)
 *   [4 B]  mission_id    — binds response to one mission
 *   [4 B]  timestamp     — verifier Unix time (anti-replay window check)
 *   [4 B]  max_latency_us — firmware must respond within this window
 *   [16 B] hmac_challenge — HMAC-SHA256(puf_key, N‖nonce‖mission_id)[0:16]
 *
 * Response (from AQPU node, 72 bytes):
 *   [4 B]  version       = 0x00000002
 *   [4 B]  N             — echo of challenge N
 *   [4 B]  P_raw         — IEEE 754 float32 of AQPU_EvaluateProbability(N)
 *   [16 B] nonce         — echo of challenge nonce
 *   [4 B]  mission_id    — echo
 *   [4 B]  latency_us    — measured computation latency
 *   [4 B]  counter       — monotonic OTP anti-replay
 *   [32 B] hmac_response — HMAC-SHA256(puf_seed, P_raw‖nonce‖counter‖"AQPU_COLLAPSE_V2")
 *
 * Security guarantees:
 *   1. HMAC challenge pre-auth: only nodes knowing puf_key can accept
 *   2. HMAC response: proves computation ran on authentic hardware
 *   3. Monotonic counter: replay within same session is detected
 *   4. Latency bound: software emulation on slow MCU is caught by max_latency_us
 *   5. PUF-seeded HMAC key: cloned chip has different seed → HMAC mismatch
 *
 * Flash: ~512 B (declarations only — implementations in aqpu_sdk.c)
 * SRAM:  sizeof(AQPU_Challenge_t) + sizeof(AQPU_Response_t) = 124 bytes
 */

#ifndef AQPU_VERIFY_H
#define AQPU_VERIFY_H

#include <stdint.h>
#include <stdbool.h>
#include "aqpu_security.h"  /* AQPU_Sec_Status_t, g_aqpu_puf_seed, g_aqpu_puf_ready */
#include "aqpu_core.h"      /* AQPU_EvaluateProbability */

#ifdef __cplusplus
extern "C" {
#endif

/* ── Protocol constants ──────────────────────────────────────────────────── */
#define AQPU_COLLAPSE_VERSION       2u
#define AQPU_COLLAPSE_TAG           "AQPU_COLLAPSE_V2"
#define AQPU_COLLAPSE_TAG_LEN       16u

#define AQPU_N_MIN                  4u     /*!< Minimum valid N             */
#define AQPU_N_MAX_CHALLENGE        1023u  /*!< Maximum N in challenge      */
#define AQPU_LATENCY_BUDGET_US      500u   /*!< Default: 500 µs deadline    */

/* ── Wire structures ─────────────────────────────────────────────────────── */

/**
 * AQPU_Challenge_t — 52-byte challenge received from verifier.
 * Packed: transmit/receive as raw bytes over UART/SPI.
 */
typedef struct __attribute__((packed)) {
    uint32_t version;          /*!< Must equal AQPU_COLLAPSE_VERSION (2)    */
    uint32_t N;                /*!< Qubit dimensionality to evaluate        */
    uint8_t  nonce[16];        /*!< 128-bit random nonce from verifier      */
    uint32_t mission_id;       /*!< Mission binding                         */
    uint32_t timestamp;        /*!< Verifier Unix time (seconds)            */
    uint32_t max_latency_us;   /*!< Response deadline [µs]                  */
    uint8_t  hmac_challenge[16]; /*!< First 16 bytes of challenge HMAC     */
} AQPU_Challenge_t;            /* sizeof = 52 bytes */

/**
 * AQPU_Response_t — 72-byte response sent back to verifier.
 */
typedef struct __attribute__((packed)) {
    uint32_t version;          /*!< AQPU_COLLAPSE_VERSION                   */
    uint32_t N;                /*!< Echo of challenge N                     */
    float    P;                /*!< AQPU_EvaluateProbability(N)             */
    uint8_t  nonce[16];        /*!< Echo of challenge nonce                 */
    uint32_t mission_id;       /*!< Echo of challenge mission_id            */
    uint32_t latency_us;       /*!< Measured computation time [µs]          */
    uint32_t counter;          /*!< Monotonic counter (anti-replay)         */
    uint8_t  hmac_response[32]; /*!< HMAC-SHA256(puf_seed, payload)        */
} AQPU_Response_t;             /* sizeof = 72 bytes */

/** Verification status codes (extended from AQPU_Sec_Status_t) */
typedef enum {
    AQPU_VER_OK            = 0,  /*!< Response generated successfully       */
    AQPU_VER_PUF_MISSING   = 1,  /*!< PUF not captured                     */
    AQPU_VER_BAD_VERSION   = 2,  /*!< Challenge version != 2               */
    AQPU_VER_BAD_N         = 3,  /*!< N out of range [4..1023]             */
    AQPU_VER_HMAC_FAIL     = 4,  /*!< Response HMAC (puf_seed) mismatch    */
    AQPU_VER_LATENCY_FAIL  = 5,  /*!< Computation exceeded deadline        */
    AQPU_VER_ERROR         = 6,  /*!< Null pointer or internal error       */
    AQPU_VER_NONCE_FAIL    = 7,  /*!< Nonce echo mismatch in response      */
    AQPU_VER_COUNTER_FAIL  = 8,  /*!< Counter replay: response->counter
                                      <= *last_counter                      */
} AQPU_Ver_Status_t;

/* ── Global collapse counter (defined in aqpu_sdk.c) ─────────────────────── */

/** Monotonic counter — increments on every ProcessChallenge call */
extern volatile uint32_t g_aqpu_collapse_counter;

/* ── Challenge-Response API ──────────────────────────────────────────────── */

/**
 * AQPU_ProcessChallenge — handle a COLLAPSE challenge end-to-end.
 *
 * Steps:
 *   1. Validate challenge version and N range
 *   2. Verify hmac_challenge (pre-authentication)
 *   3. Measure DWT timestamp (start)
 *   4. Compute P = AQPU_EvaluateProbability(N)
 *   5. Measure latency_us
 *   6. Check latency ≤ max_latency_us
 *   7. Increment g_aqpu_collapse_counter
 *   8. Compute HMAC-SHA256(puf_seed, P‖nonce‖counter‖"AQPU_COLLAPSE_V2")
 *   9. Fill and return response
 *
 * @param challenge  Received challenge (validated inside)
 * @param response   Caller-allocated response buffer
 * @return           AQPU_VER_OK if all checks pass; error code otherwise
 *
 * SECURITY NOTE — timestamp anti-replay (SEC-03):
 *   This function does NOT validate challenge->timestamp against the node's
 *   current clock.  Timestamp window enforcement is the CALLER'S responsibility.
 *   Omitting this check allows an attacker to replay a captured challenge
 *   indefinitely (the monotonic counter prevents response replay, but does not
 *   prevent the same challenge from being accepted again and again).
 *
 *   Recommended caller pattern:
 *     uint32_t now_sec = (uint32_t)(HAL_GetTick() / 1000u) + RTC_BASE_UNIX;
 *     uint32_t age = (now_sec >= ch.timestamp) ? (now_sec - ch.timestamp) : 0u;
 *     if (age > AQPU_TIMESTAMP_MAX_AGE_SEC) { handle_replay_error(); return; }
 *     AQPU_ProcessChallenge(&ch, &resp);
 *
 * Example:
 *   AQPU_Challenge_t ch;
 *   uart_receive(&ch, sizeof(ch));
 *   AQPU_Response_t resp;
 *   if (AQPU_ProcessChallenge(&ch, &resp) == AQPU_VER_OK) {
 *       uart_transmit(&resp, sizeof(resp));
 *   }
 */
#define AQPU_TIMESTAMP_MAX_AGE_SEC  30u  /*!< Recommended max challenge age  */
AQPU_Ver_Status_t AQPU_ProcessChallenge(const AQPU_Challenge_t *challenge,
                                          AQPU_Response_t        *response);

/**
 * AQPU_VerifyResponse — verifier-side response validation.
 * Runs on the VERIFIER (e.g. ground station / server), not on the node.
 *
 * Checks:
 *   a. Response HMAC (using known puf_seed of target node)
 *   b. Nonce matches original challenge
 *   c. N matches original challenge
 *   d. P is mathematically correct for given N (±tolerance)
 *   e. Latency ≤ max_latency_us (anti-emulation)
 *   f. Counter strictly greater than last seen
 *
 * @param response          Received response from node
 * @param challenge         Original challenge sent
 * @param node_puf_seed     Known PUF seed for this node (from enrollment)
 * @param seed_len          Length of puf_seed (must be ≥ 32)
 * @param last_counter      Last counter from this node (updated on success)
 * @param p_tolerance       Acceptable error in P (suggested: 1e-5f)
 * @return                  AQPU_VER_OK if authentic
 */
AQPU_Ver_Status_t AQPU_VerifyResponse(const AQPU_Response_t   *response,
                                        const AQPU_Challenge_t  *challenge,
                                        const uint8_t           *node_puf_seed,
                                        uint32_t                 seed_len,
                                        uint32_t                *last_counter,
                                        float                    p_tolerance);

/**
 * AQPU_BuildChallenge — helper: generate a new challenge with random nonce.
 * Intended for use on the VERIFIER side (PC / ground station).
 *
 * @param out           Output challenge buffer
 * @param N             Qubit dimensionality to test [4..1023]
 * @param mission_id    Mission binding
 * @param puf_key       Shared key for hmac_challenge (from enrollment)
 * @param key_len       Key length
 * @param timestamp     Current Unix time [seconds]
 * @param max_lat_us    Maximum allowed response latency [µs]
 *
 * Nonce source: XOR of DWT cycle counter and a static counter.
 * For true CSPRNG quality, replace nonce generation with hardware RNG.
 */
void AQPU_BuildChallenge(AQPU_Challenge_t *out,
                          uint32_t          N,
                          uint32_t          mission_id,
                          const uint8_t    *puf_key,
                          uint32_t          key_len,
                          uint32_t          timestamp,
                          uint32_t          max_lat_us);

#ifdef __cplusplus
}
#endif
#endif /* AQPU_VERIFY_H */
