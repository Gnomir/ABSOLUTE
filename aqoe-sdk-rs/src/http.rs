use std::sync::Arc;
use serde_json::Value;
use crate::errors::AqoeError;

const SDK_VERSION: &str = "1.0.0";
pub const DEFAULT_BASE_URL: &str = "https://api.realityforge.io";
pub const DEFAULT_TIMEOUT_MS: u64 = 30_000;

pub struct HttpResponse {
    pub status: u16,
    pub retry_after: Option<u64>,
    pub body: String,
}

pub trait HttpClient: Send + Sync {
    fn execute(
        &self,
        method: &str,
        url: &str,
        headers: Vec<(String, String)>,
        body: Option<String>,
    ) -> Result<HttpResponse, AqoeError>;
}

// ── Real ureq-backed client ────────────────────────────────────────────────

pub struct UreqClient {
    agent: ureq::Agent,
}

impl UreqClient {
    pub fn new(timeout_ms: u64) -> Self {
        let agent = ureq::AgentBuilder::new()
            .timeout(std::time::Duration::from_millis(timeout_ms))
            .build();
        Self { agent }
    }
}

impl HttpClient for UreqClient {
    fn execute(
        &self,
        method: &str,
        url: &str,
        headers: Vec<(String, String)>,
        body: Option<String>,
    ) -> Result<HttpResponse, AqoeError> {
        let req = headers
            .iter()
            .fold(self.agent.request(method, url), |r, (k, v)| r.set(k, v));

        let result = match body {
            Some(ref b) => req.send_string(b),
            None => req.call(),
        };

        match result {
            Ok(resp) => {
                let status = resp.status();
                let retry_after = resp.header("Retry-After").and_then(|v| v.parse::<u64>().ok());
                let body = resp
                    .into_string()
                    .map_err(|e| AqoeError::Connection(e.to_string()))?;
                Ok(HttpResponse { status, retry_after, body })
            }
            Err(ureq::Error::Status(status, resp)) => {
                let retry_after = resp.header("Retry-After").and_then(|v| v.parse::<u64>().ok());
                let body = resp.into_string().unwrap_or_default();
                Ok(HttpResponse { status, retry_after, body })
            }
            Err(ureq::Error::Transport(e)) => Err(AqoeError::Connection(format!(
                "Cannot connect to AQOE API ({}): {}",
                url, e
            ))),
        }
    }
}

// ── Transport (shared, holds Arc<dyn HttpClient>) ─────────────────────────

pub struct HttpTransport {
    client: Arc<dyn HttpClient>,
    api_key: Option<String>,
    pub base_url: String,
    pub timeout_ms: u64,
}

impl HttpTransport {
    pub fn new(
        api_key: Option<String>,
        base_url: Option<String>,
        timeout_ms: Option<u64>,
        client: Arc<dyn HttpClient>,
    ) -> Self {
        Self {
            client,
            api_key,
            base_url: base_url
                .unwrap_or_else(|| DEFAULT_BASE_URL.to_string())
                .trim_end_matches('/')
                .to_string(),
            timeout_ms: timeout_ms.unwrap_or(DEFAULT_TIMEOUT_MS),
        }
    }

    fn build_headers(&self) -> Vec<(String, String)> {
        let mut h = vec![
            ("Content-Type".to_string(), "application/json".to_string()),
            ("Accept".to_string(), "application/json".to_string()),
            ("User-Agent".to_string(), format!("aqoe-sdk-rs/{}", SDK_VERSION)),
        ];
        if let Some(ref key) = self.api_key {
            if key.starts_with("aqoe_") {
                h.push(("Authorization".to_string(), format!("Bearer {}", key)));
            } else {
                h.push(("X-License-Key".to_string(), key.clone()));
            }
        }
        h
    }

    fn process(&self, resp: HttpResponse) -> Result<Value, AqoeError> {
        let data: Value = serde_json::from_str(&resp.body)
            .unwrap_or(Value::Object(Default::default()));

        if (200..300).contains(&resp.status) {
            return Ok(data);
        }

        let detail = data
            .get("detail")
            .or_else(|| data.get("message"))
            .and_then(|v| v.as_str())
            .map(|s| s.to_string())
            .unwrap_or_else(|| resp.body.clone());

        match resp.status {
            401 => Err(AqoeError::Authentication(format!(
                "Invalid API key. Get yours at https://app.realityforge.io/developer\n{}",
                detail
            ))),
            429 => Err(AqoeError::RateLimit {
                message: detail,
                retry_after: resp.retry_after.unwrap_or(60),
            }),
            402 => Err(AqoeError::QuotaExceeded(format!(
                "Credit balance exhausted. Top up at https://app.realityforge.io/billing\n{}",
                detail
            ))),
            status => Err(AqoeError::Api { status, message: detail }),
        }
    }

    pub fn post(&self, path: &str, body: Value) -> Result<Value, AqoeError> {
        let url = format!("{}/api/v1{}", self.base_url, path);
        let body_str = serde_json::to_string(&body).unwrap();
        let resp = self.client.execute("POST", &url, self.build_headers(), Some(body_str))?;
        self.process(resp)
    }

    pub fn get(&self, path: &str, params: Option<Vec<(String, String)>>) -> Result<Value, AqoeError> {
        let mut url = format!("{}/api/v1{}", self.base_url, path);
        if let Some(p) = params {
            if !p.is_empty() {
                let qs = p
                    .iter()
                    .map(|(k, v)| format!("{}={}", k, v))
                    .collect::<Vec<_>>()
                    .join("&");
                url.push('?');
                url.push_str(&qs);
            }
        }
        let resp = self.client.execute("GET", &url, self.build_headers(), None)?;
        self.process(resp)
    }

    pub fn delete(&self, path: &str) -> Result<Value, AqoeError> {
        let url = format!("{}/api/v1{}", self.base_url, path);
        let resp = self.client.execute("DELETE", &url, self.build_headers(), None)?;
        self.process(resp)
    }

    pub fn get_direct(&self, path: &str) -> Result<Value, AqoeError> {
        let url = format!("{}{}", self.base_url, path);
        let resp = self.client.execute("GET", &url, self.build_headers(), None)?;
        self.process(resp)
    }
}
