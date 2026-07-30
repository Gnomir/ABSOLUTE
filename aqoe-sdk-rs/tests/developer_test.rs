mod common;

use common::{make_client, MockClient};
use aqoe::AqoeError;
use std::sync::Arc;

fn single(status: u16, body: &str) -> Arc<MockClient> {
    Arc::new(MockClient::ok(vec![(status, body)]))
}

// ── createKey ──────────────────────────────────────────────────────────────

#[test]
fn create_key_returns_value_on_200() {
    let mock = single(200, r#"{"key_id":"k1","full_key":"aqoe_t_abc","name":"test"}"#);
    let client = make_client(Arc::clone(&mock), "aqoe_test");
    let v = client.developer.create_key("test", None, None).unwrap();
    assert_eq!(v["key_id"], "k1");
    assert_eq!(v["full_key"], "aqoe_t_abc");
}

#[test]
fn create_key_sends_free_test_defaults() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    client.developer.create_key("my-key", None, None).unwrap();
    let calls = mock.calls.lock().unwrap();
    let body: serde_json::Value =
        serde_json::from_str(calls[0].body.as_deref().unwrap()).unwrap();
    assert_eq!(body["name"], "my-key");
    assert_eq!(body["tier"], "free");
    assert_eq!(body["environment"], "test");
}

#[test]
fn create_key_accepts_valid_tier_and_env() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    let r = client.developer.create_key("prod-key", Some("startup"), Some("live"));
    assert!(r.is_ok());
    let calls = mock.calls.lock().unwrap();
    let body: serde_json::Value =
        serde_json::from_str(calls[0].body.as_deref().unwrap()).unwrap();
    assert_eq!(body["tier"], "startup");
    assert_eq!(body["environment"], "live");
}

#[test]
fn create_key_rejects_invalid_tier() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    match client.developer.create_key("x", Some("gold"), None).unwrap_err() {
        AqoeError::InvalidInput(msg) => assert!(msg.contains("tier must be one of")),
        e => panic!("wrong error {:?}", e),
    }
}

#[test]
fn create_key_rejects_invalid_environment() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    match client.developer.create_key("x", None, Some("staging")).unwrap_err() {
        AqoeError::InvalidInput(msg) => assert!(msg.contains("environment must be one of")),
        e => panic!("wrong error {:?}", e),
    }
}

// ── listKeys ───────────────────────────────────────────────────────────────

#[test]
fn list_keys_returns_plain_array() {
    let mock = single(200, r#"[{"key_id":"k1"},{"key_id":"k2"}]"#);
    let client = make_client(Arc::clone(&mock), "key");
    let keys = client.developer.list_keys().unwrap();
    assert_eq!(keys.len(), 2);
    assert_eq!(keys[0]["key_id"], "k1");
}

#[test]
fn list_keys_unwraps_keys_object() {
    let mock = single(200, r#"{"keys":[{"key_id":"k3"}]}"#);
    let client = make_client(Arc::clone(&mock), "key");
    let keys = client.developer.list_keys().unwrap();
    assert_eq!(keys.len(), 1);
    assert_eq!(keys[0]["key_id"], "k3");
}

#[test]
fn list_keys_returns_empty_for_unknown_shape() {
    let mock = single(200, r#"{"message":"no keys"}"#);
    let client = make_client(Arc::clone(&mock), "key");
    assert!(client.developer.list_keys().unwrap().is_empty());
}

// ── revokeKey ──────────────────────────────────────────────────────────────

#[test]
fn revoke_key_sends_delete_with_correct_path() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    client.developer.revoke_key("key-123").unwrap();
    let calls = mock.calls.lock().unwrap();
    assert_eq!(calls[0].method, "DELETE");
    assert!(calls[0].url.contains("/developer/keys/key-123"));
}

// ── keyUsage ───────────────────────────────────────────────────────────────

#[test]
fn key_usage_returns_data() {
    let mock = single(200, r#"{"key_id":"k1","calls_today":5,"calls_total":100}"#);
    let client = make_client(Arc::clone(&mock), "key");
    let v = client.developer.key_usage("k1").unwrap();
    assert_eq!(v["calls_today"], 5);
    assert_eq!(v["calls_total"], 100);
}

// ── tiers ──────────────────────────────────────────────────────────────────

#[test]
fn tiers_unwraps_tiers_field() {
    let mock = single(200, r#"{"tiers":[{"tier":"free"},{"tier":"scale"}]}"#);
    let client = make_client(Arc::clone(&mock), "key");
    let tiers = client.developer.tiers().unwrap();
    assert_eq!(tiers.len(), 2);
    assert_eq!(tiers[0]["tier"], "free");
}

#[test]
fn tiers_returns_empty_when_no_tiers_field() {
    let mock = single(200, r#"{}"#);
    let client = make_client(Arc::clone(&mock), "key");
    assert!(client.developer.tiers().unwrap().is_empty());
}

// ── webhooks ───────────────────────────────────────────────────────────────

#[test]
fn webhook_stats_returns_counts() {
    let mock = single(200, r#"{"pending":1,"delivered":10,"failed":2,"total":13}"#);
    let client = make_client(Arc::clone(&mock), "key");
    let v = client.developer.webhook_stats().unwrap();
    assert_eq!(v["total"], 13);
    assert_eq!(v["pending"], 1);
}

#[test]
fn webhook_events_sends_limit_param() {
    let mock = single(200, r#"{"events":[]}"#);
    let client = make_client(Arc::clone(&mock), "key");
    client.developer.webhook_events(25).unwrap();
    let calls = mock.calls.lock().unwrap();
    assert!(calls[0].url.contains("limit=25"));
}
