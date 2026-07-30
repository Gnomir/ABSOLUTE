"""A.B.S.O.L.U.T.E. - RLS Validation & Audit Layer

Security validation layer that audits database access patterns
and detects potential data leakage attempts.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 21, 2026
Security: CRITICAL - Provides audit trail for compliance
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime, timezone
from utils.bounded_collections import BoundedList

logger = logging.getLogger(__name__)


class RLSAuditLogger:
    """
    Audit logger for RLS enforcement.

    Tracks all data access attempts and flags potential violations.
    Uses BoundedList to prevent unbounded memory growth.
    """

    def __init__(self, max_log_size: int = 10000):
        """
        Initialize audit logger.

        Args:
            max_log_size: Maximum number of audit entries to retain
        """
        self._audit_log = BoundedList(max_size=max_log_size)
        self._violation_count = 0

    def log_access(
        self,
        user_id: str,
        table: str,
        operation: str,
        success: bool,
        details: Optional[Dict] = None
    ):
        """
        Log a data access attempt.

        Args:
            user_id: User attempting access
            table: Table being accessed
            operation: Operation type (SELECT, INSERT, UPDATE, DELETE)
            success: Whether access was allowed
            details: Additional context
        """
        entry = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'user_id': user_id,
            'table': table,
            'operation': operation,
            'success': success,
            'details': details or {}
        }

        self._audit_log.append(entry)

        # Log violations immediately
        if not success:
            self._violation_count += 1
            logger.warning(
                f"RLS VIOLATION: user={user_id}, table={table}, "
                f"operation={operation}, details={details}"
            )

    def get_user_access_log(
        self,
        user_id: str,
        limit: int = 100
    ) -> List[Dict]:
        """
        Get access log for specific user.

        Args:
            user_id: User to filter by
            limit: Maximum entries to return

        Returns:
            List of audit entries
        """
        entries = [
            entry for entry in self._audit_log
            if entry.get('user_id') == user_id
        ]
        return entries[-limit:]

    def get_violations(self, limit: int = 50) -> List[Dict]:
        """
        Get recent RLS violations.

        Args:
            limit: Maximum violations to return

        Returns:
            List of violation entries
        """
        violations = [
            entry for entry in self._audit_log
            if not entry.get('success', True)
        ]
        return violations[-limit:]

    def get_stats(self) -> Dict:
        """
        Get audit statistics.

        Returns:
            Dictionary with audit statistics
        """
        total_entries = len(self._audit_log)

        return {
            'total_access_attempts': total_entries,
            'total_violations': self._violation_count,
            'violation_rate': (
                self._violation_count / total_entries
                if total_entries > 0
                else 0.0
            ),
            'log_size': total_entries
        }


class RLSValidator:
    """
    Validates database queries for RLS compliance.

    Ensures that all queries on protected tables include
    proper user_id filtering.
    """

    PROTECTED_TABLES = frozenset([
        'compute_jobs',
        'subscriptions',
        'invoices'
    ])

    def __init__(self, audit_logger: Optional[RLSAuditLogger] = None):
        """
        Initialize RLS validator.

        Args:
            audit_logger: Optional audit logger instance
        """
        self.audit_logger = audit_logger or RLSAuditLogger()

    def validate_query(
        self,
        query: str,
        user_id: str,
        table: str
    ) -> bool:
        """
        Validate that a query includes proper user_id filtering.

        Args:
            query: SQL query string
            user_id: Current user ID
            table: Table being queried

        Returns:
            True if query is RLS-compliant, False otherwise
        """
        # Skip validation for non-protected tables
        if table not in self.PROTECTED_TABLES:
            return True

        # Check if query includes user_id filter
        query_lower = query.lower()

        # For SELECT, UPDATE, DELETE - must have WHERE user_id
        if any(kw in query_lower for kw in ['select', 'update', 'delete']):
            if 'where' not in query_lower or 'user_id' not in query_lower:
                self.audit_logger.log_access(
                    user_id=user_id,
                    table=table,
                    operation=self._extract_operation(query),
                    success=False,
                    details={
                        'query': query[:200],
                        'reason': 'Missing user_id filter'
                    }
                )
                return False

        return True

    def validate_job_ownership(
        self,
        job_user_id: str,
        requesting_user_id: str,
        job_id: str
    ) -> bool:
        """
        Validate that user owns the job they're accessing.

        Args:
            job_user_id: User ID that owns the job
            requesting_user_id: User ID making the request
            job_id: Job ID being accessed

        Returns:
            True if user owns the job, False otherwise
        """
        if job_user_id != requesting_user_id:
            self.audit_logger.log_access(
                user_id=requesting_user_id,
                table='compute_jobs',
                operation='SELECT',
                success=False,
                details={
                    'job_id': job_id,
                    'job_owner': job_user_id,
                    'reason': 'Job ownership violation'
                }
            )
            return False

        return True

    def _extract_operation(self, query: str) -> str:
        """Extract SQL operation type from query."""
        query_upper = query.strip().upper()

        if query_upper.startswith('SELECT'):
            return 'SELECT'
        elif query_upper.startswith('INSERT'):
            return 'INSERT'
        elif query_upper.startswith('UPDATE'):
            return 'UPDATE'
        elif query_upper.startswith('DELETE'):
            return 'DELETE'

        return 'UNKNOWN'


# Create global instances
audit_logger = RLSAuditLogger()
rls_validator = RLSValidator(audit_logger=audit_logger)
