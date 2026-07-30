use serde_json::Value;
use std::fmt;

#[derive(Debug)]
pub struct AqoeResult {
    data: Value,
    pub endpoint: String,
}

impl AqoeResult {
    pub fn new(data: Value, endpoint: impl Into<String>) -> Self {
        Self { data, endpoint: endpoint.into() }
    }

    pub fn probability(&self) -> f64 {
        self.data.get("probability")
            .or_else(|| self.data.get("amplitude"))
            .and_then(|v| v.as_f64())
            .unwrap_or(0.0)
    }

    pub fn engine(&self) -> &str {
        self.data.get("engine").and_then(|v| v.as_str()).unwrap_or("unknown")
    }

    pub fn computation_ms(&self) -> u64 {
        self.data.get("computation_ms").and_then(|v| v.as_u64()).unwrap_or(0)
    }

    pub fn raw(&self) -> &Value {
        &self.data
    }

    pub fn get(&self, key: &str) -> Option<&Value> {
        self.data.get(key)
    }

    pub fn cite(&self) -> String {
        format!(
            "A.B.S.O.L.U.T.E. AQOE Platform — O(1) Analytical Amplitude Amplification. \
             Mironov M.V. (2026). AQOE Developer API, endpoint: {}. \
             https://api.realityforge.io",
            self.endpoint
        )
    }
}

impl fmt::Display for AqoeResult {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            f,
            "AqoeResult(endpoint={}, P={:.6}, engine={})",
            self.endpoint,
            self.probability(),
            self.engine()
        )
    }
}
