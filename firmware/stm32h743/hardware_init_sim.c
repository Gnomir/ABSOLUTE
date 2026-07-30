/**
 * @file hardware_init_sim.c
 * @brief A.B.S.O.L.U.T.E. Military Modules - Simulation Implementation
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target Host Machine (x86_64) - Simulation Mode
 * @date 2026-05-15
 *
 * IMPLEMENTATION:
 *   This file provides simulation stubs for all hardware functions.
 *   Uses only standard C library - NO hardware dependencies.
 */

#include "hardware_init_sim.h"
#include <stdio.h>
#include <string.h>
#include <time.h>

#ifdef _WIN32
#include <windows.h>
#else
#include <unistd.h>
#endif

/* ── Global Variables ───────────────────────────────────────────────────────
 */

/**
 * Simulated DWT instance
 */
static DWT_Type g_dwt = {0};
DWT_Type *DWT = &g_dwt;

/**
 * Simulated UART handle
 */
UART_HandleTypeDef huart3 = {0};

/**
 * Simulated CRYP handle
 */
CRYP_HandleTypeDef hcryp = {0};

/**
 * Simulated GPIO state
 */
static int g_led_green_state = 0;
static int g_led_red_state = 0;

/* ── System Clock ───────────────────────────────────────────────────────────
 */

HAL_StatusTypeDef SystemClock_Config(void) {
  /* Simulation: Clock is already set via constant */
  return HAL_OK;
}

/* ── GPIO Initialization ────────────────────────────────────────────────────
 */

HAL_StatusTypeDef MX_GPIO_Init(void) {
  /* Simulation: No GPIO to initialize */
  return HAL_OK;
}

/* ── DWT Initialization ─────────────────────────────────────────────────────
 */

void DWT_Init(void) {
  /* Simulation: Initialize cycle counter from clock() */
  g_dwt.CYCCNT = (uint32_t)(clock() * (480000000.0 / CLOCKS_PER_SEC));
}

uint32_t perf_counter_us(void) {
  /* Simulation: Use clock() for millisecond accuracy */
  clock_t ticks = clock();
  double seconds = (double)ticks / CLOCKS_PER_SEC;
  return (uint32_t)(seconds * 1000000.0);
}

/* ── HAL_Delay ──────────────────────────────────────────────────────────────
 */

void HAL_Delay(uint32_t Delay_ms) {
#ifdef _WIN32
  Sleep(Delay_ms);
#else
  usleep(Delay_ms * 1000);
#endif
}

/* ── GPIO Operations ────────────────────────────────────────────────────────
 */

void HAL_GPIO_WritePin(void *GPIOx, uint16_t GPIO_Pin, GPIO_PinState PinState) {
  /* Simulation: Print LED state changes */
  if (GPIO_Pin == 0x0001U) {
    g_led_green_state = (PinState == GPIO_PIN_SET) ? 1 : 0;
    printf("  [GPIO] Green LED (PB0): %s\n",
           PinState == GPIO_PIN_SET ? "ON" : "OFF");
  } else if (GPIO_Pin == 0x0080U) {
    g_led_red_state = (PinState == GPIO_PIN_SET) ? 1 : 0;
    printf("  [GPIO] Red LED (PB7): %s\n",
           PinState == GPIO_PIN_SET ? "ON" : "OFF");
  }
}

GPIO_PinState HAL_GPIO_ReadPin(void *GPIOx, uint16_t GPIO_Pin) {
  /* Simulation: Button not pressed */
  return GPIO_PIN_RESET;
}

void HAL_GPIO_TogglePin(void *GPIOx, uint16_t GPIO_Pin) {
  if (GPIO_Pin == 0x0001U) {
    g_led_green_state = !g_led_green_state;
    printf("  [GPIO] Green LED (PB0): %s\n", g_led_green_state ? "ON" : "OFF");
  } else if (GPIO_Pin == 0x0080U) {
    g_led_red_state = !g_led_red_state;
    printf("  [GPIO] Red LED (PB7): %s\n", g_led_red_state ? "ON" : "OFF");
  }
}

/* ── Hardware Init Master ───────────────────────────────────────────────────
 */

HAL_StatusTypeDef Hardware_Init_All(void) {
  printf("[SIM] Initializing hardware (simulation mode)...\n");

  /* Step 1: HAL_Init (no-op in simulation) */
  printf("[SIM]   HAL_Init() - OK\n");

  /* Step 2: SystemClock_Config */
  SystemClock_Config();
  printf("[SIM]   SystemClock_Config() - 480 MHz (simulated)\n");

  /* Step 3: DWT_Init */
  DWT_Init();
  printf("[SIM]   DWT_Init() - Cycle counter started\n");

  /* Step 4: GPIO_Init */
  MX_GPIO_Init();
  printf("[SIM]   MX_GPIO_Init() - OK\n");

  /* Step 5: UART_Init */
  UART_HandleTypeDef huart3;
  MX_USART3_UART_Init(&huart3);
  printf("[SIM]   MX_USART3_UART_Init() - 115200 baud\n");

  /* Step 6: CRYP_Init */
  CRYP_Init(&hcryp);
  printf("[SIM]   CRYP_Init() - SHA-256 (simulation)\n");

  printf("[SIM] Hardware initialization complete.\n\n");

  return HAL_OK;
}

/* ── UART Initialization ────────────────────────────────────────────────────
 */

HAL_StatusTypeDef MX_USART3_UART_Init(UART_HandleTypeDef *huart) {
  huart->Instance = USART3;
  huart->Init.BaudRate = 115200;
  return HAL_OK;
}

HAL_StatusTypeDef HAL_UART_Transmit(UART_HandleTypeDef *huart, uint8_t *pData,
                                    uint16_t Size, uint32_t Timeout) {
  /* Simulation: Write to stdout */
  fwrite(pData, 1, Size, stdout);
  return HAL_OK;
}

/* ── CRYP Initialization ────────────────────────────────────────────────────
 */

HAL_StatusTypeDef CRYP_Init(CRYP_HandleTypeDef *hcryp) {
  hcryp->Instance = CRYP;
  return HAL_OK;
}

HAL_StatusTypeDef sha256_compute_hw(const uint8_t *input, size_t input_len,
                                    uint8_t *hash_out) {
  /* Simulation: Call software SHA-256 instead */
  /* Note: This requires military_modules.c to be linked */
  extern void sha256_compute(const uint8_t *input, size_t input_len,
                             uint8_t *hash_out);

  sha256_compute(input, input_len, hash_out);
  return HAL_OK;
}

/* ── PUF Extraction ─────────────────────────────────────────────────────────
 */

int PUF_ExtractSeed(char *seed_out) {
  if (!seed_out) {
    return MILITARY_ERROR_NULL_PTR;
  }

  /* Simulation: Return fixed test seed */
  const char *test_seed = "SIMULATED_PUF_SEED_NOT_FOR_PRODUCTION";
  strncpy(seed_out, test_seed, PUF_SEED_MAX_LEN - 1);
  seed_out[PUF_SEED_MAX_LEN - 1] = '\0';

  return MILITARY_SUCCESS;
}
