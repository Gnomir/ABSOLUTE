"""A.B.S.O.L.U.T.E. API Package"""

import os as _os

if _os.environ.get("TEST_MODE", "").lower() != "true":
    from .gateway import create_app
    __all__ = ["create_app"]
else:
    __all__ = []
