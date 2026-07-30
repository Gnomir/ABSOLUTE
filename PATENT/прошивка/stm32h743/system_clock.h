/**
 * @file system_clock.h
 * @brief A.B.S.O.L.U.T.E. - System Clock Configuration Interface
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743 (ARM Cortex-M7 @ 480 MHz)
 * @date 2026-05-19
 *
 * PUBLIC API for production-grade clock configuration.
 */

#ifndef SYSTEM_CLOCK_H
#define SYSTEM_CLOCK_H

#include <stdbool.h>
#include <stdint.h>


/** Clock configuration status codes */
typedef enum {
  CLOCK_SUCCESS = 0,              /*!< Configuration successful */
  CLOCK_ERROR_HSE_FAILED = -1,    /*!< HSE oscillator failed to start */
  CLOCK_ERROR_VOS_FAILED = -2,    /*!< Voltage scaling configuration failed */
  CLOCK_ERROR_FLASH_LATENCY = -3, /*!< FLASH latency configuration failed */
  CLOCK_ERROR_PLL_FAILED = -4,    /*!< PLL failed to lock */
  CLOCK_ERROR_SWITCH_FAILED = -5  /*!< Clock switch to PLL failed */
} clock_status_t;

/**
 * System Clock Configuration - Production Grade
 *
 * @return CLOCK_SUCCESS on success, error code on failure
 */
clock_status_t SystemClock_Config_Production(void);

/**
 * Get current system clock frequency
 *
 * @return System clock frequency in Hz
 */
uint32_t SystemClock_GetFrequency(void);

/**
 * Check if clock tree is stable (PLL locked, VOS0 active)
 *
 * @return true if stable, false if unstable
 */
bool SystemClock_IsStable(void);

/**
 * Emergency clock throttle (reduce frequency to prevent thermal damage)
 *
 * @return true if throttle successful, false if failed
 */
bool SystemClock_EmergencyThrottle(void);

#endif /* SYSTEM_CLOCK_H */
