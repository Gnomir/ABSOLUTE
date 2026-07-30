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
 * Read PUF seed from RTC backup registers
 *
 * @param seed_out Output buffer for 64-character hex string (must be 65 bytes)
 * @return 0 on success, -1 if PUF not available
 */
int PUF_ReadSeed(char *seed_out);

#endif /* PUF_EARLY_EXTRACT_H */
