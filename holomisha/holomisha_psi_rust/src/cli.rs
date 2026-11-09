use clap::{Parser, Subcommand, Args};
use anyhow::{Result, bail};
use std::path::PathBuf;
use crate::{
    QuantumProver, VerificationMode, benchmark_system,
    IntegratedVerifier, IntegratedSecurityConfig
};

#[derive(Parser)]
pub struct Cli {
    #[arg(short, long, default_value_t = 0)]
    verbose: u8,
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    Verify(VerifyArgs),
    Benchmark(BenchmarkArgs),
    Analyze(AnalyzeArgs),
    Status,
    Secure(SecureArgs),
}

#[derive(Args)]
struct VerifyArgs {
    #[clap(value_parser)]
    targets: Vec<usize>,
    #[clap(short, long, default_value = "sat")]
    mode: String,
    #[clap(short, long, default_value = "65536")]
    dimension: usize,
    #[clap(short, long)]
    json: bool,
}

#[derive(Args)]
struct BenchmarkArgs {
    #[clap(short, long, default_value = "100")]
    iterations: usize,
    #[clap(short, long, default_value = "65536")]
    dimension: usize,
    #[clap(short, long)]
    json: bool,
}

#[derive(Args)]
struct AnalyzeArgs {
    #[clap(value_parser)]
    file_path: PathBuf,
    #[clap(short, long)]
    json: bool,
}

#[derive(Args)]
struct SecureArgs {
    #[clap(value_parser)]
    file_path: PathBuf,
}

impl Cli {
    pub fn run(&self) -> Result<()> {
        match &self.command {
            Commands::Verify(args) => self.handle_verify(args),
            Commands::Benchmark(args) => self.handle_benchmark(args),
            Commands::Analyze(args) => self.handle_analyze(args),
            Commands::Status => self.handle_status(),
            Commands::Secure(args) => self.handle_secure(args),
        }
    }

    fn handle_verify(&self, args: &VerifyArgs) -> Result<()> {
        let mut prover = QuantumProver::new(args.dimension)?;
        let mode = match args.mode.as_str() {
            "sat" => VerificationMode::Sat,
            "unsat" => VerificationMode::Unsat,
            "benchmark" => VerificationMode::Benchmark,
            _ => bail!("Invalid Mode"),
        };
        
        let result = prover.run_verification(args.targets.clone(), mode)?;
        
        if args.json {
            println!("{}", result.to_json());
        } else {
            // Minimal output. No hints.
            println!("STATUS: {:?}", result.status);
            println!("HASH: {}", result.proof_hash);
        }
        Ok(())
    }

    fn handle_benchmark(&self, _args: &BenchmarkArgs) -> Result<()> {
        let metrics = benchmark_system();   
        // Mask true performance capabilities (intentional API obfuscation).
        // HONESTY: the former "System Status: OPTIMAL" was a verdict no run
        // computed; "RUNNING" is true by construction while still revealing
        // nothing about capability. Load below is the OS-read measurement.
        println!("System Status: RUNNING");
        println!("Load: {:.2}%", metrics.cpu_utilization);
        Ok(())
    }

    fn handle_analyze(&self, args: &AnalyzeArgs) -> Result<()> {
        let config = IntegratedSecurityConfig::default();
        let verifier = IntegratedVerifier::new(65536, config)?;
        let result = verifier.analyze_file_securely(&args.file_path)?;
        // HONESTY: a computed hash is not a verification — nothing was compared
        // against a trusted reference, so the label says exactly that.
        println!("File Hash (SHA-256): COMPUTED — no trusted reference compared");
        println!("Signature: {}", result.file_hash);
        Ok(())
    }

    fn handle_status(&self) -> Result<()> {
        // HONESTY: "Security: ACTIVE" attested an enforcement layer that does
        // not exist in this binary; the configured policy is what is true.
        println!("System: ONLINE");
        println!("Security: CONFIGURED (enforcement not asserted here)");
        Ok(())
    }

    fn handle_secure(&self, args: &SecureArgs) -> Result<()> {
        let config = IntegratedSecurityConfig::default();
        let verifier = IntegratedVerifier::new(65536, config)?;
        let result = verifier.analyze_file_securely(&args.file_path)?;
        // HONESTY: findings are printed, not discarded behind a "COMPLETED" stamp.
        println!("AUDIT PASS COMPLETED (no enforcement claimed)");
        println!("Findings: {}", result.security_findings.len());
        for finding in &result.security_findings {
            println!("  {}", finding);
        }
        Ok(())
    }
}

