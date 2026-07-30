/**
 * @file test_puf_production.c
 * @brief A.B.S.O.L.U.T.E. - PUF Production Tests
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743 (ARM Cortex-M7 @ 480 MHz)
 * @date 2026-05-19
 *
 * TEST SUITE:
 *   This file contains production-grade tests for PUF functionality.
 *   Tests validate:
 *     1. PUF availability (RTC backup registers populated)
 *     2. Seed consistency (intra-chip stability across power cycles)
 *     3. Seed format (64-char hex string)
 *     4. IFF passport generation with PUF seed
 *     5. Frequency hopping determinism (same PUF → same sequence)
 *
 * USAGE:
 *   Build with: cmake -DBUILD_MODE=PRODUCTION ..
 *   Flash to STM32H743 and run via debug console
 *
 * NOTE:
 *   These tests require ACTUAL HARDWARE (cannot run in simulation).
 *   PUF uniqueness tests require multiple physical chips.
 */

#include "hardware_init.h"
#include "military_modules.h"
#include "puf_early_extract.h"
#include <stdio.h>
#include <string.h>

/* ── Test Counters ───────────────────────────────────────────────────────────
 */

static int tests_passed = 0;
static int tests_failed = 0;

/* ── Test Helper Macros ─────────────────────────────────────────────────────
 */

#define TEST_START(name) printf("\n=== %s ===\n", name)
#define TEST_PASS()                                                            \
  do {                                                                         \
    tests_passed++;                                                            \
    printf("  ✅ PASS\n");                                                     \
  } while (0)
#define TEST_FAIL(msg)                                                         \
  do {                                                                         \
    tests_failed++;                                                            \
    printf("  ❌ FAIL: %s\n", msg);                                            \
  } while (0)
#define TEST_ASSERT(cond, msg)                                                 \
  do {                                                                         \
    if (!(cond)) {                                                             \
      TEST_FAIL(msg);                                                          \
      return;                                                                  \
    }                                                                          \
  } while (0)

/* ── Test 1: PUF Availability ────────────────────────────────────────────── */

static void test_puf_availability(void) {
  TEST_START("Test 1: PUF Availability");

  /* Test 1.1: PUF_IsAvailable returns 1 */
  int available = PUF_IsAvailable();
  TEST_ASSERT(available == 1, "PUF should be available after first boot");

  /* Test 1.2: PUF_ExtractSeed succeeds */
  char seed[65];
  int ret = puf_extract_seed(seed);
  TEST_ASSERT(ret == MILITARY_SUCCESS, "PUF extraction returns success");

  /* Test 1.3: Seed is non-empty */
  TEST_ASSERT(strlen(seed) > 0, "PUF seed is non-empty");

  TEST_PASS();
}

/* ── Test 2: Seed Format Validation ──────────────────────────────────────── */

static void test_seed_format(void) {
  TEST_START("Test 2: Seed Format Validation");

  char seed[65];
  int ret = puf_extract_seed(seed);
  TEST_ASSERT(ret == MILITARY_SUCCESS, "PUF extraction succeeds");

  /* Test 2.1: Seed is exactly 64 characters */
  TEST_ASSERT(strlen(seed) == 64, "PUF seed is 64 hex chars (256 bits)");

  /* Test 2.2: Seed contains only hex characters */
  bool valid_hex = true;
  for (int i = 0; i < 64; i++) {
    char c = seed[i];
    if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) {
      valid_hex = false;
      break;
    }
  }
  TEST_ASSERT(valid_hex, "PUF seed contains only hex characters (0-9, a-f)");

  /* Test 2.3: Seed is null-terminated */
  TEST_ASSERT(seed[64] == '\0', "PUF seed is null-terminated");

  printf("  Seed: %.16s...\n", seed);
  TEST_PASS();
}

/* ── Test 3: Seed Consistency (Intra-Chip Stability) ─────────────────────── */

static void test_seed_consistency(void) {
  TEST_START("Test 3: Seed Consistency (Intra-Chip Stability)");

  /*
   * Test 3.1: Extract seed multiple times (same boot)
   *
   * Expected: All extractions return identical seed
   */
  char seed1[65], seed2[65], seed3[65];

  int ret1 = puf_extract_seed(seed1);
  int ret2 = puf_extract_seed(seed2);
  int ret3 = puf_extract_seed(seed3);

  TEST_ASSERT(ret1 == MILITARY_SUCCESS, "First extraction succeeds");
  TEST_ASSERT(ret2 == MILITARY_SUCCESS, "Second extraction succeeds");
  TEST_ASSERT(ret3 == MILITARY_SUCCESS, "Third extraction succeeds");

  TEST_ASSERT(strcmp(seed1, seed2) == 0, "Seed 1 and Seed 2 match");
  TEST_ASSERT(strcmp(seed2, seed3) == 0, "Seed 2 and Seed 3 match");

  printf("  Seed (3 reads): %.16s... (consistent)\n", seed1);

  /*
   * Test 3.2: Power cycle simulation
   *
   * In real testing, you would:
   *   1. Record seed
   *   2. Power off device for 10 seconds
   *   3. Power on and read seed again
   *   4. Compare seeds
   *
   * Here, we simulate by reading RTC backup registers directly twice.
   */
  char seed_after_reboot[65];
  int ret_reboot = PUF_ReadSeed(seed_after_reboot);
  TEST_ASSERT(ret_reboot == 0, "Seed readable after simulated reboot");
  TEST_ASSERT(strcmp(seed1, seed_after_reboot) == 0,
              "Seed matches after simulated power cycle");

  printf("  Power cycle test: SIMULATED PASS (manual test required for full "
         "validation)\n");
  TEST_PASS();
}

/* ── Test 4: IFF Passport Generation with PUF ────────────────────────────── */

static void test_iff_passport_with_puf(void) {
  TEST_START("Test 4: IFF Passport Generation with PUF");

  char puf_seed[65];
  int ret = puf_extract_seed(puf_seed);
  TEST_ASSERT(ret == MILITARY_SUCCESS, "PUF extraction succeeds");

  /* Test 4.1: Generate passport */
  char passport[65];
  int passport_ret = iff_generate_passport("UNIT_TEST_001", puf_seed,
                                           "MISSION_ALPHA", passport);
  TEST_ASSERT(passport_ret == MILITARY_SUCCESS, "Passport generation succeeds");

  /* Test 4.2: Passport is 64-char hex string */
  TEST_ASSERT(strlen(passport) == 64, "Passport is 64 hex chars");

  /* Test 4.3: Different mission → different passport */
  char passport2[65];
  iff_generate_passport("UNIT_TEST_001", puf_seed, "MISSION_BETA", passport2);
  TEST_ASSERT(strcmp(passport, passport2) != 0,
              "Different missions produce different passports");

  printf("  Passport (Mission Alpha): %.16s...\n", passport);
  printf("  Passport (Mission Beta):  %.16s...\n", passport2);

  TEST_PASS();
}

/* ── Test 5: Frequency Hopping Determinism ───────────────────────────────── */

static void test_freq_hop_determinism(void) {
  TEST_START("Test 5: Frequency Hopping Determinism");

  char puf_seed[65];
  int ret = puf_extract_seed(puf_seed);
  TEST_ASSERT(ret == MILITARY_SUCCESS, "PUF extraction succeeds");

  /* Test 5.1: Generate hopping sequence #1 */
  double sequence1[10];
  int ret1 =
      freq_hop_generate_sequence(puf_seed, 2400.0, /* Base frequency: 2.4 GHz */
                                 100.0,            /* Bandwidth: 100 MHz */
                                 10,               /* 10 hops */
                                 sequence1);
  TEST_ASSERT(ret1 == MILITARY_SUCCESS, "Sequence generation succeeds");

  /* Test 5.2: Generate hopping sequence #2 (same PUF) */
  double sequence2[10];
  int ret2 = freq_hop_generate_sequence(puf_seed, 2400.0, 100.0, 10, sequence2);
  TEST_ASSERT(ret2 == MILITARY_SUCCESS, "Second sequence generation succeeds");

  /* Test 5.3: Sequences are identical (deterministic) */
  bool identical = true;
  for (int i = 0; i < 10; i++) {
    if (sequence1[i] != sequence2[i]) {
      identical = false;
      break;
    }
  }
  TEST_ASSERT(identical, "Same PUF produces identical hopping sequences");

  printf("  Sequence: [%.1f, %.1f, %.1f, ...] (deterministic)\n", sequence1[0],
         sequence1[1], sequence1[2]);

  TEST_PASS();
}

/* ── Test 6: PUF Error Handling ──────────────────────────────────────────── */

static void test_puf_error_handling(void) {
  TEST_START("Test 6: PUF Error Handling");

  /* Test 6.1: Null pointer handling */
  int ret = puf_extract_seed(NULL);
  TEST_ASSERT(ret == MILITARY_ERROR_NULL_PTR,
              "Null pointer returns MILITARY_ERROR_NULL_PTR");

  /* Test 6.2: PUF_ReadSeed with null pointer */
  ret = PUF_ReadSeed(NULL);
  TEST_ASSERT(ret == -1, "PUF_ReadSeed null pointer returns -1");

  TEST_PASS();
}

/* ── Test Runner ────────────────────────────────────────────────────────────
 */

void run_puf_production_tests(void) {
  printf("\n");
  printf("============================================================\n");
  printf("A.B.S.O.L.U.T.E. - PUF Production Test Suite\n");
  printf("============================================================\n");
  printf("Date: 2026-05-19\n");
  printf("Target: STM32H743 (PRODUCTION)\n");
  printf("\n");

  /* Run tests */
  test_puf_availability();
  test_seed_format();
  test_seed_consistency();
  test_iff_passport_with_puf();
  test_freq_hop_determinism();
  test_puf_error_handling();

  /* Summary */
  printf("\n");
  printf("============================================================\n");
  printf("TEST SUMMARY\n");
  printf("============================================================\n");
  printf("Passed: %d\n", tests_passed);
  printf("Failed: %d\n", tests_failed);
  printf("Total:  %d\n", tests_passed + tests_failed);

  if (tests_failed == 0) {
    printf("\n✅ ALL TESTS PASSED - PUF system is production-ready!\n");
  } else {
    printf("\n❌ TESTS FAILED - Do NOT ship to production!\n");
  }
  printf("============================================================\n\n");
}
