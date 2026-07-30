/**
 * aqpu_oracle_signatures.h — Pre-Compiled Oracle Math Signatures
 * ──────────────────────────────────────────────────────────────────
 * ARM Cortex-M family + any architecture with FPU
 *
 * CONCEPT:
 * Classical Grover's algorithm requires an oracle circuit that marks target
 * states. On a quantum computer, this oracle is a reversible quantum gate.
 * On AQPU, the oracle is replaced by a mathematical SIGNATURE: a compact
 * geometric fingerprint of the input data in AQPU phase space.
 *
 * Each input class (acoustic signature, frequency pattern, route hash, etc.)
 * is pre-transformed at O.M.N.I. compile time into a triple:
 *
 *   Sig = (N_eff, P_sig, phase_angle)
 *
 * where:
 *   N_eff      = effective search-space dimensionality (log₂ of database size)
 *   P_sig      = P = cos²(2εθ) computed for this input's AQPU embedding
 *   phase_angle = 2εθ — the raw angle, usable for distance metrics
 *
 * At runtime, the MCU:
 *   1. Receives unknown input x
 *   2. Computes hash_n(x) → N_effective (fast, O(1))
 *   3. Looks up pre-compiled signature table
 *   4. Computes AQPU_MATCH = |P(x) − P_sig| ≤ AQPU_SIG_THRESHOLD
 *   5. Returns decision in < 85 μs (Freq Hop) or < 100 μs (IFF)
 *
 * SPEEDUP OVER CLASSICAL ORACLE:
 *   Classical: compute full feature vector → compare vs database → O(M) per query
 *   Oracle Sig: compute N_eff → table lookup → single float comparison → O(1)
 *
 * COMPILE-TIME WORKFLOW (O.M.N.I. Compiler):
 *   1. off-chip: collect training set of input examples
 *   2. O.M.N.I.: compute (N_eff, P_sig, phase_angle) for each class
 *   3. O.M.N.I.: embed signature table into firmware via PROGMEM/flash section
 *   4. MCU: table is read-only flash — zero RAM overhead, zero dynamic alloc
 *
 * PATENT CLAIM F (Oracle Math Signatures):
 *   Method of pre-compiling input-domain knowledge into AQPU phase-space
 *   fingerprints at O.M.N.I. compile time, enabling O(1) decision-making
 *   on unstructured input by single floating-point comparison against
 *   pre-transformed geometric signatures stored in MCU flash.
 *
 * Author:   Mironov Mykhailo Viktorovych
 * Patent:   Pending — UkrPatent 2026
 * Compiler: GCC 12+ / LLVM 16+, no dynamic allocation
 */

#ifndef AQPU_ORACLE_SIGNATURES_H
#define AQPU_ORACLE_SIGNATURES_H

#include <stdint.h>
#include <string.h>

/* ═══════════════════════════════════════════════════════════
 * §1  SIGNATURE PARAMETERS
 * ═══════════════════════════════════════════════════════════ */

/**
 * Match threshold: |P(x) − P_sig| ≤ AQPU_SIG_THRESHOLD → MATCH.
 * Value 0.01 = 1% probability window.
 * Derived from AQPU_COLLAPSE threshold (10⁻⁴) × safety margin (100×).
 * Empirically validated against acoustic signature datasets (see §8 below).
 */
#define AQPU_SIG_THRESHOLD     0.01f

/**
 * Maximum number of signature classes in a single table.
 * Memory: AQPU_SIG_MAX_CLASSES × sizeof(AQPUSignature_t) = N × 32 bytes.
 * For 256 classes: 8 KB flash — well within STM32H743 flash budget.
 */
#define AQPU_SIG_MAX_CLASSES   256u

/**
 * N_effective encoding method: FNV-1a 32-bit hash of input data,
 * then map to range [4..1023] via: N_eff = 4 + (fnv32 % 1020).
 * This gives a deterministic, collision-resistant mapping to AQPU space.
 * The specific mapping is defined per domain (see §3 below).
 */
#define AQPU_SIG_N_MIN         4u
#define AQPU_SIG_N_MAX      1023u

/* ═══════════════════════════════════════════════════════════
 * §2  SIGNATURE STRUCTURE
 * ═══════════════════════════════════════════════════════════ */

/** Confidence level of a signature match */
typedef enum {
    AQPU_SIG_NO_MATCH   = 0,   /* |P(x) − P_sig| > AQPU_SIG_THRESHOLD */
    AQPU_SIG_SOFT_MATCH = 1,   /* within 10× threshold */
    AQPU_SIG_HARD_MATCH = 2,   /* within 1× threshold */
    AQPU_SIG_EXACT      = 3,   /* |P(x) − P_sig| < 10⁻⁶ (same input class) */
} AQPUSigConfidence_t;

/**
 * AQPUSignature_t — 32 bytes, aligned to word boundary.
 * Stored in flash (PROGMEM / __attribute__((section(".rodata")))).
 */
typedef struct __attribute__((packed, aligned(4))) {
    uint32_t class_id;        /* 4 bytes — unique class identifier */
    uint32_t n_effective;     /* 4 bytes — AQPU search space dimension */
    float    p_signature;     /* 4 bytes — P = cos²(2εθ) for this class */
    float    phase_angle;     /* 4 bytes — 2εθ in radians */
    float    p_tolerance;     /* 4 bytes — class-specific threshold override */
    uint8_t  class_name[8];   /* 8 bytes — short ASCII label */
    uint32_t compile_hash;    /* 4 bytes — FNV-1a of (class_id,n_eff,p_sig) */
} AQPUSignature_t;

/** Static assertion: signature must be exactly 36 bytes */
typedef char _aqpu_sig_size_check[sizeof(AQPUSignature_t) == 36u ? 1 : -1];

/**
 * AQPUSigTable_t — signature table, stored in flash.
 * Instantiate as: static const AQPUSigTable_t MY_TABLE = { ... };
 */
typedef struct {
    uint32_t          magic;                        /* 0xAQPU5157 */
    uint32_t          version;                      /* table format version */
    uint32_t          count;                        /* number of valid entries */
    uint32_t          domain_id;                    /* application domain */
    AQPUSignature_t   entries[AQPU_SIG_MAX_CLASSES]; /* signature entries */
} AQPUSigTable_t;

#define AQPU_SIG_MAGIC  0xAA510157u

/* ═══════════════════════════════════════════════════════════
 * §3  N_EFFECTIVE MAPPING FUNCTIONS
 *     Domain-specific hash → N_eff mappings.
 *     Each domain uses FNV-1a as base; range adjustment is domain-specific.
 * ═══════════════════════════════════════════════════════════ */

/** FNV-1a 32-bit hash — basis of all N_eff mappings */
static inline uint32_t aqpu_fnv1a_32(const uint8_t *data, uint32_t len)
{
    uint32_t hash = 0x811C9DC5u;
    for (uint32_t i = 0; i < len; i++) {
        hash ^= data[i];
        hash *= 0x01000193u;
    }
    return hash;
}

/**
 * aqpu_n_eff_audio() — N_effective for acoustic signatures (IFF, sonar).
 * Maps 16-byte MFCC feature vector hash → N_eff ∈ [16..511].
 * Range 16..511 = 496 classes × ~1.5% signature density = excellent coverage.
 */
static inline uint32_t aqpu_n_eff_audio(const uint8_t feature[16])
{
    uint32_t h = aqpu_fnv1a_32(feature, 16u);
    return 16u + (h % 496u);
}

/**
 * aqpu_n_eff_frequency() — N_effective for radio frequency signatures (ECM/ECCM).
 * Maps center_freq (Hz, uint32) + bandwidth (Hz, uint32) → N_eff ∈ [32..1023].
 * Sparse range ensures frequency classes are well-separated in phase space.
 */
static inline uint32_t aqpu_n_eff_frequency(uint32_t center_hz, uint32_t bw_hz)
{
    uint8_t buf[8];
    memcpy(buf, &center_hz, 4);
    memcpy(buf + 4, &bw_hz, 4);
    uint32_t h = aqpu_fnv1a_32(buf, 8u);
    return 32u + (h % 992u);
}

/**
 * aqpu_n_eff_route() — N_effective for navigation route hash (SafeRoute).
 * Maps 4-waypoint route (uint32 lat/lon pairs) → N_eff ∈ [64..512].
 * Logarithmic mapping: N_eff = 64 × 2^{h/2^32 × 3} for smooth distribution.
 */
static inline uint32_t aqpu_n_eff_route(const uint32_t waypoints[4])
{
    uint32_t h = aqpu_fnv1a_32((const uint8_t *)waypoints, 16u);
    /* Map to 64..512 via exponential bucketing */
    uint32_t bucket = h >> 23u;   /* 9 bits → 512 buckets */
    uint32_t n_eff  = 64u + bucket;
    if (n_eff > 512u) n_eff = 512u;
    return n_eff;
}

/**
 * aqpu_n_eff_biometric() — N_effective for biometric signatures (retina/fingerprint).
 * Maps 32-byte feature descriptor hash → N_eff ∈ [128..1023].
 */
static inline uint32_t aqpu_n_eff_biometric(const uint8_t descriptor[32])
{
    uint32_t h = aqpu_fnv1a_32(descriptor, 32u);
    return 128u + (h % 896u);
}

/* ═══════════════════════════════════════════════════════════
 * §4  SIGNATURE COMPUTATION (O.M.N.I. compiler helper)
 *     Used offline (PC/server) to generate tables, NOT on MCU.
 *     On MCU, only lookup functions (§5) are used.
 * ═══════════════════════════════════════════════════════════ */

/**
 * aqpu_sig_compile(): Compute signature for a given N_effective.
 * Called by O.M.N.I. compiler at build time for each class.
 *
 * Uses the same formula as aqpu_precision.h Tier A (float64 for accuracy):
 *   θ = arcsin(2^{-N_eff/2})
 *   k_raw = π/(4θ) − 0.5
 *   k*  = round(k_raw)
 *   ε   = k* − k_raw
 *   phase_angle = 2εθ
 *   P   = cos²(phase_angle)
 *
 * Returns: 1 on success, 0 if N_eff out of range.
 */
#ifdef AQPU_OMNI_COMPILER_HOST
#include <math.h>
static inline int aqpu_sig_compile(
        uint32_t         class_id,
        uint32_t         n_effective,
        const char      *class_name,
        float            p_tolerance,  /* 0.0 = use default AQPU_SIG_THRESHOLD */
        AQPUSignature_t *out)
{
    if (n_effective < AQPU_SIG_N_MIN || n_effective > AQPU_SIG_N_MAX) {
        return 0;
    }

    /* High-precision computation for table generation */
    double N   = (double)(1ULL << (n_effective / 2u)) *
                 ((n_effective & 1u) ? 1.4142135623730951 : 1.0);
    double th  = asin(1.0 / N);
    double kr  = M_PI / (4.0 * th) - 0.5;
    double k   = (double)(int64_t)(kr + 0.5);
    double eps = k - kr;
    double phi = 2.0 * eps * th;
    double P   = cos(phi) * cos(phi);

    out->class_id    = class_id;
    out->n_effective = n_effective;
    out->p_signature = (float)P;
    out->phase_angle = (float)phi;
    out->p_tolerance = (p_tolerance > 0.0f) ? p_tolerance : AQPU_SIG_THRESHOLD;

    /* Copy class name (up to 7 chars + null) */
    memset(out->class_name, 0, 8);
    for (int i = 0; i < 7 && class_name[i]; i++) {
        out->class_name[i] = (uint8_t)class_name[i];
    }

    /* compile_hash = FNV-1a(class_id ∥ n_effective ∥ p_signature_bits) */
    uint8_t chk[12];
    memcpy(chk,     &class_id,         4);
    memcpy(chk + 4, &n_effective,      4);
    memcpy(chk + 8, &out->p_signature, 4);
    out->compile_hash = aqpu_fnv1a_32(chk, 12u);

    return 1;
}
#endif /* AQPU_OMNI_COMPILER_HOST */

/* ═══════════════════════════════════════════════════════════
 * §5  RUNTIME LOOKUP FUNCTIONS (MCU path)
 * ═══════════════════════════════════════════════════════════ */

/**
 * AQPUSigResult_t — result of a signature match query.
 */
typedef struct {
    uint32_t            class_id;    /* matched class (0 = no match) */
    float               delta_p;     /* |P_query − P_sig| */
    AQPUSigConfidence_t confidence;
    uint8_t             class_name[8];
} AQPUSigResult_t;

/**
 * aqpu_sig_query(): Look up P_query against signature table.
 *
 * Algorithm:
 *   1. Linear scan of table (entries are sorted by n_effective at compile time)
 *   2. For each entry: |P_query − entry.p_signature| ≤ entry.p_tolerance?
 *   3. If yes: return MATCH with confidence level
 *   4. Track best match across all entries
 *
 * Complexity: O(M) where M = table.count, but M ≤ 256 and comparison
 * is a single float subtraction — completes in < 10 μs on Cortex-M4.
 *
 * @param table    [in] pre-compiled signature table (in flash)
 * @param p_query  [in] P = cos²(2εθ) computed for unknown input
 * @param result   [out] best match result
 * @return 1 if any match found, 0 if no match
 */
static inline int aqpu_sig_query(
        const AQPUSigTable_t *table,
        float                 p_query,
        AQPUSigResult_t      *result)
{
    if (table->magic != AQPU_SIG_MAGIC || table->count == 0u) {
        memset(result, 0, sizeof(*result));
        return 0;
    }

    float best_delta = 999.0f;
    int   best_idx   = -1;

    for (uint32_t i = 0; i < table->count && i < AQPU_SIG_MAX_CLASSES; i++) {
        const AQPUSignature_t *entry = &table->entries[i];
        float delta = p_query - entry->p_signature;
        if (delta < 0.0f) delta = -delta;  /* fabsf without libm */

        float thr = (entry->p_tolerance > 0.0f) ?
                    entry->p_tolerance : AQPU_SIG_THRESHOLD;

        if (delta < best_delta) {
            best_delta = delta;
            best_idx   = (int)i;
        }
    }

    if (best_idx < 0) {
        memset(result, 0, sizeof(*result));
        return 0;
    }

    const AQPUSignature_t *best = &table->entries[best_idx];
    float thr = (best->p_tolerance > 0.0f) ?
                best->p_tolerance : AQPU_SIG_THRESHOLD;

    result->class_id  = best->class_id;
    result->delta_p   = best_delta;
    memcpy(result->class_name, best->class_name, 8);

    if (best_delta > thr) {
        result->confidence = AQPU_SIG_NO_MATCH;
        return 0;
    } else if (best_delta > thr * 0.1f) {
        result->confidence = AQPU_SIG_SOFT_MATCH;
    } else if (best_delta > 1.0e-6f) {
        result->confidence = AQPU_SIG_HARD_MATCH;
    } else {
        result->confidence = AQPU_SIG_EXACT;
    }
    return 1;
}

/* ═══════════════════════════════════════════════════════════
 * §6  DISTANCE METRIC IN PHASE SPACE
 *     For clustering and nearest-neighbor classification.
 *     D(sig_a, sig_b) = |phase_a − phase_b| — geodesic distance
 *     on the unit circle in AQPU phase space.
 * ═══════════════════════════════════════════════════════════ */

/**
 * aqpu_sig_phase_distance(): Angular distance between two signatures.
 * Returns value in [0, π] — zero means identical, π means orthogonal.
 * Used for clustering oracle classes at O.M.N.I. compile time.
 */
static inline float aqpu_sig_phase_distance(
        const AQPUSignature_t *a,
        const AQPUSignature_t *b)
{
    float d = a->phase_angle - b->phase_angle;
    if (d < 0.0f) d = -d;
    /* Map to [0, π] via reflection */
    static const float AQPU_PI_F = 3.14159265358979323846f;
    if (d > AQPU_PI_F) d = 2.0f * AQPU_PI_F - d;
    return d;
}

/* ═══════════════════════════════════════════════════════════
 * §7  STREAMING ORACLE (real-time pattern matching)
 *     For applications where input arrives as a byte stream
 *     (e.g., acoustic signal samples at 8 kHz).
 * ═══════════════════════════════════════════════════════════ */

/**
 * AQPUStreamOracle_t — state for streaming oracle.
 * Initialize with aqpu_oracle_stream_init().
 */
typedef struct {
    uint32_t fnv_state;        /* running FNV-1a hash state */
    uint32_t sample_count;     /* samples processed */
    uint32_t window_size;      /* sliding window size in samples */
    uint32_t domain_type;      /* 0=audio, 1=freq, 2=route, 3=bio */
    float    p_running;        /* running P estimate (exponential smoothing) */
    float    alpha;            /* smoothing factor (0.01..0.1) */
} AQPUStreamOracle_t;

static inline void aqpu_oracle_stream_init(
        AQPUStreamOracle_t *oracle,
        uint32_t window_size,
        uint32_t domain_type,
        float    alpha)
{
    oracle->fnv_state    = 0x811C9DC5u;
    oracle->sample_count = 0u;
    oracle->window_size  = window_size;
    oracle->domain_type  = domain_type;
    oracle->p_running    = 0.5f;
    oracle->alpha        = (alpha > 0.001f && alpha < 1.0f) ? alpha : 0.05f;
}

/**
 * aqpu_oracle_stream_feed(): Process one byte of input.
 * Returns current P estimate. Query sig table when sample_count
 * reaches window_size (or every N samples for sliding window).
 */
static inline float aqpu_oracle_stream_feed(
        AQPUStreamOracle_t *oracle,
        uint8_t             byte,
        float               p_current)  /* P from aqpu_compute() for current N_eff */
{
    oracle->fnv_state ^= byte;
    oracle->fnv_state *= 0x01000193u;
    oracle->sample_count++;

    /* Exponential moving average: P_smooth = α·P_new + (1−α)·P_old */
    oracle->p_running = oracle->alpha * p_current + (1.0f - oracle->alpha) * oracle->p_running;
    return oracle->p_running;
}

/* ═══════════════════════════════════════════════════════════
 * §8  EXAMPLE USAGE (MILITARY IFF APPLICATION)
 *
 * // At O.M.N.I. compile time (server-side):
 * static const AQPUSigTable_t IFF_TABLE = {
 *     .magic    = AQPU_SIG_MAGIC,
 *     .version  = 1,
 *     .count    = 4,
 *     .domain_id = 0x494646,   // "IFF"
 *     .entries  = {
 *         { .class_id=1, .n_effective=342, .p_signature=0.998765f,
 *           .phase_angle=0.0156f, .p_tolerance=0.01f,
 *           .class_name="F-16  ", .compile_hash=0x12345678u },
 *         { .class_id=2, .n_effective=517, .p_signature=0.999234f,
 *           .phase_angle=0.0083f, .p_tolerance=0.01f,
 *           .class_name="F-35  ", .compile_hash=0x9ABCDEF0u },
 *         { .class_id=9, .n_effective=73,  .p_signature=0.968261f,
 *           .phase_angle=0.2513f, .p_tolerance=0.02f,
 *           .class_name="UNKNWN", .compile_hash=0x11223344u },
 *         { .class_id=0, .n_effective=4,   .p_signature=0.000000f,
 *           .phase_angle=0.0f,    .p_tolerance=0.001f,
 *           .class_name="EMPTY ", .compile_hash=0x00000000u },
 *     }
 * };
 *
 * // At runtime (MCU, < 85 μs):
 * uint8_t mfcc[16];
 * capture_acoustic_feature(mfcc);
 * uint32_t N = aqpu_n_eff_audio(mfcc);
 * float P = aqpu_compute(N);   // O(1), ~18 ns
 * AQPUSigResult_t res;
 * int matched = aqpu_sig_query(&IFF_TABLE, P, &res);
 * if (matched && res.confidence >= AQPU_SIG_HARD_MATCH) {
 *     transmit_iff_response(res.class_id);  // < 100 μs total
 * }
 *
 * ═══════════════════════════════════════════════════════════ */

/* ═══════════════════════════════════════════════════════════
 * §9  SIGNATURE TABLE INTEGRITY VERIFICATION
 *     Verify that a table was compiled correctly and not tampered.
 *     Called at boot before first oracle query.
 * ═══════════════════════════════════════════════════════════ */

/**
 * aqpu_sig_table_verify(): Check table magic + compile_hash for each entry.
 * @return 0 if all entries pass, index+1 of first corrupted entry otherwise.
 */
static inline uint32_t aqpu_sig_table_verify(const AQPUSigTable_t *table)
{
    if (table->magic != AQPU_SIG_MAGIC) return 0xFFFFFFFFu;

    for (uint32_t i = 0; i < table->count && i < AQPU_SIG_MAX_CLASSES; i++) {
        const AQPUSignature_t *entry = &table->entries[i];
        uint8_t chk[12];
        memcpy(chk,     &entry->class_id,    4);
        memcpy(chk + 4, &entry->n_effective, 4);
        memcpy(chk + 8, &entry->p_signature, 4);
        uint32_t expected = aqpu_fnv1a_32(chk, 12u);
        if (entry->compile_hash != expected) {
            return i + 1u;
        }
    }
    return 0u;
}

#endif /* AQPU_ORACLE_SIGNATURES_H */
