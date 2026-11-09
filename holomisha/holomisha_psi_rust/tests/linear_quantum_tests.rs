//! Linear / Quantum verification behaviour tests for the HOLOMISHA-Ψ core.
//!
//! Rewritten 2026-10-19 against the ACTUAL public API of `QuantumProver` and
//! `ProofResult`. These tests lock the topological input rules and the
//! security contract that the public result never leaks internal search details.

use holomisha_psi_rust::{ProofResult, ProofStatus, QuantumProver, VerificationMode};

/// Only non-zero power-of-two dimensions are a valid topology.
#[test]
fn test_dimension_topology_validation() {
    // Valid: powers of two.
    for dim in [1usize, 2, 16, 64, 256, 65536] {
        assert!(
            QuantumProver::new(dim).is_ok(),
            "dimension {dim} must be accepted"
        );
    }
    // Invalid: zero and non-power-of-two.
    assert!(QuantumProver::new(0).is_err(), "zero dimension must be rejected");
    assert!(QuantumProver::new(1000).is_err(), "1000 is not a power of two");
    assert!(QuantumProver::new(3).is_err(), "3 has two set bits");
}

/// An empty SAT target set is the documented "negative" proof.
#[test]
fn test_empty_sat_returns_negative_proof() {
    let mut prover = QuantumProver::new(4096).expect("4096 valid");
    let r: ProofResult = prover
        .run_verification(vec![], VerificationMode::Sat)
        .expect("SAT with empty targets should succeed");
    assert_eq!(r.status, ProofStatus::AbsenceProven);
    assert_eq!(r.confidence, 1.0);
    assert_eq!(r.proof_hash, "0xNULL");
}

/// The public `ProofResult` is intentionally minimal: it exposes only
/// `status`/`confidence`/`proof_hash` and must NOT leak iterations,
/// measured state or a complexity string. This is the Top-Secret contract.
#[test]
fn test_public_json_exposes_only_minimal_envelope() {
    let mut prover = QuantumProver::new(256).expect("256 valid");
    let r = prover
        .run_verification(vec![42], VerificationMode::Sat)
        .expect("SAT should succeed");
    let json = r.to_json();

    // Required keys are present.
    for key in ["\"status\"", "\"confidence\"", "\"proof_hash\""] {
        assert!(json.contains(key), "public JSON must contain {key}");
    }
    // Non-revealing: internal detail keys must never appear in the public proof.
    for forbidden in ["iterations", "measured_state", "complexity", "estimated_solutions"] {
        assert!(
            !json.contains(forbidden),
            "public JSON must NOT leak the internal field '{forbidden}'"
        );
    }
}

/// `to_json()` must always produce a parseable object with the three fields.
#[test]
fn test_to_json_is_well_formed() {
    let mut prover = QuantumProver::new(512).expect("512 valid");
    let r = prover
        .run_verification(vec![9], VerificationMode::Sat)
        .expect("SAT should succeed");
    let json = r.to_json();
    let v: serde_json::Value =
        serde_json::from_str(&json).expect("to_json must return valid JSON");
    assert!(v.get("status").is_some());
    assert!(v.get("confidence").is_some());
    assert!(v.get("proof_hash").is_some());
}

/// Confidence is always a valid probability regardless of the verdict.
#[test]
fn test_confidence_is_a_probability() {
    let mut prover = QuantumProver::new(1024).expect("1024 valid");
    for target in [0usize, 1, 7, 100, 1023] {
        let r = prover
            .run_verification(vec![target], VerificationMode::Sat)
            .expect("SAT should succeed");
        assert!(
            (0.0..=1.0).contains(&r.confidence),
            "confidence {} out of range",
            r.confidence
        );
    }
}
