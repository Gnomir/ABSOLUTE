/**
 * @file military_modules.h
 * @brief A.B.S.O.L.U.T.E. Military Modules - IFF & Frequency Hopping
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743 (ARM Cortex-M7 @ 480 MHz)
 *
 * MODULES:
 *   1. IFF - Identification Friend or Foe (PUF-bound, Certainty=1.0)
 *   2. Frequency Hopping - φ-based ECCM sequence (anti-jamming)
 *
 * FEATURES:
 *   - Air-gap operation (no network, GPS, radio, cloud)
 *   - PUF security from SRAM entropy
 *   - SHA-256 cryptography
 *   - O(1) IFF operations
 *   - <10ms for 1024-hop frequency sequences
 */

#ifndef MILITARY_MODULES_H
#define MILITARY_MODULES_H

#include <stdbool.h>
#include <stdint.h>
#include <string.h>


/* ── Configuration Constants ─────────────────────────────────────────────── */

#define PHI_GOLDEN_RATIO 1.6180339887498948482
#define SHA256_HASH_SIZE 32
#define SHA256_HEX_SIZE 64
#define PUF_SEED_MAX_LEN 64
#define UNIT_ID_MAX_LEN 64
#define MISSION_ID_MAX_LEN 64
#define MAX_HOPS 1024
#define MAX_UNITS_TO_VERIFY 10

/* ── IEEE 754 Bit Trick Functions (O(1) θ without FPU) ─────────────────── */

/**
 * Compute θ = 2^{-N/2} using IEEE 754 bit manipulation.
 * Performance: ~3 cycles (integer ops only) vs ~150 cycles (exp()).
 * 
 * @param n_qubits Number of qubits (N)
 * @return IEEE 754 single-precision float representing 2^{-N/2}
 */
float compute_theta_bit_trick(uint32_t n_qubits);

/**
 * High-performance amplitude computation for embedded AQPU nodes.
 * Uses bit trick + Taylor series to avoid FPU entirely.
 * Performance: ~10 cycles total.
 * 
 * @param n_qubits Number of qubits
 * @param target_amplitude Target amplitude (usually 1.0)
 * @return Probability P ∈ [0, 1]
 */
float compute_amplitude_fast(uint32_t n_qubits, float target_amplitude);

/* ── IFF Module Structures ───────────────────────────────────────────────── */

typedef struct {
  char unit_id[UNIT_ID_MAX_LEN];
  char puf_seed[PUF_SEED_MAX_LEN];
  char mission_id[MISSION_ID_MAX_LEN];
  uint32_t qubits;
} iff_request_t;

typedef struct {
  char passport[SHA256_HEX_SIZE + 1];
  char challenge_nonce[17];
  char response[SHA256_HEX_SIZE + 1];
  double certainty;
  bool verified;
  uint32_t execution_time_us;
} iff_response_t;

/* ── Frequency Hopping Structures ────────────────────────────────────────── */

typedef struct {
  char puf_seed[PUF_SEED_MAX_LEN];
  double base_freq_mhz;
  double bandwidth_mhz;
  uint16_t n_hops;
} freq_hop_request_t;

typedef struct {
  float frequencies[MAX_HOPS];
  uint16_t total_hops;
  double min_freq;
  double max_freq;
  uint16_t unique_freqs;
  double coverage_pct;
  uint32_t generation_time_us;
  bool deterministic;
  bool puf_bound;
} freq_hop_response_t;

/* ── IFF Module API ──────────────────────────────────────────────────────── */

/**
 * @brief Generate PUF-bound IFF passport
 * @param unit_id: Unit identifier
 * @param puf_seed: PUF seed from SRAM entropy
 * @param mission_id: Mission identifier
 * @param passport_out: Output buffer (65 bytes for hex + null)
 * @return 0 on success, -1 on error
 */
int iff_generate_passport(const char *unit_id, const char *puf_seed,
                          const char *mission_id, char *passport_out);

/**
 * @brief Execute IFF challenge-response verification
 * @param passport: Previously generated passport
 * @param qubits: Quantum bit count for amplitude engine
 * @param amplitude: Computed amplitude value
 * @param response_out: IFF response structure
 * @return 0 on success, -1 on error
 */
int iff_challenge_response(const char *passport, uint32_t qubits,
                           double amplitude, iff_response_t *response_out);

/**
 * @brief Complete IFF verification (passport + challenge-response)
 * @param request: IFF request parameters
 * @param response_out: IFF response structure
 * @return 0 if verified, -1 if failed
 */
int iff_verify(const iff_request_t *request, iff_response_t *response_out);

/* ── Frequency Hopping Module API ────────────────────────────────────────── */

/**
 * @brief Generate φ-based frequency hopping sequence
 * @param request: Frequency hopping parameters
 * @param response_out: Generated sequence and statistics
 * @return 0 on success, -1 on error
 */
int freq_hop_generate(const freq_hop_request_t *request,
                      freq_hop_response_t *response_out);

/**
 * @brief Verify sequence determinism (same PUF → same sequence)
 * @param puf_seed: PUF seed
 * @param base_freq: Base frequency in MHz
 * @param bandwidth: Bandwidth in MHz
 * @param n_hops: Number of hops
 * @return true if deterministic, false otherwise
 */
bool freq_hop_verify_determinism(const char *puf_seed, double base_freq,
                                 double bandwidth, uint16_t n_hops);

/* ── PUF (Physically Unclonable Function) API ────────────────────────────── */

/**
 * @brief Extract PUF seed from SRAM entropy
 * @param seed_out: Output buffer (65 bytes for hex + null)
 * @return 0 on success, -1 on error
 *
 * NOTE: Reads uninitialized SRAM cells to extract manufacturing variations.
 * Each chip has unique SRAM startup state → physically unclonable.
 */
int puf_extract_seed(char *seed_out);

/**
 * @brief Verify PUF uniqueness (avalanche effect)
 * @param seed1: First PUF seed
 * @param seed2: Second PUF seed
 * @return Difference percentage (0-100)
 */
double puf_verify_uniqueness(const char *seed1, const char *seed2);

/* ── SHA-256 Cryptographic API ───────────────────────────────────────────── */

/**
 * @brief Compute SHA-256 hash
 * @param input: Input data
 * @param input_len: Input length
 * @param hash_out: Output hash (32 bytes)
 */
void sha256_compute(const uint8_t *input, size_t input_len, uint8_t *hash_out);

/**
 * @brief Convert hash to hex string
 * @param hash: Binary hash (32 bytes)
 * @param hex_out: Hex string output (65 bytes)
 */
void sha256_to_hex(const uint8_t *hash, char *hex_out);

/* ── Amplitude Engine Stub ───────────────────────────────────────────────── */

/**
 * @brief Compute amplitude (quantum-inspired O(1) operation)
 * @param qubits: Number of qubits
 * @param amplitude_out: Computed amplitude [0, 1]
 * @return 0 on success, -1 on error
 *
 * NOTE: This is a stub. Replace with actual amplitude engine implementation.
 * For embedded systems, use simplified mathematical approximation.
 */
int amplitude_compute(uint32_t qubits, double *amplitude_out);

/* ── Performance Measurement API ─────────────────────────────────────────── */

/**
 * @brief Get current timestamp in microseconds
 * @return Timestamp in microseconds
 */
uint32_t perf_counter_us(void);

/**
 * @brief Measure execution time of a function
 * @param start_us: Start timestamp
 * @param end_us: End timestamp
 * @return Execution time in microseconds
 */
static inline uint32_t perf_elapsed_us(uint32_t start_us, uint32_t end_us) {
  return end_us - start_us;
}

/* ── Error Codes ─────────────────────────────────────────────────────────── */

#define MILITARY_SUCCESS 0
#define MILITARY_ERROR_NULL_PTR -1
#define MILITARY_ERROR_INVALID_LEN -2
#define MILITARY_ERROR_SHA256_FAIL -3
#define MILITARY_ERROR_PUF_FAIL -4
#define MILITARY_ERROR_AMP_FAIL -5
#define MILITARY_ERROR_CERTAINTY -6

#endif /* MILITARY_MODULES_H */
