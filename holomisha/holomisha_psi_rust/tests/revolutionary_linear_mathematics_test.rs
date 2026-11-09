//! Hardware-adaptive configuration, the real inspection-path complexity shape
//! and cryptographic file analysis. Rewritten 2026-10-19 against the ACTUAL
//! public API; re-tempered 2026-10-31: the "O(sqrt(N))" label was fabricated
//! and the honest surfaces are the protected verifier's DERIVED report
//! (`min(N, 4096)` probes) and the deterministic
//! `complexity_units = sqrt(len)` measure computed during file analysis.

use std::path::PathBuf;

use holomisha_psi_rust::performance::{
    classify_hardware, get_expected_performance_range, MemoryStrategy, OperationComplexity,
};
use holomisha_psi_rust::{
    adaptive_config_adjustment, IntegratedSecurityConfig, IntegratedVerifier, PerformanceMetrics,
    ProofStatus, QuantumProver, VerificationMode,
};

/// Hardware classification must place interior values in the right tier.
#[test]
fn test_hardware_tier_classification() {
    assert!(matches!(
        classify_hardware(2, 4), // score 8
        holomisha_psi_rust::HardwareProfile::Basic { .. }
    ));
    assert!(matches!(
        classify_hardware(4, 8), // score 32
        holomisha_psi_rust::HardwareProfile::Standard { .. }
    ));
    assert!(matches!(
        classify_hardware(12, 16), // score 192, interior of [64,256)
        holomisha_psi_rust::HardwareProfile::HighPerformance { .. }
    ));
    assert!(matches!(
        classify_hardware(32, 32), // score 1024
        holomisha_psi_rust::HardwareProfile::Enterprise { .. }
    ));
}

/// Expected performance ranges grow monotonically with hardware power.
#[test]
fn test_performance_ranges_increase() {
    let basic = classify_hardware(2, 4);
    let standard = classify_hardware(4, 8);
    let high = classify_hardware(12, 16);
    let enterprise = classify_hardware(64, 128);

    let (b_min, b_max) = get_expected_performance_range(&basic);
    let (s_min, s_max) = get_expected_performance_range(&standard);
    let (h_min, h_max) = get_expected_performance_range(&high);
    let (e_min, e_max) = get_expected_performance_range(&enterprise);

    assert!(s_min > b_min && s_max > b_max);
    assert!(h_min > s_min && h_max > s_max);
    assert!(e_min > h_min && e_max > h_max);
}

/// High-performance hardware is configured aggressively (many threads, big batch).
#[test]
fn test_adaptive_config_for_high_performance() {
    let metrics = PerformanceMetrics {
        ops_per_second: 9_000_000.0, // above Enterprise max (10M) * 0.7
        avg_operation_time_ns: 100.0,
        cpu_utilization: 50.0,
        memory_used_mb: 512.0,
        cores_used: 64,
        hardware_profile: classify_hardware(64, 128), // Enterprise
    };
    let cfg = adaptive_config_adjustment(&metrics);
    assert_eq!(cfg.parallel_threads, 64, "capped at 64 threads");
    assert_eq!(cfg.batch_size, 1000);
    assert!(matches!(cfg.memory_allocation_strategy, MemoryStrategy::Aggressive));
    assert!(matches!(cfg.operation_complexity, OperationComplexity::High));
}

/// Weak hardware is configured conservatively (few threads, small batch).
#[test]
fn test_adaptive_config_for_low_performance() {
    let metrics = PerformanceMetrics {
        ops_per_second: 100.0, // below Basic min (2000) * 0.3
        avg_operation_time_ns: 1_000_000.0,
        cpu_utilization: 10.0,
        memory_used_mb: 64.0,
        cores_used: 2,
        hardware_profile: classify_hardware(2, 4), // Basic
    };
    let cfg = adaptive_config_adjustment(&metrics);
    assert_eq!(cfg.parallel_threads, 2);
    assert_eq!(cfg.batch_size, 10);
    assert!(matches!(
        cfg.memory_allocation_strategy,
        MemoryStrategy::Conservative
    ));
    assert!(matches!(cfg.operation_complexity, OperationComplexity::Standard));
}

/// The protected verifier reports the real inspection shape and copies the
/// core's measured confidence (re-pinned 2026-10-31 from the fabricated
/// "O(sqrt(N))" / asserted-1.0 labels to the derived truth).
#[test]
fn test_protected_verifier_reports_probe_budget_complexity() {
    let mut verifier =
        IntegratedVerifier::new(1024, IntegratedSecurityConfig::default()).expect("valid verifier");
    let result = verifier
        .integrated_verification(vec![5, 6], VerificationMode::Sat)
        .expect("integrated SAT should succeed");
    let nova = result.nova_result.expect("protected layer enabled by default");
    assert_eq!(nova.complexity, "O(min(N, 4096))");
    assert_eq!(nova.confidence, 1.0);
    assert_eq!(nova.iterations, 1);
    assert!(!result.holo_result.proof_hash.is_empty());
}

/// File analysis performs a real SHA-256 hash and flags unsafe/TODO markers.
#[test]
fn test_secure_file_analysis() {
    let mut path = PathBuf::from(std::env::temp_dir());
    path.push(format!("holomisha_psi_analysis_test_{}.rs", std::process::id()));
    let content = "unsafe fn boom() {}\n// TODO: fix later\nfn ok() {}\n";
    std::fs::write(&path, content).expect("temp file writable");

    let verifier =
        IntegratedVerifier::new(65536, IntegratedSecurityConfig::default()).expect("valid verifier");
    let analysis = verifier
        .analyze_file_securely(&path)
        .expect("analysis should succeed");

    // SHA-256 hex digest is exactly 64 characters.
    assert_eq!(analysis.file_hash.len(), 64, "file_hash must be a SHA-256 hex digest");
    assert!(analysis
        .file_hash
        .chars()
        .all(|c| c.is_ascii_hexdigit()));
    assert_eq!(analysis.lines_of_code, 3);
    // complexity_units == floor(sqrt(byte length)) — computed from the file size.
    let expected = (content.len() as f64).sqrt() as u64;
    assert_eq!(
        analysis.complexity_units, expected,
        "complexity_units must equal sqrt(input size)"
    );
    // Findings: unsafe + development marker both detected.
    assert!(analysis
        .security_findings
        .iter()
        .any(|f| f.contains("CRITICAL") && f.contains("Unsafe")));
    assert!(analysis
        .security_findings
        .iter()
        .any(|f| f.contains("Development marker")));

    let _ = std::fs::remove_file(&path);
}

/// SAT over a full sweep still returns a well-formed public verdict.
#[test]
fn test_sat_verdict_is_always_public() {
    let mut prover = QuantumProver::new(1024).expect("1024 valid");
    let r = prover
        .run_verification((0..10).collect(), VerificationMode::Sat)
        .expect("SAT should succeed");
    assert!(matches!(
        r.status,
        ProofStatus::Confirmed | ProofStatus::Rejected | ProofStatus::AbsenceProven
    ));
    assert!(!r.proof_hash.is_empty());
}
