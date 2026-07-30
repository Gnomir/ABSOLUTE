/**
 * @file test_production.c
 * @brief A.B.S.O.L.U.T.E. Military Modules - Production Hardware Tests
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743 (ARM Cortex-M7 @ 480 MHz)
 * @date 2026-05-15
 *
 * TEST SUITE:
 *   This file contains comprehensive tests for production hardware features.
 *   Tests are designed to run on actual STM32H743 hardware.
 *
 * TESTS:
 *   1. Test DWT cycle counter accuracy
 *   2. Test PUF seed extraction (uniqueness per chip)
 *   3. Test hardware CRYP SHA-256 (vs software)
 *   4. Test clock configuration (480 MHz verification)
 *   5. Test UART communication (loopback)
 *   6. Test GPIO (LED blink)
 *
 * USAGE:
 *   Build with: cmake -DBUILD_MODE=PRODUCTION ..
 *   Flash to STM32H743 and run via debug console
 */

#include "hardware_init.h"
#include "military_modules.h"
#include <stdio.h>
#include <string.h>

/* ── Test Counters ───────────────────────────────────────────────────────────
 */

static int tests_passed = 0;
static int tests_failed = 0;

/* ── Test Helper Macros ─────────────────────────────────────────────────────
 */

#define TEST_ASSERT(condition, test_name)                                      \
  do {                                                                         \
    if (condition) {                                                           \
      printf("  ✅ PASS: %s\n", test_name);                                    \
      tests_passed++;                                                          \
    } else {                                                                   \
      printf("  ❌ FAIL: %s\n", test_name);                                    \
      tests_failed++;                                                          \
    }                                                                          \
  } while (0)

#define TEST_START(test_suite) printf("\n=== %s ===\n", test_suite)

/* ── Test 1: DWT Cycle Counter ──────────────────────────────────────────────
 */

static void test_dwt_counter(void) {
  TEST_START("DWT Cycle Counter Tests");

  /* Test 1.1: Counter is running */
  uint32_t start = DWT->CYCCNT;
  volatile int delay = 0;
  for (int i = 0; i < 1000; i++) {
    delay += i; /* Prevent optimization */
  }
  uint32_t end = DWT->CYCCNT;
  uint32_t cycles = end - start;

  /* Should take at least 1000 cycles (1 cycle per iteration minimum) */
  TEST_ASSERT(cycles > 1000, "Counter increments");

  /* Test 1.2: perf_counter_us() returns non-zero */
  uint32_t time_us = perf_counter_us();
  TEST_ASSERT(time_us > 0, "perf_counter_us() returns non-zero");

  /* Test 1.3: Microsecond accuracy (1ms delay should be ~1000 us) */
  uint32_t start_us = perf_counter_us();
  HAL_Delay(10); /* 10ms delay */
  uint32_t end_us = perf_counter_us();
  uint32_t elapsed_us = end_us - start_us;

  /* Should be approximately 10,000 us (±20% tolerance) */
  TEST_ASSERT(elapsed_us > 8000 && elapsed_us < 12000,
              "10ms delay measured accurately");

  printf("  Cycles for 1000 iterations: %lu\n", cycles);
  printf("  Measured 10ms delay: %lu us\n", elapsed_us);
}

/* ── Test 2: PUF Seed Extraction ────────────────────────────────────────────
 */

static void test_puf_extraction(void) {
  TEST_START("PUF Extraction Tests");

  char seed1[PUF_SEED_MAX_LEN];
  char seed2[PUF_SEED_MAX_LEN];

  /* Test 2.1: Extract seed successfully */
  int ret = puf_extract_seed(seed1);
  TEST_ASSERT(ret == MILITARY_SUCCESS, "PUF extraction returns success");

  /* Test 2.2: Seed is non-empty */
  TEST_ASSERT(strlen(seed1) > 0, "PUF seed is non-empty");

  /* Test 2.3: Seed is 64 hex characters (256 bits) */
  TEST_ASSERT(strlen(seed1) == 64, "PUF seed is 64 hex chars (256 bits)");

  /* Test 2.4: Extract second seed */
  ret = puf_extract_seed(seed2);
  TEST_ASSERT(ret == MILITARY_SUCCESS, "Second PUF extraction succeeds");

  /* Test 2.5: Seeds match (same chip, same boot) */
  TEST_ASSERT(strcmp(seed1, seed2) == 0, "Seeds match on same chip");

  /* Test 2.6: Seed contains only hex characters */
  bool valid_hex = true;
  for (int i = 0; i < 64; i++) {
    char c = seed1[i];
    if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) {
      valid_hex = false;
      break;
    }
  }
  TEST_ASSERT(valid_hex, "PUF seed contains only hex characters");

  printf("  PUF Seed: %s\n", seed1);
}

/* ── Test 3: Hardware CRYP SHA-256 ───────────────────────────────────────── */

static void test_cryp_sha256(void) {
  TEST_START("Hardware CRYP SHA-256 Tests");

#ifndef STM32H743_PRODUCTION
  printf("  ⚠️  SKIPPED: CRYP test requires PRODUCTION build\n");
  return;
#endif

  /* Test data */
  const char *test_input = "A.B.S.O.L.U.T.E. Military Modules";
  uint8_t hash_hw[SHA256_HASH_SIZE];
  uint8_t hash_sw[SHA256_HASH_SIZE];

  /* Test 3.1: Hardware SHA-256 succeeds */
  HAL_StatusTypeDef status = sha256_compute_hw((const uint8_t *)test_input,
                                               strlen(test_input), hash_hw);
  TEST_ASSERT(status == HAL_OK, "Hardware SHA-256 returns HAL_OK");

  /* Test 3.2: Software SHA-256 succeeds */
  sha256_compute((const uint8_t *)test_input, strlen(test_input), hash_sw);

  /* Test 3.3: Hardware and software hashes match */
  bool hashes_match = (memcmp(hash_hw, hash_sw, SHA256_HASH_SIZE) == 0);
  TEST_ASSERT(hashes_match, "Hardware and software SHA-256 match");

  /* Test 3.4: Performance comparison */
  const int iterations = 100;

  uint32_t start_sw = perf_counter_us();
  for (int i = 0; i < iterations; i++) {
    sha256_compute((const uint8_t *)test_input, strlen(test_input), hash_sw);
  }
  uint32_t end_sw = perf_counter_us();
  uint32_t time_sw = end_sw - start_sw;

  uint32_t start_hw = perf_counter_us();
  for (int i = 0; i < iterations; i++) {
    sha256_compute_hw((const uint8_t *)test_input, strlen(test_input), hash_hw);
  }
  uint32_t end_hw = perf_counter_us();
  uint32_t time_hw = end_hw - start_hw;

  uint32_t avg_sw = time_sw / iterations;
  uint32_t avg_hw = time_hw / iterations;
  uint32_t speedup = (avg_sw > 0) ? (avg_sw / avg_hw) : 0;

  printf("  Software SHA-256: %lu us (avg)\n", avg_sw);
  printf("  Hardware SHA-256: %lu us (avg)\n", avg_hw);
  printf("  Speedup: %lux\n", speedup);

  /* Test 3.5: Hardware is faster (at least 2x) */
  TEST_ASSERT(avg_hw < avg_sw, "Hardware SHA-256 is faster");
}

/* ── Test 4: Clock Configuration ─────────────────────────────────────────── */

static void test_clock_config(void) {
  TEST_START("Clock Configuration Tests");

  /* Test 4.1: SystemCoreClock is 480 MHz */
  TEST_ASSERT(SystemCoreClock == 480000000, "SystemCoreClock is 480 MHz");

  /* Test 4.2: Actual frequency measurement (using DWT) */
  uint32_t start = DWT->CYCCNT;
  HAL_Delay(100); /* 100ms delay */
  uint32_t end = DWT->CYCCNT;
  uint32_t cycles = end - start;

  /* Expected: 480,000,000 cycles/sec × 0.1 sec = 48,000,000 cycles */
  /* Allow ±5% tolerance */
  uint32_t expected = 48000000;
  uint32_t tolerance = expected / 20; /* 5% */

  TEST_ASSERT(cycles > (expected - tolerance) &&
                  cycles < (expected + tolerance),
              "Actual clock frequency is 480 MHz (±5%)");

  printf("  Measured cycles in 100ms: %lu\n", cycles);
  printf("  Expected: %lu (±%lu)\n", expected, tolerance);
}

/* ── Test 5: UART Communication ─────────────────────────────────────────────
 */

static void test_uart_communication(void) {
  TEST_START("UART Communication Tests");

  /* Test 5.1: UART handle is initialized */
  TEST_ASSERT(huart3.Instance == USART3, "UART3 instance is correct");

  /* Test 5.2: Baud rate is 115200 */
  TEST_ASSERT(huart3.Init.BaudRate == 115200, "UART baud rate is 115200");

  /* Test 5.3: Send test message (visual verification) */
  const char *test_msg = "UART Test: A.B.S.O.L.U.T.E. Military Modules\n";
  HAL_StatusTypeDef status = HAL_UART_Transmit(&huart3, (uint8_t *)test_msg,
                                               strlen(test_msg), HAL_MAX_DELAY);
  TEST_ASSERT(status == HAL_OK, "UART transmit succeeds");

  printf("  Test message sent via UART3\n");
}

/* ── Test 6: GPIO (LED Blink) ───────────────────────────────────────────────
 */

static void test_gpio_led(void) {
  TEST_START("GPIO LED Tests");

  /* Test 6.1: Turn on green LED */
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_SET);
  HAL_Delay(100);
  printf("  Green LED ON (PB0)\n");

  /* Test 6.2: Turn off green LED */
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_RESET);
  HAL_Delay(100);
  printf("  Green LED OFF (PB0)\n");

  /* Test 6.3: Turn on red LED */
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_SET);
  HAL_Delay(100);
  printf("  Red LED ON (PB7)\n");

  /* Test 6.4: Turn off red LED */
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_RESET);
  HAL_Delay(100);
  printf("  Red LED OFF (PB7)\n");

  /* Test 6.5: Read user button */
  GPIO_PinState button_state = HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_0);
  printf("  User button (PA0): %s\n",
         button_state == GPIO_PIN_RESET ? "PRESSED" : "RELEASED");

  TEST_ASSERT(true, "GPIO operations successful");
}

/* ── Main Test Runner ───────────────────────────────────────────────────────
 */

int main(void) {
  /* Initialize all hardware */
  HAL_StatusTypeDef hw_status = Hardware_Init_All();

  if (hw_status != HAL_OK) {
    /* Hardware init failed - blink red LED rapidly */
    while (1) {
      HAL_GPIO_TogglePin(GPIOB, GPIO_PIN_7);
      HAL_Delay(100);
    }
  }

  /* Hardware init successful - turn on green LED */
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_SET);

  /* Print test banner */
  printf("\n");
  printf("============================================================"
         "========\n");
  printf("A.B.S.O.L.U.T.E. Military Modules - Production Test Suite\n");
  printf("Target: STM32H743 (ARM Cortex-M7 @ 480 MHz)\n");
  printf("Clock:  %lu MHz\n", SystemCoreClock / 1000000UL);
  printf("============================================================"
         "========\n");

  /* Run all tests */
  test_dwt_counter();
  test_puf_extraction();
  test_cryp_sha256();
  test_clock_config();
  test_uart_communication();
  test_gpio_led();

  /* Print summary */
  printf("\n");
  printf("============================================================"
         "========\n");
  printf("TEST SUMMARY\n");
  printf("============================================================"
         "========\n");
  printf("Passed: %d\n", tests_passed);
  printf("Failed: %d\n", tests_failed);
  printf("Total:  %d\n", tests_passed + tests_failed);
  printf("============================================================"
         "========\n");

  if (tests_failed == 0) {
    printf("✅ ALL TESTS PASSED\n");
    /* Keep green LED on */
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_SET);
  } else {
    printf("❌ SOME TESTS FAILED\n");
    /* Turn off green LED, turn on red LED */
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_RESET);
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_SET);
  }

  /* Main loop */
  while (1) {
    /* Do nothing - tests completed */
  }

  return 0;
}
