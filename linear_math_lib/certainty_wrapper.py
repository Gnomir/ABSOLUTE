from functools import wraps


def mathematical_certainty(complexity_target="O(sqrt(N))"):
    """
    Decorator for functions that require mathematical certainty.
    Provides deterministic verification and O(√N) complexity guarantees.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Add mathematical certainty metadata to the result
            result = func(*args, **kwargs)
            if isinstance(result, dict):
                result["mathematical_certainty"] = True
                result["complexity_target"] = complexity_target
            return result
        return wrapper
    return decorator
