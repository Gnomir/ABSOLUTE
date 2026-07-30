/**
 * @file  aqpu_sdk.h
 * @brief AQPU SDK v1.1 — Master include header
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET — Not for distribution
 *
 * Single-header entry point. Include only this file in application code:
 *
 *   #include "aqpu_sdk.h"
 *
 * Module map:
 * ┌─────────────────────────────────────────────────────────────────┐
 * │  aqpu_core.h        — O(1) probability computation             │
 * │  aqpu_security.h    — PUF identity & IFF passport              │
 * │  aqpu_cluster.h     — Multi-node cluster & SPI ring frames     │
 * │  aqpu_anti_jam.h    — Golden-ratio FHSS anti-jam               │
 * │  aqpu_verify.h      — AQPU_COLLAPSE challenge-response         │
 * │  aqpu_conformance.h — 20 canonical vectors & self-test runner  │
 * │  aqpu_link16.h      — Link-16/MIDS J-messages + FHSS channel   │
 * │  aqpu_sdk.c         — SHA-256/HMAC + non-inline impls          │
 * └─────────────────────────────────────────────────────────────────┘
 *
 * Resource summary (all modules, STM32H743 @ 480 MHz):
 *   Flash:    ~5.15 KB  (SDK core + conformance ~256 B + Link-16 ~0.9 KB)
 *   SRAM:     ~256 B (PUF seed 64B + IFF counter + FHop state + globals)
 *   Latency:  ~18 ns AQPU_EvaluateProbability (Regime II, hardfp)
 *             ~300 µs HMAC-SHA256 (software, 64-byte message)
 *             ~6 µs full AQPU_ProcessChallenge (Regime II path)
 *
 * Supported targets:
 *   STM32H743/H7B0/F767/F429  (Cortex-M7 hardfp, thumbv7em-none-eabihf)
 *   nRF52840                   (Cortex-M4 hardfp)
 *   RP2040                     (Cortex-M0+, softfp — Regime II unavailable)
 *   ESP32                      (Xtensa LX7 / RISC-V, with float ABI)
 *
 * CRITICAL INTEGRATION CHECKLIST:
 *   1. Call AQPU_PUF_CAPTURE(0x20000000UL, 64U) in Reset_Handler
 *      BEFORE SystemInit and BSS zeroing.
 *   2. Link aqpu_sdk.c in your build system.
 *   3. For STM32: enable DWT in SystemInit or before first DWT_GetCycles64().
 *   4. Seed AQPU_FHop_Init with 4 bytes from g_aqpu_puf_seed.
 *   5. Never call AQPU_GetIFFPassport if !AQPU_PUF_IsReady().
 *
 * Version history:
 *   v1.0.0 (2026-05-29) — initial release; 5 modules (core/security/cluster/anti_jam/verify)
 *   v1.1.0 (2026-05-30) — add aqpu_conformance.h (20 canonical test vectors, mpmath-verified);
 *                          add aqpu_link16.h (Link-16/MIDS J2/J3/J7, STANAG 5516, FHSS 5 MHz);
 *                          fix MED-02: atomic counter RMW via LL/SC (__LDREXW/__STREXW + __DMB)
 */

#ifndef AQPU_SDK_H
#define AQPU_SDK_H

#include "aqpu_core.h"         /* O(1) probability: AQPU_EvaluateProbability   */
#include "aqpu_security.h"     /* PUF capture, IFF passport, HMAC auth         */
#include "aqpu_cluster.h"      /* Cluster aggregation, SPI ring frames         */
#include "aqpu_anti_jam.h"     /* Golden-ratio FHSS, spectral flatness         */
#include "aqpu_verify.h"       /* AQPU_COLLAPSE v2 challenge-response          */
#include "aqpu_conformance.h"  /* 20 canonical vectors, AQPU_ConformanceRun()  */
#include "aqpu_link16.h"       /* Link-16 J2/J3/J7 messages, FHSS channel     */

/* ── SDK version ─────────────────────────────────────────────────────────── */
#define AQPU_SDK_FULL_VERSION   "1.1.0"
#define AQPU_SDK_BUILD_DATE     __DATE__

/* ── Convenience macro: full chip initialisation sequence ────────────────── *
 *
 * Insert AQPU_SDK_INIT() as the very first line inside Reset_Handler,
 * before any other function call. Captures SRAM entropy while power-on
 * randomness is still present in SRAM bits.
 *
 * After main() starts, call AQPU_SDK_READY() to confirm PUF is captured.
 *
 * Example (startup_stm32h743.s):
 *   Reset_Handler:
 *     PUSH {lr}
 *     BL   AQPU_SDK_PRE_INIT      ; <-- generated from AQPU_SDK_INIT macro
 *     BL   SystemInit
 *     BL   __libc_init_array
 *     BL   main
 *     POP  {pc}
 *
 * Note: AQPU_SDK_INIT uses the STM32H743 SRAM base 0x20000000.
 * Adjust sram_base for other targets:
 *   nRF52840: 0x20000000, RP2040: 0x20000000, ESP32-S3: 0x3FC80000
 */
#define AQPU_SDK_SRAM_BASE_STM32H743   0x20000000UL
#define AQPU_SDK_SRAM_BASE_NRF52840    0x20000000UL
#define AQPU_SDK_SRAM_BASE_RP2040      0x20000000UL
#define AQPU_SDK_SRAM_BASE_ESP32S3     0x3FC80000UL

#define AQPU_SDK_INIT(sram_base)  AQPU_PUF_CAPTURE((sram_base), 64U)

/** Quick check after main() starts */
static inline bool AQPU_SDK_READY(void) { return AQPU_PUF_IsReady(); }

#endif /* AQPU_SDK_H */
