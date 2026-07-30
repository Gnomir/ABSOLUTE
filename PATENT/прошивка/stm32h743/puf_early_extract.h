/**
 * @file puf_early_extract.h
 * @brief A.B.S.O.L.U.T.E. - Early PUF Extraction Interface
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743 (ARM Cortex-M7 @ 480 MHz)
 * @date 2026-05-19
 *
 * PUBLIC API for early PUF extraction module.
 *
 * USAGE:
 *   1. PUF_EarlyExtract() is called from Reset_Handler (assembly)
 *   2. PUF_ReadSeed() is called from application code to retrieve seed
 *   3. PUF_IsAvailable() checks if PUF has been provisioned
 *
 * INTEGRATION:
 *   See startup_stm32h743.s for Reset_Handler modifications
 */

#ifndef PUF_EARLY_EXTRACT_H
#define PUF_EARLY_EXTRACT_H

#include <stdint.h>

/**
 * Early PUF Extraction - MUST be called BEFORE SRAM initialization!
 *
 * @return 0 on success, -1 on failure
 */
int PUF_EarlyExtract(void);

/**
 * Check if PUF seed has been previously extracted
 *
 * @return 1 if PUF exists, 0 if not extracted yet
 */
int PUF_IsAvailable(void);

/**
 * Read PUF seed from RTC backup registers — ISSUE-08 FIX (encrypted)
 *
 * The seed is stored AES-128-ECB encrypted.  This function decrypts it
 * using a chip-unique key = SHA-256(raw_sram_entropy XOR chip_uid)[0..15].
 * Decryption uses the hardware CRYP peripheral (requires CRYP_Init()).
 *
 * @param seed_out Output buffer for 64-character hex string (must be 65 bytes)
 * @return 0 on success, -1 if PUF not available, -2 if decryption failed
 */
int PUF_ReadSeed(char *seed_out);


/* ── ISSUE-08 FIX: Encrypted RTC backup storage ─────────────────────────────
 *
 * PROBLEM: PUF seed was stored as plain text in RTC->BKP[0..7].
 * Attack vectors:
 *   1. JTAG read (before RDP Level 1) → clone device identity
 *   2. Tamper pin trigger → RTC domain reset → PUF erased → DoS
 *   3. Voltage glitch on VBAT → backup registers corrupted
 *
 * FIX: Encrypt seed before storing; derive storage key from physical chip ID.
 *   key_material = SHA-256(raw_sram_entropy XOR chip_uid)
 *   storage_key  = key_material[0..15]  (128-bit AES key)
 *   stored_data  = AES-128-ECB(seed_bytes, storage_key)
 *
 * Rationale: even if attacker reads BKP registers via tamper, they get
 * ciphertext.  Decryption requires the same chip's SRAM entropy (PUF) and
 * chip UID — physically impossible to reproduce on a different chip.
 *
 * chip_uid is read from UID registers (96-bit, unique per STM32 die):
 *   UID[0] = *(uint32_t *)0x1FF1E800
 *   UID[1] = *(uint32_t *)0x1FF1E804
 *   UID[2] = *(uint32_t *)0x1FF1E808
 *
 * Reference: STM32H743 RM0433 §61 (UID), §50.3 (Tamper), §4.9 (Backup)
 */

/**
 * Store encrypted PUF seed in RTC backup registers — ISSUE-08 FIX
 *
 * Derives storage key from raw SRAM entropy and chip UID, then encrypts
 * the seed with AES-128-ECB before writing to RTC->BKP[4..11].
 *
 * RTC backup register layout:
 *   BKP[0]    : PUF presence marker  (0xA5C3D7E1)
 *   BKP[1]    : HMAC-SHA256 tag[0..3] for integrity check
 *   BKP[2]    : HMAC-SHA256 tag[4..7]
 *   BKP[3]    : HMAC-SHA256 tag[8..11]
 *   BKP[4..7] : AES-128-ECB(seed_bytes_lo, storage_key)  [16 bytes → 4 regs]
 *   BKP[8..11]: AES-128-ECB(seed_bytes_hi, storage_key)  [16 bytes → 4 regs]
 *
 * @param raw_entropy  256 bytes of uninitialized SRAM (captured at Reset_Handler)
 * @param seed_hex     64-char hex string of the PUF seed to store
 * @return 0 on success, -1 on CRYP failure
 *
 * @note Requires CRYP_Init() and RTC backup access enabled (PWR->CR1.DBP=1)
 * @note Called once during PUF_EarlyExtract() provisioning
 */
int PUF_StoreEncrypted(const uint8_t *raw_entropy, const char *seed_hex);

/**
 * Verify RTC backup integrity tag — ISSUE-08 FIX
 *
 * Checks HMAC-SHA256 tag against stored backup data.
 * Detects tampering or glitch attacks on backup registers.
 *
 * @return 1 if integrity OK, 0 if tampered / corrupted
 */
int PUF_VerifyIntegrity(void);

/**
 * Erase RTC backup registers (tamper response) — ISSUE-08 FIX
 *
 * Called from tamper interrupt handler.  Zeroes BKP[0..11] to prevent
 * seed extraction after physical tamper event.  Device becomes non-functional
 * until re-enrolled at factory.
 */
void PUF_EraseOnTamper(void);


#endif /* PUF_EARLY_EXTRACT_H */
