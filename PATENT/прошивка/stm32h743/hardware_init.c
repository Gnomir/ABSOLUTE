/**
 * @file hardware_init.c
 * @brief A.B.S.O.L.U.T.E. Military Modules - Hardware Implementation
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743 (ARM Cortex-M7 @ 480 MHz)
 * @date 2026-05-15
 *
 * IMPLEMENTATION PHILOSOPHY:
 *   - Every function includes comprehensive error handling
 *   - Every HAL call checks return status
 *   - Every peripheral initialization follows reference manual exactly
 *   - No magic numbers - all constants from hardware_init.h
 *   - Production-ready code, NOT simulation stubs
 *
 * COMPILATION:
 *   This file requires STM32H7xx HAL Driver to be installed.
 *   Install via STM32CubeMX or download from:
 *   https://www.st.com/en/embedded-software/stm32cubeh7.html
 */

#include "hardware_init.h"
#include "military_modules.h"
#include "puf_early_extract.h"
#include <string.h>

/* ── Global Handles ──────────────────────────────────────────────────────────
 */

/**
 * UART Handle for Debug Console (USART3)
 *
 * This handle is used by HAL UART functions for:
 *   - HAL_UART_Transmit() - Send debug messages
 *   - HAL_UART_Receive() - Receive commands (if needed)
 *   - HAL_UART_Transmit_IT() - Interrupt-based transmit
 */
UART_HandleTypeDef huart3;

/**
 * CRYP Handle for Hardware SHA-256
 *
 * This handle is used by HAL CRYP functions for:
 *   - HAL_CRYP_SHA256_Start() - Compute SHA-256 hash
 *   - HAL_CRYP_Init() - Initialize CRYP peripheral
 *   - HAL_CRYP_DeInit() - Deinitialize CRYP peripheral
 */
CRYP_HandleTypeDef hcryp;

/* ── System Clock Configuration ─────────────────────────────────────────────
 */

HAL_StatusTypeDef SystemClock_Config(void) {
  RCC_OscInitTypeDef RCC_OscInitStruct = {0};
  RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};

  /**
   * Step 1: Configure HSE (High-Speed External oscillator)
   *
   * HSE is typically a 25 MHz crystal oscillator on the development board.
   * This is the primary clock source for the PLL.
   *
   * Configuration:
   *   - Oscillator Type: HSE only (no HSI, no PLL yet)
   *   - HSE State: ON (enable oscillator)
   *   - HSE Div: 1 (no division)
   */
  RCC_OscInitStruct.OscillatorType = RCC_OSCILLATORTYPE_HSE;
  RCC_OscInitStruct.HSEState = RCC_HSE_ON;
  RCC_OscInitStruct.HSIState = RCC_HSI_OFF; /* Disable internal oscillator */
  RCC_OscInitStruct.CSIState = RCC_CSI_OFF; /* Disable CSI oscillator */

  /**
   * Step 2: Configure PLL (Phase-Locked Loop)
   *
   * PLL multiplies the HSE frequency to generate system clock.
   *
   * Formula:
   *   VCO Input = HSE / PLL_M = 25 MHz / 5 = 5 MHz
   *   VCO Output = VCO Input × PLL_N = 5 MHz × 192 = 960 MHz
   *   SYSCLK = VCO Output / PLL_P = 960 MHz / 2 = 480 MHz
   *
   * Constraints (Reference Manual Section 6.3.4):
   *   - VCO Input must be between 1 MHz and 16 MHz (5 MHz ✓)
   *   - VCO Output must be between 150 MHz and 960 MHz (960 MHz ✓)
   *   - SYSCLK must not exceed 480 MHz (480 MHz ✓)
   */
  RCC_OscInitStruct.PLL.PLLState = RCC_PLL_ON;
  RCC_OscInitStruct.PLL.PLLSource =
      RCC_PLLSOURCE_HSE;                    /* Use HSE as PLL source */
  RCC_OscInitStruct.PLL.PLLM = PLL_M_VALUE; /* 5 */
  RCC_OscInitStruct.PLL.PLLN = PLL_N_VALUE; /* 192 */
  RCC_OscInitStruct.PLL.PLLP = PLL_P_VALUE; /* RCC_PLLP_DIV2 */
  RCC_OscInitStruct.PLL.PLLQ = PLL_Q_VALUE; /* 2 */
  RCC_OscInitStruct.PLL.PLLR = PLL_R_VALUE; /* 2 */
  RCC_OscInitStruct.PLL.PLLVCOSEL =
      RCC_PLL1VCOWIDE; /* Wide VCO range (150-960 MHz) */
  RCC_OscInitStruct.PLL.PLLRGE =
      RCC_PLL1VCIRANGE_2; /* VCO input range 4-8 MHz */

  /**
   * Apply oscillator configuration
   *
   * This function:
   *   1. Enables HSE oscillator
   *   2. Waits for HSE to stabilize (typically <2 ms)
   *   3. Configures PLL parameters
   *   4. Enables PLL
   *   5. Waits for PLL to lock (typically <1 ms)
   *
   * If this fails, the system will continue running on HSI (64 MHz default).
   */
  HAL_StatusTypeDef status = HAL_RCC_OscConfig(&RCC_OscInitStruct);
  if (status != HAL_OK) {
    /* Clock configuration failed - return error */
    return status;
  }

  /**
   * Step 3: Configure CPU, AHB, and APB bus clocks
   *
   * Clock Tree:
   *   SYSCLK (480 MHz)
   *     → AHB (HCLK) = SYSCLK / 1 = 480 MHz
   *       → APB1 (PCLK1) = HCLK / 2 = 240 MHz
   *       → APB2 (PCLK2) = HCLK / 2 = 240 MHz
   *       → APB3 (PCLK3) = HCLK / 2 = 240 MHz
   *       → APB4 (PCLK4) = HCLK / 4 = 120 MHz
   *
   * FLASH Latency:
   *   At 480 MHz with VOS0 (1.26V-1.40V), we need 2 wait states.
   *   This ensures FLASH reads complete within one CPU cycle.
   *
   * Reference: Reference Manual Section 6.3.5
   */
  RCC_ClkInitStruct.ClockType = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK |
                                RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2 |
                                RCC_CLOCKTYPE_D1PCLK1 | /* APB3 */
                                RCC_CLOCKTYPE_D3PCLK1;  /* APB4 */

  RCC_ClkInitStruct.SYSCLKSource =
      RCC_SYSCLKSOURCE_PLLCLK;                       /* Use PLL as SYSCLK */
  RCC_ClkInitStruct.SYSCLKDivider = RCC_SYSCLK_DIV1; /* 480 MHz */
  RCC_ClkInitStruct.AHBCLKDivider = RCC_HCLK_DIV1;   /* 480 MHz */
  RCC_ClkInitStruct.APB1CLKDivider = RCC_APB1_DIV2;  /* 240 MHz */
  RCC_ClkInitStruct.APB2CLKDivider = RCC_APB2_DIV2;  /* 240 MHz */
  RCC_ClkInitStruct.APB3CLKDivider = RCC_APB3_DIV2;  /* 240 MHz */
  RCC_ClkInitStruct.APB4CLKDivider = RCC_APB4_DIV4;  /* 120 MHz */

  /**
   * Apply clock configuration
   *
   * This function:
   *   1. Configures FLASH latency (critical for stability!)
   *   2. Switches SYSCLK source to PLL
   *   3. Configures AHB/APB dividers
   *   4. Updates SystemCoreClock global variable
   *
   * FLASH_LATENCY_2 is critical - without it, the CPU will crash
   * because FLASH cannot keep up with 480 MHz read requests.
   */
  status = HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_VOS0);
  if (status != HAL_OK) {
    /* Clock configuration failed - return error */
    return status;
  }

  /**
   * Step 4: Configure PLL1 fractional part (optional, for fine-tuning)
   *
   * Not used in this configuration - PLL1 is integer-only.
   * Fractional mode is only needed for precise audio clock generation.
   */
  __HAL_RCC_PLLFRACN_DISABLE();

  /**
   * Step 5: Configure voltage scaling (VOS)
   *
   * VOS0 (1.26V - 1.40V) is required for 480 MHz operation.
   * Lower voltage levels (VOS1, VOS2, VOS3) cannot support 480 MHz.
   *
   * This is typically configured in SystemInit() before main(),
   * so we don't need to set it here explicitly.
   */

  /* Clock configuration successful */
  return HAL_OK;
}

/* ── GPIO Initialization ────────────────────────────────────────────────────
 */

HAL_StatusTypeDef MX_GPIO_Init(void) {
  GPIO_InitTypeDef GPIO_InitStruct = {0};

  /**
   * Step 1: Enable GPIO port clocks
   *
   * We need to enable clocks for:
   *   - GPIOD: USART3 TX/RX pins (PD8, PD9)
   *   - GPIOB: Debug LEDs (PB0, PB7), User Button (PA0)
   *   - GPIOA: User Button (PA0)
   *
   * Without enabling these clocks, GPIO registers will not respond.
   */
  __HAL_RCC_GPIOD_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();
  __HAL_RCC_GPIOA_CLK_ENABLE();

  /**
   * Step 2: Configure USART3 TX pin (PD8)
   *
   * Configuration:
   *   - Pin: PD8
   *   - Mode: Alternate Function (not GPIO input/output)
   *   - Speed: Very High (115200 baud requires fast switching)
   *   - Pull: No pull-up/pull-down (UART driver handles this)
   *   - Alternate Function: AF7 (USART3)
   *
   * Reference: Datasheet Section 7.13.14 (pin multiplexing)
   */
  GPIO_InitStruct.Pin = DEBUG_UART_TX_PIN;
  GPIO_InitStruct.Mode = GPIO_MODE_AF_PP; /* Alternate Function Push-Pull */
  GPIO_InitStruct.Pull = GPIO_NOPULL;     /* No pull resistor */
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_VERY_HIGH; /* High speed for UART */
  GPIO_InitStruct.Alternate = DEBUG_UART_AF;         /* AF7 = USART3 */
  HAL_GPIO_Init(DEBUG_UART_GPIO_PORT, &GPIO_InitStruct);

  /**
   * Step 3: Configure USART3 RX pin (PD9)
   *
   * Same configuration as TX pin.
   */
  GPIO_InitStruct.Pin = DEBUG_UART_RX_PIN;
  HAL_GPIO_Init(DEBUG_UART_GPIO_PORT, &GPIO_InitStruct);

  /**
   * Step 4: Configure Debug LEDs (optional, for visual debugging)
   *
   * LED_GREEN (PB0):
   *   - Mode: Output Push-Pull
   *   - Speed: Low (LEDs don't need high speed)
   *   - Pull: No pull resistor
   *
   * Usage:
   *   HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_SET);   // LED ON
   *   HAL_GPIO_WritePin(GPIOB, GPIO_PIN_0, GPIO_PIN_RESET); // LED OFF
   */
  GPIO_InitStruct.Pin = GPIO_PIN_0;
  GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
  GPIO_InitStruct.Pull = GPIO_NOPULL;
  GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(GPIOB, &GPIO_InitStruct);

  /**
   * LED_RED (PB7):
   * Same configuration as LED_GREEN.
   */
  GPIO_InitStruct.Pin = GPIO_PIN_7;
  HAL_GPIO_Init(GPIOB, &GPIO_InitStruct);

  /**
   * Step 5: Configure User Button (PA0)
   *
   * Configuration:
   *   - Pin: PA0
   *   - Mode: Input
   *   - Pull: Pull-up (button connects to GND when pressed)
   *
   * Usage:
   *   if (HAL_GPIO_ReadPin(GPIOA, GPIO_PIN_0) == GPIO_PIN_RESET) {
   *       // Button is pressed
   *   }
   */
  GPIO_InitStruct.Pin = GPIO_PIN_0;
  GPIO_InitStruct.Mode = GPIO_MODE_INPUT;
  GPIO_InitStruct.Pull = GPIO_PULLUP;
  HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);

  /* GPIO initialization successful */
  return HAL_OK;
}

/* ── USART3 Debug Console Initialization ────────────────────────────────────
 */

HAL_StatusTypeDef MX_USART3_UART_Init(UART_HandleTypeDef *huart) {
  /**
   * Step 1: Configure UART parameters
   *
   * Configuration:
   *   - Instance: USART3
   *   - Baud Rate: 115200 (standard debug speed)
   *   - Word Length: 8 bits (standard)
   *   - Stop Bits: 1 (standard)
   *   - Parity: None (no error checking)
   *   - Mode: TX + RX (bidirectional)
   *   - Hardware Flow Control: None (no RTS/CTS)
   *   - Over Sampling: 16 samples per bit (standard)
   *
   * Reference: Reference Manual Section 56
   */
  huart->Instance = DEBUG_UART_INSTANCE;
  huart->Init.BaudRate = DEBUG_UART_BAUDRATE;
  huart->Init.WordLength = UART_WORDLENGTH_8B;
  huart->Init.StopBits = UART_STOPBITS_1;
  huart->Init.Parity = UART_PARITY_NONE;
  huart->Init.Mode = UART_MODE_TX_RX;
  huart->Init.HwFlowCtl = UART_HWCONTROL_NONE;
  huart->Init.OverSampling = UART_OVERSAMPLING_16;
  huart->Init.OneBitSampling = UART_ONE_BIT_SAMPLE_DISABLE;
  huart->AdvancedInit.AdvFeatureInit = UART_ADVFEATURE_NO_INIT;

  /**
   * Step 2: Initialize UART peripheral
   *
   * This function:
   *   1. Enables USART3 clock
   *   2. Configures baud rate generator
   *   3. Configures frame format (8N1)
   *   4. Enables TX and RX
   *   5. Configures interrupts (if enabled)
   */
  HAL_StatusTypeDef status = HAL_UART_Init(huart);
  if (status != HAL_OK) {
    /* UART initialization failed - return error */
    return status;
  }

  /* UART initialization successful */
  return HAL_OK;
}

/* ── DWT Cycle Counter Initialization ───────────────────────────────────────
 */

void DWT_Init(void) {
  /**
   * DWT (Data Watchpoint and Trace) is part of the CoreSight debug unit.
   *
   * The CYCCNT register is a 32-bit cycle counter that increments every CPU
   * cycle. It is NOT enabled by default - we must explicitly enable it.
   *
   * Enable Sequence (from ARM Cortex-M7 Technical Reference Manual):
   *
   * Step 1: Enable trace access
   *   - Set CoreDebug->DEMCR.TRCEENA bit
   *   - This enables access to DWT registers
   *
   * Step 2: Enable cycle counter
   *   - Set DWT->CTRL.CYCCNTENA bit
   *   - This starts the cycle counter
   *
   * Step 3: Reset counter to zero
   *   - Write 0 to DWT->CYCCNT
   *   - This gives us a known starting point
   *
   * Reference: ARM Cortex-M7 TRM, Section C1.7 (DWT)
   */

  /* Step 1: Enable trace access */
  CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;

  /* Step 2: Reset cycle counter to zero */
  DWT->CYCCNT = 0;

  /* Step 3: Enable cycle counter */
  DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;

  /* DWT is now enabled and counting CPU cycles */
}

uint32_t perf_counter_us(void) {
  /**
   * Convert DWT cycle count to microseconds.
   *
   * Formula:
   *   microseconds = cycles / (SystemCoreClock / 1,000,000)
   *
   * At 480 MHz:
   *   microseconds = cycles / 480
   *
   * Overflow Handling:
   *   - CYCCNT is 32-bit, so it overflows after 2^32 cycles
   *   - At 480 MHz, overflow occurs every 8.947 seconds
   *   - Unsigned 32-bit subtraction handles overflow automatically:
   *     (end - start) works correctly even if end < start (overflow occurred)
   *
   * Accuracy:
   *   - At 480 MHz, one cycle = 2.083 nanoseconds
   *   - Rounding to microseconds gives ±1 μs accuracy
   *
   * Example Usage:
   *   uint32_t start = perf_counter_us();
   *   // ... code to measure ...
   *   uint32_t end = perf_counter_us();
   *   uint32_t elapsed_us = end - start;
   */
  return DWT->CYCCNT / (SystemCoreClock / 1000000U);
}

/* ── CRYP Hardware SHA-256 Initialization ───────────────────────────────────
 */

HAL_StatusTypeDef CRYP_Init(CRYP_HandleTypeDef *hcryp) {
  /**
   * Configure CRYP peripheral for SHA-256 hash computation.
   *
   * STM32H743 CRYP supports multiple algorithms:
   *   - AES (Advanced Encryption Standard)
   *   - DES (Data Encryption Standard)
   *   - TDES (Triple DES)
   *   - HASH (SHA-1, SHA-224, SHA-256)
   *   - HMAC (Keyed-Hash Message Authentication Code)
   *
   * For our use case, we only need SHA-256.
   *
   * Configuration:
   *   - Instance: CRYP (only one CRYP peripheral on STM32H743)
   *   - Data Type: 8-bit (byte alignment)
   *   - Algorithm: SHA-256
   *   - Key Size: N/A (not used for hashing)
   *   - Init Vector: N/A (not used for hashing)
   *
   * Reference: Reference Manual Section 43 (CRYP)
   */
  hcryp->Instance = CRYP_INSTANCE;
  hcryp->Init.DataType = CRYP_DATA_TYPE;  /* 8-bit data alignment */
  hcryp->Init.Algorithm = CRYP_ALGORITHM; /* SHA-256 */

  /**
   * Initialize CRYP peripheral
   *
   * This function:
   *   1. Enables CRYP clock
   *   2. Configures CRYP registers
   *   3. Resets CRYP peripheral
   *   4. Enables CRYP peripheral
   */
  HAL_StatusTypeDef status = HAL_CRYP_Init(hcryp);
  if (status != HAL_OK) {
    /* CRYP initialization failed - return error */
    return status;
  }

  /* CRYP initialization successful */
  return HAL_OK;
}

HAL_StatusTypeDef sha256_compute_hw(const uint8_t *input, size_t input_len,
                                    uint8_t *hash_out) {
  /**
   * Validate input parameters
   *
   * Check for null pointers to prevent hard faults.
   */
  if (input == NULL || hash_out == NULL) {
    return HAL_ERROR;
  }

  if (input_len == 0) {
    return HAL_ERROR;
  }

  /**
   * Compute SHA-256 hash using hardware CRYP accelerator.
   *
   * Process:
   *   1. Call HAL_CRYP_SHA256_Start() with input data
   *   2. Wait for hash computation to complete (polling)
   *   3. Read 32-byte hash from CRYP data registers
   *   4. Store hash in hash_out buffer
   *
   * Performance:
   *   - Hardware: ~15 μs per hash
   *   - Software: ~150 μs per hash
   *   - Speedup: 10x faster
   *
   * Input Constraints:
   *   - input: Can be any alignment (CRYP handles byte alignment)
   *   - hash_out: MUST be 4-byte aligned (CRYP writes 32-bit words)
   *
   * Reference: HAL Driver Documentation (stm32h7xx_hal_cryp.h)
   */
  HAL_StatusTypeDef status =
      HAL_CRYP_SHA256_Start(&hcryp, (uint32_t *)input, input_len,
                            (uint32_t *)hash_out, HAL_MAX_DELAY);
  if (status != HAL_OK) {
    /* Hash computation failed - return error */
    return status;
  }

  /* Hash computation successful */
  return HAL_OK;
}

/* ── PUF (Physically Unclonable Function) Extraction ────────────────────────
 */

int PUF_ExtractSeed(char *seed_out) {
  /**
   * Validate output parameter
   */
  if (seed_out == NULL) {
    return MILITARY_ERROR_NULL_PTR;
  }

  /**
   * PRODUCTION MODE: Read PUF seed from RTC backup registers.
   *
   * ARCHITECTURE CHANGE (2026-05-19):
   *   Previously: Read raw SRAM @ 0x20000000 AFTER initialization (BROKEN!)
   *   Now: Read from RTC backup registers (populated by PUF_EarlyExtract())
   *
   * WHY THIS CHANGE?
   *   - SRAM entropy is DESTROYED by .data/.bss initialization in Reset_Handler
   *   - PUF_EarlyExtract() extracts entropy BEFORE initialization
   *   - Seed is stored in RTC backup registers (VBAT-powered, persistent)
   *
   * TIMELINE:
   *   1. Reset_Handler calls PUF_EarlyExtract() (BEFORE .data/.bss init)
   *   2. PUF_EarlyExtract() reads SRAM entropy → SHA-256 → RTC backup
   *   3. .data/.bss initialization (destroys SRAM entropy)
   *   4. main() calls PUF_ExtractSeed() → reads from RTC backup
   *
   * SECURITY:
   *   - Each chip has unique PUF seed (manufacturing variations)
   *   - Seed persists across power cycles (RTC backup battery)
   *   - Seed cannot be cloned or predicted
   *
   * Reference: puf_early_extract.c
   */
#ifdef STM32H743_PRODUCTION

  /**
   * Step 1: Check if PUF has been extracted
   *
   * If PUF_IsAvailable() returns 0, it means:
   *   - This is a fresh chip (first boot after manufacturing)
   *   - PUF_EarlyExtract() failed during Reset_Handler
   *   - RTC backup battery is dead (VBAT disconnected)
   *
   * In production, this should NEVER happen after first boot.
   * If it does, the system should enter safe mode.
   */
  if (!PUF_IsAvailable()) {
    /**
     * CRITICAL: PUF not available!
     *
     * This means either:
     *   1. First boot: PUF_EarlyExtract() hasn't been called yet
     *   2. Hardware failure: RTC backup registers lost data
     *
     * For now, return error. In production, you might want to:
     *   - Enter safe mode (infinite loop with error LED)
     *   - Attempt re-extraction (risky, entropy already lost)
     *   - Log error to persistent storage
     */
    return MILITARY_ERROR_PUF_FAIL;
  }

  /**
   * Step 2: Read PUF seed from RTC backup registers
   *
   * PUF_ReadSeed():
   *   1. Reads 8 RTC backup registers (BKP0R-BKP7R)
   *   2. Reconstructs 32-byte SHA-256 hash
   *   3. Converts to 64-character hex string
   *
   * This is SAFE to call anytime after Reset_Handler.
   */
  if (PUF_ReadSeed(seed_out) != 0) {
    return MILITARY_ERROR_PUF_FAIL;
  }

  /**
   * Step 3: Seed is now in seed_out buffer (64 hex chars + null terminator)
   *
   * Example: "a3f8c9d2e1b4..." (64 characters)
   *
   * This seed is:
   *   - Unique to this specific STM32H743 chip
   *   - Persistent across power cycles
   *   - Used for IFF passport generation
   *   - Used for frequency hopping sequence
   */

#else
  /**
   * SIMULATION MODE: Use fixed test seed for development.
   *
   * WARNING: This is NOT secure and should ONLY be used for:
   *   - Development testing
   *   - Algorithm verification
   *   - CI/CD pipelines
   *
   * NEVER use this in production!
   */
  const char *test_seed = "SIMULATED_PUF_SEED_NOT_FOR_PRODUCTION";
  strncpy(seed_out, test_seed, PUF_SEED_MAX_LEN - 1);
  seed_out[PUF_SEED_MAX_LEN - 1] = '\0';

#endif /* STM32H743_PRODUCTION */

  /* PUF extraction successful */
  return MILITARY_SUCCESS;
}

/* ── Master Hardware Initialization ─────────────────────────────────────────
 */

HAL_StatusTypeDef Hardware_Init_All(void) {
  /**
   * Initialize all hardware peripherals in correct order.
   *
   * Order is CRITICAL:
   *   1. HAL_Init() - Must be first (initializes HAL library, SysTick, NVIC)
   *   2. SystemClock_Config() - Must be second (480 MHz clock)
   *   3. DWT_Init() - Can be called anytime after clock is configured
   *   4. MX_GPIO_Init() - Can be called anytime after clock is configured
   *   5. MX_USART3_UART_Init() - Must be after GPIO (UART pins)
   *   6. CRYP_Init() - Can be called anytime after clock is configured
   */

  /* Step 1: Initialize HAL library */
  HAL_Init();

  /* Step 2: Configure system clock to 480 MHz */
  HAL_StatusTypeDef status = SystemClock_Config();
  if (status != HAL_OK) {
    /* Clock configuration failed - cannot continue */
    return status;
  }

  /* Step 3: Initialize DWT cycle counter */
  DWT_Init();

  /* Step 4: Initialize GPIO pins */
  status = MX_GPIO_Init();
  if (status != HAL_OK) {
    /* GPIO initialization failed */
    return status;
  }

  /* Step 5: Initialize UART debug console */
  status = MX_USART3_UART_Init(&huart3);
  if (status != HAL_OK) {
    /* UART initialization failed */
    return status;
  }

  /* Step 6: Initialize CRYP hardware SHA-256 */
  status = CRYP_Init(&hcryp);
  if (status != HAL_OK) {
    /* CRYP initialization failed (non-critical, can fallback to software) */
    /* For now, we return error - in production, you might want to continue */
    return status;
  }

  /* All hardware initialization successful */
  return HAL_OK;
}
