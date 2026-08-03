import hashlib

def _hash_key(raw_key: str) -> str:
    """Hash an API key using SHA-256 for secure comparison or storage."""
    return hashlib.sha256(raw_key.encode()).hexdigest()
