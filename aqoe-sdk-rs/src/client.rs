use std::sync::Arc;
use serde_json::Value;
use crate::errors::AqoeError;
use crate::http::{HttpClient, HttpTransport, UreqClient};
use crate::result::AqoeResult;
use crate::developer::DeveloperKeysModule;
use crate::compliance::ComplianceModule;

pub struct AqoeClientOptions {
    pub api_key: Option<String>,
    pub base_url: Option<String>,
    pub timeout_ms: Option<u64>,
    pub http_client: Option<Arc<dyn HttpClient>>,
}

impl Default for AqoeClientOptions {
    fn default() -> Self {
        Self { api_key: None, base_url: None, timeout_ms: None, http_client: None }
    }
}

pub struct AqoeClient {
    http: Arc<HttpTransport>,
    pub developer: DeveloperKeysModule,
    pub compliance: ComplianceModule,
}

impl AqoeClient {
    pub fn new(opts: AqoeClientOptions) -> Self {
        let api_key = opts.api_key
            .or_else(|| std::env::var("AQOE_API_KEY").ok());

        let timeout_ms = opts.timeout_ms.unwrap_or(30_000);

        let client: Arc<dyn HttpClient> = opts.http_client
            .unwrap_or_else(|| Arc::new(UreqClient::new(timeout_ms)));

        let http = Arc::new(HttpTransport::new(
            api_key,
            opts.base_url,
            opts.timeout_ms,
            client,
        ));

        let developer = DeveloperKeysModule::new(Arc::clone(&http));
        let compliance = ComplianceModule::new(Arc::clone(&http));
        Self { http, developer, compliance }
    }

    pub fn with_key(api_key: impl Into<String>) -> Self {
        Self::new(AqoeClientOptions { api_key: Some(api_key.into()), ..Default::default() })
    }

    // ── Core compute ─────────────────────────────────────────────────────

    pub fn compute(&self, qubits: u64, target: Option<f64>) -> Result<AqoeResult, AqoeError> {
        let data = self.http.post(
            "/optimize",
            serde_json::json!({ "qubits": qubits, "target": target.unwrap_or(0.5) }),
        )?;
        Ok(AqoeResult::new(data, "optimize"))
    }

    // ── Pharma ───────────────────────────────────────────────────────────

    pub fn screen(
        &self,
        compounds: &[&str],
        target: Option<&str>,
        top: Option<u32>,
        lipinski: Option<bool>,
    ) -> Result<AqoeResult, AqoeError> {
        if compounds.is_empty() {
            return Err(AqoeError::InvalidInput(
                "compounds must be a non-empty slice of SMILES strings".to_string(),
            ));
        }
        let data = self.http.post(
            "/pharma/screen-smiles",
            serde_json::json!({
                "compounds": compounds,
                "target_protein": target.unwrap_or("unknown"),
                "top_hits": top.unwrap_or(50),
                "apply_lipinski_filter": lipinski.unwrap_or(true),
            }),
        )?;
        Ok(AqoeResult::new(data, "pharma/screen"))
    }

    pub fn admet(&self, smiles: &str) -> Result<AqoeResult, AqoeError> {
        let smiles = smiles.trim();
        if smiles.is_empty() {
            return Err(AqoeError::InvalidInput(
                "smiles must be a non-empty string".to_string(),
            ));
        }
        let data = self.http.post(
            "/pharma/admet-smiles",
            serde_json::json!({ "smiles": smiles, "name": "compound" }),
        )?;
        Ok(AqoeResult::new(data, "pharma/admet"))
    }

    // ── Optimization ─────────────────────────────────────────────────────

    pub fn optimize(&self, problem: Value, module: Option<&str>) -> Result<AqoeResult, AqoeError> {
        let module = module.unwrap_or("logistics");
        let path = match module {
            "logistics"  => "/logistics/route",
            "finance"    => "/finance/portfolio",
            "government" => "/government/budget",
            "energy"     => "/energy/optimize",
            other => return Err(AqoeError::InvalidInput(format!("Unknown module: {}", other))),
        };
        let data = self.http.post(path, problem)?;
        Ok(AqoeResult::new(data, format!("{}/optimize", module)))
    }

    // ── EU AI Act certification ───────────────────────────────────────────

    pub fn certify(
        &self,
        param_budget: u64,
        task_type: Option<&str>,
        target: Option<&str>,
    ) -> Result<AqoeResult, AqoeError> {
        if param_budget < 1_000 {
            return Err(AqoeError::InvalidInput(
                "param_budget must be >= 1000".to_string(),
            ));
        }
        let data = self.http.post(
            "/synergy/certified-nas",
            serde_json::json!({
                "param_budget": param_budget,
                "task_type": task_type.unwrap_or("nlp"),
                "target": target.unwrap_or("balanced"),
                "eu_ai_act_compliance": true,
            }),
        )?;
        Ok(AqoeResult::new(data, "synergy/certify"))
    }

    // ── Utilities ─────────────────────────────────────────────────────────

    pub fn health(&self) -> Result<Value, AqoeError> {
        self.http.get_direct("/health")
    }

    pub fn credits(&self) -> Result<Value, AqoeError> {
        self.http.get("/billing/credits/balance", None)
    }

    pub fn benchmark(&self) -> Result<AqoeResult, AqoeError> {
        let data = self.http.get("/benchmark/quick", None)?;
        Ok(AqoeResult::new(data, "benchmark"))
    }
}
