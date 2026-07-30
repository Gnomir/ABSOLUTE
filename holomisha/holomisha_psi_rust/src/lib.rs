//! HOLOMISHA-Ψ - Революційний квантовий верифікатор
//! Українська технологія з лінійною складністю O(n)

pub mod core;
pub mod performance;
pub mod cli;
pub mod nova_proof_integration;

pub use core::{QuantumProver, VerificationMode, ProofResult, ProofStatus};
pub use performance::{benchmark_system, adaptive_config_adjustment, PerformanceMetrics, HardwareProfile};
pub use cli::Cli;
pub use nova_proof_integration::{
    IntegratedVerifier, 
    IntegratedSecurityConfig, 
    IntegratedVerificationResult, 
    ProtectedVerificationResult,
    ProtectedVerificationStatus,
    SecureAnalysisResult
};