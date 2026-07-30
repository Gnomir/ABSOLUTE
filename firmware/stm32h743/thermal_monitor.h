/**
 * @file thermal_monitor.h
 * @brief A.B.S.O.L.U.T.E. - Thermal Monitoring & Clock Throttling Interface
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743 (ARM Cortex-M7 @ 480 MHz)
 * @date 2026-05-19
 *
 * PUBLIC API for thermal monitoring system.
 */

#ifndef THERMAL_MONITOR_H
#define THERMAL_MONITOR_H

#include <stdbool.h>
#include <stdint.h>


/** Thermal state enumeration */
typedef enum {
  THERMAL_STATE_NORMAL = 0,   /* < 85°C: Full 480 MHz operation */
  THERMAL_STATE_WARNING = 1,  /* 85°C - 95°C: Reduce to 360 MHz */
  THERMAL_STATE_CRITICAL = 2, /* 95°C - 105°C: Reduce to 240 MHz */
  THERMAL_STATE_EMERGENCY = 3 /* > 105°C: Reduce to 64 MHz HSI */
} thermal_state_t;

/**
 * Initialize thermal monitoring system
 *
 * @return true if successful, false if failed
 */
bool ThermalMonitor_Init(void);

/**
 * Poll temperature sensor and apply throttling if needed
 *
 * @return Current thermal state
 */
thermal_state_t ThermalMonitor_Poll(void);

/**
 * Get current temperature
 *
 * @return Temperature in milli-Celsius (e.g., 75000 = 75.0°C)
 */
uint32_t ThermalMonitor_GetTemperature_mC(void);

/**
 * Get current thermal state
 *
 * @return Current thermal state
 */
thermal_state_t ThermalMonitor_GetState(void);

/**
 * Get throttle event count
 *
 * @return Number of times clock has been throttled
 */
uint32_t ThermalMonitor_GetThrottleCount(void);

/**
 * Check if system is thermally stable (no throttling needed)
 *
 * @return true if operating at full speed, false if throttled
 */
bool ThermalMonitor_IsStable(void);

#endif /* THERMAL_MONITOR_H */
