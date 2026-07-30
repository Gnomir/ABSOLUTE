/**
 * @file  aqpu_cluster.h
 * @brief AQPU SDK v1.1 — Multi-node cluster probability & SPI ring transport
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET — Not for distribution
 *
 * Cluster probability model (N independent AQPU nodes):
 *   P_cluster = 1 - ∏(1 - P_i)   for i = 0..N-1
 *
 * Six-nines reliability (P_c ≥ 0.999999):
 *   Even a single AQPU node with P = 0.995 needs only 3 nodes.
 *
 * SPI Ring Frame (14 bytes, daisy-chain topology):
 *   [1 B] node_id   — sender ID (0-based, max 15)
 *   [1 B] seq       — frame sequence number (rolls over)
 *   [4 B] N         — qubit dimensionality (uint32 LE)
 *   [4 B] P_raw     — IEEE 754 float32 probability (LE)
 *   [2 B] timestamp — SysTick ms (uint16 LE, rolls over at 65535 ms)
 *   [2 B] crc16     — FNV-1a 16-bit over bytes [0..11]
 *
 * Flash: ~256 B   SRAM: 0 B (all inline, pure computation)
 */

#ifndef AQPU_CLUSTER_H
#define AQPU_CLUSTER_H

#include <stdint.h>
#include <stdbool.h>
#include "aqpu_core.h"    /* AQPU_EvaluateProbability */

#ifdef __cplusplus
extern "C" {
#endif

/* ── Cluster limits ──────────────────────────────────────────────────────── */
#define AQPU_CLUSTER_MAX_NODES   16u   /*!< Hard cap — matches node_id field width */

/* ── SPI Ring frame ─────────────────────────────────────────────────────── */
#define AQPU_SPI_FRAME_BYTES  14u

/**
 * AQPU_SPI_Frame_t — 14-byte daisy-chain ring frame.
 *
 * Packed to avoid any padding on all ARM/GCC targets.
 * Transmit byte-by-byte in order of struct fields.
 */
typedef struct __attribute__((packed)) {
    uint8_t  node_id;      /*!< Sender node (0-15)                        */
    uint8_t  seq;          /*!< Sequence number (anti-reorder)            */
    uint32_t N;            /*!< Qubit dimensionality (little-endian)      */
    float    P;            /*!< AQPU_EvaluateProbability(N) result        */
    uint16_t timestamp_ms; /*!< SysTick time [ms], wraps at 65535        */
    uint16_t crc16;        /*!< FNV-1a 16-bit over bytes [0..11]         */
} AQPU_SPI_Frame_t;        /* sizeof = 14 bytes */

/* ── FNV-1a 16-bit ──────────────────────────────────────────────────────── */

/**
 * _aqpu_fnv1a16 — FNV-1a 16-bit over arbitrary byte buffer.
 * Folds 32-bit FNV-1a into 16 bits via XOR-folding.
 * ~1 cycle/byte on Cortex-M7.
 */
static inline uint16_t _aqpu_fnv1a16(const uint8_t *data, uint32_t len)
{
    uint32_t hash = 2166136261UL;  /* FNV offset basis */
    for (uint32_t i = 0u; i < len; i++) {
        hash ^= (uint32_t)data[i];
        hash *= 16777619UL;        /* FNV prime */
    }
    /* XOR-fold 32→16 */
    return (uint16_t)((hash >> 16u) ^ (hash & 0xFFFFu));
}

/* ── SPI frame helpers ──────────────────────────────────────────────────── */

/**
 * AQPU_SPI_BuildFrame — fill a frame and compute CRC16.
 *
 * @param frame        Caller-provided buffer to fill
 * @param node_id      This node's ID (0-15)
 * @param seq          Sequence counter (caller increments)
 * @param N            Dimensionality to include
 * @param P            Pre-computed probability (from AQPU_EvaluateProbability)
 * @param timestamp_ms SysTick-derived millisecond timestamp
 */
static inline void AQPU_SPI_BuildFrame(AQPU_SPI_Frame_t *frame,
                                        uint8_t           node_id,
                                        uint8_t           seq,
                                        uint32_t          N,
                                        float             P,
                                        uint16_t          timestamp_ms)
{
    frame->node_id      = node_id;
    frame->seq          = seq;
    frame->N            = N;
    frame->P            = P;
    frame->timestamp_ms = timestamp_ms;
    /* CRC covers all fields except the CRC field itself */
    frame->crc16 = _aqpu_fnv1a16((const uint8_t *)frame,
                                   AQPU_SPI_FRAME_BYTES - 2u);
}

/**
 * AQPU_SPI_VerifyFrame — verify CRC16 of a received frame.
 *
 * @param frame  Received frame (all fields populated)
 * @return true  if CRC matches
 */
static inline bool AQPU_SPI_VerifyFrame(const AQPU_SPI_Frame_t *frame)
{
    uint16_t expected = _aqpu_fnv1a16((const uint8_t *)frame,
                                       AQPU_SPI_FRAME_BYTES - 2u);
    return (frame->crc16 == expected);
}

/* ── Cluster probability ────────────────────────────────────────────────── */

/**
 * AQPU_Cluster_Evaluate — combine N-node probabilities into cluster result.
 *
 * Formula: P_c = 1 - ∏(1 - P_i)
 * Monotonically increasing with each additional node.
 *
 * @param probs   Array of per-node probabilities P_i ∈ [0.0f, 1.0f]
 * @param count   Number of nodes (1-AQPU_CLUSTER_MAX_NODES)
 * @return        Cluster probability P_c ∈ [0.0f, 1.0f]
 *
 * Example:
 *   float p[3] = {0.99f, 0.97f, 0.995f};
 *   float pc = AQPU_Cluster_Evaluate(p, 3);  // ≈ 0.999985
 */
static inline float AQPU_Cluster_Evaluate(const float *probs, uint8_t count)
{
    if (count == 0u || probs == (const float *)0) { return 0.0f; }
    if (count > AQPU_CLUSTER_MAX_NODES) { count = AQPU_CLUSTER_MAX_NODES; }

    /* Product of failure probabilities (1 - P_i) */
    float p_fail = 1.0f;
    for (uint8_t i = 0u; i < count; i++) {
        float pi = probs[i];
        if (pi < 0.0f) { pi = 0.0f; }
        if (pi > 1.0f) { pi = 1.0f; }
        p_fail *= (1.0f - pi);
    }
    return 1.0f - p_fail;
}

/**
 * AQPU_Cluster_EvaluateFromN — evaluate cluster directly from N values.
 * Calls AQPU_EvaluateProbability internally for each node.
 *
 * @param N_arr   Array of dimensionality values per node
 * @param count   Number of nodes
 * @return        Cluster probability P_c
 */
static inline float AQPU_Cluster_EvaluateFromN(const uint64_t *N_arr, uint8_t count)
{
    if (count == 0u || N_arr == (const uint64_t *)0) { return 0.0f; }
    if (count > AQPU_CLUSTER_MAX_NODES) { count = AQPU_CLUSTER_MAX_NODES; }

    float p_fail = 1.0f;
    for (uint8_t i = 0u; i < count; i++) {
        float pi = AQPU_EvaluateProbability(N_arr[i]);
        p_fail *= (1.0f - pi);
    }
    return 1.0f - p_fail;
}

/**
 * AQPU_Cluster_NodesForTarget — minimum node count for target reliability.
 *
 * Solves: (1 - P_node)^n ≤ 1 - P_target
 * Returns n = ceil(log(1-P_target) / log(1-P_node))
 *
 * @param P_node    Per-node probability (must be > 0)
 * @param P_target  Desired cluster probability (must be < 1)
 * @return          Minimum node count (0 on invalid input, capped at 255)
 *
 * Example (six-nines):
 *   uint8_t n = AQPU_Cluster_NodesForTarget(0.995f, 0.999999f);  // = 3
 */
static inline uint8_t AQPU_Cluster_NodesForTarget(float P_node, float P_target)
{
    if (P_node <= 0.0f || P_node >= 1.0f) { return 0u; }
    if (P_target <= 0.0f) { return 1u; }
    if (P_target >= 1.0f) { return 255u; }

    /* log computed via repeated multiplication (no libm needed on bare-metal) */
    float fail_node   = 1.0f - P_node;
    float fail_target = 1.0f - P_target;

    uint8_t n = 0u;
    float   p = 1.0f;
    while (p > fail_target && n < 255u) {
        p *= fail_node;
        n++;
    }
    return n;
}

/**
 * AQPU_Cluster_AggregateSPIRing — collect frames from ring and aggregate.
 *
 * Processes up to `ring_len` frames; ignores frames with invalid CRC.
 * Fills probs[] with valid P values, returns count of valid frames.
 *
 * @param frames   Array of received SPI frames
 * @param ring_len Number of frames in array
 * @param probs    Output: valid probabilities (must be ≥ ring_len in size)
 * @return         Number of valid frames (≤ ring_len)
 *
 * Example:
 *   uint8_t valid = AQPU_Cluster_AggregateSPIRing(frames, 8, probs);
 *   float pc = AQPU_Cluster_Evaluate(probs, valid);
 */
static inline uint8_t AQPU_Cluster_AggregateSPIRing(
    const AQPU_SPI_Frame_t *frames,
    uint8_t                 ring_len,
    float                  *probs)
{
    uint8_t valid = 0u;
    for (uint8_t i = 0u; i < ring_len && valid < AQPU_CLUSTER_MAX_NODES; i++) {
        if (AQPU_SPI_VerifyFrame(&frames[i])) {
            probs[valid++] = frames[i].P;
        }
    }
    return valid;
}

#ifdef __cplusplus
}
#endif
#endif /* AQPU_CLUSTER_H */
