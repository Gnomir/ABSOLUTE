# -*- coding: utf-8 -*-
"""Make a standalone script talk to the same database as the running app.

ISS-044 (10.11.2026). `api.db.database` resolves DATABASE_URL at module
import time from env vars, and `api/gateway.py` is the only entry point
that calls `load_dotenv()` before those imports. A standalone script
(benchmark, validation suite, diagnostic) that imports the pipeline
directly therefore starts with no DB_PASSWORD in the environment, takes
the development SQLite fallback (`data/realityforge.db`), and -- because
that fallback is only logged, not announced -- measures a completely
different, usually empty database while reporting the numbers as the
pipeline's own.

That is how `precognition_professional_validation_suite.py` produced a
full 12-metric report in September against the dev SQLite file instead of
the live Postgres the system actually serves from.

Unit tests deliberately run on that SQLite fallback, so `database.py`
itself must NOT load `.env` -- doing so would repoint the whole suite at
Postgres. The fix therefore belongs to the caller: a script that measures
or diagnoses the real system calls `load_project_env()` before importing
anything under `api.db`, and `assert_real_database()` after, so a wrong
database fails the run instead of quietly changing what the numbers mean.

    from api.db.env_bootstrap import load_project_env, assert_real_database
    load_project_env()                     # BEFORE importing api.db.*
    ...
    assert_real_database()                 # refuses the dev fallback
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEV_SQLITE_MARKER = "sqlite"


def load_project_env(dotenv_path: Optional[Path] = None) -> bool:
    """Load the repo's `.env` into os.environ. Returns True if a file was read.

    Idempotent and non-destructive: variables already set in the
    environment win, matching `load_dotenv()`'s default and keeping an
    explicit `DB_HOST=...` on the command line in control.
    """
    path = Path(dotenv_path) if dotenv_path else _REPO_ROOT / ".env"
    if not path.is_file():
        return False
    try:
        from dotenv import load_dotenv
    except ImportError:  # python-dotenv absent -- parse the few lines we need
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        return True
    load_dotenv(path)
    return True


def current_database_label() -> str:
    """Password-masked description of the DB this process actually resolved."""
    from api.db.database import DATABASE_URL

    try:
        from sqlalchemy.engine import URL

        if isinstance(DATABASE_URL, URL):
            return DATABASE_URL.render_as_string(hide_password=True)
    except ImportError:
        pass
    return str(DATABASE_URL)


def is_dev_sqlite_fallback() -> bool:
    """True when this process resolved to the development SQLite file."""
    return _DEV_SQLITE_MARKER in current_database_label().lower()


def assert_real_database(context: str = "this measurement") -> str:
    """Raise unless the process is on a real (non-SQLite-fallback) database.

    Returns the masked DB label so a report can state which database the
    numbers came from -- a figure without that is not comparable.
    """
    label = current_database_label()
    if is_dev_sqlite_fallback():
        raise RuntimeError(
            f"{context} resolved to the development SQLite fallback ({label}). "
            f"Numbers measured there do not describe the deployed system. Call "
            f"load_project_env() before importing api.db.*, or set DB_PASSWORD/"
            f"DB_HOST explicitly. Refusing to report figures from the wrong database."
        )
    return label
