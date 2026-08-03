def validate_sensitivity(v: str) -> str:
    """Validate sensitivity levels: low, balanced, high."""
    if v not in ("low", "balanced", "high"):
        raise ValueError("sensitivity must be: low, balanced, high")
    return v
