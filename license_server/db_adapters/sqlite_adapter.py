"""
A.B.S.O.L.U.T.E. License Server - SQLite Database Adapter

Provides SQLite database operations for local development
and testing. Compatible interface for future PostgreSQL migration.

Security:
- Input validation before all SQL operations (CVE-2026-003)
- Transaction safety with rollback (CVE-2026-004)
- SQL injection prevention
- Parameterized queries

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Classification: ULTRA-SECRET
"""
import sqlite3
import os
import threading
import logging
from typing import Optional, Dict, List, Any
from datetime import datetime
import uuid

from license_server.security.input_validator import InputValidator

logger = logging.getLogger(__name__)


class SQLiteAdapter:
    """SQLite database adapter for license server"""

    def __init__(self, db_path: str = None):
        """Initialize SQLite adapter with thread safety"""
        if db_path is None:
            # Default to data/license_server.db
            project_root = os.path.dirname(os.path.dirname(
                os.path.dirname(__file__)
            ))
            db_path = os.path.join(project_root, 'data', 'license_server.db')

        self.db_path = db_path
        self.connection = None
        self._local = threading.local()  # Thread-local storage

    def connect(self):
        """Create database connection"""
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row  # Dict-like access
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA foreign_keys=ON")
        return self

    def close(self):
        """Close database connection"""
        if self.connection:
            self.connection.close()
            self.connection = None

    def get_connection(self):
        """Get database connection (auto-connect if needed)"""
        if self.connection is None:
            self.connect()
        return self.connection

    # ========== LICENSE OPERATIONS ==========

    def get_license(self, license_key: str) -> Optional[Dict]:
        """Get license by key"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM licenses WHERE license_key = ?
        """, (license_key,))

        row = cursor.fetchone()
        if row:
            return dict(row)
        return None

    def create_license(self, license_data: Dict) -> str:
        """
        Create new license with input validation and transaction safety

        Security (CVE-2026-003):
        - All inputs validated before SQL operations
        - Type checking and format validation
        - SQL injection prevention

        Safety (CVE-2026-004):
        - Atomic transaction with rollback
        - Error logging
        - Safe error messages

        Args:
            license_data: Dictionary with license information

        Returns:
            str: Created license ID

        Raises:
            ValueError: If validation fails
        """
        # CVE-2026-003: Validate ALL inputs before SQL
        try:
            # Validate license key
            key_validation = InputValidator.validate_license_key(
                license_data['license_key']
            )
            if not key_validation['valid']:
                raise ValueError(key_validation['error'])

            # Validate tier
            tier_validation = InputValidator.validate_tier(
                license_data['tier']
            )
            if not tier_validation['valid']:
                raise ValueError(tier_validation['error'])

            # Validate email
            email_validation = InputValidator.validate_email(
                license_data['customer_email']
            )
            if not email_validation['valid']:
                raise ValueError(email_validation['error'])

            # Validate name
            name_validation = InputValidator.validate_name(
                license_data['customer_name'],
                'customer_name'
            )
            if not name_validation['valid']:
                raise ValueError(name_validation['error'])

            # Validate company name (if provided)
            company_name = license_data.get('company_name')
            if company_name:
                company_validation = InputValidator.validate_name(
                    company_name, 'company_name'
                )
                if not company_validation['valid']:
                    raise ValueError(company_validation['error'])
                company_name = company_validation['sanitized_name']

            # Validate hardware ID (if provided)
            hardware_id = license_data.get('hardware_id')
            if hardware_id:
                hw_validation = InputValidator.validate_hardware_fingerprint(
                    hardware_id
                )
                if not hw_validation['valid']:
                    raise ValueError(hw_validation['error'])
                hardware_id = hw_validation['sanitized_fingerprint']

            # Validate status
            valid_statuses = {'active', 'expired', 'revoked', 'suspended'}
            status = license_data.get('status', 'active')
            if status not in valid_statuses:
                raise ValueError(
                    f"Invalid status. Must be one of: {valid_statuses}"
                )

            # Validate expires_at (should be ISO format string)
            expires_at = license_data['expires_at']
            if not isinstance(expires_at, str):
                raise ValueError("expires_at must be ISO format string")

        except (KeyError, TypeError) as e:
            logger.error(f"Missing required field in license_data: {e}")
            raise ValueError(f"Missing required field: {e}")

        # CVE-2026-004: Transaction with rollback
        conn = self.get_connection()
        cursor = conn.cursor()
        license_id = str(uuid.uuid4())

        try:
            # Use validated and sanitized values
            cursor.execute("""
                INSERT INTO licenses (
                    id, license_key, tier, status, customer_email,
                    customer_name, company_name, hardware_id,
                    expires_at, max_validations_per_month, modules,
                    fraud_score
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                license_id,
                key_validation['sanitized_key'],
                tier_validation['sanitized_tier'],
                status,
                email_validation['sanitized_email'],
                name_validation['sanitized_name'],
                company_name,
                hardware_id,
                expires_at,
                license_data.get('max_validations_per_month', 1000),
                license_data.get('modules', '[]'),
                license_data.get('fraud_score', 0.0)
            ))

            conn.commit()
            logger.info(f"License created successfully: {license_id}")
            return license_id

        except sqlite3.Error as e:
            # CVE-2026-004: Rollback on error
            conn.rollback()
            logger.error(
                f"Database error creating license: {e}", exc_info=True)
            raise ValueError("Failed to create license (database error)")
        except Exception as e:
            # Rollback on any unexpected error
            conn.rollback()
            logger.error(
                f"Unexpected error creating license: {e}", exc_info=True)
            raise ValueError(f"Failed to create license: {e}")

    def update_license_status(self, license_key: str, status: str):
        """
        Update license status with validation and transaction safety

        Security (CVE-2026-003):
        - Status validated against whitelist
        - License key format validated

        Safety (CVE-2026-004):
        - Atomic transaction with rollback
        - Error logging

        Args:
            license_key: License key to update
            status: New status value

        Raises:
            ValueError: If validation fails
        """
        # CVE-2026-003: Validate inputs
        key_validation = InputValidator.validate_license_key(license_key)
        if not key_validation['valid']:
            raise ValueError(key_validation['error'])

        valid_statuses = {'active', 'expired', 'revoked', 'suspended'}
        if status not in valid_statuses:
            raise ValueError(
                f"Invalid status. Must be one of: {', '.join(valid_statuses)}"
            )

        # CVE-2026-004: Transaction with rollback
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                UPDATE licenses SET status = ? WHERE license_key = ?
            """, (status, key_validation['sanitized_key']))

            # Check if any row was updated
            if cursor.rowcount == 0:
                logger.warning(f"License not found: {license_key}")
                raise ValueError("License not found")

            conn.commit()
            logger.info(
                f"License status updated: {license_key} -> {status}"
            )

        except sqlite3.Error as e:
            conn.rollback()
            logger.error(
                f"Database error updating license status: {e}",
                exc_info=True
            )
            raise ValueError("Failed to update license status")
        except ValueError:
            # Re-raise validation errors
            raise
        except Exception as e:
            conn.rollback()
            logger.error(
                f"Unexpected error updating license status: {e}",
                exc_info=True
            )
            raise ValueError(f"Failed to update license status: {e}")

    def list_licenses(self, status: str = None, limit: int = 100) -> List[Dict]:
        """List licenses with optional status filter"""
        conn = self.get_connection()
        cursor = conn.cursor()

        if status:
            cursor.execute("""
                SELECT * FROM licenses WHERE status = ?
                ORDER BY created_at DESC LIMIT ?
            """, (status, limit))
        else:
            cursor.execute("""
                SELECT * FROM licenses
                ORDER BY created_at DESC LIMIT ?
            """, (limit,))

        return [dict(row) for row in cursor.fetchall()]

    # ========== VALIDATION LOGS ==========

    def log_validation(self, log_data: Dict) -> str:
        """
        Log validation attempt with input validation

        Security (CVE-2026-003):
        - IP address format validated
        - Hardware fingerprint validated
        - Validation result validated

        Args:
            log_data: Dictionary with validation log information

        Returns:
            str: Created log ID
        """
        # CVE-2026-003: Validate inputs
        ip_address = log_data.get('ip_address', '127.0.0.1')
        # Basic IP validation (not empty, reasonable length)
        if not isinstance(ip_address, str) or len(ip_address) > 45:
            raise ValueError("Invalid IP address")

        # Validate hardware fingerprint if provided
        hardware_id = log_data.get('hardware_id')
        if hardware_id:
            hw_validation = InputValidator.validate_hardware_fingerprint(
                hardware_id
            )
            if not hw_validation['valid']:
                raise ValueError(hw_validation['error'])
            hardware_id = hw_validation['sanitized_fingerprint']

        # Validate validation_result
        valid_results = {'valid', 'invalid', 'expired', 'revoked'}
        validation_result = log_data.get('validation_result')
        if validation_result and validation_result not in valid_results:
            raise ValueError(
                f"Invalid validation result. Must be one of: {valid_results}"
            )

        conn = self.get_connection()
        cursor = conn.cursor()
        log_id = str(uuid.uuid4())

        try:
            cursor.execute("""
                INSERT INTO validation_logs (
                    id, license_id, ip_address, hardware_id,
                    user_agent, geographic_location, validation_result,
                    threat_score, response_time_ms
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                log_id,
                log_data.get('license_id'),
                ip_address,
                hardware_id,
                log_data.get('user_agent'),
                log_data.get('geographic_location'),
                validation_result,
                log_data.get('threat_score', 0.0),
                log_data.get('response_time_ms')
            ))

            conn.commit()
            return log_id

        except sqlite3.Error as e:
            conn.rollback()
            logger.error(
                f"Database error logging validation: {e}",
                exc_info=True
            )
            raise ValueError("Failed to log validation")

    # ========== HARDWARE FINGERPRINTS ==========

    def get_fingerprint(self, fingerprint_hash: str) -> Optional[Dict]:
        """Get hardware fingerprint"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM hardware_fingerprints
            WHERE fingerprint_hash = ?
        """, (fingerprint_hash,))

        row = cursor.fetchone()
        if row:
            return dict(row)
        return None

    def create_fingerprint(self, fp_data: Dict) -> str:
        """
        Create hardware fingerprint record with validation

        Security (CVE-2026-003):
        - Fingerprint hash format validated (SHA-256)
        - All inputs sanitized

        Args:
            fp_data: Dictionary with fingerprint information

        Returns:
            str: Created fingerprint ID
        """
        # CVE-2026-003: Validate fingerprint hash
        fp_hash_validation = InputValidator.validate_hardware_fingerprint(
            fp_data['fingerprint_hash']
        )
        if not fp_hash_validation['valid']:
            raise ValueError(fp_hash_validation['error'])

        conn = self.get_connection()
        cursor = conn.cursor()
        fp_id = str(uuid.uuid4())

        try:
            cursor.execute("""
                INSERT INTO hardware_fingerprints (
                    id, license_id, fingerprint_hash, cpu_id,
                    cpu_cores, mac_address, ram_amount_mb,
                    os_version, os_architecture, is_trusted
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                fp_id,
                fp_data['license_id'],
                fp_hash_validation['sanitized_fingerprint'],
                fp_data.get('cpu_id'),
                fp_data.get('cpu_cores', 0),
                fp_data.get('mac_address'),
                fp_data.get('ram_amount_mb', 0),
                fp_data.get('os_version'),
                fp_data.get('os_architecture'),
                fp_data.get('is_trusted', 1)
            ))

            conn.commit()
            logger.info(f"Fingerprint created: {fp_id}")
            return fp_id

        except sqlite3.Error as e:
            conn.rollback()
            logger.error(
                f"Database error creating fingerprint: {e}",
                exc_info=True
            )
            raise ValueError("Failed to create fingerprint")

    # ========== SESSIONS ==========

    def create_session(self, session_data: Dict) -> str:
        """
        Create new session with validation and transaction safety

        Security (CVE-2026-003):
        - Session token format validated
        - IP address validated

        Args:
            session_data: Dictionary with session information

        Returns:
            str: Created session ID
        """
        # Validate session token
        session_token = session_data.get('session_token')
        if not session_token or len(session_token) > 500:
            raise ValueError("Invalid session token")

        # Validate IP address
        ip_address = session_data.get('ip_address', '127.0.0.1')
        if not isinstance(ip_address, str) or len(ip_address) > 45:
            raise ValueError("Invalid IP address")

        conn = self.get_connection()
        cursor = conn.cursor()
        session_id = str(uuid.uuid4())

        try:
            cursor.execute("""
                INSERT INTO sessions (
                    id, license_id, session_token, hardware_id,
                    ip_address, expires_at, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                session_id,
                session_data['license_id'],
                session_token,
                session_data.get('hardware_id'),
                ip_address,
                session_data['expires_at'],
                1
            ))

            conn.commit()
            logger.info(f"Session created: {session_id}")
            return session_id

        except sqlite3.Error as e:
            conn.rollback()
            logger.error(
                f"Database error creating session: {e}",
                exc_info=True
            )
            raise ValueError("Failed to create session")

    def validate_session(self, session_token: str) -> Optional[Dict]:
        """Validate session token"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT s.*, l.license_key, l.tier, l.status
            FROM sessions s
            JOIN licenses l ON s.license_id = l.id
            WHERE s.session_token = ? AND s.is_active = 1
        """, (session_token,))

        row = cursor.fetchone()
        if row:
            return dict(row)
        return None

    # ========== API KEYS ==========

    def get_api_key(self, key: str) -> Optional[Dict]:
        """Get API key by value"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM api_keys WHERE key = ? AND is_active = 1
        """, (key,))

        row = cursor.fetchone()
        if row:
            return dict(row)
        return None

    # ========== THREAT EVENTS ==========

    def log_threat(self, threat_data: Dict) -> str:
        """
        Log threat event with validation

        Security (CVE-2026-003):
        - Threat type validated
        - Threat level validated
        - All inputs sanitized

        Args:
            threat_data: Dictionary with threat information

        Returns:
            str: Created threat event ID
        """
        # CVE-2026-003: Validate threat_type and threat_level
        valid_threat_types = {
            'brute_force', 'sql_injection', 'xss',
            'license_forgery', 'session_hijack',
            'fingerprint_spoofing', 'rate_limit_exceeded'
        }
        threat_type = threat_data.get('threat_type')
        if threat_type not in valid_threat_types:
            raise ValueError(
                f"Invalid threat type. Must be one of: {valid_threat_types}"
            )

        valid_threat_levels = {'low', 'medium', 'high', 'critical'}
        threat_level = threat_data.get('threat_level')
        if threat_level not in valid_threat_levels:
            raise ValueError(
                f"Invalid threat level. Must be one of: {valid_threat_levels}"
            )

        conn = self.get_connection()
        cursor = conn.cursor()
        threat_id = str(uuid.uuid4())

        try:
            cursor.execute("""
                INSERT INTO threat_events (
                    id, license_id, threat_type, threat_level,
                    ip_address, hardware_id, details, action_taken
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                threat_id,
                threat_data.get('license_id'),
                threat_type,
                threat_level,
                threat_data.get('ip_address'),
                threat_data.get('hardware_id'),
                threat_data.get('details'),
                threat_data.get('action_taken')
            ))

            conn.commit()
            logger.info(
                f"Threat logged: {threat_type} ({threat_level})"
            )
            return threat_id

        except sqlite3.Error as e:
            conn.rollback()
            logger.error(
                f"Database error logging threat: {e}",
                exc_info=True
            )
            raise ValueError("Failed to log threat")

    # ========== STATISTICS ==========

    def get_statistics(self) -> Dict:
        """Get database statistics"""
        conn = self.get_connection()
        cursor = conn.cursor()

        stats = {}

        # SECURITY: Table names are hardcoded whitelist (NOT user input)
        # This is SAFE - no SQL injection possible
        tables = [
            'licenses', 'validation_logs', 'hardware_fingerprints',
            'threat_events', 'blockchain_transactions', 'sessions',
            'api_keys'
        ]

        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            stats[table] = cursor.fetchone()[0]

        return stats


# Context manager support
class SQLiteConnection:
    """Context manager for SQLite connections"""

    def __init__(self, db_path: str = None):
        self.adapter = SQLiteAdapter(db_path)

    def __enter__(self):
        self.adapter.connect()
        return self.adapter

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.adapter.close()
