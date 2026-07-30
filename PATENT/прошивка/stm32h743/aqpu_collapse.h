/**
 * aqpu_collapse.h — AQPU_COLLAPSE Proof-of-Flash Responder API
 *
 * Classification: ULTRA-SECRET
 * Author: Mironov Mykhailo Viktorovych
 *
 * Chip-side implementation of the AQPU_COLLAPSE challenge-response protocol.
 * Host sends N_c, chip responds with P(N_c) computed in float32.
 * Host verifies: |P_chip - P_ref(N_c)| < tau = 1e-4
 *
 * Usage (SPI or UART command handler):
 *   float p;
 *   int ret = aqpu_collapse_compute(challenge_n_c, &p);
 *   if (ret == AQPU_COLLAPSE_OK) transmit_float32(p);
 */

#ifndef AQPU_COLLAPSE_H
#define AQPU_COLLAPSE_H

#include <stdint.h>

/* ── Return codes ─────────────────────────────────────────────────────────── */
#define AQPU_COLLAPSE_OK           0
#define AQPU_COLLAPSE_ERR_NULL    -1
#define AQPU_COLLAPSE_ERR_INVALID -2

/* ── Protocol constants ───────────────────────────────────────────────────── */
#define AQPU_COLLAPSE_STANDARD_COUNT  5
#define AQPU_COLLAPSE_TOLERANCE       1e-4f
#define AQPU_COLLAPSE_EXACT_THRESHOLD 53U
#define AQPU_COLLAPSE_UNDERFLOW_N     10000000U

/* ── Challenge-response pair ──────────────────────────────────────────────── */
typedef struct {
    uint32_t n_c;        /**< Challenge: search space size */
    float    p_response; /**< Float32 amplitude response P(N_c) */
} aqpu_collapse_response_t;

/* ── Public API ───────────────────────────────────────────────────────────── */

/**
 * aqpu_collapse_compute() — Compute P(N_c) for a single challenge.
 *
 * Formula: theta = asinf(1/sqrtf(n_c))
 *          k     = round(pi/(4*theta) - 0.5)
 *          eps   = k - (pi/(4*theta) - 0.5)
 *          if n_c <= 53:  P = sinf((2k+1)*theta)^2
 *          else:          P = cosf(2*eps*theta)^2
 *          if n_c >= 10M: P = 1.0f (underflow)
 *
 * Float32 precision: |P_float32 - P_float64| <= 1.2e-7 < tau = 1e-4
 *
 * @param n_c    Challenge value (search space size)
 * @param p_out  Output: float32 amplitude [0.0, 1.0]
 * @return AQPU_COLLAPSE_OK or error code
 */
int aqpu_collapse_compute(uint32_t n_c, float *p_out);

/**
 * aqpu_collapse_respond_standard() — Compute responses for all 5 standard challenges.
 *
 * Standard challenges: 4, 16, 64, 1024, 1000000
 * Fills resp_out[0..4] in order. Sets *count_out = 5.
 *
 * @param resp_out   Output array (caller allocates AQPU_COLLAPSE_STANDARD_COUNT entries)
 * @param count_out  Output: number of responses written
 * @return AQPU_COLLAPSE_OK or error code
 */
int aqpu_collapse_respond_standard(
    aqpu_collapse_response_t *resp_out,
    uint8_t *count_out
);

#endif /* AQPU_COLLAPSE_H */
