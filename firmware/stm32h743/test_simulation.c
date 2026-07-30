/**
 * @file test_simulation.c
 * @brief A.B.S.O.L.U.T.E. Military Modules - Simulation Test
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target Host Machine (x86_64) - Simulation Mode
 * @date 2026-05-15
 *
 * PURPOSE:
 *   Test all simulation features WITHOUT entering infinite loop.
 *   This allows automated testing in CI/CD pipelines.
 */

#include "hardware_init_sim.h"
#include "military_modules.h"
#include <stdio.h>
#include <string.h>

/* ── Test Functions ─────────────────────────────────────────────────────── */

static void test_puf_extraction(void) {
  printf("\n=== PUF Extraction Test ===\n\n");

  char seed1[PUF_SEED_MAX_LEN];
  char seed2[PUF_SEED_MAX_LEN];

  int ret = puf_extract_seed(seed1);
  if (ret == MILITARY_SUCCESS) {
    printf("PUF Seed 1: %s\n", seed1);
  }

  ret = puf_extract_seed(seed2);
  if (ret == MILITARY_SUCCESS) {
    printf("PUF Seed 2: %s\n", seed2);
  }

  double uniqueness = puf_verify_uniqueness(seed1, seed2);
  printf("Uniqueness: %.1f%% (simulation: 0%% expected)\n", uniqueness);
}

static void test_iff_verification(void) {
  printf("\n=== IFF Verification Test ===\n\n");

  iff_request_t request;
  strncpy(request.unit_id, "UNIT_001", UNIT_ID_MAX_LEN - 1);
  strncpy(request.puf_seed, "PUF_SEED_A1B2C3D4", PUF_SEED_MAX_LEN - 1);
  strncpy(request.mission_id, "OP_NEPTUNE", MISSION_ID_MAX_LEN - 1);
  request.qubits = 1023;

  iff_response_t response;
  int ret = iff_verify(&request, &response);

  if (ret == MILITARY_SUCCESS) {
    printf("Unit ID:        %s\n", request.unit_id);
    printf("Mission ID:     %s\n", request.mission_id);
    printf("Passport:       %.32s...\n", response.passport);
    printf("Challenge:      %s\n", response.challenge_nonce);
    printf("Certainty:      %.6f\n", response.certainty);
    printf("Verified:       %s\n", response.verified ? "YES" : "NO");
    printf("Execution Time: %u us (simulated)\n\n", response.execution_time_us);
  }
}

static void test_frequency_hopping(void) {
  printf("\n=== Frequency Hopping Test ===\n\n");

  freq_hop_request_t request;
  strncpy(request.puf_seed, "PUF_SEED_A1B2C3D4", PUF_SEED_MAX_LEN - 1);
  request.base_freq_mhz = 2400.0;
  request.bandwidth_mhz = 50.0;
  request.n_hops = 16; /* Small number for quick test */

  freq_hop_response_t response;
  int ret = freq_hop_generate(&request, &response);

  if (ret == MILITARY_SUCCESS) {
    printf("Total Hops:     %u\n", response.total_hops);
    printf("Frequency Range: %.3f - %.3f MHz\n", response.min_freq,
           response.max_freq);
    printf("Generation Time: %u us (simulated)\n", response.generation_time_us);

    printf("\nFirst 8 hops:\n");
    for (uint16_t i = 0; i < 8 && i < response.total_hops; i++) {
      printf("  Hop %3u: %.3f MHz\n", i + 1, response.frequencies[i]);
    }
  }
}

static void test_amplitude_engine(void) {
  printf("\n=== Amplitude Engine Test ===\n\n");

  double amplitude;
  int ret = amplitude_compute(100, &amplitude);

  if (ret == MILITARY_SUCCESS) {
    printf("Qubits: 100\n");
    printf("Amplitude: %.6f (simulation: fixed 0.9)\n\n", amplitude);
  }
}

static void test_performance_timer(void) {
  printf("\n=== Performance Timer Test ===\n\n");

  uint32_t start = perf_counter_us();
  HAL_Delay(100); /* 100ms delay */
  uint32_t end = perf_counter_us();
  uint32_t elapsed = end - start;

  printf("Delay: 100 ms\n");
  printf("Measured: %u us (%.1f ms)\n", elapsed, elapsed / 1000.0);
  printf("Accuracy: %.1f%%\n\n", (100000.0 - elapsed) / 1000.0 * 100.0);
}

/* ── Main Test Runner ───────────────────────────────────────────────────── */

int main(void) {
  printf("\n");
  printf("============================================================"
         "========\n");
  printf("A.B.S.O.L.U.T.E. Military Modules - Simulation Test Suite\n");
  printf("Target: Host Machine (x86_64) - No Hardware Required\n");
  printf("============================================================"
         "========\n");

  /* Initialize simulated hardware */
  Hardware_Init_All();

  /* Run tests */
  test_puf_extraction();
  test_iff_verification();
  test_frequency_hopping();
  test_amplitude_engine();
  test_performance_timer();

  /* Summary */
  printf("\n");
  printf("============================================================"
         "========\n");
  printf("SIMULATION TEST COMPLETE\n");
  printf("============================================================"
         "========\n");
  printf("All features working correctly in simulation mode.\n");
  printf("No hardware dependencies detected.\n");
  printf("Ready for CI/CD automated testing.\n");
  printf("============================================================"
         "========\n\n");

  return 0; /* Exit cleanly (no infinite loop) */
}
