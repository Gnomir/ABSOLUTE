/**
 * puf_auto_read.c — STM32H743 Automatic PUF Seed Extraction
 *
 * Classification: ULTRA-SECRET
 * Author: Mironov Mykhailo Viktorovych
 *
 * Reads the 96-bit Unique Device ID from the STM32H743 factory-programmed
 * registers and derives a cryptographic PUF seed via SHA-256.
 *
 * STM32H743 UID registers (3 × 32-bit = 96 bits total):
 *   Word 0: 0x1FF1E800  (bits [31:0])
 *   Word 1: 0x1FF1E804  (bits [63:32])
 *   Word 2: 0x1FF1E808  (bits [95:64])
 *
 * The UID is factory-programmed and CANNOT be modified.
 * Each chip has a statistically unique UID — collision probability < 1/2^96.
 *
 * This module:
 *   1. Reads the 96-bit UID from silicon registers
 *   2. Mixes with mission_id (per-mission uniqueness)
 *   3. Derives puf_seed = SHA-256(uid_bytes || mission_id)[0..31] as hex string
 *
 * Replaces manual PUF seed entry — no operator action required at boot.
 *
 * Dependencies: aqpu_puf_fuzzy.h (SHA-256), standard C99 string ops.
 * No malloc. No stdlib. Bare-metal safe.
 */

#include "puf_auto_read.h"
#include "aqpu_puf_fuzzy.h"
#include <stdint.h>
#include <string.h>

/* ── STM32H743 UID Register Base Address ─────────────────────────────────── */
#define STM32H7_UID_BASE  0x1FF1E800UL
#define STM32H7_UID_WORD0 (*(volatile const uint32_t *)(STM32H7_UID_BASE + 0x00))
#define STM32H7_UID_WORD1 (*(volatile const uint32_t *)(STM32H7_UID_BASE + 0x04))
#define STM32H7_UID_WORD2 (*(volatile const uint32_t *)(STM32H7_UID_BASE + 0x08))

/* ── Internal SHA-256 state (minimal, no dynamic allocation) ─────────────── */
#define SHA256_BLOCK_SIZE  64
#define SHA256_DIGEST_SIZE 32

/* ── Helpers ─────────────────────────────────────────────────────────────── */

static void uint32_to_be(uint32_t v, uint8_t *buf) {
    buf[0] = (uint8_t)(v >> 24);
    buf[1] = (uint8_t)(v >> 16);
    buf[2] = (uint8_t)(v >>  8);
    buf[3] = (uint8_t)(v      );
}

static const char _HEX_TABLE[] = "0123456789abcdef";

static void bytes_to_hex(const uint8_t *src, size_t len, char *dst) {
    for (size_t i = 0; i < len; i++) {
        dst[2*i    ] = _HEX_TABLE[(src[i] >> 4) & 0x0F];
        dst[2*i + 1] = _HEX_TABLE[ src[i]       & 0x0F];
    }
    dst[2*len] = '\0';
}

/* ── Public API ──────────────────────────────────────────────────────────── */

/**
 * puf_read_uid96() — Read the STM32H743 96-bit factory UID.
 *
 * @param[out] uid_out  Buffer of at least 12 bytes to receive the UID.
 *                      Layout: bytes 0-3 = WORD0 (big-endian),
 *                              bytes 4-7 = WORD1, bytes 8-11 = WORD2.
 */
void puf_read_uid96(uint8_t uid_out[PUF_UID_BYTES]) {
    uint32_to_be(STM32H7_UID_WORD0, uid_out + 0);
    uint32_to_be(STM32H7_UID_WORD1, uid_out + 4);
    uint32_to_be(STM32H7_UID_WORD2, uid_out + 8);
}

/**
 * puf_derive_seed() — Derive cryptographic PUF seed from chip UID + mission ID.
 *
 * Algorithm (matches Python _derive_auto_puf):
 *   input  = uid_bytes (12) || ':' || mission_id
 *   digest = SHA-256(input)
 *   seed   = hex(digest[0..15])  → 32 printable hex chars (128-bit key material)
 *
 * @param[in]  mission_id   Null-terminated mission identifier string.
 * @param[out] seed_hex_out Buffer of at least PUF_SEED_HEX_LEN+1 bytes.
 *                          Receives 32 hex chars + null terminator.
 *
 * @return PUF_OK on success, PUF_ERR_MISSION_TOO_LONG if mission_id > 64 chars.
 */
int puf_derive_seed(const char *mission_id, char seed_hex_out[PUF_SEED_HEX_LEN + 1]) {
    if (!mission_id || !seed_hex_out) return PUF_ERR_NULL_PTR;

    size_t mission_len = 0;
    while (mission_id[mission_len] != '\0') {
        mission_len++;
        if (mission_len > PUF_MAX_MISSION_LEN) return PUF_ERR_MISSION_TOO_LONG;
    }

    /* Build SHA-256 input: uid_bytes (12) || ':' (1) || mission_id */
    uint8_t sha_input[PUF_UID_BYTES + 1 + PUF_MAX_MISSION_LEN];
    uint8_t uid_bytes[PUF_UID_BYTES];

    puf_read_uid96(uid_bytes);
    memcpy(sha_input, uid_bytes, PUF_UID_BYTES);
    sha_input[PUF_UID_BYTES] = ':';
    memcpy(sha_input + PUF_UID_BYTES + 1, mission_id, mission_len);

    size_t total_len = PUF_UID_BYTES + 1 + mission_len;

    /* SHA-256 (aqpu_puf_fuzzy.h provides aqpu_sha256_raw) */
    uint8_t digest[SHA256_DIGEST_SIZE];
    aqpu_sha256_raw(sha_input, total_len, digest);

    /* Only first 16 bytes → 32 hex chars (128 bits of key material) */
    bytes_to_hex(digest, 16, seed_hex_out);

    /* Zero intermediate buffers (security hygiene) */
    memset(sha_input, 0, sizeof(sha_input));
    memset(uid_bytes, 0, sizeof(uid_bytes));

    return PUF_OK;
}

/**
 * puf_uid_to_hex() — Convert UID bytes to hex string for API transmission.
 *
 * @param[out] hex_out  Buffer of at least 25 bytes (24 hex chars + null).
 */
void puf_uid_to_hex(char hex_out[PUF_UID_HEX_LEN + 1]) {
    uint8_t uid_bytes[PUF_UID_BYTES];
    puf_read_uid96(uid_bytes);
    bytes_to_hex(uid_bytes, PUF_UID_BYTES, hex_out);
}
