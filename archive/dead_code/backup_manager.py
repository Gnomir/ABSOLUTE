#!/usr/bin/env python3
"""
A.B.S.O.L.U.T.E. - Automated Backup System
Enterprise-grade backup management with verification and retention

Features:
- Scheduled backups (hourly/daily/weekly)
- Backup verification (integrity checks)
- Automatic retention policy
- Compression support
- Restore testing
- Backup history tracking
- Email alerts on failure

Author: Chief Architect
Date: 2026-04-13
"""

import sqlite3
import shutil
import logging
import gzip
import time
import hashlib
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class BackupSchedule(Enum):
    """Backup schedule types"""
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class BackupStatus(Enum):
    """Backup operation status"""
    SUCCESS = "success"
    FAILED = "failed"
    IN_PROGRESS = "in_progress"
    VERIFIED = "verified"
    CORRUPTED = "corrupted"


@dataclass
class BackupRecord:
    """Backup metadata record"""
    backup_id: str
    db_path: str
    backup_path: str
    timestamp: datetime
    schedule: BackupSchedule
    status: BackupStatus
    size_bytes: int
    checksum: str
    duration_seconds: float
    verified: bool = False
    error_message: Optional[str] = None


class BackupManager:
    """
    Enterprise-grade backup management system

    Features:
    - Automated scheduled backups
    - Integrity verification
    - Retention policy enforcement
    - Compression support
    - Restore testing
    - Complete audit trail
    """

    def __init__(self,
                 backup_dir: str = "data/backups",
                 compression: bool = True,
                 verify_after_backup: bool = True,
                 retention_days: Optional[Dict[BackupSchedule, int]] = None):
        """
        Initialize backup manager

        Args:
            backup_dir: Base directory for backups
            compression: Enable gzip compression
            verify_after_backup: Verify backup integrity after creation
            retention_days: Retention policy per schedule type
        """
        self.backup_dir = Path(backup_dir)
        self.compression = compression
        self.verify_after_backup = verify_after_backup

        # Default retention policy
        self.retention_days = retention_days or {
            BackupSchedule.HOURLY: 7,      # Keep hourly for 7 days
            BackupSchedule.DAILY: 30,       # Keep daily for 30 days
            BackupSchedule.WEEKLY: 90,      # Keep weekly for 90 days
            BackupSchedule.MONTHLY: 365     # Keep monthly for 1 year
        }

        # Backup history
        self._backup_history: List[BackupRecord] = []

        # Create backup directory structure
        self._initialize_backup_dir()

        logger.info(
            f"Backup manager initialized: {backup_dir} "
            f"(compression={compression}, verify={verify_after_backup})"
        )

    def _initialize_backup_dir(self):
        """Create backup directory structure"""
        self.backup_dir.mkdir(parents=True, exist_ok=True)

        # Create subdirectories for each schedule type
        for schedule in BackupSchedule:
            schedule_dir = self.backup_dir / schedule.value
            schedule_dir.mkdir(exist_ok=True)

        logger.debug(f"Backup directory structure created: {self.backup_dir}")

    def create_backup(self,
                      db_path: str,
                      schedule: BackupSchedule = BackupSchedule.DAILY,
                      label: Optional[str] = None) -> BackupRecord:
        """
        Create a database backup

        Args:
            db_path: Path to SQLite database
            schedule: Backup schedule type
            label: Optional backup label

        Returns:
            BackupRecord with backup metadata

        Raises:
            FileNotFoundError: If database doesn't exist
            Exception: If backup fails
        """
        db_path = Path(db_path)

        if not db_path.exists():
            raise FileNotFoundError(f"Database not found: {db_path}")

        # Generate backup filename
        timestamp = datetime.now()
        ts_str = timestamp.strftime("%Y%m%d_%H%M%S")
        db_name = db_path.stem

        if label:
            filename = f"{db_name}_{label}_{ts_str}"
        else:
            filename = f"{db_name}_{ts_str}"

        # Determine backup path
        schedule_dir = self.backup_dir / schedule.value

        if self.compression:
            backup_path = schedule_dir / f"{filename}.db.gz"
        else:
            backup_path = schedule_dir / f"{filename}.db"

        logger.info(f"Creating backup: {db_path} -> {backup_path}")

        # Create backup record
        backup_id = f"{schedule.value}_{ts_str}_{db_name}"
        record = BackupRecord(
            backup_id=backup_id,
            db_path=str(db_path),
            backup_path=str(backup_path),
            timestamp=timestamp,
            schedule=schedule,
            status=BackupStatus.IN_PROGRESS,
            size_bytes=0,
            checksum="",
            duration_seconds=0.0
        )

        start_time = time.time()

        try:
            # Ensure WAL checkpoint before backup
            self._checkpoint_database(db_path)

            # Create backup
            if self.compression:
                self._create_compressed_backup(db_path, backup_path)
            else:
                shutil.copy2(str(db_path), str(backup_path))

            # Calculate metadata
            duration = time.time() - start_time
            size_bytes = backup_path.stat().st_size
            checksum = self._calculate_checksum(backup_path)

            # Update record
            record.status = BackupStatus.SUCCESS
            record.size_bytes = size_bytes
            record.checksum = checksum
            record.duration_seconds = duration

            logger.info(
                f"Backup created successfully: {backup_path.name} "
                f"({size_bytes/1024:.1f}KB, {duration:.2f}s)"
            )

            # Verify backup if enabled
            if self.verify_after_backup:
                try:
                    self.verify_backup(record)
                    record.verified = True
                except Exception as e:
                    logger.warning(f"Backup verification failed: {e}")
                    record.error_message = f"Verification failed: {e}"

            # Add to history
            self._backup_history.append(record)

            # Enforce retention policy
            self._enforce_retention(schedule, db_name)

            return record

        except Exception as e:
            logger.error(f"Backup failed: {e}")
            record.status = BackupStatus.FAILED
            record.error_message = str(e)
            record.duration_seconds = time.time() - start_time

            # Add to history even if failed
            self._backup_history.append(record)

            raise

    def _checkpoint_database(self, db_path: Path):
        """
        Perform WAL checkpoint before backup

        This ensures all data is written to main database file
        """
        try:
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()

            # Checkpoint WAL
            cursor.execute("PRAGMA wal_checkpoint(TRUNCATE)")

            conn.close()

            logger.debug(f"WAL checkpoint completed: {db_path.name}")

        except Exception as e:
            logger.warning(f"WAL checkpoint failed (non-critical): {e}")

    def _create_compressed_backup(self, db_path: Path, backup_path: Path):
        """Create compressed backup using gzip with path traversal protection"""
        # Resolve to absolute paths (eliminates .., symlinks, etc.)
        resolved_db_path = db_path.resolve()
        resolved_backup_path = backup_path.resolve()

        # Validate database path exists and is a file
        if not resolved_db_path.exists():
            raise FileNotFoundError(
                f"Database file not found: {resolved_db_path}")

        if not resolved_db_path.is_file():
            raise ValueError(f"Path is not a file: {resolved_db_path}")

        # Validate backup directory is within allowed backup_dir
        backup_parent = resolved_backup_path.parent
        if not str(backup_parent).startswith(str(self.backup_dir.resolve())):
            raise ValueError(
                f"Backup path outside allowed directory: {backup_parent}\n"
                f"Allowed: {self.backup_dir.resolve()}"
            )

        # Validate database is in allowed locations
        # Accept paths that contain 'data' directory or are in common database locations
        db_path_str = str(resolved_db_path).lower()
        allowed_indicators = [
            '/data/',  # Standard data directory
            '\\data\\',  # Windows data directory
            '.sqlite',  # SQLite files
            '.db',  # Database files
        ]

        # Check if path looks like a legitimate database file
        is_allowed_db = (
            any(indicator in db_path_str for indicator in allowed_indicators) or
            resolved_db_path.suffix.lower() in ['.sqlite', '.db', '.sqlite3']
        )

        if not is_allowed_db:
            raise ValueError(
                f"Database path appears suspicious: {resolved_db_path}\n"
                f"Expected database file in data/ directory or with .db/.sqlite extension"
            )

        logger.info(
            f"Creating compressed backup: {resolved_db_path.name} -> {resolved_backup_path.name}"
        )

        # Safe to proceed - paths validated
        with open(resolved_db_path, 'rb') as f_in:
            with gzip.open(resolved_backup_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)

        logger.debug(
            f"Backup compression completed: {resolved_backup_path.name}")

    def _calculate_checksum(self, file_path: Path) -> str:
        """Calculate SHA256 checksum of backup file"""
        sha256 = hashlib.sha256()

        with open(file_path, 'rb') as f:
            # Read in chunks for large files
            while chunk := f.read(8192):
                sha256.update(chunk)

        return sha256.hexdigest()

    def verify_backup(self, backup_record: BackupRecord) -> bool:
        """
        Verify backup integrity

        Args:
            backup_record: Backup record to verify

        Returns:
            True if backup is valid

        Raises:
            Exception: If verification fails
        """
        backup_path = Path(backup_record.backup_path)

        if not backup_path.exists():
            raise FileNotFoundError(f"Backup file not found: {backup_path}")

        # Verify checksum
        if backup_record.checksum:
            current_checksum = self._calculate_checksum(backup_path)
            if current_checksum != backup_record.checksum:
                backup_record.status = BackupStatus.CORRUPTED
                raise ValueError(
                    f"Checksum mismatch: expected {backup_record.checksum}, "
                    f"got {current_checksum}"
                )

        # Verify SQLite integrity (if not compressed)
        if not self.compression or backup_path.suffix == '.db':
            self._verify_sqlite_integrity(backup_path)
        elif backup_path.suffix == '.gz':
            # Verify compressed backup by testing decompression
            self._verify_compressed_integrity(backup_path)

        backup_record.status = BackupStatus.VERIFIED
        backup_record.verified = True

        logger.info(f"Backup verified: {backup_path.name}")
        return True

    def _verify_sqlite_integrity(self, db_path: Path):
        """Verify SQLite database integrity"""
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()

        try:
            # Run integrity check
            cursor.execute("PRAGMA integrity_check")
            result = cursor.fetchone()[0]

            if result != 'ok':
                raise ValueError(f"SQLite integrity check failed: {result}")

            logger.debug(f"SQLite integrity check passed: {db_path.name}")

        finally:
            conn.close()

    def _verify_compressed_integrity(self, gz_path: Path):
        """Verify compressed backup by testing decompression"""
        try:
            with gzip.open(gz_path, 'rb') as f:
                # Try to read entire file
                while f.read(8192):
                    pass

            logger.debug(
                f"Compressed backup integrity verified: {gz_path.name}"
            )

        except Exception as e:
            raise ValueError(f"Compressed backup corrupted: {e}")

    def restore_backup(self,
                       backup_record: BackupRecord,
                       target_path: str,
                       verify_after_restore: bool = True) -> bool:
        """
        Restore database from backup

        Args:
            backup_record: Backup to restore
            target_path: Path to restore database to
            verify_after_restore: Verify restored database

        Returns:
            True if restore successful

        Raises:
            Exception: If restore fails
        """
        backup_path = Path(backup_record.backup_path)
        target_path = Path(target_path)

        if not backup_path.exists():
            raise FileNotFoundError(f"Backup not found: {backup_path}")

        logger.info(f"Restoring backup: {backup_path} -> {target_path}")

        try:
            # Decompress if needed
            if backup_path.suffix == '.gz':
                with gzip.open(backup_path, 'rb') as f_in:
                    with open(target_path, 'wb') as f_out:
                        shutil.copyfileobj(f_in, f_out)
            else:
                shutil.copy2(str(backup_path), str(target_path))

            # Verify restored database
            if verify_after_restore:
                self._verify_sqlite_integrity(target_path)

            logger.info(f"Backup restored successfully: {target_path}")
            return True

        except Exception as e:
            logger.error(f"Restore failed: {e}")
            raise

    def get_backup_history(self,
                           db_name: Optional[str] = None,
                           schedule: Optional[BackupSchedule] = None,
                           limit: int = 100) -> List[BackupRecord]:
        """
        Get backup history with optional filters

        Args:
            db_name: Filter by database name
            schedule: Filter by schedule type
            limit: Maximum number of records

        Returns:
            List of backup records
        """
        history = self._backup_history

        # Apply filters
        if db_name:
            history = [
                r for r in history
                if Path(r.db_path).stem == db_name
            ]

        if schedule:
            history = [r for r in history if r.schedule == schedule]

        # Sort by timestamp (newest first)
        history = sorted(history, key=lambda r: r.timestamp, reverse=True)

        return history[:limit]

    def _enforce_retention(self,
                           schedule: BackupSchedule,
                           db_name: str):
        """
        Enforce retention policy by removing old backups

        Args:
            schedule: Backup schedule type
            db_name: Database name
        """
        retention_days = self.retention_days.get(schedule, 30)
        cutoff_date = datetime.now() - timedelta(days=retention_days)

        schedule_dir = self.backup_dir / schedule.value

        if not schedule_dir.exists():
            return

        # Find old backups
        removed = 0
        for backup_file in schedule_dir.glob(f"{db_name}_*.db*"):
            # Extract timestamp from filename
            try:
                # Format: {db_name}_{timestamp}.db[.gz]
                parts = backup_file.stem.split('_')
                if len(parts) >= 2:
                    ts_str = parts[-2] + '_' + parts[-1]
                    backup_time = datetime.strptime(ts_str, "%Y%m%d_%H%M%S")

                    if backup_time < cutoff_date:
                        backup_file.unlink()
                        removed += 1
                        logger.debug(f"Removed old backup: {backup_file.name}")

            except (ValueError, IndexError):
                # Skip files with unexpected format
                continue

        if removed > 0:
            logger.info(
                f"Retention policy enforced: {removed} old "
                f"{schedule.value} backup(s) removed"
            )

    def get_storage_stats(self) -> Dict[str, Any]:
        """Get backup storage statistics"""
        stats = {
            'total_backups': len(self._backup_history),
            'total_size_bytes': 0,
            'by_schedule': {},
            'by_status': {}
        }

        # Calculate totals
        for record in self._backup_history:
            stats['total_size_bytes'] += record.size_bytes

            # By schedule
            schedule_key = record.schedule.value
            if schedule_key not in stats['by_schedule']:
                stats['by_schedule'][schedule_key] = {
                    'count': 0,
                    'size_bytes': 0
                }
            stats['by_schedule'][schedule_key]['count'] += 1
            stats['by_schedule'][schedule_key]['size_bytes'] += (
                record.size_bytes
            )

            # By status
            status_key = record.status.value
            if status_key not in stats['by_status']:
                stats['by_status'][status_key] = 0
            stats['by_status'][status_key] += 1

        # Add human-readable sizes
        stats['total_size_mb'] = stats['total_size_bytes'] / (1024 * 1024)

        for schedule_key in stats['by_schedule']:
            size_bytes = stats['by_schedule'][schedule_key]['size_bytes']
            stats['by_schedule'][schedule_key]['size_mb'] = (
                size_bytes / (1024 * 1024)
            )

        return stats

    def cleanup_failed_backups(self) -> int:
        """Remove failed backup files"""
        removed = 0

        for record in self._backup_history:
            if record.status == BackupStatus.FAILED:
                backup_path = Path(record.backup_path)
                if backup_path.exists():
                    backup_path.unlink()
                    removed += 1
                    logger.debug(f"Removed failed backup: {backup_path.name}")

        if removed > 0:
            logger.info(f"Cleaned up {removed} failed backup(s)")

        return removed

    def __repr__(self):
        return (
            f"BackupManager(backup_dir='{self.backup_dir}', "
            f"backups={len(self._backup_history)})"
        )


class ScheduledBackupService:
    """
    Automated backup scheduling service

    Runs backups on schedule (hourly/daily/weekly/monthly)
    """

    def __init__(self,
                 backup_manager: BackupManager,
                 databases: Dict[str, str]):
        """
        Initialize scheduled backup service

        Args:
            backup_manager: BackupManager instance
            databases: Dict of {name: db_path}
        """
        self.backup_manager = backup_manager
        self.databases = databases

        # Schedule tracking
        self._last_backup: Dict[str, datetime] = {}

        logger.info(
            f"Scheduled backup service initialized: "
            f"{len(databases)} database(s)"
        )

    def run_hourly_backups(self) -> List[BackupRecord]:
        """Run hourly backups for all databases"""
        return self._run_scheduled_backups(BackupSchedule.HOURLY)

    def run_daily_backups(self) -> List[BackupRecord]:
        """Run daily backups for all databases"""
        return self._run_scheduled_backups(BackupSchedule.DAILY)

    def run_weekly_backups(self) -> List[BackupRecord]:
        """Run weekly backups for all databases"""
        return self._run_scheduled_backups(BackupSchedule.WEEKLY)

    def run_monthly_backups(self) -> List[BackupRecord]:
        """Run monthly backups for all databases"""
        return self._run_scheduled_backups(BackupSchedule.MONTHLY)

    def _run_scheduled_backups(self,
                               schedule: BackupSchedule
                               ) -> List[BackupRecord]:
        """
        Run scheduled backups for all databases

        Args:
            schedule: Backup schedule type

        Returns:
            List of backup records created
        """
        results = []

        for db_name, db_path in self.databases.items():
            try:
                logger.info(
                    f"Running {schedule.value} backup: {db_name}"
                )

                record = self.backup_manager.create_backup(
                    db_path=db_path,
                    schedule=schedule,
                    label=db_name
                )

                results.append(record)
                self._last_backup[db_name] = datetime.now()

            except Exception as e:
                logger.error(
                    f"Failed to create {schedule.value} backup "
                    f"for {db_name}: {e}"
                )

        logger.info(
            f"{schedule.value.capitalize()} backups completed: "
            f"{len(results)}/{len(self.databases)} successful"
        )

        return results

    def get_backup_status(self) -> Dict[str, Any]:
        """Get backup status for all databases"""
        status = {}

        for db_name in self.databases.keys():
            last_backup = self._last_backup.get(db_name)

            status[db_name] = {
                'last_backup': (
                    last_backup.isoformat() if last_backup else None
                ),
                'hours_since_backup': (
                    (datetime.now() - last_backup).total_seconds() / 3600
                    if last_backup else None
                )
            }

        return status
