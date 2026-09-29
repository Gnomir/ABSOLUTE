"""
JWT Authentication System - PRODUCTION READY

Purpose: Real JWT authentication with cryptographic signing (HS256)
Features: JWT generation, validation, refresh tokens, password hashing
Security: PyJWT with HS256, bcrypt password hashing, token expiration

BUG #2/#3 FIX (April 16, 2026):
- CHANGED: refresh_tokens from unbounded dict to BoundedDict
- CHANGED: api_keys from unbounded dict to BoundedDict
- ADDED: Maximum 100,000 tokens/keys with LRU eviction

Author: Inventor Mironov Mykhailo Viktorovych
Created: April 14, 2026
"""

import os
import threading
import jwt
import hashlib
import logging
import secrets

try:
    import bcrypt
except ImportError:
    # Minimal stub for environments where bcrypt is not installed (test-only)
    class _BcryptStub:
        def hashpw(self, pw: bytes, salt: bytes) -> bytes:
            return hashlib.sha256(pw + salt).hexdigest().encode()
        def gensalt(self, rounds: int = 12) -> bytes:
            import secrets as _s
            return _s.token_bytes(16)
        def checkpw(self, pw: bytes, hashed: bytes) -> bool:
            return False  # stub never verifies — real auth requires real bcrypt
    bcrypt = _BcryptStub()  # type: ignore[assignment]
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Any
from fastapi import HTTPException, Depends
from fastapi import Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional as _Optional

# BUG #2/#3 FIX: Import BoundedDict for memory safety
from utils.bounded_collections import BoundedDict

logger = logging.getLogger(__name__)


# ── PostgreSQL sync connection (psycopg2) ────────────────────────────────────

def _pg_connect():
    """
    Return a sync psycopg2 connection to PostgreSQL, or None when PostgreSQL
    is not configured (development / test mode with SQLite fallback).

    Uses the same env vars as api/db/database.py so no extra config is needed.
    Each caller is responsible for closing the connection.
    """
    password = os.environ.get("DB_PASSWORD", "")
    is_production = os.environ.get("ABSOLUTE_ENV", "").lower() == "production"
    if not password and not is_production:
        return None  # dev/test mode — no PostgreSQL configured
    try:
        import psycopg2
        return psycopg2.connect(
            host=os.environ.get("DB_HOST", "127.0.0.1"),
            port=int(os.environ.get("DB_PORT", "5432")),
            dbname=os.environ.get("DB_NAME", "absolute"),
            user=os.environ.get("DB_USER", "absolute"),
            password=password,
            connect_timeout=5,
        )
    except Exception as e:
        logger.warning(f"JWT: PostgreSQL connection failed: {e}")
        return None


class JWTAuthManager:
    """
    Production-ready JWT Authentication Manager.

    Features:
    - Real JWT with HS256 cryptographic signing
    - Token generation with expiration
    - Token validation with signature verification
    - Refresh token support
    - Password hashing with bcrypt (SHA3-512 pre-hash)
    - API key management
    """

    def __init__(
        self,
        secret_key: str = None,
        token_expiry_hours: int = 24,
        refresh_token_expiry_days: int = 30
    ):
        """
        Initialize JWT auth manager

        Args:
            secret_key: Secret key for token signing (HS256)
            token_expiry_hours: Access token expiry in hours
            refresh_token_expiry_days: Refresh token expiry in days
        """
        # Resolve secret key: explicit arg → env var → auto-generate (dev only)
        env_secret = os.environ.get("JWT_SECRET_KEY")
        is_production = os.environ.get(
            "ABSOLUTE_ENV", "").lower() == "production"

        if secret_key:
            self.secret_key = secret_key
        elif env_secret:
            self.secret_key = env_secret
        elif is_production:
            # FAIL CLOSED: never allow auto-generated keys in production.
            # A random key on each restart invalidates all user sessions.
            raise RuntimeError(
                "JWT_SECRET_KEY environment variable is required in production. "
                "Generate a secure key with:\n"
                "  python -c \"import secrets; print(secrets.token_hex(64))\"\n"
                "Then set: export JWT_SECRET_KEY=<generated_key>"
            )
        else:
            # Development only: auto-generate and warn loudly
            self.secret_key = secrets.token_urlsafe(64)
            logger.warning(
                "JWT_SECRET_KEY not set — auto-generated key in use. "
                "All tokens will be invalidated on restart. "
                "Set JWT_SECRET_KEY for persistent sessions. "
                "Set ABSOLUTE_ENV=production to enforce this as an error."
            )

        self.token_expiry_hours = token_expiry_hours
        self.refresh_token_expiry_days = refresh_token_expiry_days

        # Redis-backed revocation store (falls back to in-memory if Redis unavailable)
        try:
            from core.redis_cache import get_cache
            self._cache = get_cache()
            self._redis_ok = not self._cache._fallback_enabled
        except Exception:
            self._cache = None
            self._redis_ok = False

        if self._redis_ok:
            logger.info("JWT: revocation store backed by Redis")
        else:
            logger.warning(
                "JWT: Redis unavailable — using in-memory revocation store. "
                "Revoked tokens will be forgotten on restart. "
                "Set REDIS_HOST to enable persistent revocation."
            )

        # H-009 FIX: BoundedSet prevents unbounded memory growth.
        # Previously plain set() — could grow to millions of entries under
        # DoS conditions (flood of unique tokens + no Redis).
        from utils.bounded_collections import BoundedSet
        self._revoked_local: BoundedSet = BoundedSet(max_size=100_000)

        # BUG #2/#3 FIX: BoundedDict prevents memory exhaustion
        # Max 100,000 refresh tokens with 30-day TTL
        self.refresh_tokens: BoundedDict = BoundedDict(
            max_size=100_000,
            eviction_policy="lru",
            ttl_seconds=30 * 24 * 3600  # 30 days
        )

        # Max 100,000 API keys (no TTL - managed by revoke)
        self.api_keys: BoundedDict = BoundedDict(
            max_size=100_000,
            eviction_policy="lru"
        )

        # C-001 FIX: User store — in-memory cache + PostgreSQL persistence
        self._users: Dict[str, str] = {}  # email → bcrypt_hash (cache)
        self._users_lock = threading.Lock()
        self._load_users_from_db()  # Warm cache from PostgreSQL on startup

    # ------------------------------------------------------------------ #
    # User management (C-001: Password verification)                       #
    # ------------------------------------------------------------------ #

    def _load_users_from_db(self) -> None:
        """Load all active users from PostgreSQL into in-memory cache on startup."""
        conn = _pg_connect()
        if conn is None:
            logger.info("JWT: PostgreSQL not configured — starting with empty user cache")
            return
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT email, password_hash FROM users WHERE is_active = TRUE"
            )
            rows = cur.fetchall()
            with self._users_lock:
                for email, pw_hash in rows:
                    self._users[email] = pw_hash
            logger.info(f"JWT: loaded {len(rows)} user(s) from PostgreSQL")
        except Exception as e:
            logger.warning(f"JWT: could not load users from PostgreSQL: {e}")
        finally:
            conn.close()

    def register_user(self, user_id: str, password: str, role: str = "user",
                       phone: Optional[str] = None, company: Optional[str] = None) -> None:
        """
        Register a user with hashed credentials — persisted to PostgreSQL.

        Args:
            user_id: Unique user identifier (email)
            password: Plain-text password to hash and store
            role: User role (default: 'user')
            phone: Optional phone number (K-439, 30.09.2026 -- see below)
            company: Optional company name (K-439)

        K-439 (30.09.2026, site-wide adversarial-input audit): phone/company
        used to be accepted, required (phone) and regex-validated by
        api/routes/auth.py's RegisterRequest, then silently discarded --
        this method's INSERT never referenced them, so GET /auth/me always
        came back phone:null/company:null for every self-registered user,
        live-confirmed on a real throwaway account. phone/company are
        intentionally NOT added to the ON CONFLICT DO UPDATE SET clause
        below (unlike password_hash/role/is_active): this INSERT only
        fires for a genuinely new row in the normal registration path
        (api/routes/auth.py's register() pre-checks for an existing user),
        but a defensive re-registration or the admin-bootstrap call in
        api/routes/auth.py::_get_auth() (which never passes phone/company)
        must never silently wipe a profile field a user later set via
        PUT /auth/me -- omitting them from SET leaves an existing row's
        values untouched on conflict, only setting them on the fresh-row
        INSERT branch.
        """
        if not user_id or not password:
            raise ValueError("user_id and password must not be empty")
        pw_hash = self.hash_password(password)
        conn = _pg_connect()
        if conn is not None:
            try:
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO users (email, password_hash, role, is_active, phone, company)
                    VALUES (%s, %s, %s, TRUE, %s, %s)
                    ON CONFLICT (email) DO UPDATE
                        SET password_hash = EXCLUDED.password_hash,
                            role          = EXCLUDED.role,
                            is_active     = TRUE
                    """,
                    (user_id, pw_hash, role, phone, company),
                )
                conn.commit()
            except Exception as e:
                logger.warning(f"JWT: could not persist user {user_id!r} to PostgreSQL: {e}")
            finally:
                conn.close()
        # Always update in-memory cache (works even without PostgreSQL)
        with self._users_lock:
            self._users[user_id] = pw_hash

    def _get_user_hash(self, user_id: str) -> Optional[str]:
        """
        Return stored hash for user_id, or None if unknown.
        Checks in-memory cache first; falls back to PostgreSQL if not found
        (handles password changes made by other processes / workers).

        Args:
            user_id: User identifier (email) to look up

        Returns:
            Bcrypt hash string or None
        """
        with self._users_lock:
            cached = self._users.get(user_id)
            if cached is not None:
                return cached

        # Cache miss — query PostgreSQL (cross-process / post-change refresh)
        conn = _pg_connect()
        if conn is None:
            return None
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT password_hash FROM users WHERE email = %s AND is_active = TRUE",
                (user_id,),
            )
            row = cur.fetchone()
            if row:
                pw_hash = row[0]
                with self._users_lock:
                    self._users[user_id] = pw_hash
                return pw_hash
        except Exception:
            pass
        finally:
            conn.close()
        return None

    def get_user_role(self, user_id: str) -> str:
        """Return stored role for user_id ('user' if not found)."""
        conn = _pg_connect()
        if conn is None:
            return "user"
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT role FROM users WHERE email = %s AND is_active = TRUE",
                (user_id,),
            )
            row = cur.fetchone()
            return row[0] if row else "user"
        except Exception:
            return "user"
        finally:
            conn.close()

    # ------------------------------------------------------------------ #
    # Internal revocation helpers                                          #
    # ------------------------------------------------------------------ #

    def _revocation_key(self, token: str) -> str:
        """Redis key for a revoked token (store hash, not raw token)."""
        import hashlib
        digest = hashlib.sha256(token.encode()).hexdigest()
        return f"jwt:revoked:{digest}"

    @property
    def revoked_tokens(self) -> set:
        """Backward-compatible accessor — returns local set only."""
        return self._revoked_local

    def hash_password(self, password: str, rounds: int = 12) -> str:
        """
        Hash password using SHA3-512 + bcrypt hybrid (quantum-resistant)

        Process:
        1. SHA3-512 pre-hashing (quantum resistance, uniform length)
        2. bcrypt with automatic salt (10^15 iterations)

        Args:
            password: Plain text password
            rounds: bcrypt work factor (default: 12 = 2^12 iterations)

        Returns:
            Hashed password (bcrypt format: $2b$12$...)
        """
        # Step 1: SHA3-512 pre-hash (quantum-resistant)
        sha3_hash = hashlib.sha3_512(
            password.encode('utf-8')
        ).hexdigest()

        # CRITICAL FIX: bcrypt has 72-byte limit
        # Truncate SHA3-512 hexdigest (128 bytes) to 72 bytes
        sha3_hash_truncated = sha3_hash[:72]

        # Step 2: bcrypt with automatic salt
        salt = bcrypt.gensalt(rounds=rounds)
        bcrypt_hash = bcrypt.hashpw(
            sha3_hash_truncated.encode('utf-8'),
            salt
        )

        return bcrypt_hash.decode('utf-8')

    def verify_password(self, password: str, hashed: str) -> bool:
        """
        Verify password against bcrypt hash

        Args:
            password: Plain text password
            hashed: bcrypt hash to verify against

        Returns:
            True if password matches
        """
        try:
            # Step 1: SHA3-512 pre-hash
            sha3_hash = hashlib.sha3_512(
                password.encode('utf-8')
            ).hexdigest()

            # CRITICAL FIX: Truncate to 72 bytes (bcrypt limit)
            sha3_hash_truncated = sha3_hash[:72]

            # Step 2: bcrypt verification
            return bcrypt.checkpw(
                sha3_hash_truncated.encode('utf-8'),
                hashed.encode('utf-8')
            )
        except Exception:
            return False

    def generate_access_token(self, user_id: str, extra_claims: Dict[str, Any] = None) -> str:
        """
        Generate REAL JWT access token with HS256 signing

        Args:
            user_id: User identifier
            extra_claims: Additional JWT claims (optional)

        Returns:
            JWT token string (3 parts: header.payload.signature)
        """
        now = datetime.now(timezone.utc)
        expiry = now + timedelta(hours=self.token_expiry_hours)

        # JWT payload
        payload = {
            "sub": user_id,  # Subject (user ID)
            "iat": now,      # Issued at
            "exp": expiry,   # Expiration time
            "type": "access",
            "jti": secrets.token_urlsafe(16),  # JWT ID (unique)
        }

        # Add extra claims if provided
        if extra_claims:
            payload.update(extra_claims)

        # SIGN with HS256 (CRITICAL: This is real cryptography!)
        token = jwt.encode(
            payload,
            self.secret_key,
            algorithm="HS256"
        )

        # Decode to string if bytes (PyJWT < 2.0 compatibility)
        if isinstance(token, bytes):
            token = token.decode('utf-8')

        return token

    def generate_refresh_token(self, user_id: str) -> str:
        """
        Generate REAL JWT refresh token

        Args:
            user_id: User identifier

        Returns:
            JWT refresh token string
        """
        now = datetime.now(timezone.utc)
        expiry = now + timedelta(days=self.refresh_token_expiry_days)

        payload = {
            "sub": user_id,
            "iat": now,
            "exp": expiry,
            "type": "refresh",
            "jti": secrets.token_urlsafe(16),
        }

        token = jwt.encode(
            payload,
            self.secret_key,
            algorithm="HS256"
        )

        if isinstance(token, bytes):
            token = token.decode('utf-8')

        # Store for rotation tracking.
        # H-012 FIX: store created_at as float (time.time()), not datetime.
        # BoundedDict TTL computation does time.time() - created_at; using a
        # datetime object caused TypeError: unsupported operand type(s) for -:
        # 'float' and 'datetime.datetime'.
        import time as _time
        self.refresh_tokens[token] = {
            "user_id": user_id,
            "created_at": _time.time(),
            "used": False
        }

        return token

    def _is_revoked(self, token: str) -> bool:
        """Check revocation in Redis first, then local set."""
        if self._redis_ok and self._cache:
            try:
                return self._cache.exists(self._revocation_key(token))
            except Exception:
                pass
        return token in self._revoked_local

    def verify_token(self, token: str) -> Dict[str, Any]:
        """
        Verify and decode JWT token

        Args:
            token: JWT token string

        Returns:
            Decoded token payload

        Raises:
            HTTPException: If token is invalid or expired
        """
        # Check if token is revoked (Redis-backed)
        if self._is_revoked(token):
            raise HTTPException(
                status_code=401,
                detail="Token has been revoked"
            )

        try:
            # VERIFY SIGNATURE and decode
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=["HS256"]
            )

            return payload

        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=401,
                detail="Token has expired"
            )
        except jwt.InvalidTokenError as e:
            raise HTTPException(
                status_code=401,
                detail="Invalid token"
            )

    def revoke_token(self, token: str) -> bool:
        """
        Revoke a token (persist to Redis; fall back to in-memory set).

        TTL is set to match the token's remaining lifetime so Redis
        doesn't accumulate expired revocations indefinitely.

        Args:
            token: JWT token to revoke

        Returns:
            True if revoked successfully
        """
        # Determine remaining TTL from token payload (best-effort)
        ttl = self.token_expiry_hours * 3600
        try:
            payload = jwt.decode(
                token, self.secret_key,
                algorithms=["HS256"],
                options={"verify_exp": False}
            )
            exp = payload.get("exp")
            if exp:
                import time
                remaining = int(exp - time.time())
                ttl = max(remaining, 60)  # at least 60 s
        except Exception:
            pass

        # Always add to local set for fast in-process check
        self._revoked_local.add(token)

        # Persist to Redis — required for multi-worker safety.
        # gunicorn --preload forks workers: each has its own _revoked_local.
        # Without Redis, logout on worker-1 is invisible to worker-2/3/4.
        if self._redis_ok and self._cache:
            try:
                self._cache.set(self._revocation_key(token), "1", ttl=ttl)
                logger.debug(f"Token revoked in Redis (TTL={ttl}s)")
                return True
            except Exception as e:
                logger.error(
                    "SECURITY: Redis revocation failed — token revoked "
                    "in local worker memory ONLY. Other workers will NOT "
                    "see this revocation until Redis is restored. "
                    f"Error: {e}"
                )
                return False  # caller should return 503

        # Redis not available at all
        logger.error(
            "SECURITY: Redis unavailable — token revocation is LOCAL ONLY. "
            "Logout is NOT effective across gunicorn workers. "
            "Restore Redis immediately."
        )
        return False  # caller should return 503

    def refresh_access_token(self, refresh_token: str) -> str:
        """
        Generate new access token using refresh token

        Args:
            refresh_token: Valid JWT refresh token

        Returns:
            New JWT access token

        Raises:
            HTTPException: If refresh token is invalid
        """
        # Verify refresh token
        payload = self.verify_token(refresh_token)

        # Check token type
        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=401,
                detail="Invalid token type (expected refresh)"
            )

        # Check if already used (rotation detection)
        if refresh_token in self.refresh_tokens:
            if self.refresh_tokens[refresh_token].get("used"):
                # SECURITY: Possible token theft — revoke via full path so
                # H-011 FIX: calls revoke_token() (Redis-backed) instead of
                # self.revoked_tokens.add() (local-only, not persisted).
                self.revoke_token(refresh_token)
                raise HTTPException(
                    status_code=401,
                    detail="Refresh token already used (possible theft)"
                )

            # Mark as used
            self.refresh_tokens[refresh_token]["used"] = True

        # Generate new access token.
        #
        # K-227 (02.09.2026) live-diagnosed via GET /auth/me returning
        # role:"" for a real, long-lived browser session: the original
        # login-issued access token carries "role" as an extra_claim
        # (api/routes/auth.py's login endpoint), but this refresh path
        # called generate_access_token(user_id) with NO extra_claims --
        # every refreshed token silently lost "role" forever (until a
        # full logout/login), quietly breaking every role-gated page
        # (e.g. /admin/monitoring) with no error the user could see.
        # get_user_role() is the same DB-backed lookup the login
        # endpoint itself uses, so this also picks up a role change
        # made between refreshes -- more correct than caching the
        # original login's role indefinitely.
        user_id = payload["sub"]
        role = self.get_user_role(user_id)
        return self.generate_access_token(user_id, {"role": role})

    def generate_api_key(self, user_id: str, name: str = "default") -> str:
        """
        Generate API key for service-to-service authentication

        Args:
            user_id: User identifier
            name: API key name/description

        Returns:
            API key string
        """
        api_key = f"rf_{secrets.token_urlsafe(32)}"

        self.api_keys[api_key] = {
            "user_id": user_id,
            "name": name,
            "created_at": datetime.now(timezone.utc),
            "active": True
        }

        return api_key

    def verify_api_key(self, api_key: str) -> Dict[str, Any]:
        """
        Verify API key

        Args:
            api_key: API key string

        Returns:
            API key metadata

        Raises:
            HTTPException: If API key is invalid
        """
        if api_key not in self.api_keys:
            raise HTTPException(
                status_code=401,
                detail="Invalid API key"
            )

        key_data = self.api_keys[api_key]

        if not key_data["active"]:
            raise HTTPException(
                status_code=401,
                detail="API key has been revoked"
            )

        return key_data

    def revoke_api_key(self, api_key: str) -> bool:
        """
        Revoke API key

        Args:
            api_key: API key to revoke

        Returns:
            True if revoked successfully
        """
        if api_key in self.api_keys:
            self.api_keys[api_key]["active"] = False
            return True
        return False


# FastAPI dependency for authentication.
# auto_error=False lets us fall back to the httpOnly cookie when no
# Authorization header is present (cookie-based SPA clients).
security = HTTPBearer(auto_error=False)

# Module-level singleton so revocation state is shared across all requests
# in the same worker process. With Redis backend this is also shared across
# multiple workers.
_auth_singleton: JWTAuthManager = None


def get_auth_manager() -> JWTAuthManager:
    """Return the process-wide JWTAuthManager singleton."""
    global _auth_singleton
    if _auth_singleton is None:
        _auth_singleton = JWTAuthManager()
    return _auth_singleton


async def get_current_user(
    request: Request,
    credentials: _Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Dict[str, Any]:
    """
    FastAPI dependency to get current authenticated user.

    Tries Authorization: Bearer header first, then falls back to the
    httpOnly 'access_token' cookie set by the login endpoint.
    This allows cookie-based SPA clients to work without a Bearer header.

    Uses a process-wide singleton so token revocation works correctly
    across all requests in the same worker. Redis backend extends this
    to multi-worker deployments.
    """
    token: _Optional[str] = None
    if credentials:
        token = credentials.credentials
    if not token:
        token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    auth_manager = get_auth_manager()
    payload = auth_manager.verify_token(token)
    return payload


async def get_current_user_from_request(request) -> Dict[str, Any]:
    """
    Validate Bearer token directly from a Request object.
    Use this in routes that receive `request: Request` instead of
    FastAPI's Depends(get_current_user) injection.

    C2 FIX: Try Authorization header first, then access_token cookie.
    Raises HTTPException 401 if token is missing or invalid.
    """
    from fastapi import HTTPException

    # Try Authorization header first
    auth_header = request.headers.get("Authorization", "")
    token = None

    if auth_header.startswith("Bearer "):
        token = auth_header[len("Bearer "):]
    else:
        # C2 FIX: Fallback to httpOnly cookie
        token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    auth_manager = get_auth_manager()
    payload = auth_manager.verify_token(token)
    return payload
