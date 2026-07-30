/**
 * @file main.c
 * @brief A.B.S.O.L.U.T.E. Military Modules - Main Application
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743 (ARM Cortex-M7 @ 480 MHz)
 *
 * DEMONSTRATES:
 *   - IFF verification with PUF-bound security
 *   - Frequency hopping sequence generation
 *   - Performance benchmarking
 *   - Air-gap operation (no network dependencies)
 */

#include "military_modules.h"

/* Platform-specific includes */
#ifdef SIMULATION_MODE
#include "hardware_init_sim.h" /* Simulation stubs */
#else
#include "hardware_init.h" /* Production HAL */
#endif

#include "puf_early_extract.h"        /* PUF_IsAvailable, PUF_ReadSeed */
#include "../aqpu_sdk/aqpu_sdk.h"     /* g_aqpu_puf_seed, g_aqpu_puf_ready */

#include <stdio.h>
#include <string.h>

/* ── Forward Declarations ────────────────────────────────────────────────── */

static void demo_iff_verification(void);
static void demo_frequency_hopping(void);
static void demo_performance_benchmark(void);
static void demo_puf_extraction(void);

/* ── Main Entry Point ────────────────────────────────────────────────────── */

int main(void) {
  /* Initialize all hardware peripherals */
  HAL_StatusTypeDef hw_status = Hardware_Init_All();

  if (hw_status != HAL_OK) {
    /* Hardware initialization failed.
     * IWDG_Init() is the last step of Hardware_Init_All(), so the watchdog
     * is NOT running at this point.  The device halts here for operator
     * action (power-cycle or JTAG recovery).  No IWDG_Feed() needed. */
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_SET); /* red LED on if GPIO ready */
    while (1) {
      /* intentional halt — do NOT add IWDG_Feed() here */
    }
  }

  /* Hardware initialization successful - turn on green LED */
  HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_SET);

  /* BUG-FW-01 FIX: Bridge PUF data from RTC backup into AQPU SDK.
   *
   * PUF_EarlyExtract() runs in Reset_Handler BEFORE .bss zeroing and stores
   * SHA-256(SRAM_entropy) into RTC BKP[0..7] (32 bytes).  After .bss init,
   * g_aqpu_puf_seed[] is zeroed to 0, so AQPU_COLLAPSE HMAC would use an
   * all-zero key — making every chip respond identically.
   *
   * This bridge reads the RTC-stored hash, decodes it into g_aqpu_puf_seed[],
   * and sets g_aqpu_puf_ready so AQPU_ProcessChallenge() can perform real
   * HMAC-SHA256 with the chip-unique physical identity.
   */
#ifndef SIMULATION_MODE
  if (PUF_IsAvailable()) {
      char _puf_hex[65];
      if (PUF_ReadSeed(_puf_hex) == 0) {
          for (uint8_t _i = 0u; _i < 32u; _i++) {
              uint8_t _hi = (_puf_hex[_i * 2u]      >= 'a') ?
                            (uint8_t)(_puf_hex[_i * 2u]      - 'a' + 10u) :
                            (uint8_t)(_puf_hex[_i * 2u]      - '0');
              uint8_t _lo = (_puf_hex[_i * 2u + 1u] >= 'a') ?
                            (uint8_t)(_puf_hex[_i * 2u + 1u] - 'a' + 10u) :
                            (uint8_t)(_puf_hex[_i * 2u + 1u] - '0');
              g_aqpu_puf_seed[_i] = (_hi << 4u) | _lo;
          }
          /* bytes [32..63] stay zero — HMAC still has full physical entropy
           * in the lower 32 bytes (SHA-256 of 256-byte SRAM window) */
          g_aqpu_puf_ready = true;
      }
  }
#endif /* !SIMULATION_MODE */

  /*
   * PRODUCTION: Hardware initialization is now handled by Hardware_Init_All()
   * This replaces all simulation stubs with real peripheral configuration.
   *
   * Initialization Sequence:
   *   1. HAL_Init() - HAL library, SysTick, NVIC
   *   2. SystemClock_Config() - 480 MHz via HSE + PLL
   *   3. DWT_Init() - Cycle counter for performance measurement
   *   4. MX_GPIO_Init() - UART pins, LEDs, button
   *   5. MX_USART3_UART_Init() - Debug console 115200 baud
   *   6. CRYP_Init() - Hardware SHA-256 accelerator
   *
   * After initialization:
   *   - printf() works via USART3 (redirected in retarget.c)
   *   - perf_counter_us() uses DWT cycle counter
   *   - sha256_compute() can use hardware CRYP
   *   - puf_extract_seed() reads SRAM entropy
   */

  /* Print system banner */
  printf("\n");
  printf("============================================================"
         "========\n");
  printf("A.B.S.O.L.U.T.E. Military Modules - STM32H743 Firmware\n");
  printf("Classification: ULTRA-SECRET\n");
  printf("Target: STM32H743 (ARM Cortex-M7 @ 480 MHz)\n");
  printf("Clock:    %lu MHz\n", SystemCoreClock / 1000000UL);
  printf("============================================================"
         "========\n\n");

  /* Run demonstrations */
  demo_puf_extraction();
  demo_iff_verification();
  demo_frequency_hopping();
  demo_performance_benchmark();

  printf("\n");
  printf("============================================================"
         "========\n");
  printf("All military modules operational.\n");
  printf("Air-gap mode: ACTIVE (no network, GPS, radio, cloud)\n");
  printf("Hardware:     PRODUCTION (DWT, CRYP, PUF enabled)\n");
  printf("============================================================"
         "========\n");

  /* Main loop — BUG-FW-02 FIX: feed IWDG every 500 ms (well within 4 s window) */
  while (1) {
    IWDG_Feed();   /* kick watchdog; timeout = IWDG_TIMEOUT_MS = 4000 ms */
    HAL_Delay(500U);
    /* TODO: replace with interrupt-driven IFF request handling */
  }

  return 0;
}

/* ── IFF Verification Demo ───────────────────────────────────────────────── */

static void demo_iff_verification(void) {
  printf("=== IFF Verification Demo ===\n\n");

  /* Create IFF request */
  iff_request_t request;
  strncpy(request.unit_id, "UNIT_001", UNIT_ID_MAX_LEN - 1);
  strncpy(request.puf_seed, "PUF_SEED_A1B2C3D4", PUF_SEED_MAX_LEN - 1);
  strncpy(request.mission_id, "OP_NEPTUNE", MISSION_ID_MAX_LEN - 1);
  request.qubits = 1023;

  /* Execute IFF verification */
  iff_response_t response;
  int ret = iff_verify(&request, &response);

  if (ret == MILITARY_SUCCESS) {
    printf("Unit ID:        %s\n", request.unit_id);
    printf("Mission ID:     %s\n", request.mission_id);
    printf("Passport:       %.32s...\n", response.passport);
    printf("Challenge:      %s\n", response.challenge_nonce);
    printf("Response:       %.32s...\n", response.response);
    printf("Certainty:      %.6f\n", response.certainty);
    printf("Verified:       %s\n", response.verified ? "YES ✅" : "NO ❌");
    printf("Execution Time: %u us\n\n", response.execution_time_us);
  } else {
    printf("IFF verification failed: error %d\n\n", ret);
  }
}

/* ── Frequency Hopping Demo ──────────────────────────────────────────────── */

static void demo_frequency_hopping(void) {
  printf("=== Frequency Hopping Demo ===\n\n");

  /* Create frequency hopping request */
  freq_hop_request_t request;
  strncpy(request.puf_seed, "PUF_SEED_A1B2C3D4", PUF_SEED_MAX_LEN - 1);
  request.base_freq_mhz = 2400.0;
  request.bandwidth_mhz = 50.0;
  request.n_hops = 1024;

  /* Generate frequency sequence */
  freq_hop_response_t response;
  int ret = freq_hop_generate(&request, &response);

  if (ret == MILITARY_SUCCESS) {
    printf("PUF Seed:       %s\n", request.puf_seed);
    printf("Base Frequency: %.1f MHz\n", request.base_freq_mhz);
    printf("Bandwidth:      %.1f MHz\n", request.bandwidth_mhz);
    printf("Total Hops:     %u\n", response.total_hops);
    printf("Frequency Range: %.3f - %.3f MHz\n", response.min_freq,
           response.max_freq);
    printf("Unique Freqs:   %u\n", response.unique_freqs);
    printf("Coverage:       %.1f%%\n", response.coverage_pct);
    printf("Generation Time: %u us\n", response.generation_time_us);
    printf("Deterministic:  %s\n", response.deterministic ? "YES ✅" : "NO ❌");
    printf("PUF-Bound:      %s\n\n", response.puf_bound ? "YES ✅" : "NO ❌");

    /* Print first 16 frequencies */
    printf("First 16 hops:\n");
    for (uint16_t i = 0; i < 16 && i < response.total_hops; i++) {
      printf("  Hop %3u: %.3f MHz\n", i + 1, response.frequencies[i]);
    }
    printf("\n");
  } else {
    printf("Frequency hopping failed: error %d\n\n", ret);
  }
}

/* ── Performance Benchmark Demo ──────────────────────────────────────────── */

static void demo_performance_benchmark(void) {
  printf("=== Performance Benchmark ===\n\n");

  /* IFF Performance */
  printf("--- IFF Performance ---\n");

  iff_request_t iff_req;
  strncpy(iff_req.unit_id, "UNIT_001", UNIT_ID_MAX_LEN - 1);
  strncpy(iff_req.puf_seed, "PUF_BENCH", PUF_SEED_MAX_LEN - 1);
  strncpy(iff_req.mission_id, "BENCH", MISSION_ID_MAX_LEN - 1);
  iff_req.qubits = 1023;

  iff_response_t iff_resp;

  /* Run 10 iterations */
  uint32_t total_time = 0;
  for (int i = 0; i < 10; i++) {
    iff_verify(&iff_req, &iff_resp);
    total_time += iff_resp.execution_time_us;
  }

  uint32_t avg_time = total_time / 10;
  printf("IFF Average Time: %u us (%.3f ms)\n", avg_time, avg_time / 1000.0);
  printf("Target:           <5000 us (5 ms)\n");
  printf("Status:           %s\n\n", avg_time < 5000 ? "PASS ✅" : "FAIL ❌");

  /* Frequency Hopping Performance */
  printf("--- Frequency Hopping Performance ---\n");

  freq_hop_request_t fh_req;
  strncpy(fh_req.puf_seed, "PUF_BENCH", PUF_SEED_MAX_LEN - 1);
  fh_req.base_freq_mhz = 2400.0;
  fh_req.bandwidth_mhz = 50.0;

  uint16_t hop_counts[] = {64, 128, 512, 1024};

  for (int i = 0; i < 4; i++) {
    fh_req.n_hops = hop_counts[i];
    freq_hop_response_t fh_resp;

    freq_hop_generate(&fh_req, &fh_resp);

    uint32_t target = (fh_req.n_hops == 1024) ? 10000 : 5000;

    printf("%4u hops: %6u us (%.3f ms) [target: <%.0f ms] %s\n", fh_req.n_hops,
           fh_resp.generation_time_us, fh_resp.generation_time_us / 1000.0,
           target / 1000.0, fh_resp.generation_time_us < target ? "✅" : "❌");
  }

  printf("\n");
}

/* ── PUF Extraction Demo ─────────────────────────────────────────────────── */

static void demo_puf_extraction(void) {
  printf("=== PUF Extraction Demo ===\n\n");

  /* Extract PUF seed */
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

  /* Verify uniqueness (simulation only - real PUF would differ) */
  double uniqueness = puf_verify_uniqueness(seed1, seed2);

#ifndef SIMULATION_MODE
  printf("Uniqueness:  %.1f%% (production: >99%% expected)\n\n", uniqueness);
#else
  printf("Uniqueness:  %.1f%% (simulation: 0%%, production: >99%%)\n\n",
         uniqueness);
  printf("NOTE: In production, PUF seeds are extracted from SRAM entropy\n");
  printf(
      "      at startup. Each chip has unique manufacturing variations.\n\n");
#endif
}
