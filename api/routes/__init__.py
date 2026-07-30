"""API Routes Package"""

import os as _os

if _os.environ.get("TEST_MODE", "").lower() != "true":
    from . import optimize
    from . import chemistry
    from . import benchmark
    from . import batch
    from . import dialogue

    try:
        from . import blockchain
        _blockchain_available = True
    except ImportError as _e:
        import logging as _logging
        _logging.getLogger(__name__).warning(
            f"Blockchain module unavailable (missing dependency): {_e}. "
            "Blockchain endpoints will be disabled."
        )
        blockchain = None
        _blockchain_available = False

__all__ = ["optimize", "chemistry", "benchmark", "batch", "blockchain", "dialogue"]
