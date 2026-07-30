/**
 * puf_auto_read.h — STM32H743 Automatic PUF Seed Extraction API
 *
 * Classification: ULTRA-SECRET
 * Author: Mironov Mykhailo Viktorovych
 */
#ifndef PUF_AUTO_READ_H
#define PUF_AUTO_READ_H

#include <stdint.h>
#include <stddef.h>

/* ── Constants ────────────────────────────────────────────────────────────── */
#define PUF_UID_BYTES       12    /* 96-bit UID = 12 bytes */
#define PUF_UID_HEX_LEN     24    /* 24 hex chars */
#define PUF_SEED_HEX_LEN    32    /* 32 hex chars (first 16 bytes of SHA-256) */
#define PUF_MAX_MISSION_LEN 64    /* max mission_id string length */

/* ── Return codes ─────────────────────────────────────────────────────────── */
#define PUF_OK                  0
#define PUF_ERR_NULL_PTR       -1
#define PUF_ERR_MISSION_TOO_LONG -2

/* ── Public API ───────────────────────────────────────────────────────────── */

/**
 * Read 96-bit factory UID from STM32H743 registers 0x1FF1E800..0x1FF1E808.
 * @param[out] uid_out  12-byte output buffer.
 */
void puf_read_uid96(uint8_t uid_out[PUF_UID_BYTES]);

/**
 * Derive 32-char hex PUF seed from UID + mission_id.
 * Matches Python: hashlib.sha256(f"{chip_uid}:{mission_id}".encode()).hexdigest()[:32]
 *
 * @param[in]  mission_id    Null-terminated mission string (max 64 chars).
 * @param[out] seed_hex_out  33-byte buffer (32 hex chars + null).
 * @return PUF_OK or error code.
 */
int puf_derive_seed(const char *mission_id, char seed_hex_out[PUF_SEED_HEX_LEN + 1]);

/**
 * Convert UID bytes to 24-char hex string for IFF API chip_uid field.
 * @param[out] hex_out  25-byte buffer (24 hex chars + null).
 */
void puf_uid_to_hex(char hex_out[PUF_UID_HEX_LEN + 1]);

#endif /* PUF_AUTO_READ_H */
