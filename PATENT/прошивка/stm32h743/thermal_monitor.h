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


/* ── ISSUE-06 FIX: UART BRR reconfiguration after clock change ──────────────
 *
 * PROBLEM: THERMAL_STATE_EMERGENCY drops clock to 64 MHz (HSI).
 * APB prescaler is NOT recalculated → USART3->BRR holds a value computed
 * for 480 MHz → actual baud becomes ~115200 × 64/480 ≈ 15360 baud
 * → AQPU_COLLAPSE challenge-response hangs → verified=False (timeout).
 *
 * FIX: After every clock change, call ThermalMonitor_ReconfigureUART()
 * which recalculates BRR based on the new APB clock frequency.
 *
 * APB clock table per thermal state (STM32H743 @ 480/360/240/64 MHz SYSCLK):
 *   NORMAL    → SYSCLK=480 MHz, APB1=240 MHz → BRR=240000000/115200=2083
 *   WARNING   → SYSCLK=360 MHz, APB1=180 MHz → BRR=180000000/115200=1562
 *   CRITICAL  → SYSCLK=240 MHz, APB1=120 MHz → BRR=120000000/115200=1041
 *   EMERGENCY → SYSCLK= 64 MHz, APB1= 32 MHz → BRR= 32000000/115200= 277
 *
 * Response also adds "thermal_state" field so host aqpu_verifier.py can
 * select an appropriate VerifyProfile (FIELD or LEGACY) when throttled.
 */

/** APB1 clock (Hz) for each thermal state — used for BRR recalculation */
static const uint32_t THERMAL_APB1_HZ[4] = {
    240000000U,  /* THERMAL_STATE_NORMAL    */
    180000000U,  /* THERMAL_STATE_WARNING   */
    120000000U,  /* THERMAL_STATE_CRITICAL  */
     32000000U,  /* THERMAL_STATE_EMERGENCY */
};

/**
 * Reconfigure USART3 baud rate after a clock frequency change — ISSUE-06 FIX
 *
 * Must be called from ThermalMonitor_Apply() immediately after
 * SystemClock_Reconfigure() changes the SYSCLK frequency.
 *
 * Recalculation: BRR = APB1_Hz / baud_rate
 * (USART3 is on APB1 bus; OVER8=0 so divisor is 16-bit integer)
 *
 * @param new_state  New thermal state (determines APB1 clock)
 * @param baud       Target baud rate (pass DEBUG_UART_BAUDRATE = 115200)
 */
static inline void ThermalMonitor_ReconfigureUART(thermal_state_t new_state,
                                                   uint32_t baud)
{
    if ((uint32_t)new_state >= 4U) return;
    uint32_t apb_hz = THERMAL_APB1_HZ[(uint32_t)new_state];
    /* Disable UART, update BRR, re-enable — minimum safe sequence per RM0433 */
    USART3->CR1 &= ~USART_CR1_UE;
    USART3->BRR  = apb_hz / baud;
    USART3->CR1 |=  USART_CR1_UE;
}

/**
 * Apply new thermal state: change clock AND reconfigure UART — ISSUE-06 FIX
 *
 * Replace the existing ad-hoc throttle calls with this function to ensure
 * UART baud is always consistent with the current clock.
 *
 * @param new_state  Target thermal state
 * @param baud       UART baud rate (typically DEBUG_UART_BAUDRATE)
 */
void ThermalMonitor_Apply(thermal_state_t new_state, uint32_t baud);


/* ── ISSUE-15 FIX: Thermal hysteresis — prevent oscillation at thresholds ────
 *
 * PROBLEM: Without hysteresis, temperature hovering at exactly 85°C triggers
 * repeated NORMAL→WARNING→NORMAL transitions each poll cycle.  Each transition
 * calls SystemClock_Reconfigure() which acquires PLL lock (≈300 µs overhead)
 * and ThermalMonitor_ReconfigureUART() → measurable jitter in AQPU timing.
 *
 * FIX: Up-transitions are immediate (thermal safety must not be delayed).
 *       Down-transitions require temp to drop below (lower boundary − 2°C).
 *
 * Threshold lower-boundaries (°C → mC):
 *   NORMAL→WARNING  : 85 000 mC   down allowed at < 83 000 mC
 *   WARNING→CRITICAL: 95 000 mC   down allowed at < 93 000 mC
 *   CRITICAL→EMERG  :105 000 mC   down allowed at <103 000 mC
 */

/** Hysteresis band for down-transitions: 2 °C expressed in milli-Celsius */
#define THERMAL_HYSTERESIS_mC  2000U

/** Lower-boundary thresholds in mC (index = current state, 0=NORMAL unused) */
static const uint32_t THERMAL_THRESH_LOW_mC[4] = {
    0U,        /* NORMAL    — no down-transition possible */
    85000U,    /* WARNING   → NORMAL    when temp < 85000 − 2000 = 83000 mC */
    95000U,    /* CRITICAL  → WARNING   when temp < 95000 − 2000 = 93000 mC */
   105000U,    /* EMERGENCY → CRITICAL  when temp < 105000 − 2000 = 103000 mC */
};

/**
 * Apply hysteresis before committing a thermal state transition.
 *
 * Call this in ThermalMonitor_Poll() instead of assigning the raw measured
 * state directly:
 *
 *   new_state = ThermalMonitor_ApplyHysteresis(
 *                   current_state, measured_state, temp_mC);
 *
 * @param current   State currently in effect
 * @param measured  State the raw temperature reading maps to
 * @param temp_mC   Raw temperature in milli-Celsius
 * @return          State to apply (may equal current if hysteresis holds)
 */
static inline thermal_state_t ThermalMonitor_ApplyHysteresis(
    thermal_state_t current,
    thermal_state_t measured,
    uint32_t        temp_mC)
{
    /* Up-transitions are always immediate (safety-critical). */
    if (measured > current) { return measured; }

    /* Down-transition: only commit when temp falls below threshold − hysteresis. */
    if (measured < current) {
        uint32_t idx = (uint32_t)current;
        if (idx < 4U &&
            temp_mC < (THERMAL_THRESH_LOW_mC[idx] - THERMAL_HYSTERESIS_mC)) {
            return measured;
        }
        return current;   /* stay in current state — hysteresis holds */
    }

    return current;   /* measured == current: no change */
}


#endif /* THERMAL_MONITOR_H */
