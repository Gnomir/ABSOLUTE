#![allow(dead_code)]

use std::sync::Mutex;
use aqoe::{AqoeClient, AqoeClientOptions, AqoeError, HttpClient, HttpResponse};
use std::sync::Arc;

pub enum MockResp {
    Ok(u16, String),
    OkWithRetry(u16, u64, String),
    ConnErr(String),
}

pub struct Call {
    pub method: String,
    pub url: String,
    pub headers: Vec<(String, String)>,
    pub body: Option<String>,
}

pub struct MockClient {
    responses: Mutex<Vec<MockResp>>,
    pub calls: Mutex<Vec<Call>>,
}

impl MockClient {
    pub fn new(responses: Vec<MockResp>) -> Self {
        Self {
            responses: Mutex::new(responses),
            calls: Mutex::new(vec![]),
        }
    }

    pub fn ok(responses: Vec<(u16, &str)>) -> Self {
        Self::new(
            responses
                .into_iter()
                .map(|(s, b)| MockResp::Ok(s, b.to_string()))
                .collect(),
        )
    }
}

impl HttpClient for MockClient {
    fn execute(
        &self,
        method: &str,
        url: &str,
        headers: Vec<(String, String)>,
        body: Option<String>,
    ) -> Result<HttpResponse, AqoeError> {
        self.calls.lock().unwrap().push(Call {
            method: method.to_string(),
            url: url.to_string(),
            headers: headers.clone(),
            body: body.clone(),
        });

        let resp = {
            let mut lock = self.responses.lock().unwrap();
            if lock.is_empty() {
                Err(AqoeError::Connection("MockClient: no responses queued".to_string()))
            } else {
                Ok(lock.remove(0))
            }
        };

        match resp? {
            MockResp::Ok(status, body) => Ok(HttpResponse { status, retry_after: None, body }),
            MockResp::OkWithRetry(status, retry_after, body) => Ok(HttpResponse {
                status,
                retry_after: Some(retry_after),
                body,
            }),
            MockResp::ConnErr(msg) => Err(AqoeError::Connection(msg)),
        }
    }
}

pub fn make_client(mock: Arc<MockClient>, api_key: &str) -> AqoeClient {
    AqoeClient::new(AqoeClientOptions {
        api_key: Some(api_key.to_string()),
        http_client: Some(mock as Arc<dyn HttpClient>),
        ..Default::default()
    })
}

pub fn header_value(calls: &[Call], idx: usize, name: &str) -> Option<String> {
    calls[idx]
        .headers
        .iter()
        .find(|(k, _)| k.eq_ignore_ascii_case(name))
        .map(|(_, v)| v.clone())
}
