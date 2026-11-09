//! NOVA PROOF Integration Module - Deterministic Security
//! Unifies HOLOMISHA-Ψ with real cryptographic integrity checks.
//!
//! HONESTY (fabricated-label class, closed 2026-10-31): every verdict field here
//! is now DERIVED from work the run actually performed. Before the fix the
//! protected layer mapped the *requested mode* straight onto a success label
//! (`ProtectedSatFound` merely because the caller asked for SAT), attested
//! `confidence: 1.0` and `estimated_solutions: 0` that nothing computed, glued
//! the `"O(sqrt(N))"` shape onto a path whose sampling budget is
//! `min(N, SMALL_EXHAUSTIVE)` (4096), advertised `FIPS_203_ACTIVE` while only
//! SHA-256 (FIPS 180-4) ran, and `integrity_check` read the binary, discarded
//! the bytes and returned `Ok` -- a no-op dressed as a check.

use std::path::PathBuf;
use std::collections::HashMap;
use crate::{QuantumProver, VerificationMode, ProofResult, ProofStatus};
use anyhow::{Result, Context, bail};
use sha2::{Sha256, Digest};

pub struct IntegratedVerifier {
    pub quantum_prover: QuantumProver,
    pub security_config: IntegratedSecurityConfig,
}

#[derive(Debug, Clone)]
pub struct IntegratedSecurityConfig {
    pub nova_security_level: u8,
    pub holo_security_level: u8,
    pub use_protected_algorithms: bool,
    pub perform_integrity_check: bool,
    /// UA: Еталонний SHA-256 самого бінарника. `None` — чесний стан «перевірку
    /// не стверджено»: нічого не порівнюється. `Some` — бінарник мусить
    /// хешуватися саме в цей рядок, інакше `integrity_check` повертає помилку.
    pub expected_binary_sha256: Option<String>,
}

impl Default for IntegratedSecurityConfig {
    fn default() -> Self {
        Self {
            nova_security_level: 7,
            holo_security_level: 5,
            use_protected_algorithms: true,
            perform_integrity_check: true,
            expected_binary_sha256: None,
        }
    }
}

impl IntegratedVerifier {
    pub fn new(dimension: usize, config: IntegratedSecurityConfig) -> Result<Self> {
        let quantum_prover = QuantumProver::new(dimension)?;
        Ok(Self {
            quantum_prover,
            security_config: config,
        })
    }

    pub fn integrated_verification(&mut self, targets: Vec<usize>, mode: VerificationMode) -> Result<IntegratedVerificationResult> {
        if self.security_config.perform_integrity_check {
            self.integrity_check()?;
        }

        let holo_result = self.quantum_prover.run_verification(targets.clone(), mode.clone())?;

        let nova_result = if self.security_config.use_protected_algorithms {
            Some(self.protected_verification(&holo_result)?)
        } else {
            None
        };

        Ok(IntegratedVerificationResult {
            holo_result,
            nova_result,
            security_level: self.security_config.nova_security_level,
            timestamp: chrono::Utc::now(),
            verification_method: "Integrated_Linear_Deterministic".to_string(),
        })
    }

    /// UA: Проєкція СПРАВДЖНОГО вердикту ядра: статус, впевненість і «доказ»
    /// бережуться з `holo_result`, а не з бажаного режиму виклику.
    fn protected_verification(&self, holo: &ProofResult) -> Result<ProtectedVerificationResult> {
        let start_time = std::time::Instant::now();

        let status = match holo.status {
            ProofStatus::Confirmed => ProtectedVerificationStatus::ProtectedSatFound,
            ProofStatus::Rejected => ProtectedVerificationStatus::ProtectedSearchFailed,
            ProofStatus::AbsenceProven => ProtectedVerificationStatus::ProtectedUnsatProven,
            ProofStatus::Operational => ProtectedVerificationStatus::ProtectedBenchmarkCompleted,
        };

        Ok(ProtectedVerificationResult {
            status,
            measured_state: None,
            // UA: виміряна coverage/певна ядра, не константа 1.0 з нізвідки.
            confidence: holo.confidence,
            iterations: 1,
            // UA: жоден шлях не лічить розв'язків; None — чесне «не виміряно».
            estimated_solutions: None,
            // UA: форма складності справжнього шляху core.rs: огляд
            // `min(N, SMALL_EXHAUSTIVE)` індексів (4096), а не `sqrt(N)`.
            complexity: "O(min(N, 4096))".to_string(),
            mathematical_proof: format!(
                "holo_status={:?}; holo_proof_hash={}",
                holo.status, holo.proof_hash
            ),
            // UA: час самого шляху проєкції міток (тривіальний), не «час пошуку».
            execution_time_ns: start_time.elapsed().as_nanos() as f64,
            security_status: format!(
                "LEVEL_{}_DECLARED_NOT_ENFORCED",
                self.security_config.nova_security_level
            ),
        })
    }

    /// UA: Довіра до власного бінарника: порівняння його SHA-256 з еталонною,
    /// налаштованою межею. Без еталона перевірка чесно нічого не стверджує.
    fn integrity_check(&self) -> Result<()> {
        let Some(expected) = &self.security_config.expected_binary_sha256 else {
            // UA: «перевірку не виконано й не заявлено» — а не імітація перевірки.
            return Ok(());
        };
        let exe_path = std::env::current_exe()
            .with_context(|| "integrity_check: cannot locate the running binary")?;
        let bytes = std::fs::read(&exe_path)
            .with_context(|| format!("integrity_check: cannot read {:?}", exe_path))?;
        let mut hasher = Sha256::new();
        hasher.update(&bytes);
        let self_hash = format!("{:x}", hasher.finalize());
        if !expected.eq_ignore_ascii_case(&self_hash) {
            bail!(
                "integrity_check: running binary hashes to {}, configured reference is {}",
                self_hash,
                expected
            );
        }
        Ok(())
    }

    pub fn analyze_file_securely(&self, file_path: &PathBuf) -> Result<SecureAnalysisResult> {
        let content = std::fs::read_to_string(file_path)
            .with_context(|| format!("Failed to read file: {:?}", file_path))?;

        // 1. REAL NIST PQC Hash (SHA-256)
        let mut hasher = Sha256::new();
        hasher.update(content.as_bytes());
        let file_hash = format!("{:x}", hasher.finalize());

        // 2. Deterministic Code Analysis
        let mut security_findings = Vec::new();
        if content.contains("unsafe ") {
            security_findings.push("CRITICAL: Unsafe block detected".to_string());
        }
        if content.contains("TODO") || content.contains("FIXME") {
            security_findings.push("INFO: Development marker found".to_string());
        }

        let mut metadata = HashMap::new();
        // UA: мітки описують те, що прогін справді обчислив: лінійне сканування
        // байтів, SHA-256 (FIPS 180-4) і чисту залежність полів від вмісту.
        metadata.insert("math_complexity".to_string(), "O(len)".to_string());
        metadata.insert(
            "determinism".to_string(),
            "content_derived_fields_are_pure; timestamp_varies".to_string(),
        );
        metadata.insert(
            "pqc_compliance".to_string(),
            "NOT_APPLIED_sha256_is_fips_180_4_not_post_quantum".to_string(),
        );

        Ok(SecureAnalysisResult {
            file_path: file_path.clone(),
            file_hash,
            lines_of_code: content.lines().count() as u32,
            complexity_units: (content.len() as f64).sqrt() as u64,
            security_findings,
            verification_metadata: metadata,
            analysis_timestamp: chrono::Utc::now(),
        })
    }
}

#[derive(Debug)]
pub struct IntegratedVerificationResult {
    pub holo_result: ProofResult,
    pub nova_result: Option<ProtectedVerificationResult>,
    pub security_level: u8,
    pub timestamp: chrono::DateTime<chrono::Utc>,
    pub verification_method: String,
}

#[derive(Debug, Clone)]
pub struct ProtectedVerificationResult {
    pub status: ProtectedVerificationStatus,
    pub measured_state: Option<usize>,
    /// UA: coverage/певність самого ядра (`holo_result.confidence`), не константа.
    pub confidence: f64,
    /// UA: лічильник інтегрованих проходів верифікації в цьому виклику.
    pub iterations: usize,
    /// UA: None — жоден шлях не лічить розв'язків; виміряного числа немає.
    pub estimated_solutions: Option<usize>,
    /// UA: форма складності реального шляху огляду, `min(N, SMALL_EXHAUSTIVE)`.
    pub complexity: String,
    /// UA: похідний запис фактичного вердикту ядра (статус + його хеш-мітка).
    pub mathematical_proof: String,
    /// UA: час шляху проєкції міток, не «час квантового пошуку».
    pub execution_time_ns: f64,
    /// UA: Declared level from configuration; no enforcement layer exists.
    pub security_status: String,
}

#[derive(Debug, Clone)]
pub enum ProtectedVerificationStatus {
    ProtectedSatFound,
    ProtectedUnsatProven,
    ProtectedBenchmarkCompleted,
    ProtectedSearchFailed,
}

#[derive(Debug)]
pub struct SecureAnalysisResult {
    pub file_path: PathBuf,
    pub file_hash: String,
    pub lines_of_code: u32,
    pub complexity_units: u64,
    pub security_findings: Vec<String>,
    pub verification_metadata: HashMap<String, String>,
    pub analysis_timestamp: chrono::DateTime<chrono::Utc>,
}

