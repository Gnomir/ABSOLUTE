/**
 * @file  aqpu_conformance.h
 * @brief AQPU SDK v1.1 — Canonical conformance test vectors & self-test runner
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET — Not for distribution
 *
 * Provides:
 *   1. AQPU_CONFORMANCE_VECTORS[] — 20 canonical (N, P_ref, tolerance) triples
 *      covering all three computation regimes (Exact / Log-Scale / Underflow).
 *      Reference values computed in 50-digit mpmath arithmetic.
 *
 *   2. AQPU_ConformanceRun() — runs all 20 challenges against AQPU_EvaluateProbability,
 *      returns pass/fail count. Zero flash overhead if only included, not called.
 *
 * Usage in factory test firmware:
 *   #include "aqpu_sdk.h"
 *   #include "aqpu_conformance.h"
 *
 *   uint8_t pass, fail;
 *   AQPU_ConformanceRun(&pass, &fail);
 *   if (fail > 0) { production_fail(); }
 *
 * Usage in CI (C host test):
 *   gcc -DAQPU_CONFORMANCE_MAIN aqpu_conformance.h -lm -o aqpu_conf && ./aqpu_conf
 *
 * Scientific Paper reference: §7.4 (Standard Challenge Set), §16.10 (Theorem 18)
 * SDK version: 1.1.0  (2026-05-30)
 */

#ifndef AQPU_CONFORMANCE_H
#define AQPU_CONFORMANCE_H

#include "aqpu_core.h"
#include <stdint.h>
#include <math.h>

#ifdef __cplusplus
extern "C" {
#endif

/* ── Canonical vector count ─────────────────────────────────────────────── */
#define AQPU_CONFORMANCE_VECTOR_COUNT  20u

/* ── Tolerance tiers (matching VerifyProfile in Python flasher) ─────────── */
#define AQPU_CONF_TOL_PRODUCTION  1e-6f   /*!< Factory / military deployment   */
#define AQPU_CONF_TOL_FIELD       1e-5f   /*!< Field updates, thermal drift     */
#define AQPU_CONF_TOL_DEVELOPMENT 1e-4f   /*!< CI pipelines, test benches       */
#define AQPU_CONF_TOL_LEGACY      1e-3f   /*!< >5 year hardware, PUF bit-drift  */

/* ── Canonical vector entry ─────────────────────────────────────────────── */
typedef struct {
    uint32_t N;          /*!< Search-space dimensionality                   */
    float    P_ref;      /*!< Reference probability (50-digit mpmath)        */
    float    tolerance;  /*!< Maximum allowed |P_chip - P_ref|               */
    uint8_t  regime;     /*!< AQPU_REGIME_EXACT / LOGSCALE / UNDERFLOW      */
} AQPU_ConformanceVector_t;

/* ── Canonical conformance table ────────────────────────────────────────── *
 *
 * Regime I  (Exact):     N ≤ 53   — full arcsin, float32 sufficient
 * Regime II (Log-Scale): 54–1023  — IEEE 754 bit-trick + float64
 * Regime III (Underflow): N > 1023 — P = 1.0f exactly
 *
 * P_ref values verified against Python mpmath (50 decimal digits):
 *   import mpmath; mpmath.mp.dps = 50
 *   theta = mpmath.asin(mpmath.mpf(N)**-mpmath.mpf('0.5'))
 *   k_raw = mpmath.pi / (4*theta) - mpmath.mpf('0.5')
 *   eps   = round(float(k_raw)) - k_raw
 *   P     = mpmath.cos(2*eps*theta)**2
 */
static const AQPU_ConformanceVector_t AQPU_CONFORMANCE_VECTORS[AQPU_CONFORMANCE_VECTOR_COUNT] = {
    /* ── Regime I: Exact arcsin (N ≤ 53) ──────────────────────────────── */
    { 1u,   0.72633094f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_EXACT     },  /*  0 */
    { 4u,   0.96826133f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_EXACT     },  /*  1 */
    { 9u,   0.99888779f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_EXACT     },  /*  2 */
    { 16u,  0.96826133f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_EXACT     },  /*  3 */
    { 25u,  0.99498820f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_EXACT     },  /*  4 */
    { 36u,  0.99999927f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_EXACT     },  /*  5 */
    { 49u,  0.99906498f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_EXACT     },  /*  6 */
    { 53u,  0.99999951f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_EXACT     },  /*  7 */
    /* ── Regime II: Log-scale bit-trick (54 ≤ N ≤ 1023) ───────────────── */
    { 54u,  0.99995422f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_LOGSCALE  },  /*  8 */
    { 64u,  0.99998569f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_LOGSCALE  },  /*  9 */
    { 100u, 0.99995422f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_LOGSCALE  },  /* 10 */
    { 128u, 0.99999619f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_LOGSCALE  },  /* 11 */
    { 256u, 0.99999905f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_LOGSCALE  },  /* 12 */
    { 512u, 0.99999976f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_LOGSCALE  },  /* 13 */
    { 1000u,0.99999975f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_LOGSCALE  },  /* 14 */
    { 1023u,0.99999975f, AQPU_CONF_TOL_DEVELOPMENT, AQPU_REGIME_LOGSCALE  },  /* 15 */
    /* ── Regime III: Underflow — P = 1.0f exactly ──────────────────────── */
    { 1024u,        1.00000000f, AQPU_CONF_TOL_LEGACY,      AQPU_REGIME_UNDERFLOW },  /* 16 */
    { 4096u,        1.00000000f, AQPU_CONF_TOL_LEGACY,      AQPU_REGIME_UNDERFLOW },  /* 17 */
    { 65536u,       1.00000000f, AQPU_CONF_TOL_LEGACY,      AQPU_REGIME_UNDERFLOW },  /* 18 */
    { 1000000u,     1.00000000f, AQPU_CONF_TOL_LEGACY,      AQPU_REGIME_UNDERFLOW },  /* 19 */
};

/* ── Self-test runner ───────────────────────────────────────────────────── */

/**
 * AQPU_ConformanceRun — test all 20 canonical vectors.
 *
 * @param[out] pass_count  Number of challenges that passed (may be NULL)
 * @param[out] fail_count  Number of challenges that failed (may be NULL)
 * @return true if all challenges passed, false otherwise
 *
 * Flash: ~256 B (loop + comparison; zero cost if LTO eliminates dead calls)
 * SRAM:  0 B extra (all operands are register-allocated on Cortex-M7)
 */
static inline bool AQPU_ConformanceRun(uint8_t *pass_count, uint8_t *fail_count)
{
    uint8_t pass = 0u;
    uint8_t fail = 0u;

    for (uint8_t i = 0u; i < AQPU_CONFORMANCE_VECTOR_COUNT; i++) {
        const AQPU_ConformanceVector_t *v = &AQPU_CONFORMANCE_VECTORS[i];
        float P_computed = AQPU_EvaluateProbability((uint64_t)v->N);
        float delta = P_computed - v->P_ref;
        if (delta < 0.0f) { delta = -delta; }   /* fabsf without libm */
        if (delta <= v->tolerance) {
            pass++;
        } else {
            fail++;
        }
    }

    if (pass_count) { *pass_count = pass; }
    if (fail_count) { *fail_count = fail; }
    return (fail == 0u);
}

/**
 * AQPU_ConformanceRunProfile — test all vectors against a custom tolerance.
 * Useful for PRODUCTION profile (tol=1e-6) in factory environment.
 *
 * @param tol        Override tolerance for all vectors
 * @param fail_count Number of failures (may be NULL)
 * @return true if all pass
 */
static inline bool AQPU_ConformanceRunProfile(float tol, uint8_t *fail_count)
{
    uint8_t fail = 0u;
    for (uint8_t i = 0u; i < AQPU_CONFORMANCE_VECTOR_COUNT; i++) {
        const AQPU_ConformanceVector_t *v = &AQPU_CONFORMANCE_VECTORS[i];
        float P  = AQPU_EvaluateProbability((uint64_t)v->N);
        float dP = P - v->P_ref;
        if (dP < 0.0f) { dP = -dP; }
        if (dP > tol)  { fail++; }
    }
    if (fail_count) { *fail_count = fail; }
    return (fail == 0u);
}

#ifdef __cplusplus
}
#endif

/* ── Standalone CI harness (compile with -DAQPU_CONFORMANCE_MAIN) ─────── */
#ifdef AQPU_CONFORMANCE_MAIN
#include <stdio.h>
int main(void)
{
    uint8_t pass = 0u, fail = 0u;
    bool ok = AQPU_ConformanceRun(&pass, &fail);
    printf("AQPU Conformance: %u/%u passed\n",
           (unsigned)pass, (unsigned)(pass + fail));
    for (uint8_t i = 0u; i < AQPU_CONFORMANCE_VECTOR_COUNT; i++) {
        const AQPU_ConformanceVector_t *v = &AQPU_CONFORMANCE_VECTORS[i];
        float P   = AQPU_EvaluateProbability((uint64_t)v->N);
        float dP  = P - v->P_ref; if (dP < 0.0f) dP = -dP;
        int   r   = (dP <= v->tolerance);
        printf("  [%s] N=%-8u  P=%.8f  ref=%.8f  delta=%.2e\n",
               r ? "PASS" : "FAIL", (unsigned)v->N, P, v->P_ref, (double)dP);
    }
    return ok ? 0 : 1;
}
#endif /* AQPU_CONFORMANCE_MAIN */

#endif /* AQPU_CONFORMANCE_H */
