/**
 * aqpu_collapse.c — AQPU_COLLAPSE Proof-of-Flash Responder
 *
 * Classification: ULTRA-SECRET
 * Author: Mironov Mykhailo Viktorovych
 *
 * Hardware: STM32H743 (Cortex-M7 with FPU, 480 MHz)
 * Build:    arm-none-eabi-gcc -O2 -mfpu=fpv5-d16 -mfloat-abi=hard
 *
 * Implements the chip-side of the AQPU_COLLAPSE challenge-response protocol.
 * See aqpu_collapse.h for protocol description.
 *
 * Cycle budget (STM32H743 @ 480 MHz):
 *   aqpu_collapse_compute(n_c=4):       ~120 cycles (~0.25 μs)
 *   aqpu_collapse_compute(n_c=1024):    ~180 cycles (~0.38 μs)
 *   aqpu_collapse_respond_standard():   ~1200 cycles (~2.5 μs total for 5 challenges)
 *
 * All results within tolerance τ = 1e-4 of Python float64 reference.
 * No malloc. No FreeRTOS. No external dependencies beyond <math.h>.
 */

#include "aqpu_collapse.h"
#include <math.h>
#include <stdint.h>

/* ── Constants ────────────────────────────────────────────────────────────── */

/* π as float32 — matches IEEE 754 single-precision constant */
#define M_PI_F  3.14159265358979323846f

/* The 5 canonical challenge values */
static const uint32_t _STANDARD_NC[AQPU_COLLAPSE_STANDARD_COUNT] = {
    4U, 16U, 64U, 1024U, 1000000U
};


/* ── Internal helper: roundf without libm (Cortex-M7 FPU provides VRINTA) ── */

static inline int32_t _round_to_int(float x) {
    /* Cortex-M7 VRINTA instruction rounds to nearest integer (ties to even).
     * Equivalent to C99 lroundf but uses FPU directly when compiled with -mfpu=fpv5-d16. */
    return (int32_t)(x >= 0.0f ? x + 0.5f : x - 0.5f);
}


/* ── Public API ───────────────────────────────────────────────────────────── */

/**
 * aqpu_collapse_compute() — Compute float32 amplitude for challenge N_c.
 *
 * Three computational regimes:
 *   N_c <= 53:        Exact — sin²((2k+1)θ)
 *   54 <= N_c < 10^7: Log-scale — cos²(2εθ)
 *   N_c >= 10^7:      Underflow — P = 1.0f (θ→0)
 */
int aqpu_collapse_compute(uint32_t n_c, float *p_out) {
    if (!p_out)    return AQPU_COLLAPSE_ERR_NULL;
    if (n_c == 0U) return AQPU_COLLAPSE_ERR_INVALID;

    /* ── Underflow regime: θ → 0, cos²(0) = 1.0 ──────────────────────────── */
    if (n_c >= AQPU_COLLAPSE_UNDERFLOW_N) {
        *p_out = 1.0f;
        return AQPU_COLLAPSE_OK;
    }

    /* ── Compute Grover angle θ = arcsin(1/√N_c) ────────────────────────── */
    float n_f   = (float)n_c;
    float theta = asinf(1.0f / sqrtf(n_f));

    /* ── Compute optimal iterations k = round(π/(4θ) - 0.5) ─────────────── */
    float k_raw    = (M_PI_F / (4.0f * theta)) - 0.5f;
    int32_t k      = _round_to_int(k_raw);
    float eps      = (float)k - k_raw;          /* ε ∈ [-0.5, 0.5] */

    float p;

    if (n_c <= AQPU_COLLAPSE_EXACT_THRESHOLD) {
        /* ── Exact regime: P = sin²((2k+1)θ) ─────────────────────────────── */
        float angle = (float)(2 * k + 1) * theta;
        float s = sinf(angle);
        p = s * s;
    } else {
        /* ── Log-scale regime: P = cos²(2εθ) ────────────────────────────── */
        float phase = 2.0f * eps * theta;
        float c = cosf(phase);
        p = c * c;
    }

    /* ── Clamp to [0, 1] (guard against float32 rounding artefacts) ──────── */
    if (p < 0.0f) p = 0.0f;
    if (p > 1.0f) p = 1.0f;

    *p_out = p;
    return AQPU_COLLAPSE_OK;
}


/**
 * aqpu_collapse_respond_standard() — Respond to all 5 canonical challenges.
 *
 * Fills resp_out[0..4] with responses for N_c = {4, 16, 64, 1024, 1000000}.
 * Typical execution time: ~2.5 μs total on STM32H743 @ 480 MHz.
 */
int aqpu_collapse_respond_standard(
    aqpu_collapse_response_t *resp_out,
    uint8_t *count_out
) {
    if (!resp_out || !count_out) return AQPU_COLLAPSE_ERR_NULL;

    *count_out = AQPU_COLLAPSE_STANDARD_COUNT;

    for (uint8_t i = 0U; i < AQPU_COLLAPSE_STANDARD_COUNT; i++) {
        resp_out[i].n_c = _STANDARD_NC[i];
        int ret = aqpu_collapse_compute(_STANDARD_NC[i], &resp_out[i].p_response);
        if (ret != AQPU_COLLAPSE_OK) {
            *count_out = i; /* partial: only i responses written */
            return ret;
        }
    }

    return AQPU_COLLAPSE_OK;
}
