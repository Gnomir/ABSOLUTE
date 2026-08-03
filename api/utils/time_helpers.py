from datetime import datetime, timezone

def _utcnow() -> str:
    """Return the current UTC time in ISO format."""
    return datetime.now(timezone.utc).isoformat()
