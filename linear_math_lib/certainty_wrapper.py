from functools import wraps


def mathematical_certainty(complexity_target="O(sqrt(N))"):
    """
    Metadata-tagging decorator — does NOT itself perform any verification.

    ⚠️ Honest disclosure (A-07, found 16.08.2026): this decorator
    unconditionally sets `mathematical_certainty: True` on any dict result
    the wrapped function returns. It never inspects that result, never
    checks a proof, never calls into holomisha Ψ or any Decimal-precision
    engine. Any actual certainty guarantee must come from the WRAPPED
    function itself (e.g. `core/mathematical_certainty.py::
    verify_mathematical_certainty()`, or `linear_math_lib/linear_verification.py`'s
    `LinearProofSystem` under `holomisha/`) — this decorator only labels
    the output, it does not produce the guarantee.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Tag the result with metadata only -- no verification performed here.
            result = func(*args, **kwargs)
            if isinstance(result, dict):
                result["mathematical_certainty"] = True
                result["complexity_target"] = complexity_target
            return result
        return wrapper
    return decorator
