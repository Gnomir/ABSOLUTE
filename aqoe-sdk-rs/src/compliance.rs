use std::sync::Arc;
use serde_json::{Map, Value};
use crate::errors::AqoeError;
use crate::http::HttpTransport;

/// EU AI Act Article 9 assessment/certification (Etap 1-3) plus the
/// Pre-Compliance Dry Run Toolkit (Etap 6) — self-audit dry-run checks
/// for pharma/biotech/MedTech clients. Assistive tooling only. Mirrors
/// api/routes/compliance.py 1:1 (added 2026-08-23 — see audit/findings/K.md K-87).
pub struct ComplianceModule {
    http: Arc<HttpTransport>,
}

pub struct AssessParams {
    pub system_id: String,
    pub domain: String,
    pub qubits: Option<u64>,
    pub has_logging: Option<bool>,
    pub has_human_oversight: Option<bool>,
    pub energy_kwh: Option<f64>,
    pub description: Option<String>,
}

pub struct CertifyParams {
    pub system_id: String,
    pub assessment_id: String,
    pub include_evidence_package: Option<bool>,
    pub include_ai_components: Option<bool>,
    pub include_declaration_template: Option<bool>,
}

pub struct FullPackageParams {
    pub system_id: String,
    pub domain: String,
    pub qubits: Option<u64>,
    pub has_logging: Option<bool>,
    pub has_human_oversight: Option<bool>,
    pub energy_kwh: Option<f64>,
    pub description: Option<String>,
    pub include_ai_components: Option<bool>,
}

pub struct PipelineDriftScanParams {
    pub source_code: String,
    pub filename: Option<String>,
    pub hit_variable_names: Option<Vec<String>>,
}

#[derive(Default)]
pub struct DataProvenanceCheckParams {
    pub dataset_id: String,
    pub domain: String,
    pub design_choices: Option<String>,
    pub collection_origin_and_purpose: Option<String>,
    pub preparation_operations: Option<String>,
    pub data_assumptions: Option<String>,
    pub availability_quantity_suitability: Option<String>,
    pub bias_examination: Option<String>,
    pub bias_mitigation_measures: Option<String>,
    pub data_gaps_and_solutions: Option<String>,
    pub quality_attestation: Option<bool>,
    pub context_characteristics: Option<bool>,
}

#[derive(Default)]
pub struct HumanOversightCheckParams {
    pub system_id: String,
    pub domain: String,
    pub involves_biometric_identification: Option<bool>,
    pub monitoring_and_anomaly_detection: Option<String>,
    pub automation_bias_awareness: Option<String>,
    pub output_interpretation_capability: Option<String>,
    pub override_mechanism: Option<String>,
    pub stop_mechanism: Option<String>,
    pub two_person_biometric_verification: Option<String>,
}

impl ComplianceModule {
    pub fn new(http: Arc<HttpTransport>) -> Self {
        Self { http }
    }

    // ── Etap 1-3: Article 9 assessment/certification ───────────────────────

    pub fn assess(&self, p: AssessParams) -> Result<Value, AqoeError> {
        let mut body = Map::new();
        body.insert("system_id".into(), Value::from(p.system_id));
        body.insert("domain".into(), Value::from(p.domain));
        body.insert("qubits".into(), Value::from(p.qubits.unwrap_or(1023)));
        body.insert("has_logging".into(), Value::from(p.has_logging.unwrap_or(true)));
        body.insert("has_human_oversight".into(), Value::from(p.has_human_oversight.unwrap_or(true)));
        body.insert("energy_kwh".into(), Value::from(p.energy_kwh.unwrap_or(0.0001)));
        if let Some(d) = p.description {
            body.insert("description".into(), Value::from(d));
        }
        self.http.post("/compliance/article9/assess", Value::Object(body))
    }

    pub fn report(&self, assessment_id: &str) -> Result<Value, AqoeError> {
        self.http.get(&format!("/compliance/article9/report/{}", assessment_id), None)
    }

    pub fn gap_analysis(&self, assessment_id: &str) -> Result<Value, AqoeError> {
        self.http.get(&format!("/compliance/article9/gap-analysis/{}", assessment_id), None)
    }

    pub fn certify(&self, p: CertifyParams) -> Result<Value, AqoeError> {
        self.http.post(
            "/compliance/article9/certify",
            serde_json::json!({
                "system_id": p.system_id,
                "assessment_id": p.assessment_id,
                "include_evidence_package": p.include_evidence_package.unwrap_or(false),
                "include_ai_components": p.include_ai_components.unwrap_or(false),
                "include_declaration_template": p.include_declaration_template.unwrap_or(false),
            }),
        )
    }

    pub fn full_package(&self, p: FullPackageParams) -> Result<Value, AqoeError> {
        let mut body = Map::new();
        body.insert("system_id".into(), Value::from(p.system_id));
        body.insert("domain".into(), Value::from(p.domain));
        body.insert("qubits".into(), Value::from(p.qubits.unwrap_or(1023)));
        body.insert("has_logging".into(), Value::from(p.has_logging.unwrap_or(true)));
        body.insert("has_human_oversight".into(), Value::from(p.has_human_oversight.unwrap_or(true)));
        body.insert("energy_kwh".into(), Value::from(p.energy_kwh.unwrap_or(0.0001)));
        body.insert("include_ai_components".into(), Value::from(p.include_ai_components.unwrap_or(false)));
        if let Some(d) = p.description {
            body.insert("description".into(), Value::from(d));
        }
        self.http.post("/compliance/article9/full-package", Value::Object(body))
    }

    pub fn standards(&self) -> Result<Value, AqoeError> {
        self.http.get("/compliance/standards", None)
    }

    pub fn domains(&self) -> Result<Value, AqoeError> {
        self.http.get("/compliance/domains", None)
    }

    // ── Etap 6: Pre-Compliance Dry Run Toolkit ──────────────────────────────

    pub fn pipeline_drift_scan(&self, p: PipelineDriftScanParams) -> Result<Value, AqoeError> {
        let mut body = Map::new();
        body.insert("source_code".into(), Value::from(p.source_code));
        body.insert("filename".into(), Value::from(p.filename.unwrap_or_else(|| "client_pipeline".to_string())));
        if let Some(names) = p.hit_variable_names {
            body.insert("hit_variable_names".into(), Value::from(names));
        }
        self.http.post("/compliance/pipeline-drift/scan", Value::Object(body))
    }

    pub fn data_provenance_check(&self, p: DataProvenanceCheckParams) -> Result<Value, AqoeError> {
        let mut body = Map::new();
        body.insert("dataset_id".into(), Value::from(p.dataset_id));
        body.insert("domain".into(), Value::from(p.domain));
        if let Some(v) = p.design_choices { body.insert("design_choices".into(), Value::from(v)); }
        if let Some(v) = p.collection_origin_and_purpose { body.insert("collection_origin_and_purpose".into(), Value::from(v)); }
        if let Some(v) = p.preparation_operations { body.insert("preparation_operations".into(), Value::from(v)); }
        if let Some(v) = p.data_assumptions { body.insert("data_assumptions".into(), Value::from(v)); }
        if let Some(v) = p.availability_quantity_suitability { body.insert("availability_quantity_suitability".into(), Value::from(v)); }
        if let Some(v) = p.bias_examination { body.insert("bias_examination".into(), Value::from(v)); }
        if let Some(v) = p.bias_mitigation_measures { body.insert("bias_mitigation_measures".into(), Value::from(v)); }
        if let Some(v) = p.data_gaps_and_solutions { body.insert("data_gaps_and_solutions".into(), Value::from(v)); }
        if let Some(v) = p.quality_attestation { body.insert("quality_attestation".into(), Value::from(v)); }
        if let Some(v) = p.context_characteristics { body.insert("context_characteristics".into(), Value::from(v)); }
        self.http.post("/compliance/data-provenance/check", Value::Object(body))
    }

    pub fn human_oversight_check(&self, p: HumanOversightCheckParams) -> Result<Value, AqoeError> {
        let mut body = Map::new();
        body.insert("system_id".into(), Value::from(p.system_id));
        body.insert("domain".into(), Value::from(p.domain));
        body.insert(
            "involves_biometric_identification".into(),
            Value::from(p.involves_biometric_identification.unwrap_or(false)),
        );
        if let Some(v) = p.monitoring_and_anomaly_detection { body.insert("monitoring_and_anomaly_detection".into(), Value::from(v)); }
        if let Some(v) = p.automation_bias_awareness { body.insert("automation_bias_awareness".into(), Value::from(v)); }
        if let Some(v) = p.output_interpretation_capability { body.insert("output_interpretation_capability".into(), Value::from(v)); }
        if let Some(v) = p.override_mechanism { body.insert("override_mechanism".into(), Value::from(v)); }
        if let Some(v) = p.stop_mechanism { body.insert("stop_mechanism".into(), Value::from(v)); }
        if let Some(v) = p.two_person_biometric_verification { body.insert("two_person_biometric_verification".into(), Value::from(v)); }
        self.http.post("/compliance/human-oversight/check", Value::Object(body))
    }

    pub fn data_bias_check(&self, dataset_id: &str, smiles: &[&str]) -> Result<Value, AqoeError> {
        self.http.post(
            "/compliance/data-bias/check",
            serde_json::json!({ "dataset_id": dataset_id, "smiles": smiles }),
        )
    }

    pub fn uncertainty_quantification_check(&self, smiles: &str, model: &str) -> Result<Value, AqoeError> {
        self.http.post(
            "/compliance/uncertainty-quantification/check",
            serde_json::json!({ "smiles": smiles, "model": model }),
        )
    }

    pub fn audit_trail_check(&self, sample_records: &[Value]) -> Result<Value, AqoeError> {
        self.http.post(
            "/compliance/audit-trail/check",
            serde_json::json!({ "sample_records": sample_records }),
        )
    }

    pub fn genomic_sanitizer_check(&self, text: &str) -> Result<Value, AqoeError> {
        self.http.post("/compliance/genomic-sanitizer/check", serde_json::json!({ "text": text }))
    }

    pub fn representation_robustness_check(
        &self,
        smiles: &str,
        model: &str,
        n_variants: Option<u32>,
    ) -> Result<Value, AqoeError> {
        self.http.post(
            "/compliance/representation-robustness/check",
            serde_json::json!({ "smiles": smiles, "model": model, "n_variants": n_variants.unwrap_or(10) }),
        )
    }

    pub fn feature_attribution_check(
        &self,
        smiles: &str,
        model: &str,
        top_k: Option<u32>,
    ) -> Result<Value, AqoeError> {
        self.http.post(
            "/compliance/feature-attribution/check",
            serde_json::json!({ "smiles": smiles, "model": model, "top_k": top_k.unwrap_or(10) }),
        )
    }

    pub fn engine_consensus_check(&self, n_qubits: u64) -> Result<Value, AqoeError> {
        self.http.post(
            "/compliance/engine-consensus/check",
            serde_json::json!({ "n_qubits": n_qubits }),
        )
    }
}
