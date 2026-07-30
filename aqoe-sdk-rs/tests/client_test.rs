mod common;

use common::{make_client, header_value, MockClient, MockResp};
use aqoe::AqoeError;
use std::sync::Arc;

// ── helpers ────────────────────────────────────────────────────────────────

fn single(status: u16, body: &str) -> Arc<MockClient> {
    Arc::new(MockClient::ok(vec![(status, body)]))
}

// ── compute ────────────────────────────────────────────────────────────────

#[test]
fn compute_returns_result_on_200() {
    let mock = single(200, r#"{"probability":0.9,"engine":"rust","computation_ms":1}"#);
    let client = make_client(Arc::clone(&mock), "aqoe_test");
    let r = client.compute(4, None).unwrap();
    assert!((r.probability() - 0.9).abs() < 1e-9);
    assert_eq!(r.engine(), "rust");
    assert_eq!(r.computation_ms(), 1);
}

#[test]
fn compute_sends_correct_path() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    client.compute(2, Some(0.8)).unwrap();
    let calls = mock.calls.lock().unwrap();
    assert!(calls[0].url.contains("/api/v1/optimize"));
    let body: serde_json::Value = serde_json::from_str(calls[0].body.as_deref().unwrap()).unwrap();
    assert_eq!(body["qubits"], 2);
    assert!((body["target"].as_f64().unwrap() - 0.8).abs() < 1e-9);
}

#[test]
fn compute_bearer_for_aqoe_key() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "aqoe_live_abc");
    client.compute(1, None).unwrap();
    let calls = mock.calls.lock().unwrap();
    assert_eq!(
        header_value(&calls, 0, "Authorization").as_deref(),
        Some("Bearer aqoe_live_abc")
    );
}

#[test]
fn compute_x_license_key_for_non_aqoe() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "ENTERPRISE-KEY-123");
    client.compute(1, None).unwrap();
    let calls = mock.calls.lock().unwrap();
    assert_eq!(
        header_value(&calls, 0, "X-License-Key").as_deref(),
        Some("ENTERPRISE-KEY-123")
    );
    assert!(header_value(&calls, 0, "Authorization").is_none());
}

#[test]
fn compute_auth_error_on_401() {
    let mock = single(401, r#"{"detail":"bad key"}"#);
    let client = make_client(Arc::clone(&mock), "bad");
    match client.compute(1, None).unwrap_err() {
        AqoeError::Authentication(_) => {}
        e => panic!("expected Authentication, got {:?}", e),
    }
}

#[test]
fn compute_rate_limit_on_429_with_retry_after() {
    let mock = Arc::new(MockClient::new(vec![MockResp::OkWithRetry(
        429,
        30,
        r#"{"detail":"slow down"}"#.to_string(),
    )]));
    let client = make_client(Arc::clone(&mock), "key");
    match client.compute(1, None).unwrap_err() {
        AqoeError::RateLimit { retry_after, .. } => assert_eq!(retry_after, 30),
        e => panic!("expected RateLimit, got {:?}", e),
    }
}

#[test]
fn compute_quota_exceeded_on_402() {
    let mock = single(402, r#"{"detail":"out of credits"}"#);
    let client = make_client(Arc::clone(&mock), "key");
    matches!(client.compute(1, None).unwrap_err(), AqoeError::QuotaExceeded(_));
}

#[test]
fn compute_connection_error() {
    let mock = Arc::new(MockClient::new(vec![MockResp::ConnErr(
        "connection refused".to_string(),
    )]));
    let client = make_client(Arc::clone(&mock), "key");
    matches!(client.compute(1, None).unwrap_err(), AqoeError::Connection(_));
}

// ── screen ─────────────────────────────────────────────────────────────────

#[test]
fn screen_returns_result_on_200() {
    let mock = single(200, r#"{"hits":[],"engine":"wasm"}"#);
    let client = make_client(Arc::clone(&mock), "key");
    let r = client.screen(&["CCO", "CC(=O)O"], None, None, None).unwrap();
    assert_eq!(r.endpoint, "pharma/screen");
    assert_eq!(r.engine(), "wasm");
}

#[test]
fn screen_error_on_empty_compounds() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    matches!(
        client.screen(&[], None, None, None).unwrap_err(),
        AqoeError::InvalidInput(_)
    );
}

#[test]
fn screen_sends_correct_body() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    client.screen(&["CCO"], Some("ACE2"), Some(10), None).unwrap();
    let calls = mock.calls.lock().unwrap();
    let body: serde_json::Value =
        serde_json::from_str(calls[0].body.as_deref().unwrap()).unwrap();
    assert_eq!(body["target_protein"], "ACE2");
    assert_eq!(body["top_hits"], 10);
}

// ── admet ──────────────────────────────────────────────────────────────────

#[test]
fn admet_error_on_blank_smiles() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    matches!(client.admet("   ").unwrap_err(), AqoeError::InvalidInput(_));
}

#[test]
fn admet_trims_smiles_before_sending() {
    let mock = single(200, r#"{"logP":1.2}"#);
    let client = make_client(Arc::clone(&mock), "key");
    client.admet("  CCO  ").unwrap();
    let calls = mock.calls.lock().unwrap();
    let body: serde_json::Value =
        serde_json::from_str(calls[0].body.as_deref().unwrap()).unwrap();
    assert_eq!(body["smiles"], "CCO");
}

// ── optimize ───────────────────────────────────────────────────────────────

#[test]
fn optimize_routes_to_logistics_by_default() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    client.optimize(serde_json::json!({"items": 5}), None).unwrap();
    let calls = mock.calls.lock().unwrap();
    assert!(calls[0].url.contains("/logistics/route"));
}

#[test]
fn optimize_routes_to_energy_module() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    client.optimize(serde_json::json!({"grid": 100}), Some("energy")).unwrap();
    let calls = mock.calls.lock().unwrap();
    assert!(calls[0].url.contains("/energy/optimize"));
}

// ── health / credits / benchmark ───────────────────────────────────────────

#[test]
fn health_returns_data() {
    let mock = single(200, r#"{"status":"ok","engine":"rust","version":"1.0.0"}"#);
    let client = make_client(Arc::clone(&mock), "key");
    let v = client.health().unwrap();
    assert_eq!(v["status"], "ok");
}

#[test]
fn credits_passes_through_response() {
    let mock = single(200, r#"{"balance":42}"#);
    let client = make_client(Arc::clone(&mock), "key");
    let v = client.credits().unwrap();
    assert_eq!(v["balance"], 42);
}

#[test]
fn benchmark_returns_result() {
    let mock = single(200, r#"{"probability":1.0,"engine":"rust"}"#);
    let client = make_client(Arc::clone(&mock), "key");
    let r = client.benchmark().unwrap();
    assert_eq!(r.endpoint, "benchmark");
    assert!((r.probability() - 1.0).abs() < 1e-9);
}
