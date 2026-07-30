/**
 * @file  aqpu_security.h
 * @brief AQPU SDK v1.1 — PUF identity & IFF passport
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET — Not for distribution
 *
 * Abstracts the PUF (Physically Unclonable Function) pipeline:
 *   1. SRAM entropy capture at power-on (before C-runtime init)
 *   2. BCH(255,191,8) error correction for temperature/voltage drift
 *   3. SHA-256 hashing into stable chip identity
 *   4. IFF passport generation: SHA-256(seed ∥ mission_id ∥ nonce)
 *   5. HMAC-SHA256 authentication tag (anti-spoofing)
 *
 * CRITICAL INTEGRATION STEP:
 *   Place AQPU_PUF_CAPTURE() in Reset_Handler BEFORE C-runtime init.
 *   After BSS zeroing, SRAM entropy is destroyed and PUF is lost.
 *
 *   Example (startup_stm32h743.s):
 *     Reset_Handler:
 *       BL  AQPU_PUF_CaptureEntropy   ; <-- ADD THIS LINE
 *       BL  SystemInit
 *       BL  __libc_init_array
 *       BL  main
 *
 * Flash: ~3 KB  SRAM: ~128 B (seed buffer + 1 bool)
 */

#ifndef AQPU_SECURITY_H
#define AQPU_SECURITY_H

#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#ifdef __cplusplus
extern "C" {
#endif

/* ── Sizes ───────────────────────────────────────────────────────────────── */
#define AQPU_PUF_SEED_BYTES   64u   /*!< 512 bits of raw SRAM entropy         */
#define AQPU_HASH_BYTES       32u   /*!< SHA-256 output: 256 bits             */
#define AQPU_NONCE_BYTES      16u   /*!< 128-bit nonce (anti-replay)          */
#define AQPU_HMAC_BYTES       32u   /*!< HMAC-SHA256 tag: 256 bits            */
#define AQPU_PASSPORT_HEX     65u   /*!< SHA-256 hex string + null terminator */

/* ── IFF Passport ────────────────────────────────────────────────────────── */

/**
 * AQPU_IFF_Passport_t — chip-unique, mission-bound identity token.
 *
 * Binary form (suitable for radio transmission, 82 bytes total):
 *   [32 B] hash    — SHA-256(puf_seed ∥ mission_id ∥ nonce)
 *   [16 B] nonce   — random 128-bit nonce (prevents replay)
 *   [ 4 B] mission_id
 *   [ 4 B] counter — monotonic OTP (increments per verification)
 *   [32 B] hmac    — HMAC-SHA256(puf_seed, hash ∥ counter)
 */
typedef struct {
    uint8_t  hash[AQPU_HASH_BYTES];
    uint8_t  nonce[AQPU_NONCE_BYTES];
    uint32_t mission_id;
    uint32_t counter;
    uint8_t  hmac[AQPU_HMAC_BYTES];
} AQPU_IFF_Passport_t;              /* sizeof = 88 bytes */

/** Return codes for all security functions */
typedef enum {
    AQPU_SEC_OK           = 0,  /*!< Success                              */
    AQPU_SEC_PUF_MISSING  = 1,  /*!< PUF not captured (call before BSS)  */
    AQPU_SEC_HMAC_FAIL    = 2,  /*!< HMAC verification failed             */
    AQPU_SEC_REPLAY       = 3,  /*!< Monotonic counter mismatch / replay  */
    AQPU_SEC_MISSION_FAIL = 4,  /*!< Mission ID does not match            */
    AQPU_SEC_ERROR        = 5,  /*!< Internal error (null pointer, etc.)  */
} AQPU_Sec_Status_t;

/* ── Global PUF state (defined in aqpu_sdk.c) ───────────────────────────── */

/** Raw SRAM bytes captured at power-on. Stable after BCH correction. */
extern uint8_t           g_aqpu_puf_seed[AQPU_PUF_SEED_BYTES];

/** True after AQPU_PUF_CaptureEntropy() succeeds. */
extern volatile bool     g_aqpu_puf_ready;

/** Monotonic counter — increments on every successful IFF verification. */
extern volatile uint32_t g_aqpu_iff_counter;

/* ── Entropy capture macro ───────────────────────────────────────────────────
 *
 * Place this in Reset_Handler BEFORE SystemInit and C-runtime init.
 * SRAM holds power-on random bits only in the first microseconds after
 * power-up. After BSS zeroing, this window is closed permanently.
 *
 * Parameters:
 *   sram_base  — SRAM start address (0x20000000 for STM32H743)
 *   len        — bytes to sample (must be ≥ AQPU_PUF_SEED_BYTES = 64)
 *
 * Example:
 *   AQPU_PUF_CAPTURE(0x20000000UL, 64U);
 */
#define AQPU_PUF_CAPTURE(sram_base, len)                                       \
    do {                                                                        \
        const volatile uint8_t *_s =                                           \
            (const volatile uint8_t *)(uintptr_t)(sram_base);                 \
        uint32_t _n = (uint32_t)(len) < AQPU_PUF_SEED_BYTES                   \
                      ? (uint32_t)(len) : AQPU_PUF_SEED_BYTES;                \
        for (uint32_t _i = 0u; _i < _n; _i++) {                               \
            g_aqpu_puf_seed[_i] = _s[_i];                                     \
        }                                                                       \
        g_aqpu_puf_ready = true;                                               \
    } while (0)

/* ── API ─────────────────────────────────────────────────────────────────── */

/**
 * AQPU_PUF_CaptureEntropy — function form of AQPU_PUF_CAPTURE macro.
 * Usable from C startup files that call functions before BSS init.
 *
 * @param sram_base  Pointer to SRAM start (cast from address constant)
 * @param len_bytes  Bytes to sample (≥ AQPU_PUF_SEED_BYTES recommended)
 */
void AQPU_PUF_CaptureEntropy(const void *sram_base, uint32_t len_bytes);

/**
 * AQPU_PUF_IsReady — check whether entropy was captured.
 *
 * @return true if AQPU_PUF_CAPTURE / AQPU_PUF_CaptureEntropy was called
 */
static inline bool AQPU_PUF_IsReady(void)
{
    return g_aqpu_puf_ready;
}

/**
 * AQPU_GetIFFPassport — generate chip-unique IFF identification passport.
 *
 * Algorithm:
 *   1. Generate 128-bit nonce (from DWT+SysTick counter mix)
 *   2. hash = SHA-256(puf_seed ∥ mission_id_le32 ∥ nonce)
 *   3. counter = ++g_aqpu_iff_counter  (monotonic, anti-replay)
 *   4. hmac = HMAC-SHA256(puf_seed, hash ∥ counter_le32)
 *
 * Clone mitigation: any cloned chip has different SRAM power-on pattern
 * → different puf_seed → different hash → IFF verification fails.
 *
 * @param mission_id  Mission identifier (binds passport to one mission)
 * @param out         Caller-allocated passport structure
 * @return            AQPU_SEC_OK, or AQPU_SEC_PUF_MISSING if not captured
 *
 * Example:
 *   AQPU_IFF_Passport_t p;
 *   if (AQPU_GetIFFPassport(0xBEEF1234u, &p) == AQPU_SEC_OK) {
 *       radio_transmit(&p, sizeof(p));
 *   }
 */
AQPU_Sec_Status_t AQPU_GetIFFPassport(uint32_t            mission_id,
                                       AQPU_IFF_Passport_t *out);

/**
 * AQPU_VerifyIFFPassport — authenticate a received IFF passport.
 *
 * Checks:
 *   a. HMAC-SHA256 integrity (using local puf_seed)
 *   b. mission_id matches expected
 *   c. counter > last_seen_counter (replay detection)
 *
 * @param passport          Received passport (from radio / UART)
 * @param expected_mission  Expected mission ID
 * @param last_counter      Last counter value seen from this unit (update after OK)
 * @return                  AQPU_SEC_OK if all checks pass
 */
AQPU_Sec_Status_t AQPU_VerifyIFFPassport(const AQPU_IFF_Passport_t *passport,
                                           uint32_t                   expected_mission,
                                           uint32_t                  *last_counter);

#ifdef __cplusplus
}
#endif
#endif /* AQPU_SECURITY_H */
