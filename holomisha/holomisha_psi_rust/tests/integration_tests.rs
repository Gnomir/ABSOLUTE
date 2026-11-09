//! Integration Tests for HOLOMISHA-Ψ Linear Quantum Mathematics System
//!
//! These tests validate the integration between the different components of
//! the Linear Mathematics technology: the obfuscated `QuantumProver` core, the
//! performance/adaptive-scaling module and the NOVA-PROOF `IntegratedVerifier`.
//!
//! Rewritten 2026-10-19 against the ACTUAL public API. The deliberately-hidden
//! details (iterations / complexity / measured state) are NOT part of the
//! public `ProofResult`; they are exposed only through the NOVA-PROOF protected
//! layer (`ProtectedVerificationResult`). These tests assert that separation as
//! a contract, which is exactly the security design of the Top-Secret core.

use holomisha_psi_rust::{
    adaptive_config_adjustment, benchmark_system, IntegratedSecurityConfig, IntegratedVerifier,
    ProofResult, ProofStatus, ProtectedVerificationStatus, QuantumProver, VerificationMode,
};

/// The full workflow: benchmark the host, adapt configuration, then run a
/// verification through the obfuscated core and the integrated verifier.
#[test]
fn test_full_integration_workflow() {
    // Step 1: system benchmarking (reads real hardware).
    let perf_metrics = benchmark_system();
    assert!(perf_metrics.cores_used >= 1, "must detect at least one core");
    assert!(
        perf_metrics.ops_per_second > 0.0,
        "benchmark must report a positive throughput"
    );

    // Step 2: adaptive configuration derived from the benchmark.
    let adaptive_config = adaptive_config_adjustment(&perf_metrics);
    assert!(adaptive_config.parallel_threads >= 1);
    assert!(adaptive_config.batch_size >= 1);

    // Step 3: initialize the obfuscated quantum prover (power-of-two topology).
    let mut prover = QuantumProver::new(1024).expect("1024 is a valid dimension");

    // Step 4: a SAT run must always return a well-formed public proof.
    let sat_result = prover
        .run_verification(vec![100, 200, 300], VerificationMode::Sat)
        .expect("SAT verification should succeed");
    assert_public_proof_shape(&sat_result);

    // Step 5: the integrated verifier wraps the core proof plus protected data.
    let mut verifier =
        IntegratedVerifier::new(1024, IntegratedSecurityConfig::default()).expect("valid verifier");
    let integrated = verifier
        .integrated_verification(vec![10, 20], VerificationMode::Sat)
        .expect("integrated verification should succeed");

    assert_public_proof_shape(&integrated.holo_result);
    assert_eq!(integrated.security_level, 7);
    assert_eq!(integrated.verification_method, "Integrated_Linear_Deterministic");
    let nova = integrated
        .nova_result
        .expect("protected algorithms are enabled by default");
    // UA: the honest shape of the real inspection path (min(N, 4096) probes),
    // re-pinned 2026-10-31 when the fabricated "O(sqrt(N))" label was closed.
    assert_eq!(nova.complexity, "O(min(N, 4096))");
    // Exhaustive domain (1024 <= 4096): the derived confidence of the core is 1.0;
    // the protected layer now copies that measurement instead of asserting it.
    assert_eq!(nova.confidence, 1.0);
    assert!(matches!(nova.status, ProtectedVerificationStatus::ProtectedSatFound));
    assert_eq!(nova.security_status, "LEVEL_7_DECLARED_NOT_ENFORCED");
    assert_eq!(nova.estimated_solutions, None, "nothing counts solutions");
    assert!(nova.execution_time_ns >= 0.0);
}

/// AUDIT 2026-10-31: the protected verdict must FOLLOW the real core verdict,
/// not the requested mode. A SAT request whose targets all fall outside a small
/// domain is Rejected by the core; the pre-fix protected layer still stamped it
/// "ProtectedSatFound" purely because the caller had asked for SAT.
#[test]
fn test_protected_status_follows_the_real_verdict() {
    let mut verifier =
        IntegratedVerifier::new(1024, IntegratedSecurityConfig::default()).expect("valid verifier");
    let rejected = verifier
        .integrated_verification(vec![5000], VerificationMode::Sat)
        .expect("SAT with only invalid targets still verifies (and rejects)");
    assert_eq!(rejected.holo_result.status, ProofStatus::Rejected);
    let nova = rejected.nova_result.expect("protected layer enabled");
    assert!(
        matches!(nova.status, ProtectedVerificationStatus::ProtectedSearchFailed),
        "a rejected core verdict must not wear a found-label"
    );
    assert!(nova.mathematical_proof.contains("Rejected"));
}

/// Every public proof must carry the minimal, non-revealing envelope: a status,
/// a confidence in [0,1] and a non-empty hash — nothing more.
fn assert_public_proof_shape(result: &ProofResult) {
    let valid_status = matches!(
        result.status,
        ProofStatus::Confirmed | ProofStatus::Rejected | ProofStatus::AbsenceProven
    );
    assert!(valid_status, "SAT status must be one of the public variants");
    assert!(
        (0.0..=1.0).contains(&result.confidence),
        "confidence must be a probability"
    );
    assert!(!result.proof_hash.is_empty(), "proof_hash must be present");
}

/// UNSAT is deterministic: it always yields the "absence proven" verdict.
#[test]
fn test_unsat_protocol_is_deterministic() {
    let mut prover = QuantumProver::new(256).expect("256 is a valid dimension");
    for _ in 0..10 {
        let r = prover
            .run_verification(vec![], VerificationMode::Unsat)
            .expect("UNSAT should succeed");
        assert_eq!(r.status, ProofStatus::AbsenceProven);
        assert_eq!(r.confidence, 1.0);
        assert_eq!(r.proof_hash, "0xABSENCE_PROVEN");
    }
}

/// BENCHMARK always reports the operational heartbeat with a SIGMA_-prefixed hash.
#[test]
fn test_benchmark_protocol_reports_operational() {
    let mut prover = QuantumProver::new(512).expect("512 is a valid dimension");
    let r = prover
        .run_verification(vec![1], VerificationMode::Benchmark)
        .expect("BENCHMARK should succeed");
    assert_eq!(r.status, ProofStatus::Operational);
    assert!(
        r.proof_hash.starts_with("SIGMA_"),
        "benchmark hash should carry the SIGMA_ marker, got {}",
        r.proof_hash
    );
}

/// The SAT path is deterministic across runs for the same input.
#[test]
fn test_sat_is_deterministic_across_runs() {
    let targets = vec![5, 7, 11, 13];
    let mut a = QuantumProver::new(1024).unwrap();
    let mut b = QuantumProver::new(1024).unwrap();
    let ra = a.run_verification(targets.clone(), VerificationMode::Sat).unwrap();
    let rb = b.run_verification(targets.clone(), VerificationMode::Sat).unwrap();
    assert_eq!(ra.status, rb.status, "same input must give the same verdict");
    assert_eq!(ra.proof_hash, rb.proof_hash);
}

/// AUDIT-02: SAT over a small domain must EXHAUSTIVELY confirm every valid
/// singleton target, not sample sqrt(N) positions and reject the rest with a
/// false certainty of 1.0.
#[test]
fn test_sat_exhaustively_confirms_every_singleton_target() {
    let dimension = 16;
    for target in 0..dimension {
        let mut prover = QuantumProver::new(dimension).expect("16 is a valid dimension");
        let r = prover
            .run_verification(vec![target], VerificationMode::Sat)
            .expect("SAT should succeed");
        assert_eq!(
            r.status,
            ProofStatus::Confirmed,
            "valid singleton target {} must be Confirmed (exhaustive proof)",
            target
        );
        assert_eq!(r.confidence, 1.0, "an exhaustive proof is certain");
    }
}

/// AUDIT-02: an UNSAT "absence proven" verdict must not be claimed when a valid
/// target actually exists in the domain.
#[test]
fn test_unsat_absence_proof_is_refuted_by_a_present_target() {
    let mut prover = QuantumProver::new(16).expect("16 is a valid dimension");
    let present = prover
        .run_verification(vec![0], VerificationMode::Unsat)
        .expect("UNSAT should succeed");
    assert_ne!(
        present.status,
        ProofStatus::AbsenceProven,
        "a valid target (0 < dimension) refutes any absence claim"
    );
    // Absence is legitimately proven only when no supplied target is valid.
    let absent = prover
        .run_verification(vec![16, 99], VerificationMode::Unsat)
        .expect("UNSAT should succeed");
    assert_eq!(absent.status, ProofStatus::AbsenceProven);
}
