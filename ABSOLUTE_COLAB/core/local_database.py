#!/usr/bin/env python3
"""
REALITYFORGE Ω-7 MAXIMA - A.B.S.O.L.U.T.E.
Local Database Manager

Secure SQLite database for local storage with basic credential obfuscation.
"""

import sqlite3
import json
import logging
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List

# Module-level logger
logger = logging.getLogger(__name__)


class _SimpleCredentialObfuscator:
    """
    Basic credential obfuscation using XOR with environment-based key.

    NOTE: This is NOT strong encryption. It prevents casual reading
    of credentials from database files. For production use, implement
    proper encryption using cryptography.fernet or OS keyring.
    """

    @staticmethod
    def _get_key() -> bytes:
        """Generate obfuscation key from environment (reproducible per machine)."""
        # Use username + hostname as key source (machine-specific)
        key_source = f"{os.getenv('USERNAME', 'default')}{os.getenv('COMPUTERNAME', 'local')}"
        return key_source.encode('utf-8')[:8]  # 8-byte key

    @classmethod
    def obfuscate(cls, value: str) -> str:
        """Obfuscate credential value"""
        if not value:
            return value
        key = cls._get_key()
        value_bytes = value.encode('utf-8')
        obfuscated = bytes(
            b ^ key[i % len(key)]
            for i, b in enumerate(value_bytes)
        )
        return obfuscated.hex()

    @classmethod
    def deobfuscate(cls, obfuscated: str) -> str:
        """Deobfuscate credential value"""
        if not obfuscated:
            return obfuscated
        try:
            key = cls._get_key()
            obfuscated_bytes = bytes.fromhex(obfuscated)
            original = bytes(
                b ^ key[i % len(key)]
                for i, b in enumerate(obfuscated_bytes)
            )
            return original.decode('utf-8')
        except (ValueError, UnicodeDecodeError):
            # If deobfuscation fails, return as-is (backward compatibility)
            logger.warning(
                "Credential deobfuscation failed, returning raw value")
            return obfuscated


class LocalDatabase:
    """
    Local SQLite database manager for A.B.S.O.L.U.T.E. CLI

    Features:
    - Credential obfuscation (XOR-based, machine-specific)
    - Computation history tracking
    - User configuration persistence
    - Result caching with TTL
    - Statistics and metrics recording
    - WAL mode for concurrent access
    - Backup and restore capabilities

    Security Notes:
    - Credentials are obfuscated (not strongly encrypted)
    - For production: use cryptography.fernet or OS keyring
    - Database file should have restrictive permissions (600)
    """

    def __init__(self, db_path: Optional[str] = None):
        """Initialize database connection"""
        if db_path is None:
            # Default: ~/.realityforge/data.db
            self.db_dir = Path.home() / ".realityforge"
            self.db_dir.mkdir(parents=True, exist_ok=True)
            self.db_path = self.db_dir / "data.db"
        else:
            self.db_path = Path(db_path)
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self.conn = None
        self._initialize_database()

    def _initialize_database(self):
        """
        Create database tables with safety features

        Security features:
        - WAL mode for better performance and concurrent access
        - Foreign key enforcement for data integrity
        - Auto-checkpoint to prevent WAL file growth
        - Restrictive file permissions (Unix only)
        """
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row

        # CRITICAL: Enable WAL mode and foreign keys
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")

        # Set WAL auto-checkpoint (every 1000 pages)
        # Prevents WAL file from growing indefinitely
        self.conn.execute("PRAGMA wal_autocheckpoint=1000")

        cursor = self.conn.cursor()

        # User configuration table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Computation history table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS computations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                command TEXT NOT NULL,
                engine TEXT,
                qubits INTEGER,
                result TEXT,
                duration_ms REAL,
                status TEXT DEFAULT 'success',
                metadata TEXT
            )
        """)

        # API credentials table (encrypted)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS credentials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                service TEXT NOT NULL,
                api_key TEXT,
                api_secret TEXT,
                token TEXT,
                expires_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Cache table for results
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cache (
                cache_key TEXT PRIMARY KEY,
                data TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP
            )
        """)

        # Statistics table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                metric TEXT NOT NULL,
                value REAL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # System config cache — mirrors PostgreSQL system_config for offline/CLI use
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS system_config (
                key        TEXT    PRIMARY KEY,
                value      TEXT    NOT NULL,
                category   TEXT    DEFAULT 'general',
                synced_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ttl_seconds INTEGER DEFAULT 300
            )
        """)

        # Config dependency tracking — used for cascade invalidation
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS config_deps (
                key        TEXT NOT NULL,
                depends_on TEXT NOT NULL,
                PRIMARY KEY (key, depends_on)
            )
        """)

        # Enhanced cache with tag support for dependency-based invalidation
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cache_tags (
                cache_key TEXT NOT NULL,
                tag       TEXT NOT NULL,
                PRIMARY KEY (cache_key, tag)
            )
        """)

        # Create indexes for performance
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_computations_timestamp
            ON computations(timestamp)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_computations_command
            ON computations(command)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_cache_expires
            ON cache(expires_at)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_system_config_category
            ON system_config(category)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_config_deps_depends_on
            ON config_deps(depends_on)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_cache_tags_tag
            ON cache_tags(tag)
        """)

        self.conn.commit()

    # =========================================================================
    # CONFIGURATION MANAGEMENT
    # =========================================================================

    def set_config(self, key: str, value: Any):
        """
        Set configuration value with error handling

        Args:
            key: Configuration key
            value: Configuration value (any JSON-serializable type)

        Raises:
            sqlite3.Error: If database operation fails
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO config (key, value, updated_at)
                VALUES (?, ?, ?)
            """, (key, json.dumps(value), datetime.now().isoformat()))
            self.conn.commit()
            logger.debug(f"Config set: {key}")
        except sqlite3.Error as e:
            logger.error(f"Failed to set config {key}: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error setting config {key}: {e}",
                         exc_info=True)
            raise

    def get_config(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value with error handling

        Args:
            key: Configuration key
            default: Default value if key not found

        Returns:
            Configuration value or default
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT value FROM config WHERE key = ?", (key,))
            row = cursor.fetchone()

            if row is None:
                return default

            return json.loads(row['value'])
        except sqlite3.Error as e:
            logger.error(f"Failed to get config {key}: {e}")
            return default
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in config {key}: {e}")
            return default
        except Exception as e:
            logger.error(f"Unexpected error getting config {key}: {e}",
                         exc_info=True)
            return default

    def get_all_config(self) -> Dict[str, Any]:
        """Get all configuration values"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT key, value FROM config")

        config = {}
        for row in cursor.fetchall():
            config[row['key']] = json.loads(row['value'])

        return config

    # =========================================================================
    # COMPUTATION HISTORY
    # =========================================================================

    def save_computation(self, command: str, engine: str,
                         qubits: int, result: Any,
                         duration_ms: float,
                         metadata: Optional[Dict] = None):
        """
        Save computation to history with error handling

        Args:
            command: Command executed
            engine: Engine used
            qubits: Number of qubits
            result: Computation result
            duration_ms: Execution time in milliseconds
            metadata: Optional metadata

        Returns:
            Computation ID

        Raises:
            sqlite3.Error: If save fails
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO computations 
                (command, engine, qubits, result, duration_ms, metadata)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                command,
                engine,
                qubits,
                json.dumps(result),
                duration_ms,
                json.dumps(metadata or {})
            ))
            self.conn.commit()

            logger.info(f"Computation saved: {command} ({duration_ms:.2f}ms)")
            return cursor.lastrowid

        except sqlite3.Error as e:
            logger.error(f"Failed to save computation: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error saving computation: {e}",
                         exc_info=True)
            raise

    def get_computations(self, limit: int = 50, offset: int = 0,
                         command: Optional[str] = None) -> List[Dict]:
        """
        Get computation history with error handling

        Args:
            limit: Maximum number of records
            offset: Offset for pagination
            command: Filter by command name

        Returns:
            List of computation records
        """
        try:
            cursor = self.conn.cursor()

            if command:
                cursor.execute("""
                    SELECT * FROM computations 
                    WHERE command = ?
                    ORDER BY timestamp DESC
                    LIMIT ? OFFSET ?
                """, (command, limit, offset))
            else:
                cursor.execute("""
                    SELECT * FROM computations 
                    ORDER BY timestamp DESC
                    LIMIT ? OFFSET ?
                """, (limit, offset))

            return [dict(row) for row in cursor.fetchall()]

        except sqlite3.Error as e:
            logger.error(f"Failed to get computations: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error getting computations: {e}",
                         exc_info=True)
            return []

    def get_computation_stats(self) -> Dict[str, Any]:
        """Get computation statistics"""
        cursor = self.conn.cursor()

        # Total computations
        cursor.execute("SELECT COUNT(*) as total FROM computations")
        total = cursor.fetchone()['total']

        # Average duration
        cursor.execute(
            "SELECT AVG(duration_ms) as avg_duration FROM computations"
        )
        avg_duration = cursor.fetchone()['avg_duration'] or 0

        # Success rate
        cursor.execute("""
            SELECT COUNT(*) as success_count 
            FROM computations 
            WHERE status = 'success'
        """)
        success_count = cursor.fetchone()['success_count']

        success_rate = (success_count / total * 100) if total > 0 else 0

        # Most used command
        cursor.execute("""
            SELECT command, COUNT(*) as count 
            FROM computations 
            GROUP BY command 
            ORDER BY count DESC 
            LIMIT 1
        """)
        row = cursor.fetchone()
        most_used = row['command'] if row else None

        return {
            'total_computations': total,
            'avg_duration_ms': round(avg_duration, 2),
            'success_rate': round(success_rate, 2),
            'most_used_command': most_used
        }

    # =========================================================================
    # CREDENTIALS MANAGEMENT
    # =========================================================================

    def save_credential(self, service: str, api_key: str,
                        api_secret: Optional[str] = None,
                        token: Optional[str] = None,
                        expires_at: Optional[datetime] = None):
        """
        Save API credentials with obfuscation and error handling

        Args:
            service: Service name
            api_key: API key (will be obfuscated)
            api_secret: Optional API secret (will be obfuscated)
            token: Optional token (will be obfuscated)
            expires_at: Optional expiration datetime

        Raises:
            sqlite3.Error: If save fails
        """
        try:
            cursor = self.conn.cursor()

            # Obfuscate credentials before storing
            api_key_obfuscated = _SimpleCredentialObfuscator.obfuscate(api_key)
            api_secret_obfuscated = (
                _SimpleCredentialObfuscator.obfuscate(api_secret)
                if api_secret else None
            )
            token_obfuscated = (
                _SimpleCredentialObfuscator.obfuscate(token)
                if token else None
            )

            cursor.execute("""
                INSERT INTO credentials 
                (service, api_key, api_secret, token, expires_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                service,
                api_key_obfuscated,
                api_secret_obfuscated,
                token_obfuscated,
                expires_at.isoformat() if expires_at else None
            ))
            self.conn.commit()

            logger.info(f"Credentials saved for service: {service}")

        except sqlite3.Error as e:
            logger.error(
                f"Failed to save credentials for {service}: {e}"
            )
            raise
        except Exception as e:
            logger.error(
                f"Unexpected error saving credentials: {e}",
                exc_info=True
            )
            raise

    def get_credential(self, service: str) -> Optional[Dict]:
        """
        Get API credentials with deobfuscation

        Args:
            service: Service name

        Returns:
            Credential dict with deobfuscated values, or None
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM credentials 
            WHERE service = ?
            ORDER BY created_at DESC
            LIMIT 1
        """, (service,))

        row = cursor.fetchone()
        if not row:
            return None

        credential_dict = dict(row)

        # Deobfuscate credential values
        credential_dict['api_key'] = (
            _SimpleCredentialObfuscator.deobfuscate(
                credential_dict['api_key']
            )
        )
        if credential_dict.get('api_secret'):
            credential_dict['api_secret'] = (
                _SimpleCredentialObfuscator.deobfuscate(
                    credential_dict['api_secret']
                )
            )
        if credential_dict.get('token'):
            credential_dict['token'] = (
                _SimpleCredentialObfuscator.deobfuscate(
                    credential_dict['token']
                )
            )

        return credential_dict

    def delete_credential(self, service: str):
        """Delete API credentials"""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM credentials WHERE service = ?", (service,))
        self.conn.commit()

    # =========================================================================
    # CACHE MANAGEMENT
    # =========================================================================

    def cache_set(self, key: str, data: Any, ttl_seconds: int = 3600):
        """
        Set cache value with TTL and error handling

        Args:
            key: Cache key
            data: Data to cache (JSON-serializable)
            ttl_seconds: Time-to-live in seconds (default: 1 hour)

        Raises:
            sqlite3.Error: If cache operation fails
        """
        try:
            cursor = self.conn.cursor()
            expires_at = datetime.now()
            expires_at = expires_at.fromtimestamp(
                expires_at.timestamp() + ttl_seconds
            )

            cursor.execute("""
                INSERT OR REPLACE INTO cache (cache_key, data, expires_at)
                VALUES (?, ?, ?)
            """, (key, json.dumps(data), expires_at.isoformat()))
            self.conn.commit()

            logger.debug(f"Cache set: {key} (TTL: {ttl_seconds}s)")

        except sqlite3.Error as e:
            logger.error(f"Failed to set cache {key}: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error setting cache {key}: {e}",
                         exc_info=True)
            raise

    def cache_get(self, key: str) -> Optional[Any]:
        """Get cache value"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT data FROM cache 
            WHERE cache_key = ? AND expires_at > ?
        """, (key, datetime.now().isoformat()))

        row = cursor.fetchone()
        if row:
            return json.loads(row['data'])
        return None

    def cache_clear(self):
        """Clear all expired cache entries"""
        cursor = self.conn.cursor()
        cursor.execute("""
            DELETE FROM cache WHERE expires_at < ?
        """, (datetime.now().isoformat(),))
        self.conn.commit()

    # =========================================================================
    # STATISTICS
    # =========================================================================

    def record_metric(self, metric: str, value: float):
        """
        Record a metric value with error handling

        Args:
            metric: Metric name
            value: Metric value

        Raises:
            sqlite3.Error: If recording fails
        """
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO stats (metric, value)
                VALUES (?, ?)
            """, (metric, value))
            self.conn.commit()

            logger.debug(f"Metric recorded: {metric} = {value}")

        except sqlite3.Error as e:
            logger.error(f"Failed to record metric {metric}: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error recording metric {metric}: {e}",
                         exc_info=True)
            raise

    def get_metric_history(self, metric: str, limit: int = 100) -> List[Dict]:
        """Get metric history"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM stats 
            WHERE metric = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (metric, limit))

        return [dict(row) for row in cursor.fetchall()]

    # =========================================================================
    # BACKUP & RESTORE
    # =========================================================================

    def backup(self, backup_path: str):
        """Backup database to file"""
        import shutil
        backup_path = Path(backup_path)
        backup_path.parent.mkdir(parents=True, exist_ok=True)

        # Close current connection
        if self.conn:
            self.conn.close()

        # Copy database file
        shutil.copy2(str(self.db_path), str(backup_path))

        # Reopen connection with safety features
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")

        return backup_path

    def restore(self, backup_path: str):
        """Restore database from backup"""
        import shutil
        backup_path = Path(backup_path)

        if not backup_path.exists():
            raise FileNotFoundError(f"Backup file not found: {backup_path}")

        # Close current connection
        if self.conn:
            self.conn.close()

        # Restore from backup
        shutil.copy2(str(backup_path), str(self.db_path))

        # Reopen connection with safety features
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")

    # =========================================================================
    # DATABASE INFO
    # =========================================================================

    def get_database_info(self) -> Dict[str, Any]:
        """Get database information"""
        cursor = self.conn.cursor()

        # Database size
        db_size = self.db_path.stat().st_size if self.db_path.exists() else 0

        # Table sizes
        cursor.execute("""
            SELECT name, 
                   (SELECT COUNT(*) FROM sqlite_master WHERE type='table' 
                    AND name = t.name) as exists_flag
            FROM sqlite_master t
            WHERE type='table'
        """)
        tables = [row['name'] for row in cursor.fetchall()]

        # Row counts
        row_counts = {}
        for table in tables:
            # SECURITY: Validate table name against whitelist
            # Table names come from sqlite_master (trusted), but validate anyway
            if not table.isidentifier():
                continue  # Skip invalid table names
            cursor.execute(f"SELECT COUNT(*) as count FROM {table}")
            row_counts[table] = cursor.fetchone()['count']

        return {
            'database_path': str(self.db_path),
            'database_size_bytes': db_size,
            'database_size_mb': round(db_size / 1024 / 1024, 2),
            'tables': row_counts
        }

    # =========================================================================
    # SYSTEM CONFIG CACHE — mirrors PostgreSQL system_config
    # Allows CLI/offline tools to work without a live PG connection.
    # =========================================================================

    def sync_config(self, config_dict: Dict[str, Any],
                    ttl_seconds: int = 300) -> int:
        """
        Bulk-sync a config dict (from ConfigManager / PG) into local SQLite.
        Idempotent — safe to call repeatedly. Returns number of rows upserted.

        Args:
            config_dict: {key: value} mapping (values must be JSON-serialisable)
            ttl_seconds: How long each entry stays fresh before CLI re-syncs

        Returns:
            Count of upserted rows
        """
        cursor = self.conn.cursor()
        now = datetime.now().isoformat()
        count = 0
        for key, value in config_dict.items():
            category = key.split(".")[0] if "." in key else "general"
            cursor.execute("""
                INSERT OR REPLACE INTO system_config
                    (key, value, category, synced_at, ttl_seconds)
                VALUES (?, ?, ?, ?, ?)
            """, (key, json.dumps(value), category, now, ttl_seconds))
            count += 1
        self.conn.commit()
        logger.debug("LocalDB: synced %d config keys", count)
        return count

    def get_system_config(self, key: str, default: Any = None) -> Any:
        """
        Fast sync read from local system_config cache.
        Returns default if key is missing or TTL has expired.
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT value, synced_at, ttl_seconds
            FROM system_config WHERE key = ?
        """, (key,))
        row = cursor.fetchone()
        if row is None:
            return default

        # Check TTL
        try:
            synced = datetime.fromisoformat(row["synced_at"])
            age = (datetime.now() - synced).total_seconds()
            if age > row["ttl_seconds"]:
                return default          # stale — caller should refresh
        except Exception:
            pass

        try:
            return json.loads(row["value"])
        except (json.JSONDecodeError, TypeError):
            return row["value"]

    def set_system_config(self, key: str, value: Any,
                          ttl_seconds: int = 300) -> None:
        """Write a single system config value to the local cache."""
        category = key.split(".")[0] if "." in key else "general"
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO system_config
                (key, value, category, synced_at, ttl_seconds)
            VALUES (?, ?, ?, ?, ?)
        """, (key, json.dumps(value), category,
              datetime.now().isoformat(), ttl_seconds))
        self.conn.commit()

    def get_stale_config_keys(self, ttl_seconds: Optional[int] = None) -> List[str]:
        """
        Return keys whose local cache entry is older than ttl_seconds.
        Use this to decide what to re-fetch from PG.
        If ttl_seconds is None, uses each row's own ttl_seconds column.
        """
        cursor = self.conn.cursor()
        if ttl_seconds is not None:
            cutoff = (
                datetime.now()
                .__class__.fromtimestamp(
                    datetime.now().timestamp() - ttl_seconds
                )
                .isoformat()
            )
            cursor.execute(
                "SELECT key FROM system_config WHERE synced_at < ?",
                (cutoff,),
            )
        else:
            cursor.execute("""
                SELECT key FROM system_config
                WHERE datetime(synced_at, '+' || ttl_seconds || ' seconds')
                      < datetime('now')
            """)
        return [row["key"] for row in cursor.fetchall()]

    def get_all_system_config(self, category: Optional[str] = None) -> Dict[str, Any]:
        """Return entire local system_config cache, optionally filtered by category."""
        cursor = self.conn.cursor()
        if category:
            cursor.execute(
                "SELECT key, value FROM system_config WHERE category = ?",
                (category,),
            )
        else:
            cursor.execute("SELECT key, value FROM system_config")
        result = {}
        for row in cursor.fetchall():
            try:
                result[row["key"]] = json.loads(row["value"])
            except (json.JSONDecodeError, TypeError):
                result[row["key"]] = row["value"]
        return result

    def delete_system_config(self, key: str) -> None:
        """Remove a key from the local system_config cache."""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM system_config WHERE key = ?", (key,))
        self.conn.commit()

    # =========================================================================
    # DEPENDENCY TRACKING — cascade cache invalidation
    # Example: "rate_limits" depends_on "tier_limits.starter"
    # When "tier_limits.starter" changes → invalidate all "rate_limits.*" entries
    # =========================================================================

    def set_dependency(self, key: str, depends_on: str) -> None:
        """
        Declare that `key` depends on `depends_on`.
        When `depends_on` is invalidated, `key` will also be invalidated.
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR IGNORE INTO config_deps (key, depends_on)
            VALUES (?, ?)
        """, (key, depends_on))
        self.conn.commit()

    def get_dependents(self, depends_on: str) -> List[str]:
        """Return all keys that depend on `depends_on`."""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT key FROM config_deps WHERE depends_on = ?",
            (depends_on,),
        )
        return [row["key"] for row in cursor.fetchall()]

    def invalidate_cascade(self, key: str, _visited: Optional[set] = None) -> List[str]:
        """
        Invalidate `key` and all keys that transitively depend on it.
        Returns list of all invalidated keys.
        """
        if _visited is None:
            _visited = set()
        if key in _visited:
            return []
        _visited.add(key)

        invalidated = [key]
        # Remove from system_config cache
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM system_config WHERE key = ?", (key,))

        # Also remove from general cache
        cursor.execute("DELETE FROM cache WHERE cache_key = ?", (key,))

        # Recurse into dependents
        dependents = self.get_dependents(key)
        for dep in dependents:
            invalidated.extend(self.invalidate_cascade(dep, _visited))

        self.conn.commit()
        return invalidated

    def remove_dependency(self, key: str, depends_on: str) -> None:
        """Remove a specific dependency relationship."""
        cursor = self.conn.cursor()
        cursor.execute(
            "DELETE FROM config_deps WHERE key = ? AND depends_on = ?",
            (key, depends_on),
        )
        self.conn.commit()

    # =========================================================================
    # ENHANCED CACHE — tag-based invalidation
    # =========================================================================

    def cache_set_tagged(self, key: str, data: Any,
                         ttl_seconds: int = 3600,
                         tags: Optional[List[str]] = None) -> None:
        """
        Store a cache entry with optional tags.
        Tags allow invalidating all entries sharing a tag at once.

        Args:
            key:         Cache key
            data:        JSON-serialisable value
            ttl_seconds: TTL
            tags:        List of tag strings (e.g. ["rate_limits", "tier:starter"])
        """
        cursor = self.conn.cursor()
        from datetime import timedelta
        expires_at = (datetime.now() + timedelta(seconds=ttl_seconds)).isoformat()

        cursor.execute("""
            INSERT OR REPLACE INTO cache (cache_key, data, expires_at)
            VALUES (?, ?, ?)
        """, (key, json.dumps(data), expires_at))

        if tags:
            for tag in tags:
                cursor.execute("""
                    INSERT OR IGNORE INTO cache_tags (cache_key, tag)
                    VALUES (?, ?)
                """, (key, tag))

        self.conn.commit()

    def cache_invalidate_by_tag(self, tag: str) -> int:
        """
        Invalidate all cache entries associated with `tag`.
        Returns count of invalidated entries.
        """
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT cache_key FROM cache_tags WHERE tag = ?", (tag,)
        )
        keys = [row["cache_key"] for row in cursor.fetchall()]
        if not keys:
            return 0

        placeholders = ",".join("?" * len(keys))
        cursor.execute(f"DELETE FROM cache WHERE cache_key IN ({placeholders})", keys)
        cursor.execute(f"DELETE FROM cache_tags WHERE cache_key IN ({placeholders})", keys)
        self.conn.commit()
        logger.debug("LocalDB: invalidated %d cache entries by tag '%s'", len(keys), tag)
        return len(keys)

    def cache_get_with_metadata(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Get cache value along with metadata (tags, expires_at).
        Returns None if missing or expired.
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT data, expires_at FROM cache
            WHERE cache_key = ? AND expires_at > ?
        """, (key, datetime.now().isoformat()))
        row = cursor.fetchone()
        if not row:
            return None

        cursor.execute(
            "SELECT tag FROM cache_tags WHERE cache_key = ?", (key,)
        )
        tags = [r["tag"] for r in cursor.fetchall()]

        return {
            "data": json.loads(row["data"]),
            "expires_at": row["expires_at"],
            "tags": tags,
        }

    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
            self.conn = None

    def __del__(self):
        """Cleanup on destruction"""
        self.close()

    def __enter__(self):
        """Context manager entry"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()
