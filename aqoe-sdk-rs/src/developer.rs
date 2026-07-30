use std::sync::Arc;
use serde_json::Value;
use crate::errors::AqoeError;
use crate::http::HttpTransport;

const VALID_TIERS: &[&str] = &["free", "developer", "startup", "scale", "enterprise"];
const VALID_ENVS: &[&str] = &["test", "live"];

pub struct DeveloperKeysModule {
    http: Arc<HttpTransport>,
}

impl DeveloperKeysModule {
    pub fn new(http: Arc<HttpTransport>) -> Self {
        Self { http }
    }

    pub fn create_key(
        &self,
        name: &str,
        tier: Option<&str>,
        environment: Option<&str>,
    ) -> Result<Value, AqoeError> {
        let tier = tier.unwrap_or("free");
        let environment = environment.unwrap_or("test");

        if !VALID_TIERS.contains(&tier) {
            return Err(AqoeError::InvalidInput(format!(
                "tier must be one of: {}",
                VALID_TIERS.join(", ")
            )));
        }
        if !VALID_ENVS.contains(&environment) {
            return Err(AqoeError::InvalidInput(format!(
                "environment must be one of: {}",
                VALID_ENVS.join(", ")
            )));
        }

        self.http.post(
            "/developer/keys",
            serde_json::json!({ "name": name, "tier": tier, "environment": environment }),
        )
    }

    pub fn list_keys(&self) -> Result<Vec<Value>, AqoeError> {
        let data = self.http.get("/developer/keys", None)?;
        if let Some(arr) = data.as_array() {
            return Ok(arr.clone());
        }
        if let Some(arr) = data.get("keys").and_then(|v| v.as_array()) {
            return Ok(arr.clone());
        }
        Ok(vec![])
    }

    pub fn revoke_key(&self, key_id: &str) -> Result<(), AqoeError> {
        self.http.delete(&format!("/developer/keys/{}", key_id))?;
        Ok(())
    }

    pub fn key_usage(&self, key_id: &str) -> Result<Value, AqoeError> {
        self.http.get(&format!("/developer/keys/{}/usage", key_id), None)
    }

    pub fn tiers(&self) -> Result<Vec<Value>, AqoeError> {
        let data = self.http.get("/developer/tiers", None)?;
        if let Some(arr) = data.get("tiers").and_then(|v| v.as_array()) {
            return Ok(arr.clone());
        }
        Ok(vec![])
    }

    pub fn webhook_stats(&self) -> Result<Value, AqoeError> {
        self.http.get("/developer/webhooks/stats", None)
    }

    pub fn webhook_events(&self, limit: u32) -> Result<Value, AqoeError> {
        self.http.get(
            "/developer/webhooks/events",
            Some(vec![("limit".to_string(), limit.to_string())]),
        )
    }
}
