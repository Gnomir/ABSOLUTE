mod common;

use common::{make_client, MockClient};
use aqoe::compliance::{AssessParams, DataProvenanceCheckParams, HumanOversightCheckParams};
use std::sync::Arc;

fn single(status: u16, body: &str) -> Arc<MockClient> {
    Arc::new(MockClient::ok(vec![(status, body)]))
}

#[test]
fn assess_posts_system_id_and_domain() {
    let mock = single(200, r#"{"assessment_id":"a-1"}"#);
    let client = make_client(Arc::clone(&mock), "aqoe_test");
    let v = client.compliance.assess(AssessParams {
        system_id: "sys-1".to_string(),
        domain: "pharma".to_string(),
        qubits: None,
        has_logging: None,
        has_human_oversight: None,
        energy_kwh: None,
        description: None,
    }).unwrap();
    assert_eq!(v["assessment_id"], "a-1");
    let calls = mock.calls.lock().unwrap();
    assert!(calls[0].url.contains("/compliance/article9/assess"));
    let body: serde_json::Value = serde_json::from_str(calls[0].body.as_deref().unwrap()).unwrap();
    assert_eq!(body["system_id"], "sys-1");
    assert_eq!(body["domain"], "pharma");
    assert!(body.get("description").is_none());
}

#[test]
fn report_and_gap_analysis_get_by_id() {
    let mock = Arc::new(MockClient::ok(vec![(200, r#"{"status":"ok"}"#), (200, r#"{"status":"ok"}"#)]));
    let client = make_client(Arc::clone(&mock), "key");
    client.compliance.report("assess-1").unwrap();
    client.compliance.gap_analysis("assess-1").unwrap();
    let calls = mock.calls.lock().unwrap();
    assert!(calls[0].url.contains("/compliance/article9/report/assess-1"));
    assert!(calls[1].url.contains("/compliance/article9/gap-analysis/assess-1"));
}

#[test]
fn data_provenance_check_requires_domain() {
    let mock = single(200, r#"{"status":"ok"}"#);
    let client = make_client(Arc::clone(&mock), "key");
    client.compliance.data_provenance_check(DataProvenanceCheckParams {
        dataset_id: "ds-1".to_string(),
        domain: "pharma".to_string(),
        design_choices: Some("a real, sufficiently long design rationale".to_string()),
        quality_attestation: Some(true),
        ..Default::default()
    }).unwrap();
    let calls = mock.calls.lock().unwrap();
    let body: serde_json::Value = serde_json::from_str(calls[0].body.as_deref().unwrap()).unwrap();
    assert_eq!(body["dataset_id"], "ds-1");
    assert_eq!(body["domain"], "pharma");
    assert_eq!(body["design_choices"], "a real, sufficiently long design rationale");
    assert_eq!(body["quality_attestation"], true);
    assert!(body.get("collection_origin_and_purpose").is_none());
}

#[test]
fn human_oversight_check_defaults_biometric_flag_false() {
    let mock = single(200, r#"{"status":"ok"}"#);
    let client = make_client(Arc::clone(&mock), "key");
    client.compliance.human_oversight_check(HumanOversightCheckParams {
        system_id: "sys-1".to_string(),
        domain: "pharma".to_string(),
        monitoring_and_anomaly_detection: Some("real-time drift monitor".to_string()),
        ..Default::default()
    }).unwrap();
    let calls = mock.calls.lock().unwrap();
    let body: serde_json::Value = serde_json::from_str(calls[0].body.as_deref().unwrap()).unwrap();
    assert_eq!(body["system_id"], "sys-1");
    assert_eq!(body["domain"], "pharma");
    assert_eq!(body["involves_biometric_identification"], false);
    assert_eq!(body["monitoring_and_anomaly_detection"], "real-time drift monitor");
}

#[test]
fn engine_consensus_check_posts_n_qubits() {
    let mock = single(200, r#"{"consensus":true}"#);
    let client = make_client(Arc::clone(&mock), "key");
    client.compliance.engine_consensus_check(53).unwrap();
    let calls = mock.calls.lock().unwrap();
    assert!(calls[0].url.contains("/compliance/engine-consensus/check"));
    let body: serde_json::Value = serde_json::from_str(calls[0].body.as_deref().unwrap()).unwrap();
    assert_eq!(body["n_qubits"], 53);
}
