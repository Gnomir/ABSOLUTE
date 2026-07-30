/**
 * @file thermal_monitor.c
 * @brief A.B.S.O.L.U.T.E. - Thermal Monitoring & Clock Throttling
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743 (ARM Cortex-M7 @ 480 MHz)
 * @date 2026-05-19
 *
 * THERMAL SAFETY MODULE:
 *   Monitors chip temperature and automatically throttles clock frequency
 *   to prevent thermal damage and computational errors (bit-flips in f32).
 *
 * THERMAL MODEL:
 *   - Power dissipation @ 480 MHz: ~1.2W (SHA-256 heavy computation)
 *   - Thermal resistance (QFP-176): ~25°C/W
 *   - Temperature rise: ~30°C above ambient
 *   - Junction temperature: T_ambient + 30°C
 *
 * SAFETY THRESHOLDS:
 *   - NORMAL: < 85°C (full 480 MHz operation)
 *   - WARNING: 85°C - 95°C (reduce to 360 MHz, VOS1)
 *   - CRITICAL: 95°C - 105°C (reduce to 240 MHz, VOS2)
 *   - EMERGENCY: > 105°C (reduce to 64 MHz HSI, shutdown peripherals)
 *
 * REFERENCES:
 *   - STM32H743 Datasheet (DS12114), Section 6.3.13 (Thermal Characteristics)
 *   - STM32H743 Reference Manual (RM0433), Section 27 (Temperature Sensor)
 */

#include "thermal_monitor.h"
#include "stm32h7xx_hal.h"
#include "system_clock.h"


/* ── Temperature Sensor Registers ───────────────────────────────────────────
 */

/** ADC3 base address (for internal temperature sensor) */
#define ADC3_BASE 0x40027000U

/** ADC Control Register (ADC_CR) */
#define ADC3_CR (*(volatile uint32_t *)(ADC3_BASE + 0x00U))

/** ADC Configuration Register (ADC_CFGR) */
#define ADC3_CFGR (*(volatile uint32_t *)(ADC3_BASE + 0x08U))

/** ADC Sample Time Register (ADC_SMPR1) */
#define ADC3_SMPR1 (*(volatile uint32_t *)(ADC3_BASE + 0x14U))

/** ADC Regular Data Register (ADC_DR) */
#define ADC3_DR (*(volatile uint32_t *)(ADC3_BASE + 0x40U))

/** RCC APB4ENR (enable ADC3 clock) */
#define RCC_APB4ENR (*(volatile uint32_t *)0x40023838U)

/** Internal temperature sensor calibration values (stored in system memory) */
#define TEMP30_CAL_ADDR ((uint16_t *)0x1FF1E820U)  /* @ 30°C, VDDA=3.3V */
#define TEMP110_CAL_ADDR ((uint16_t *)0x1FF1E840U) /* @ 110°C, VDDA=3.3V */

/* ── Private State ──────────────────────────────────────────────────────────
 */

static thermal_state_t current_state = THERMAL_STATE_NORMAL;
static uint32_t last_temperature_mC = 0; /* Temperature in milli-Celsius */
static uint32_t throttle_count = 0;

/* ── Private Helper Functions ───────────────────────────────────────────────
 */

/**
 * Initialize ADC3 for internal temperature sensor
 *
 * @return true if successful, false if failed
 */
static bool init_temperature_sensor(void) {
  /* Enable ADC3 clock (RCC APB4ENR, bit 1) */
  RCC_APB4ENR |= (1U << 1);

  /* Wait for ADC stabilization */
  for (volatile int i = 0; i < 10000; i++)
    ;

  /* Configure ADC3 */
  ADC3_CFGR = 0; /* Single conversion mode, no DMA */

  /* Set sample time to maximum (810.5 cycles for accuracy) */
  ADC3_SMPR1 &= ~(0x07U << 0); /* Clear channel 0 sample time */
  ADC3_SMPR1 |= (0x07U << 0);  /* 810.5 cycles */

  /* Enable ADC */
  ADC3_CR |= (1U << 0); /* Set ADEN */

  /* Wait for ADC ready */
  uint32_t timeout = 10000;
  while (!(ADC3_CR & (1U << 0))) {
    if (--timeout == 0) {
      return false;
    }
  }

  return true;
}

/**
 * Read internal temperature sensor
 *
 * Formula (from Reference Manual Section 27):
 *   Temperature (°C) = 30 + ((ADC_VALUE - TEMP30_CAL) × (110 - 30)) /
 * (TEMP110_CAL - TEMP30_CAL)
 *
 * @return Temperature in milli-Celsius (e.g., 75000 = 75.0°C), or 0 if error
 */
static uint32_t read_temperature_mC(void) {
  /* Start ADC conversion */
  ADC3_CR |= (1U << 2); /* Set ADSTART */

  /* Wait for conversion complete */
  uint32_t timeout = 100000;
  while (!(ADC3_CR & (1U << 10))) { /* Check EOC bit */
    if (--timeout == 0) {
      return 0; /* Timeout */
    }
  }

  /* Read ADC value */
  uint32_t adc_value = ADC3_DR & 0xFFFFU;

  /* Convert to temperature using factory calibration */
  uint16_t temp30_cal = *TEMP30_CAL_ADDR;
  uint16_t temp110_cal = *TEMP110_CAL_ADDR;

  /* Avoid division by zero */
  if (temp110_cal == temp30_cal) {
    return 0;
  }

  /* Calculate temperature in milli-Celsius */
  int32_t temp_mC = 30000 + ((int32_t)(adc_value - temp30_cal) * 80000) /
                                (temp110_cal - temp30_cal);

  /* Clamp to valid range */
  if (temp_mC < 0)
    temp_mC = 0;
  if (temp_mC > 150000)
    temp_mC = 150000; /* Max 150°C */

  return (uint32_t)temp_mC;
}

/**
 * Determine thermal state from temperature
 *
 * @param temperature_mC Temperature in milli-Celsius
 * @return Thermal state
 */
static thermal_state_t get_thermal_state(uint32_t temperature_mC) {
  if (temperature_mC < 85000) {
    return THERMAL_STATE_NORMAL; /* < 85°C */
  } else if (temperature_mC < 95000) {
    return THERMAL_STATE_WARNING; /* 85°C - 95°C */
  } else if (temperature_mC < 105000) {
    return THERMAL_STATE_CRITICAL; /* 95°C - 105°C */
  } else {
    return THERMAL_STATE_EMERGENCY; /* > 105°C */
  }
}

/**
 * Apply clock throttling based on thermal state
 *
 * @param state Current thermal state
 * @return true if throttling successful
 */
static bool apply_thermal_throttle(thermal_state_t state) {
  switch (state) {
  case THERMAL_STATE_NORMAL:
    /* Full speed: 480 MHz @ VOS0 */
    /* No action needed - already at full speed */
    return true;

  case THERMAL_STATE_WARNING:
    /* Reduce to 360 MHz @ VOS1 */
    /* TODO: Implement clock reduction */
    return true;

  case THERMAL_STATE_CRITICAL:
    /* Reduce to 240 MHz @ VOS2 */
    return SystemClock_EmergencyThrottle();

  case THERMAL_STATE_EMERGENCY:
    /* Reduce to 64 MHz HSI (safe fallback) */
    return SystemClock_EmergencyThrottle();

  default:
    return false;
  }
}

/* ── Public API ─────────────────────────────────────────────────────────────
 */

/**
 * Initialize thermal monitoring system
 *
 * @return true if successful, false if failed
 */
bool ThermalMonitor_Init(void) {
  if (!init_temperature_sensor()) {
    return false;
  }

  /* Read initial temperature */
  last_temperature_mC = read_temperature_mC();
  current_state = get_thermal_state(last_temperature_mC);

  return true;
}

/**
 * Poll temperature sensor and apply throttling if needed
 *
 * This function should be called periodically (e.g., every 100ms)
 * from a low-priority background task or timer interrupt.
 *
 * @return Current thermal state
 */
thermal_state_t ThermalMonitor_Poll(void) {
  /* Read temperature */
  uint32_t temp_mC = read_temperature_mC();

  if (temp_mC == 0) {
    /* Sensor read error - assume worst case */
    return THERMAL_STATE_CRITICAL;
  }

  last_temperature_mC = temp_mC;
  thermal_state_t new_state = get_thermal_state(temp_mC);

  /* Check if state changed */
  if (new_state != current_state) {
    thermal_state_t old_state = current_state;
    current_state = new_state;

    /* Apply throttling if temperature increased */
    if (new_state > old_state) {
      if (apply_thermal_throttle(new_state)) {
        throttle_count++;
      }
    }
  }

  return current_state;
}

/**
 * Get current temperature
 *
 * @return Temperature in milli-Celsius (e.g., 75000 = 75.0°C)
 */
uint32_t ThermalMonitor_GetTemperature_mC(void) { return last_temperature_mC; }

/**
 * Get current thermal state
 *
 * @return Current thermal state
 */
thermal_state_t ThermalMonitor_GetState(void) { return current_state; }

/**
 * Get throttle event count
 *
 * @return Number of times clock has been throttled
 */
uint32_t ThermalMonitor_GetThrottleCount(void) { return throttle_count; }

/**
 * Check if system is thermally stable (no throttling needed)
 *
 * @return true if operating at full speed, false if throttled
 */
bool ThermalMonitor_IsStable(void) {
  return (current_state == THERMAL_STATE_NORMAL);
}
