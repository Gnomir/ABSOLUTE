use std::fmt;

#[derive(Debug, PartialEq)]
pub enum AqoeError {
    Authentication(String),
    RateLimit { message: String, retry_after: u64 },
    QuotaExceeded(String),
    Connection(String),
    InvalidInput(String),
    Api { status: u16, message: String },
}

impl fmt::Display for AqoeError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Authentication(m)  => write!(f, "AuthenticationError: {}", m),
            Self::RateLimit { message, retry_after } => {
                write!(f, "RateLimitError (retry after {}s): {}", retry_after, message)
            }
            Self::QuotaExceeded(m)   => write!(f, "QuotaExceededError: {}", m),
            Self::Connection(m)      => write!(f, "AqoeConnectionError: {}", m),
            Self::InvalidInput(m)    => write!(f, "InvalidInputError: {}", m),
            Self::Api { status, message } => write!(f, "AqoeError ({}): {}", status, message),
        }
    }
}

impl std::error::Error for AqoeError {}
