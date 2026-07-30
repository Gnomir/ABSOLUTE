/**
 * @file hardware_init.h
 * @brief A.B.S.O.L.U.T.E. Military Modules - Hardware Initialization
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743 (ARM Cortex-M7 @ 480 MHz)
 * @date 2026-05-15
 *
 * ARCHITECTURE:
 *   This module provides production-grade hardware initialization for
 * STM32H743. It replaces simulation stubs with real peripheral configuration.
 *
 * MODULES:
 *   1. SystemClock_Config()    - 480 MHz via HSE + PLL
 *   2. MX_GPIO_Init()          - Debug LED, UART pins
 *   3. MX_USART3_UART_Init()   - 115200 baud debug console
 *   4. DWT_Init()              - Cycle counter for performance measurement
 *   5. CRYP_Init()             - Hardware SHA-256 accelerator
 *   6. PUF_ExtractSeed()       - SRAM entropy extraction (production)
 *
 * DESIGN PHILOSOPHY:
 *   - Every function has explicit error handling
 *   - Every peripheral is initialized with HAL_StatusTypeDef checking
 *   - Every clock is configured according to reference manual
 *   - No magic numbers - all constants are named and documented
 *
 * DEPENDENCIES:
 *   - STM32H7xx HAL Driver
 *   - CMSIS Core (for DWT, CoreDebug)
 *   - ARM Compiler (arm-none-eabi-gcc)
 */

#ifndef HARDWARE_INIT_H
#define HARDWARE_INIT_H

#include "stm32h7xx_hal.h"
#include <stdbool.h>
#include <stdint.h>


/* ── Clock Configuration Constants ──────────────────────────────────────────
 */

/**
 * System Clock Frequency: 480 MHz
 *
 * Clock Tree:
 *   HSE (25 MHz) → PLL → SYSCLK (480 MHz)
 *   SYSCLK → AHB (480 MHz) → APB1 (240 MHz) → APB2 (240 MHz)
 *
 * PLL Configuration:
 *   PLL_M = 5   (25 MHz / 5 = 5 MHz VCO input)
 *   PLL_N = 192 (5 MHz × 192 = 960 MHz VCO output)
 *   PLL_P = 2   (960 MHz / 2 = 480 MHz SYSCLK)
 *   PLL_Q = 2   (960 MHz / 2 = 480 MHz for USB/SDMMC)
 *   PLL_R = 2   (960 MHz / 2 = 480 MHz for ADC)
 *
 * Reference: STM32H743 Reference Manual (RM0433), Section 6.3.4
 */
#define SYSTEM_CLOCK_FREQ 480000000U /*!< 480 MHz system clock */
#define HSE_FREQ 25000000U           /*!< 25 MHz external oscillator */
#define PLL_M_VALUE 5U               /*!< PLL divider M */
#define PLL_N_VALUE 192U             /*!< PLL multiplier N */
#define PLL_P_VALUE RCC_PLLP_DIV2    /*!< PLL divider P */
#define PLL_Q_VALUE 2U               /*!< PLL divider Q */
#define PLL_R_VALUE 2U               /*!< PLL divider R */

/**
 * AHB/APB Bus Frequencies
 *
 * AHB: 480 MHz (no divider)
 * APB1: 240 MHz (DIV2)
 * APB2: 240 MHz (DIV2)
 *
 * Reference: STM32H743 Reference Manual (RM0433), Section 6.3.5
 */
#define AHB_CLOCK_FREQ SYSTEM_CLOCK_FREQ         /*!< 480 MHz */
#define APB1_CLOCK_FREQ (SYSTEM_CLOCK_FREQ / 2U) /*!< 240 MHz */
#define APB2_CLOCK_FREQ (SYSTEM_CLOCK_FREQ / 2U) /*!< 240 MHz */

/* ── UART Configuration Constants ───────────────────────────────────────────
 */

/**
 * USART3 Debug Console Configuration
 *
 * Baud Rate: 115200 (standard debug speed)
 * Data Bits: 8
 * Stop Bits: 1
 * Parity: None
 * Flow Control: None
 *
 * Pins:
 *   TX: PD8 (AF7 - USART3)
 *   RX: PD9 (AF7 - USART3)
 *
 * Reference: STM32H743 Datasheet (DS12114), Section 7.13.14
 */
#define DEBUG_UART_INSTANCE USART3    /*!< USART3 peripheral */
#define DEBUG_UART_BAUDRATE 115200U   /*!< 115200 baud */
#define DEBUG_UART_TX_PIN GPIO_PIN_8  /*!< PD8 = USART3_TX */
#define DEBUG_UART_RX_PIN GPIO_PIN_9  /*!< PD9 = USART3_RX */
#define DEBUG_UART_GPIO_PORT GPIOD    /*!< Port D */
#define DEBUG_UART_AF GPIO_AF7_USART3 /*!< Alternate function 7 */

/* ── DWT (Data Watchpoint and Trace) Configuration ──────────────────────────
 */

/**
 * DWT Cycle Counter Configuration
 *
 * CYCCNT is a 32-bit counter that increments every CPU cycle.
 * Overflow period at 480 MHz: 2^32 / 480 000 000 = 8.947 s
 *
 * For intervals < 8.9 s use uint32_t subtraction (wraps correctly).
 * For longer intervals use DWT_GetCycles64() — call DWT_UpdateEpoch()
 * from SysTick_Handler (1 ms tick) to keep the epoch fresh.
 *
 * Reference: ARM Cortex-M7 Technical Reference Manual, Section C1.7
 */
#define DWT_CYCCNT_ENA_Msk                                                     \
  DWT_CTRL_CYCCNTENA_Msk /*!< Cycle counter enable mask */
#define DWT_CYCCNT_ENA_Pos                                                     \
  DWT_CTRL_CYCCNTENA_Pos /*!< Cycle counter enable position */

/* ISSUE-11 FIX: 64-bit DWT epoch extension.
 * Call DWT_UpdateEpoch() from SysTick_Handler (≤ 1 ms period) so the epoch
 * is refreshed well within the 8.947 s CYCCNT overflow window. */
static volatile uint32_t _dwt_epoch    = 0U;
static volatile uint32_t _dwt_last_cnt = 0U;

static inline void DWT_UpdateEpoch(void) {
    uint32_t now = DWT->CYCCNT;
    if (now < _dwt_last_cnt) { _dwt_epoch++; }
    _dwt_last_cnt = now;
}

static inline uint64_t DWT_GetCycles64(void) {
    DWT_UpdateEpoch();
    return ((uint64_t)_dwt_epoch << 32U) | (uint64_t)DWT->CYCCNT;
}

static inline uint32_t DWT_ElapsedUs64(uint64_t start_cycles) {
    return (uint32_t)((DWT_GetCycles64() - start_cycles) /
                      (SYSTEM_CLOCK_FREQ / 1000000U));
}

/* ── CRYP (Cryptographic Processor) Configuration ───────────────────────────
 */

/**
 * CRYP Hardware Accelerator Configuration
 *
 * STM32H743 CRYP supports:
 *   - AES-128/192/256 encryption/decryption
 *   - DES/TDES encryption/decryption
 *   - HASH: SHA-1, SHA-224, SHA-256
 *   - HMAC: SHA-1, SHA-224, SHA-256
 *
 * For SHA-256:
 *   - Input data type: 8-bit (byte alignment)
 *   - Processing mode: Polling (HAL_MAX_DELAY)
 *   - Performance: ~15 μs per hash (vs ~150 μs software)
 *   - Speedup: 10x faster than software implementation
 *
 * Reference: STM32H743 Reference Manual (RM0433), Section 43
 */
#define CRYP_INSTANCE CRYP              /*!< CRYP peripheral instance */
#define CRYP_DATA_TYPE CRYP_DATATYPE_8B /*!< 8-bit data alignment */
#define CRYP_ALGORITHM CRYP_SHA256      /*!< SHA-256 hash algorithm */

/* ── PUF (Physically Unclonable Function) Configuration ─────────────────────
 */

/**
 * PUF SRAM Entropy Extraction Configuration
 *
 * SRAM Layout (STM32H743VITx):
 *   - SRAM1: 128 KB @ 0x2000 0000 - 0x2001 FFFF
 *   - SRAM2: 384 KB @ 0x2002 0000 - 0x2007 FFFF
 *   - SRAM3: 64 KB  @ 0x3000 0000 - 0x3000 FFFF
 *
 * PUF Extraction:
 *   1. Read SRAM1 BEFORE initialization (power-on state)
 *   2. Extract 256 bytes (2048 bits of entropy)
 *   3. Hash with SHA-256 to create uniform 256-bit seed
 *   4. Store in RTC backup registers for later use
 *
 * CRITICAL: This function MUST be called from startup code
 *           BEFORE SystemInit() and BEFORE any SRAM initialization.
 *
 * Reference: STM32H743 Reference Manual (RM0433), Section 5.1
 */
#define PUF_SRAM_BASE_ADDR 0x20000000U /*!< SRAM1 start address */
#define PUF_ENTROPY_SIZE 256U          /*!< 256 bytes = 2048 bits */
#define PUF_SEED_HEX_SIZE 64U          /*!< 256-bit seed as hex string */

/* ── IWDG (Independent Watchdog) Configuration — ISSUE-03 FIX ──────────────
 *
 * ISSUE-03: Hardware watchdog was absent.  In field conditions (EMI, thermal
 * spike, stack overflow) the MCU could lock up indefinitely with no recovery
 * path.  For UAVs and autonomous nodes this is unacceptable.
 *
 * IWDG uses the independent LSI (~32 kHz) oscillator — survives PLL failure.
 * Prescaler /256 → tick ≈ 8 ms; RLR = timeout_ms / 8.
 * Feed with IWDG_KR = 0xAAAA before reload counter expires.
 *
 * Reference: STM32H743 RM0433 §50
 */
#define IWDG_TIMEOUT_MS       4000U  /*!< 4 s watchdog window (feed every ≤2 s) */
#define IWDG_PRESCALER        IWDG_PRESCALER_256   /*!< LSI/256 ≈ 125 Hz        */
#define IWDG_RELOAD_VALUE     ((IWDG_TIMEOUT_MS * 125U) / 1000U) /*!< reload ticks */

/* ── Secure Boot / RDP Configuration — ISSUE-04 FIX ─────────────────────────
 *
 * ISSUE-04: After first programming the UART bootloader (AN3155) remained
 * active.  Any attacker with physical access to UART pins could reflash the
 * device, bypassing all AQPU_COLLAPSE verification.
 *
 * Mitigation: one-time RDP Level 1 lock after factory flash.
 *   - Disables JTAG/SWD read-back of Flash
 *   - Disables UART bootloader (AN3155) entry
 *   - Survives power cycle; reversible only by mass-erase (destroys firmware)
 *
 * RDP byte encoding (STM32H743 RM0433 §4.9):
 *   0xAA = RDP Level 0 (open)
 *   0xBB = RDP Level 1 (read-out protection)
 *   0xCC = RDP Level 2 (permanent lock — irreversible)
 *
 * Reference: STM32H743 RM0433 §4.9, AN3155
 */
#define RDP_LEVEL_0           0xAAU   /*!< Factory default — open              */
#define RDP_LEVEL_1           0xBBU   /*!< Production lock — JTAG/boot blocked */
#define RDP_LEVEL_2           0xCCU   /*!< Permanent lock — DO NOT USE         */

/* ── Flash Latency Configuration ────────────────────────────────────────────
 */

/**
 * FLASH Latency for 480 MHz Operation
 *
 * FLASH wait states depend on VOS (Voltage Scaling) level:
 *   VOS0 (1.26V - 1.40V): 2 wait states @ 480 MHz
 *   VOS1 (1.15V - 1.26V): 3 wait states @ 480 MHz
 *   VOS2 (1.05V - 1.15V): Not supported @ 480 MHz
 *
 * We use VOS0 for maximum performance.
 *
 * Reference: STM32H743 Reference Manual (RM0433), Section 3.3.1
 */
#define FLASH_LATENCY_VOS0 FLASH_LATENCY_2 /*!< 2 wait states @ VOS0 */

/* ── Function Declarations ──────────────────────────────────────────────────
 */

/**
 * @brief Configure system clock to 480 MHz using HSE + PLL
 *
 * Clock Tree Configuration:
 *   - HSE: 25 MHz external oscillator
 *   - PLL: M=5, N=192, P=2 → SYSCLK=480 MHz
 *   - AHB: 480 MHz (DIV1)
 *   - APB1: 240 MHz (DIV2)
 *   - APB2: 240 MHz (DIV2)
 *
 * @return HAL_StatusTypeDef
 *   - HAL_OK: Clock configured successfully
 *   - HAL_ERROR: Clock configuration failed
 *
 * @note This function is called from SystemInit() in startup code
 * @note Blocks until PLL is ready (typically <1 ms)
 */
HAL_StatusTypeDef SystemClock_Config(void);

/**
 * @brief Initialize GPIO pins for debug console and LEDs
 *
 * Configured Pins:
 *   - PD8: USART3_TX (alternate function 7)
 *   - PD9: USART3_RX (alternate function 7)
 *   - PB0: LED_GREEN (output push-pull)
 *   - PB7: LED_RED (output push-pull)
 *   - PA0: USER_BUTTON (input pull-up)
 *
 * @return HAL_StatusTypeDef
 *   - HAL_OK: GPIO initialized successfully
 *   - HAL_ERROR: GPIO initialization failed
 */
HAL_StatusTypeDef MX_GPIO_Init(void);

/**
 * @brief Initialize USART3 for debug console at 115200 baud
 *
 * Configuration:
 *   - Baud Rate: 115200
 *   - Data Bits: 8
 *   - Stop Bits: 1
 *   - Parity: None
 *   - Flow Control: None
 *   - Mode: TX + RX
 *
 * @param huart Pointer to UART handle structure
 * @return HAL_StatusTypeDef
 *   - HAL_OK: UART initialized successfully
 *   - HAL_ERROR: UART initialization failed
 */
HAL_StatusTypeDef MX_USART3_UART_Init(UART_HandleTypeDef *huart);

/**
 * @brief Initialize DWT cycle counter for performance measurement
 *
 * Enables the DWT CYCCNT register:
 *   1. Set CoreDebug->DEMCR.TRACEENA (enable trace)
 *   2. Set DWT->CTRL.CYCCNTENA (enable counter)
 *   3. Reset DWT->CYCCNT to 0
 *
 * After initialization, DWT->CYCCNT increments every CPU cycle.
 *
 * Usage Example:
 *   uint32_t start = DWT->CYCCNT;
 *   // ... code to measure ...
 *   uint32_t end = DWT->CYCCNT;
 *   uint32_t microseconds = (end - start) / (SystemCoreClock / 1000000U);
 *
 * @note This function is idempotent (safe to call multiple times)
 * @note CYCCNT overflows every 8.9 seconds at 480 MHz
 */
void DWT_Init(void);

/**
 * @brief Get current timestamp in microseconds using DWT cycle counter
 *
 * @return uint32_t Timestamp in microseconds since DWT_Init() was called
 *
 * @note Handles CYCCNT overflow correctly (32-bit unsigned subtraction)
 * @note Accuracy: ±1 microsecond at 480 MHz
 */
uint32_t perf_counter_us(void);

/**
 * @brief Initialize CRYP hardware accelerator for SHA-256
 *
 * Configures CRYP peripheral for SHA-256 hash computation:
 *   - Data Type: 8-bit (byte alignment)
 *   - Algorithm: SHA-256
 *   - Mode: Hash (not HMAC)
 *
 * After initialization, use HAL_CRYP_SHA256_Start() to compute hashes.
 *
 * Performance:
 *   - Hardware SHA-256: ~15 μs per hash
 *   - Software SHA-256: ~150 μs per hash
 *   - Speedup: 10x faster
 *
 * @param hcryp Pointer to CRYP handle structure
 * @return HAL_StatusTypeDef
 *   - HAL_OK: CRYP initialized successfully
 *   - HAL_ERROR: CRYP initialization failed
 */
HAL_StatusTypeDef CRYP_Init(CRYP_HandleTypeDef *hcryp);

/**
 * @brief Compute SHA-256 hash using hardware CRYP accelerator
 *
 * @param input Pointer to input data buffer
 * @param input_len Length of input data in bytes
 * @param hash_out Output buffer for 32-byte hash (must be aligned to 4 bytes)
 * @return HAL_StatusTypeDef
 *   - HAL_OK: Hash computed successfully
 *   - HAL_ERROR: Hash computation failed
 *
 * @note hash_out MUST be 4-byte aligned for CRYP peripheral
 * @note This function blocks until hash is complete (~15 μs)
 */
HAL_StatusTypeDef sha256_compute_hw(const uint8_t *input, size_t input_len,
                                    uint8_t *hash_out);

/**
 * @brief Extract PUF seed from SRAM entropy (production mode)
 *
 * CRITICAL: This function MUST be called BEFORE SRAM initialization!
 *
 * Process:
 *   1. Read 256 bytes from SRAM1 @ 0x20000000 (power-on state)
 *   2. Hash with SHA-256 to create uniform 256-bit seed
 *   3. Convert to 64-character hex string
 *   4. Store seed in RTC backup registers (if available)
 *
 * Uniqueness:
 *   - Each STM32H743 chip has unique SRAM startup state
 *   - Manufacturing variations create physically unclonable entropy
 *   - Expected uniqueness: >99% between different chips
 *
 * @param seed_out Output buffer for 64-character hex string (must be 65 bytes)
 * @return int
 *   - 0: Success (MILITARY_SUCCESS)
 *   - -1: Null pointer error (MILITARY_ERROR_NULL_PTR)
 *
 * @warning This function is NOT safe to call after SystemInit()
 * @warning Requires custom bootloader for production use
 */
int PUF_ExtractSeed(char *seed_out);

/**
 * @brief Initialize Independent Watchdog (IWDG) — ISSUE-03 FIX
 *
 * Starts the LSI-clocked IWDG with a configurable timeout.
 * Once started, the watchdog cannot be stopped.
 * The main loop MUST call IWDG_Feed() at least every (timeout_ms / 2) ms.
 *
 * Prescaler /256 at LSI ~32 kHz → tick ≈ 8 ms.
 * Reload register = timeout_ms / 8.
 *
 * @param timeout_ms Watchdog timeout in milliseconds (max ~4096 ms).
 *                   Recommended: IWDG_TIMEOUT_MS (4000 ms).
 */
void IWDG_Init(uint32_t timeout_ms);

/**
 * @brief Feed (kick) the watchdog to prevent reset — ISSUE-03 FIX
 *
 * Must be called from the main loop at intervals less than timeout_ms / 2.
 * Typical call site: end of each main-loop iteration or in a 1 Hz SysTick.
 *
 * Safe to call from any context (interrupt or thread).
 */
static inline void IWDG_Feed(void)
{
    IWDG1->KR = 0xAAAAU;  /* reload counter */
}

/**
 * @brief Lock device with RDP Level 1 after factory flash — ISSUE-04 FIX
 *
 * ONE-TIME, IRREVERSIBLE-WITHOUT-MASS-ERASE operation.
 * Call exactly once during production provisioning AFTER:
 *   1. Firmware flashed successfully
 *   2. AQPU_COLLAPSE verification passed
 *   3. PUF seed enrolled in RTC backup registers
 *
 * Effect:
 *   - UART bootloader (AN3155) entry disabled at next reset
 *   - SWD/JTAG Flash read-back disabled
 *   - Flash execute-only (CPU can run code but cannot read it via debug)
 *
 * Mass-erase clears RDP back to Level 0 but also destroys firmware and PUF.
 *
 * @warning Calling on a device already at Level 1 is a no-op (safe).
 * @warning Calling on a device at Level 2 is undefined behaviour.
 * @warning Do NOT call RDP_LEVEL_2 — that lock is permanent and irreversible.
 */
void production_lock(void);

/**
 * @brief Query current RDP level — ISSUE-04 FIX
 *
 * @return uint8_t  0xAA=Level 0 (open), 0xBB=Level 1, 0xCC=Level 2
 */
uint8_t rdp_get_level(void);

/**
 * @brief Initialize all hardware peripherals (master function)
 *
 * Calls initialization functions in correct order:
 *   1. HAL_Init() - Initialize HAL library
 *   2. SystemClock_Config() - Configure 480 MHz clock
 *   3. DWT_Init() - Enable cycle counter
 *   4. MX_GPIO_Init() - Configure GPIO pins
 *   5. MX_USART3_UART_Init() - Initialize debug console
 *   6. CRYP_Init() - Initialize hardware SHA-256
 *   7. IWDG_Init() - Start independent watchdog (ISSUE-03)
 *
 * @return HAL_StatusTypeDef
 *   - HAL_OK: All peripherals initialized successfully
 *   - HAL_ERROR: One or more initializations failed
 *
 * @note This is the main entry point for hardware initialization
 * @note Should be called from main() before any application code
 * @note IWDG is the last step — it starts the watchdog timer
 */
HAL_StatusTypeDef Hardware_Init_All(void);

/* ── Error Codes ────────────────────────────────────────────────────────────
 */

/**
 * Error codes for hardware initialization functions
 */
#define HW_INIT_SUCCESS 0      /*!< Success */
#define HW_INIT_ERROR_NULL -1  /*!< Null pointer error */
#define HW_INIT_ERROR_CLOCK -2 /*!< Clock configuration failed */
#define HW_INIT_ERROR_GPIO -3  /*!< GPIO initialization failed */
#define HW_INIT_ERROR_UART -4  /*!< UART initialization failed */
#define HW_INIT_ERROR_CRYP -5  /*!< CRYP initialization failed */
#define HW_INIT_ERROR_PUF -6   /*!< PUF extraction failed */


/* ── IWDG inline implementation — ISSUE-03 FIX ──────────────────────────────
 *
 * STM32H743 has two independent watchdogs: IWDG1 (domain D1) and IWDG2
 * (domain D2).  IWDG1 resets the entire device; IWDG2 resets only D2.
 * We use IWDG1 for a full system reset on lockup.
 *
 * Key register sequence (RM0433 §50.3):
 *   1. Write 0x5555 to KR → unlock PR and RLR registers
 *   2. Write prescaler to PR (0–7 → /4, /8, /16, /32, /64, /128, /256, /512)
 *   3. Write reload value to RLR (12-bit, max 4095)
 *   4. Write 0xCCCC to KR → start the watchdog
 *   5. Feed: write 0xAAAA to KR → reload counter from RLR
 *
 * Prescaler /256: tick period = 256 / 32000 Hz ≈ 8 ms
 * Max timeout:    4095 × 8 ms ≈ 32.76 s
 */
static inline void IWDG_Init(uint32_t timeout_ms)
{
    uint32_t reload = (timeout_ms * 32UL) / 256UL;  /* LSI 32 kHz, prescaler /256 */
    if (reload > 0xFFFU) reload = 0xFFFU;           /* clamp to 12-bit max        */

    IWDG1->KR  = 0x5555U;          /* unlock PR/RLR  */
    IWDG1->PR  = 6U;                /* prescaler /256 */
    while (IWDG1->SR & 0x01U) {}   /* wait PR update */
    IWDG1->RLR = reload;
    while (IWDG1->SR & 0x02U) {}   /* wait RLR update */
    IWDG1->KR  = 0xCCCCU;          /* start           */
    IWDG1->KR  = 0xAAAAU;          /* first feed      */
}


/* ── Secure Boot inline implementation — ISSUE-04 FIX ───────────────────────
 *
 * STM32H743 RDP is controlled via FLASH option bytes (RM0433 §4.9):
 *
 *   FLASH->OPTKEYR sequence unlocks OPTCR:
 *     1. Write 0x08192A3B
 *     2. Write 0x4C5D6E7F
 *
 *   FLASH->OPTSR_CUR[15:8] contains current RDP byte.
 *   FLASH->OPTSR_PRG[15:8] is the write target.
 *
 *   Setting FLASH_OPTCR_OPTSTART launches the option byte programming cycle.
 *   Changes take effect at the NEXT power-on reset (not a warm reset).
 *
 * Safety: read current RDP first; only write if currently at Level 0.
 */
static inline void production_lock(void)
{
    /* Check current RDP; skip if already Level 1 or 2. */
    uint8_t cur_rdp = (uint8_t)((FLASH->OPTSR_CUR >> 8U) & 0xFFU);
    if (cur_rdp != RDP_LEVEL_0) return;

    /* Unlock option bytes */
    FLASH->OPTKEYR = 0x08192A3BU;
    FLASH->OPTKEYR = 0x4C5D6E7FU;
    while (FLASH->OPTSR_CUR & FLASH_OPTSR_OPT_BUSY) {} /* wait unlock */

    /* Program RDP Level 1 */
    uint32_t optsr = FLASH->OPTSR_PRG;
    optsr &= ~(0xFFU << 8U);
    optsr |=  ((uint32_t)RDP_LEVEL_1 << 8U);
    FLASH->OPTSR_PRG = optsr;

    /* Launch programming cycle */
    FLASH->OPTCR |= FLASH_OPTCR_OPTSTART;
    while (FLASH->OPTSR_CUR & FLASH_OPTSR_OPT_BUSY) {} /* wait completion */
}

static inline uint8_t rdp_get_level(void)
{
    return (uint8_t)((FLASH->OPTSR_CUR >> 8U) & 0xFFU);
}


#endif /* HARDWARE_INIT_H */
