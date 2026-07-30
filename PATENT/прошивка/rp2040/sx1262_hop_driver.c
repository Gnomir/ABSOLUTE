/**
 * sx1262_hop_driver.c — RP2040 SPI Driver for SX1262 LoRa/FSK Radio
 *
 * Classification: ULTRA-SECRET
 * Author: Mironov Mykhailo Viktorovych
 *
 * Hardware: Raspberry Pi RP2040 + Semtech SX1262 radio module
 * Interface: SPI0 (4-wire: SCK=GP2, MOSI=GP3, MISO=GP4, CS=GP5)
 * Busy pin: GP6 (SX1262 BUSY — must be low before next command)
 * Reset pin: GP7 (active-low, hold 100 μs)
 * DIO1 pin: GP8 (IRQ: TxDone / RxDone / Timeout)
 *
 * This driver implements:
 *   1. SX1262 hardware init (FSK mode for FHSS, LoRa mode for long-range)
 *   2. Frequency set (SetRfFrequency command)
 *   3. TX packet (FSK burst)
 *   4. φ-FHSS hop execution: apply pre-computed hop sequence hop-by-hop
 *      called from phi_fhss.pio PIO state machine via DMA
 *
 * φ-FHSS sequence is computed by A.B.S.O.L.U.T.E. O(1) engine and loaded
 * into a DMA ring buffer. The PIO state machine drives timing; this driver
 * handles SPI command bytes to SX1262.
 *
 * Reference: SX1262 datasheet rev 1.2, §13 Command Reference.
 * No malloc. No FreeRTOS. Pure RP2040 SDK + hardware_spi.
 */

#include "sx1262_hop_driver.h"
#include "hardware/spi.h"
#include "hardware/gpio.h"
#include "pico/stdlib.h"
#include <string.h>

/* ── SX1262 Command Opcodes ──────────────────────────────────────────────── */
#define SX1262_CMD_SET_SLEEP            0x84
#define SX1262_CMD_SET_STANDBY          0x80
#define SX1262_CMD_SET_TX               0x83
#define SX1262_CMD_SET_RX               0x82
#define SX1262_CMD_SET_RF_FREQUENCY     0x86
#define SX1262_CMD_SET_PACKET_TYPE      0x8A
#define SX1262_CMD_SET_TX_PARAMS        0x8E
#define SX1262_CMD_SET_BUFFER_BASE_ADDR 0x8F
#define SX1262_CMD_WRITE_BUFFER         0x0E
#define SX1262_CMD_READ_BUFFER          0x1E
#define SX1262_CMD_SET_PA_CONFIG        0x95
#define SX1262_CMD_SET_DIO_IRQ_PARAMS   0x08
#define SX1262_CMD_CLEAR_IRQ_STATUS     0x02
#define SX1262_CMD_GET_IRQ_STATUS       0x12
#define SX1262_CMD_CALIBRATE            0x89
#define SX1262_CMD_SET_MOD_PARAMS_FSK   0x8B
#define SX1262_CMD_SET_PKT_PARAMS_FSK   0x8C

/* ── Packet type constants ────────────────────────────────────────────────── */
#define SX1262_PACKET_TYPE_GFSK  0x00
#define SX1262_PACKET_TYPE_LORA  0x01

/* ── BUSY wait timeout (microseconds) ───────────────────────────────────── */
#define SX1262_BUSY_TIMEOUT_US  5000

/* ── Module-level state ──────────────────────────────────────────────────── */
static sx1262_config_t _cfg;
static bool _initialized = false;

/* ── Internal helpers ────────────────────────────────────────────────────── */

static inline void _cs_low(void) {
    gpio_put(_cfg.pin_cs, 0);
}

static inline void _cs_high(void) {
    gpio_put(_cfg.pin_cs, 1);
}

static bool _wait_busy(void) {
    uint32_t t = 0;
    while (gpio_get(_cfg.pin_busy)) {
        sleep_us(1);
        if (++t > SX1262_BUSY_TIMEOUT_US) return false;
    }
    return true;
}

static void _spi_write(const uint8_t *cmd, size_t len) {
    _cs_low();
    spi_write_blocking(SX1262_SPI_INST, cmd, len);
    _cs_high();
}

static void _spi_transfer(const uint8_t *tx, uint8_t *rx, size_t len) {
    _cs_low();
    spi_write_read_blocking(SX1262_SPI_INST, tx, rx, len);
    _cs_high();
}

static void _cmd1(uint8_t opcode) {
    _wait_busy();
    _spi_write(&opcode, 1);
}

/* ── Public API ──────────────────────────────────────────────────────────── */

/**
 * sx1262_init() — Initialise SX1262 hardware.
 *
 * Configures SPI0, GPIO pins, resets SX1262, sets FSK packet mode,
 * calibrates the RC64k oscillator, and sets PA config for +22 dBm.
 *
 * @param cfg  Configuration struct (see sx1262_hop_driver.h).
 * @return SX1262_OK on success.
 */
int sx1262_init(const sx1262_config_t *cfg) {
    if (!cfg) return SX1262_ERR_NULL;
    memcpy(&_cfg, cfg, sizeof(sx1262_config_t));

    /* SPI init — 10 MHz, CPOL=0, CPHA=0 (SX1262 mode 0) */
    spi_init(SX1262_SPI_INST, 10 * 1000 * 1000);
    spi_set_format(SX1262_SPI_INST, 8, SPI_CPOL_0, SPI_CPHA_0, SPI_MSB_FIRST);
    gpio_set_function(_cfg.pin_sck,  GPIO_FUNC_SPI);
    gpio_set_function(_cfg.pin_mosi, GPIO_FUNC_SPI);
    gpio_set_function(_cfg.pin_miso, GPIO_FUNC_SPI);

    /* CS, BUSY, RESET, DIO1 */
    gpio_init(_cfg.pin_cs);    gpio_set_dir(_cfg.pin_cs,    GPIO_OUT); gpio_put(_cfg.pin_cs, 1);
    gpio_init(_cfg.pin_busy);  gpio_set_dir(_cfg.pin_busy,  GPIO_IN);
    gpio_init(_cfg.pin_reset); gpio_set_dir(_cfg.pin_reset, GPIO_OUT); gpio_put(_cfg.pin_reset, 1);
    gpio_init(_cfg.pin_dio1);  gpio_set_dir(_cfg.pin_dio1,  GPIO_IN);

    /* Hardware reset: pull low 100 μs, release, wait 5 ms */
    gpio_put(_cfg.pin_reset, 0);
    sleep_us(100);
    gpio_put(_cfg.pin_reset, 1);
    sleep_ms(5);

    /* Wait for BUSY low (SX1262 executing internal init) */
    if (!_wait_busy()) return SX1262_ERR_BUSY_TIMEOUT;

    /* Set STDBY_RC mode */
    uint8_t cmd_standby[2] = { SX1262_CMD_SET_STANDBY, 0x00 }; /* STDBY_RC */
    _spi_write(cmd_standby, 2);

    /* Packet type: GFSK for FHSS */
    uint8_t cmd_pkt[2] = { SX1262_CMD_SET_PACKET_TYPE, SX1262_PACKET_TYPE_GFSK };
    _wait_busy();
    _spi_write(cmd_pkt, 2);

    /* PA config: SX1262, device PA optimal +22 dBm */
    uint8_t cmd_pa[5] = { SX1262_CMD_SET_PA_CONFIG, 0x04, 0x07, 0x00, 0x01 };
    _wait_busy();
    _spi_write(cmd_pa, 5);

    /* TX params: +22 dBm, 200 μs ramp */
    uint8_t cmd_tx_params[3] = { SX1262_CMD_SET_TX_PARAMS, 22, 0x04 };
    _wait_busy();
    _spi_write(cmd_tx_params, 3);

    /* Calibrate RC64k, RC13M */
    uint8_t cmd_cal[2] = { SX1262_CMD_CALIBRATE, 0x7F };
    _wait_busy();
    _spi_write(cmd_cal, 2);
    sleep_ms(5); /* calibration time */

    _initialized = true;
    return SX1262_OK;
}

/**
 * sx1262_set_frequency() — Set RF carrier frequency.
 *
 * SX1262 uses 32-bit integer: freq_reg = (freq_hz / 32e6) * 2^25
 * Valid range: 150 MHz – 960 MHz.
 *
 * @param freq_hz  Carrier frequency in Hz.
 * @return SX1262_OK or error code.
 */
int sx1262_set_frequency(uint32_t freq_hz) {
    if (!_initialized) return SX1262_ERR_NOT_INIT;

    uint32_t freq_reg = (uint32_t)(((uint64_t)freq_hz << 25) / 32000000UL);

    uint8_t cmd[5] = {
        SX1262_CMD_SET_RF_FREQUENCY,
        (uint8_t)(freq_reg >> 24),
        (uint8_t)(freq_reg >> 16),
        (uint8_t)(freq_reg >>  8),
        (uint8_t)(freq_reg      ),
    };
    _wait_busy();
    _spi_write(cmd, 5);
    return SX1262_OK;
}

/**
 * sx1262_fhss_hop() — Execute one frequency hop in the φ-FHSS sequence.
 *
 * Called by the PIO state machine (via DMA) at each hop interval.
 * Sets new carrier frequency and triggers a short TX burst (beacon packet).
 *
 * @param freq_hz    New carrier frequency (from hop_sequence[] array).
 * @param payload    Pointer to hop payload bytes (IFF nonce, sync word, etc).
 * @param len        Payload length (max 255 bytes).
 * @return SX1262_OK or error code.
 */
int sx1262_fhss_hop(uint32_t freq_hz, const uint8_t *payload, uint8_t len) {
    int ret;
    if (!_initialized) return SX1262_ERR_NOT_INIT;

    /* Set new frequency */
    ret = sx1262_set_frequency(freq_hz);
    if (ret != SX1262_OK) return ret;

    /* Write payload to TX buffer (offset 0) */
    if (payload && len > 0) {
        uint8_t hdr[2] = { SX1262_CMD_WRITE_BUFFER, 0x00 };
        _wait_busy();
        _cs_low();
        spi_write_blocking(SX1262_SPI_INST, hdr, 2);
        spi_write_blocking(SX1262_SPI_INST, payload, len);
        _cs_high();
    }

    /* Start TX (timeout=0 → single packet, returns to STBY after TxDone) */
    uint8_t cmd_tx[4] = { SX1262_CMD_SET_TX, 0x00, 0x00, 0x00 };
    _wait_busy();
    _spi_write(cmd_tx, 4);

    return SX1262_OK;
}

/**
 * sx1262_fhss_run_sequence() — Execute full pre-computed hop sequence.
 *
 * Iterates through the N-hop sequence with dwell_us between hops.
 * Payload on each hop = sync_word (4 bytes) + hop_index (1 byte).
 *
 * In field deployment, the PIO state machine handles timing; this function
 * is used for software-timed testing or when PIO DMA is unavailable.
 *
 * @param hops       Array of frequencies in Hz (n_hops entries).
 * @param n_hops     Number of hops.
 * @param dwell_us   Dwell time per frequency in microseconds.
 * @param sync_word  4-byte sync word (shared secret with receiver).
 * @return SX1262_OK or first error code encountered.
 */
int sx1262_fhss_run_sequence(
    const uint32_t *hops, uint8_t n_hops,
    uint32_t dwell_us, const uint8_t sync_word[4]
) {
    if (!hops || n_hops == 0) return SX1262_ERR_NULL;

    for (uint8_t i = 0; i < n_hops; i++) {
        uint8_t payload[5];
        payload[0] = sync_word[0];
        payload[1] = sync_word[1];
        payload[2] = sync_word[2];
        payload[3] = sync_word[3];
        payload[4] = i; /* hop index for receiver sync */

        int ret = sx1262_fhss_hop(hops[i], payload, 5);
        if (ret != SX1262_OK) return ret;

        /* Wait dwell_us (RP2040 busy-wait at this granularity is acceptable) */
        sleep_us(dwell_us);
    }
    return SX1262_OK;
}
