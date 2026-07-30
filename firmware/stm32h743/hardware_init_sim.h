/**
 * @file hardware_init_sim.h
 * @brief A.B.S.O.L.U.T.E. Military Modules - Simulation Hardware Stubs
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target Host Machine (x86_64) - Simulation Mode
 * @date 2026-05-15
 *
 * PURPOSE:
 *   This header provides simulation stubs for hardware-specific functions.
 *   It allows building and testing WITHOUT STM32 HAL library installed.
 *
 * SIMULATION MODE:
 *   - No hardware dependencies
 *   - Portable to any platform (Windows, Linux, macOS)
 *   - Uses standard C library only
 */

#ifndef HARDWARE_INIT_SIM_H
#define HARDWARE_INIT_SIM_H

#include <stddef.h>
#include <stdint.h>


/* ── Simulation Constants ───────────────────────────────────────────────────
 */

/**
 * Simulated System Clock: 480 MHz
 *
 * In simulation, this is just a constant for testing calculations.
 */
#define SystemCoreClock 480000000UL

/* ── Type Definitions (HAL stubs) ───────────────────────────────────────────
 */

/**
 * Simulated HAL Status
 */
typedef enum {
  HAL_OK = 0x00U,
  HAL_ERROR = 0x01U,
  HAL_BUSY = 0x02U,
  HAL_TIMEOUT = 0x03U
} HAL_StatusTypeDef;

/**
 * Simulated GPIO Pin State
 */
typedef enum { GPIO_PIN_RESET = 0U, GPIO_PIN_SET = 1U } GPIO_PinState;

/* ── GPIO Constants (simulation stubs) ──────────────────────────────────────
 */

#define GPIOB ((void *)0x01) /* Dummy pointer */
#define GPIO_PIN_0 ((uint16_t)0x0001U)
#define GPIO_PIN_7 ((uint16_t)0x0080U)

/* ── DWT Simulation Stub ────────────────────────────────────────────────────
 */

/**
 * Simulated DWT structure
 *
 * In simulation, we use a simple counter that increments.
 */
typedef struct {
  uint32_t CYCCNT; /* Cycle counter */
} DWT_Type;

/* Global simulated DWT instance */
extern DWT_Type *DWT;

/* ── Function Declarations ──────────────────────────────────────────────────
 */

/**
 * @brief Simulated SystemClock_Config
 *
 * In simulation mode, this is a no-op.
 * Clock frequency is set via SystemCoreClock constant.
 *
 * @return HAL_OK always
 */
HAL_StatusTypeDef SystemClock_Config(void);

/**
 * @brief Simulated GPIO initialization
 *
 * In simulation mode, this is a no-op.
 *
 * @return HAL_OK always
 */
HAL_StatusTypeDef MX_GPIO_Init(void);

/**
 * @brief Simulated DWT initialization
 *
 * In simulation mode, this starts a simple counter.
 */
void DWT_Init(void);

/**
 * @brief Get simulated timestamp in microseconds
 *
 * Uses clock() from time.h for millisecond accuracy.
 *
 * @return Timestamp in microseconds (simulated)
 */
uint32_t perf_counter_us(void);

/**
 * @brief Simulated HAL_Delay
 *
 * Uses platform-specific sleep function.
 *
 * @param Delay_ms Delay in milliseconds
 */
void HAL_Delay(uint32_t Delay_ms);

/**
 * @brief Simulated GPIO write pin
 *
 * In simulation mode, this prints to console.
 *
 * @param GPIOx GPIO port (ignored in simulation)
 * @param GPIO_Pin Pin number (ignored in simulation)
 * @param PinState Pin state (printed to console)
 */
void HAL_GPIO_WritePin(void *GPIOx, uint16_t GPIO_Pin, GPIO_PinState PinState);

/**
 * @brief Simulated GPIO read pin
 *
 * In simulation mode, this returns GPIO_PIN_RESET (button not pressed).
 *
 * @param GPIOx GPIO port (ignored in simulation)
 * @param GPIO_Pin Pin number (ignored in simulation)
 * @return GPIO_PIN_RESET (simulated button not pressed)
 */
GPIO_PinState HAL_GPIO_ReadPin(void *GPIOx, uint16_t GPIO_Pin);

/**
 * @brief Simulated GPIO toggle pin
 *
 * In simulation mode, this prints to console.
 *
 * @param GPIOx GPIO port (ignored in simulation)
 * @param GPIO_Pin Pin number (ignored in simulation)
 */
void HAL_GPIO_TogglePin(void *GPIOx, uint16_t GPIO_Pin);

/**
 * @brief Simulated Hardware initialization (master function)
 *
 * In simulation mode, this initializes the DWT counter.
 *
 * @return HAL_OK always
 */
HAL_StatusTypeDef Hardware_Init_All(void);

/* ── UART Simulation Stubs ──────────────────────────────────────────────────
 */

/**
 * Simulated UART handle
 */
typedef struct {
  void *Instance;
  struct {
    uint32_t BaudRate;
  } Init;
} UART_HandleTypeDef;

#define USART3 ((void *)0x03) /* Dummy pointer */
extern UART_HandleTypeDef huart3;

/**
 * @brief Simulated UART initialization
 *
 * @param huart Pointer to UART handle
 * @return HAL_OK always
 */
HAL_StatusTypeDef MX_USART3_UART_Init(UART_HandleTypeDef *huart);

/**
 * @brief Simulated UART transmit
 *
 * In simulation mode, this writes to stdout.
 *
 * @param huart Pointer to UART handle
 * @param pData Data to transmit
 * @param Size Data size
 * @param Timeout Timeout (ignored in simulation)
 * @return HAL_OK always
 */
HAL_StatusTypeDef HAL_UART_Transmit(UART_HandleTypeDef *huart, uint8_t *pData,
                                    uint16_t Size, uint32_t Timeout);

/* ── CRYP Simulation Stubs ──────────────────────────────────────────────────
 */

/**
 * Simulated CRYP handle
 */
typedef struct {
  void *Instance;
} CRYP_HandleTypeDef;

#define CRYP ((void *)0x04) /* Dummy pointer */
extern CRYP_HandleTypeDef hcryp;

/**
 * @brief Simulated CRYP initialization
 *
 * @param hcryp Pointer to CRYP handle
 * @return HAL_OK always
 */
HAL_StatusTypeDef CRYP_Init(CRYP_HandleTypeDef *hcryp);

/**
 * @brief Simulated SHA-256 computation
 *
 * In simulation mode, this calls software SHA-256.
 *
 * @param input Input data
 * @param input_len Input length
 * @param hash_out Output hash (32 bytes)
 * @return HAL_OK always
 */
HAL_StatusTypeDef sha256_compute_hw(const uint8_t *input, size_t input_len,
                                    uint8_t *hash_out);

/* ── PUF Simulation ─────────────────────────────────────────────────────────
 */

/**
 * @brief Simulated PUF seed extraction
 *
 * In simulation mode, this returns a fixed test seed.
 *
 * @param seed_out Output buffer for seed
 * @return 0 (success)
 */
int PUF_ExtractSeed(char *seed_out);

/* ── Error Codes ────────────────────────────────────────────────────────────
 */

#define MILITARY_SUCCESS 0
#define MILITARY_ERROR_NULL_PTR -1
#define MILITARY_ERROR_INVALID_LEN -2
/* Note: MILITARY_ERROR_PUF_FAIL is defined in military_modules.h */

/* ── Constants ──────────────────────────────────────────────────────────────
 */

#define SHA256_HASH_SIZE 32
#define SHA256_HEX_SIZE 64
#define PUF_SEED_MAX_LEN 64 /* Must match military_modules.h */
#define UNIT_ID_MAX_LEN 64
#define MISSION_ID_MAX_LEN 64

#endif /* HARDWARE_INIT_SIM_H */
