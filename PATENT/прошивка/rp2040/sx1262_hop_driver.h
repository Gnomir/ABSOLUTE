/**
 * sx1262_hop_driver.h — SX1262 FHSS Driver API for RP2040
 *
 * Classification: ULTRA-SECRET
 * Author: Mironov Mykhailo Viktorovych
 */
#ifndef SX1262_HOP_DRIVER_H
#define SX1262_HOP_DRIVER_H

#include <stdint.h>
#include <stdbool.h>

/* ── SPI instance (RP2040 has SPI0 and SPI1) ─────────────────────────────── */
#define SX1262_SPI_INST spi0

/* ── Return codes ─────────────────────────────────────────────────────────── */
#define SX1262_OK              0
#define SX1262_ERR_NULL       -1
#define SX1262_ERR_BUSY_TIMEOUT -2
#define SX1262_ERR_NOT_INIT   -3
#define SX1262_ERR_FREQ_RANGE -4

/* ── Configuration struct ─────────────────────────────────────────────────── */
typedef struct {
    uint8_t pin_sck;     /* SPI clock       (default GP2) */
    uint8_t pin_mosi;    /* SPI MOSI        (default GP3) */
    uint8_t pin_miso;    /* SPI MISO        (default GP4) */
    uint8_t pin_cs;      /* Chip select     (default GP5, active-low) */
    uint8_t pin_busy;    /* SX1262 BUSY     (default GP6, active-high = busy) */
    uint8_t pin_reset;   /* SX1262 RESET    (default GP7, active-low) */
    uint8_t pin_dio1;    /* SX1262 DIO1 IRQ (default GP8) */
} sx1262_config_t;

/* ── Default pin configuration ────────────────────────────────────────────── */
#define SX1262_DEFAULT_CONFIG { \
    .pin_sck  = 2, \
    .pin_mosi = 3, \
    .pin_miso = 4, \
    .pin_cs   = 5, \
    .pin_busy = 6, \
    .pin_reset= 7, \
    .pin_dio1 = 8, \
}

/* ── Public API ───────────────────────────────────────────────────────────── */

/** Initialise SX1262 — call once after RP2040 boot. */
int sx1262_init(const sx1262_config_t *cfg);

/** Set RF frequency. freq_hz must be 150e6..960e6 Hz. */
int sx1262_set_frequency(uint32_t freq_hz);

/** Execute single hop: set frequency + transmit payload burst. */
int sx1262_fhss_hop(uint32_t freq_hz, const uint8_t *payload, uint8_t len);

/**
 * Execute full N-hop φ-FHSS sequence (software-timed).
 * For hardware-timed operation use phi_fhss.pio PIO state machine.
 */
int sx1262_fhss_run_sequence(
    const uint32_t *hops, uint8_t n_hops,
    uint32_t dwell_us, const uint8_t sync_word[4]
);

#endif /* SX1262_HOP_DRIVER_H */
