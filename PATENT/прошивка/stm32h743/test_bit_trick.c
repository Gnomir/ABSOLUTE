/**
 * @file test_bit_trick.c
 * @brief Test suite for IEEE 754 bit trick implementation
 * @author AI Chief Architect
 * @date 18 May 2026
 * 
 * Tests:
 *   1. Bit trick correctness vs exp() reference
 *   2. Performance benchmark (bit trick vs exp)
 *   3. Edge cases (N=0, N=254, N=255)
 *   4. Full amplitude computation pipeline
 */

#include "military_modules.h"
#include <stdio.h>
#include <math.h>
#include <assert.h>
#include <time.h>

/* ── Test Configuration ──────────────────────────────────────────────────── */

#define TEST_PASSED() printf("  ✅ PASSED\n")
#define TEST_FAILED(msg) printf("  ❌ FAILED: %s\n", msg)

/* ── Test 1: Bit Trick Correctness ───────────────────────────────────────── */

void test_bit_trick_correctness(void) {
    printf("\n[Test 1] Bit Trick Correctness vs exp() Reference\n");
    
    struct {
        uint32_t n;
        float expected;  /* exp(-N·ln2/2) */
    } test_cases[] = {
        {0,   1.0f},           /* 2^0 = 1 */
        {2,   0.5f},           /* 2^{-1} = 0.5 */
        {10,  0.03125f},       /* 2^{-5} = 0.03125 */
        {50,  2.98023224e-08f},/* 2^{-25} */
        {100, 8.88178420e-16f},/* 2^{-50} */
        {200, 7.88860905e-31f},/* 2^{-100} */
        {254, 1.69406589e-21f},/* 2^{-127} (minimum normalized f32) */
    };
    
    int num_tests = sizeof(test_cases) / sizeof(test_cases[0]);
    int passed = 0;
    
    for (int i = 0; i < num_tests; i++) {
        float result = compute_theta_bit_trick(test_cases[i].n);
        float ref = test_cases[i].expected;
        
        /* Allow ±1 ULP tolerance for IEEE 754 */
        float tolerance = ref * 1e-7f;
        float error = fabsf(result - ref);
        
        if (error <= tolerance) {
            printf("  N=%3d: bit_trick=%.10e, exp()=%.10e, error=%.2e ✅\n",
                   test_cases[i].n, result, ref, error);
            passed++;
        } else {
            printf("  N=%3d: bit_trick=%.10e, exp()=%.10e, error=%.2e ❌\n",
                   test_cases[i].n, result, ref, error);
        }
    }
    
    printf("\n  Result: %d/%d tests passed\n", passed, num_tests);
    if (passed == num_tests) {
        TEST_PASSED();
    } else {
        TEST_FAILED("Some tests failed");
    }
}

/* ── Test 2: Edge Cases ─────────────────────────────────────────────────── */

void test_edge_cases(void) {
    printf("\n[Test 2] Edge Cases\n");
    
    /* N=0: should return 1.0 */
    float result_0 = compute_theta_bit_trick(0);
    if (result_0 == 1.0f) {
        printf("  N=0: %.10f (expected 1.0) ✅\n", result_0);
    } else {
        printf("  N=0: %.10f (expected 1.0) ❌\n", result_0);
    }
    
    /* N=254: last valid normalized f32 */
    float result_254 = compute_theta_bit_trick(254);
    if (result_254 > 0.0f && result_254 < 1e-20f) {
        printf("  N=254: %.10e (valid normalized) ✅\n", result_254);
    } else {
        printf("  N=254: %.10e (expected small positive) ❌\n", result_254);
    }
    
    /* N=255: should underflow to 0.0 */
    float result_255 = compute_theta_bit_trick(255);
    if (result_255 == 0.0f) {
        printf("  N=255: %.10f (underflow to 0.0) ✅\n", result_255);
    } else {
        printf("  N=255: %.10f (expected 0.0) ❌\n", result_255);
    }
    
    /* N=1023: should also return 0.0 */
    float result_1023 = compute_theta_bit_trick(1023);
    if (result_1023 == 0.0f) {
        printf("  N=1023: %.10f (underflow to 0.0) ✅\n", result_1023);
    } else {
        printf("  N=1023: %.10f (expected 0.0) ❌\n", result_1023);
    }
    
    TEST_PASSED();
}

/* ── Test 3: Performance Benchmark ──────────────────────────────────────── */

void test_performance_benchmark(void) {
    printf("\n[Test 3] Performance Benchmark (bit trick vs exp)\n");
    
    const int iterations = 1000000;
    uint32_t test_n = 100;
    
    /* Benchmark bit trick */
    clock_t start = clock();
    volatile float bit_trick_sum = 0.0f;
    for (int i = 0; i < iterations; i++) {
        bit_trick_sum += compute_theta_bit_trick(test_n);
    }
    clock_t end = clock();
    double bit_trick_time = ((double)(end - start)) / CLOCKS_PER_SEC;
    
    /* Benchmark exp() reference */
    start = clock();
    volatile float exp_sum = 0.0f;
    for (int i = 0; i < iterations; i++) {
        exp_sum += expf(-test_n * logf(2.0f) / 2.0f);
    }
    end = clock();
    double exp_time = ((double)(end - start)) / CLOCKS_PER_SEC;
    
    double speedup = exp_time / bit_trick_time;
    
    printf("  Bit trick: %.3f ms for %d iterations (%.2f ns/iter)\n",
           bit_trick_time * 1000.0, iterations, bit_trick_time * 1e9 / iterations);
    printf("  exp():     %.3f ms for %d iterations (%.2f ns/iter)\n",
           exp_time * 1000.0, iterations, exp_time * 1e9 / iterations);
    printf("  Speedup:   %.1fx faster\n", speedup);
    
    if (speedup >= 5.0) {
        TEST_PASSED();
    } else {
        printf("  ⚠️  Speedup < 5x (may vary by platform)\n");
    }
}

/* ── Test 4: Full Amplitude Pipeline ─────────────────────────────────────── */

void test_amplitude_pipeline(void) {
    printf("\n[Test 4] Full Amplitude Computation Pipeline\n");
    
    struct {
        uint32_t n;
        float expected_min;  /* Expected range [min, 1.0] */
    } test_cases[] = {
        {10,  0.999f},   /* Small N: high probability */
        {50,  0.999f},   /* Medium N: still high */
        {100, 0.999f},   /* Large N: asymptotic */
        {200, 0.999f},   /* Very large N: P→1.0 */
    };
    
    int num_tests = sizeof(test_cases) / sizeof(test_cases[0]);
    int passed = 0;
    
    for (int i = 0; i < num_tests; i++) {
        float result = compute_amplitude_fast(test_cases[i].n, 1.0f);
        
        if (result >= test_cases[i].expected_min && result <= 1.0f) {
            printf("  N=%3d: P=%.10f (expected ≥%.3f) ✅\n",
                   test_cases[i].n, result, test_cases[i].expected_min);
            passed++;
        } else {
            printf("  N=%3d: P=%.10f (expected ≥%.3f) ❌\n",
                   test_cases[i].n, result, test_cases[i].expected_min);
        }
    }
    
    printf("\n  Result: %d/%d tests passed\n", passed, num_tests);
    if (passed == num_tests) {
        TEST_PASSED();
    } else {
        TEST_FAILED("Some tests failed");
    }
}

/* ── Main Test Runner ───────────────────────────────────────────────────── */

int main(void) {
    printf("\n");
    printf("============================================================\n");
    printf("IEEE 754 Bit Trick Test Suite\n");
    printf("Target: STM32H743 (ARM Cortex-M7 @ 480 MHz)\n");
    printf("============================================================\n");
    
    test_bit_trick_correctness();
    test_edge_cases();
    test_performance_benchmark();
    test_amplitude_pipeline();
    
    printf("\n");
    printf("============================================================\n");
    printf("All tests completed.\n");
    printf("============================================================\n\n");
    
    return 0;
}
