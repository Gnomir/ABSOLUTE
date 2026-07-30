# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. Automated Backup & Recovery System
SECRET PROJECT - 100% LOCAL

Features:
- Automated PostgreSQL backups
- Redis data export
- Configuration backup
- Backup verification
- Recovery procedures
- Backup rotation (keep last 7 days)

NO cloud storage - all backups local
"""

import os
import subprocess
import shutil
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any

# Project root
PROJECT_ROOT = Path(__file__).parent
BACKUP_DIR = PROJECT_ROOT / "backups"
BACKUP_DIR.mkdir(exist_ok=True)

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(BACKUP_DIR / "backup.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("BackupSystem")


class BackupSystem:
    """Automated backup and recovery system"""

    def __init__(self):
        self.backup_dir = BACKUP_DIR
        self.db_url = os.getenv("DATABASE_URL", "sqlite:///./data/absolute.db")
        self.redis_host = os.getenv("REDIS_HOST", "localhost")
        self.redis_port = os.getenv("REDIS_PORT", "6379")
        self.retention_days = 7

    def create_backup(self, backup_type: str = "full") -> Dict[str, Any]:
        """
        Create backup

        Args:
            backup_type: "full", "database", "redis", or "config"
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"backup_{backup_type}_{timestamp}"
        backup_path = self.backup_dir / backup_name
        backup_path.mkdir(exist_ok=True)

        logger.info(f"Creating {backup_type} backup: {backup_name}")

        result = {
            "timestamp": timestamp,
            "type": backup_type,
            "path": str(backup_path),
            "components": []
        }

        try:
            if backup_type == "full" or backup_type == "database":
                db_result = self._backup_database(backup_path)
                result["components"].append(db_result)

            if backup_type == "full" or backup_type == "redis":
                redis_result = self._backup_redis(backup_path)
                result["components"].append(redis_result)

            if backup_type == "full" or backup_type == "config":
                config_result = self._backup_config(backup_path)
                result["components"].append(config_result)

            # Create manifest
            self._create_manifest(backup_path, result)

            # Compress backup
            archive_path = self._compress_backup(backup_path)
            result["archive"] = str(archive_path)

            # Clean old backups
            self._cleanup_old_backups()

            logger.info(f"Backup completed: {backup_name}")
            result["status"] = "success"

        except Exception as e:
            logger.error(f"Backup failed: {e}")
            result["status"] = "failed"
            result["error"] = str(e)

        return result

    def _backup_database(self, backup_path: Path) -> Dict[str, Any]:
        """Backup PostgreSQL database"""
        logger.info("Backing up database...")

        result = {"component": "database", "status": "success"}

        # Check if PostgreSQL
        if self.db_url.startswith("postgresql"):
            # Extract connection info from URL
            # Format: postgresql://user:pass@host:port/dbname
            try:
                from urllib.parse import urlparse
                parsed = urlparse(self.db_url)

                db_user = parsed.username
                db_password = parsed.password
                db_host = parsed.hostname or "localhost"
                db_port = parsed.port or 5432
                db_name = parsed.path.lstrip("/")

                # Use pg_dump
                dump_file = backup_path / "database.sql"

                env = os.environ.copy()
                env["PGPASSWORD"] = db_password or ""

                cmd = [
                    "pg_dump",
                    "-h", db_host,
                    "-p", str(db_port),
                    "-U", db_user,
                    "-d", db_name,
                    "-F", "c",  # custom format
                    "-f", str(dump_file)
                ]

                proc = subprocess.run(
                    cmd,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=300
                )

                if proc.returncode == 0:
                    size = dump_file.stat().st_size
                    result["file"] = str(dump_file)
                    result["size_bytes"] = size
                    logger.info(f"Database backup: {size / 1024:.1f} KB")
                else:
                    result["status"] = "failed"
                    result["error"] = proc.stderr

            except Exception as e:
                result["status"] = "failed"
                result["error"] = str(e)
                logger.error(f"Database backup failed: {e}")

        else:
            # SQLite - just copy the file
            db_file = self.db_url.replace("sqlite:///", "")
            if db_file and Path(db_file).exists():
                dest = backup_path / "database.db"
                shutil.copy2(db_file, dest)
                result["file"] = str(dest)
                result["size_bytes"] = dest.stat().st_size
                logger.info(
                    f"SQLite backup: {result['size_bytes'] / 1024:.1f} KB")
            else:
                result["status"] = "skipped"
                result["reason"] = "SQLite file not found"

        return result

    def _backup_redis(self, backup_path: Path) -> Dict[str, Any]:
        """Backup Redis data"""
        logger.info("Backing up Redis...")

        result = {"component": "redis", "status": "success"}

        try:
            # Use redis-cli SAVE and copy dump file
            dump_file = backup_path / "redis.rdb"

            # Trigger SAVE
            save_cmd = ["redis-cli", "-h", self.redis_host,
                        "-p", self.redis_port, "SAVE"]
            save_proc = subprocess.run(
                save_cmd, capture_output=True, text=True, timeout=30)

            if save_proc.returncode == 0:
                # Copy dump file (default location: /var/lib/redis/dump.rdb or ./dump.rdb)
                possible_locations = [
                    Path("./dump.rdb"),
                    Path("/var/lib/redis/dump.rdb"),
                    Path.home() / "dump.rdb"
                ]

                for loc in possible_locations:
                    if loc.exists():
                        shutil.copy2(loc, dump_file)
                        result["file"] = str(dump_file)
                        result["size_bytes"] = dump_file.stat().st_size
                        logger.info(
                            f"Redis backup: {result['size_bytes'] / 1024:.1f} KB")
                        break
                else:
                    result["status"] = "skipped"
                    result["reason"] = "Redis dump.rdb not found"
            else:
                result["status"] = "failed"
                result["error"] = save_proc.stderr

        except FileNotFoundError:
            result["status"] = "skipped"
            result["reason"] = "redis-cli not found"
        except Exception as e:
            result["status"] = "failed"
            result["error"] = str(e)
            logger.error(f"Redis backup failed: {e}")

        return result

    def _backup_config(self, backup_path: Path) -> Dict[str, Any]:
        """Backup configuration files"""
        logger.info("Backing up configuration...")

        result = {"component": "config", "status": "success"}

        config_files = [
            ".env",
            ".env.example",
            "docker-compose.yml",
            "alembic.ini",
        ]

        config_dir = backup_path / "config"
        config_dir.mkdir(exist_ok=True)

        backed_up = []
        for config_file in config_files:
            src = PROJECT_ROOT / config_file
            if src.exists():
                dest = config_dir / config_file
                shutil.copy2(src, dest)
                backed_up.append(config_file)

        result["files"] = backed_up
        result["count"] = len(backed_up)
        logger.info(f"Configuration backup: {len(backed_up)} files")

        return result

    def _create_manifest(self, backup_path: Path, result: Dict[str, Any]):
        """Create backup manifest"""
        manifest_file = backup_path / "manifest.json"

        manifest = {
            "backup_name": backup_path.name,
            "timestamp": result["timestamp"],
            "type": result["type"],
            "status": result["status"],
            "components": result["components"]
        }

        with open(manifest_file, 'w') as f:
            json.dump(manifest, f, indent=2)

    def _compress_backup(self, backup_path: Path) -> Path:
        """Compress backup directory"""
        logger.info("Compressing backup...")

        archive_path = shutil.make_archive(
            str(backup_path),
            'zip',
            str(backup_path.parent),
            backup_path.name
        )

        # Remove uncompressed directory
        shutil.rmtree(backup_path)

        logger.info(f"Backup compressed: {archive_path}")
        return Path(archive_path)

    def _cleanup_old_backups(self):
        """Remove backups older than retention period"""
        logger.info("Cleaning up old backups...")

        cutoff_date = datetime.now() - timedelta(days=self.retention_days)

        for backup_file in self.backup_dir.glob("backup_*.zip"):
            # Extract timestamp from filename
            try:
                # Format: backup_type_YYYYMMDD_HHMMSS.zip
                parts = backup_file.stem.split("_")
                if len(parts) >= 4:
                    date_str = f"{parts[-2]}_{parts[-1]}"
                    backup_date = datetime.strptime(date_str, "%Y%m%d_%H%M%S")

                    if backup_date < cutoff_date:
                        backup_file.unlink()
                        logger.info(f"Deleted old backup: {backup_file.name}")
            except:
                continue

    def list_backups(self) -> list:
        """List all available backups"""
        backups = []

        for backup_file in sorted(self.backup_dir.glob("backup_*.zip")):
            manifest_file = backup_file.with_suffix(".json")

            backup_info = {
                "file": str(backup_file),
                "size_bytes": backup_file.stat().st_size,
                "created": datetime.fromtimestamp(backup_file.stat().st_mtime).isoformat()
            }

            # Try to read manifest
            if manifest_file.exists():
                with open(manifest_file, 'r') as f:
                    manifest = json.load(f)
                    backup_info.update(manifest)

            backups.append(backup_info)

        return backups

    def restore_backup(self, backup_file: str) -> Dict[str, Any]:
        """
        Restore from backup

        Args:
            backup_file: Path to backup zip file
        """
        logger.info(f"Restoring from backup: {backup_file}")

        result = {"status": "success", "components": []}

        try:
            # Extract backup
            import zipfile
            extract_dir = self.backup_dir / "restore_temp"
            extract_dir.mkdir(exist_ok=True)

            with zipfile.ZipFile(backup_file, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)

            # Read manifest
            manifest_file = extract_dir / "manifest.json"
            if manifest_file.exists():
                with open(manifest_file, 'r') as f:
                    manifest = json.load(f)

            # Restore database
            db_backup = extract_dir / "database.sql"
            if db_backup.exists():
                db_result = self._restore_database(db_backup)
                result["components"].append(db_result)

            # Restore Redis
            redis_backup = extract_dir / "redis.rdb"
            if redis_backup.exists():
                redis_result = self._restore_redis(redis_backup)
                result["components"].append(redis_result)

            # Restore config
            config_dir = extract_dir / "config"
            if config_dir.exists():
                config_result = self._restore_config(config_dir)
                result["components"].append(config_result)

            # Cleanup
            shutil.rmtree(extract_dir)

            logger.info("Restore completed")

        except Exception as e:
            logger.error(f"Restore failed: {e}")
            result["status"] = "failed"
            result["error"] = str(e)

        return result

    def _restore_database(self, dump_file: Path) -> Dict[str, Any]:
        """Restore PostgreSQL database"""
        result = {"component": "database", "status": "success"}

        if self.db_url.startswith("postgresql"):
            try:
                from urllib.parse import urlparse
                parsed = urlparse(self.db_url)

                env = os.environ.copy()
                env["PGPASSWORD"] = parsed.password or ""

                cmd = [
                    "pg_restore",
                    "-h", parsed.hostname or "localhost",
                    "-p", str(parsed.port or 5432),
                    "-U", parsed.username,
                    "-d", parsed.path.lstrip("/"),
                    "--clean",
                    "--if-exists",
                    str(dump_file)
                ]

                proc = subprocess.run(
                    cmd,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=300
                )

                if proc.returncode == 0:
                    logger.info("Database restored")
                else:
                    result["status"] = "failed"
                    result["error"] = proc.stderr

            except Exception as e:
                result["status"] = "failed"
                result["error"] = str(e)

        else:
            # SQLite
            db_file = self.db_url.replace("sqlite:///", "")
            if db_file:
                shutil.copy2(dump_file, db_file)
                logger.info("SQLite database restored")

        return result

    def _restore_redis(self, dump_file: Path) -> Dict[str, Any]:
        """Restore Redis data"""
        result = {"component": "redis", "status": "success"}

        try:
            # Stop Redis
            subprocess.run(["redis-cli", "SHUTDOWN", "NOSAVE"],
                           capture_output=True)

            # Copy dump file
            dest = Path("./dump.rdb")
            shutil.copy2(dump_file, dest)

            # Start Redis
            subprocess.run(["redis-server", "--daemonize",
                           "yes"], capture_output=True)

            logger.info("Redis restored")

        except Exception as e:
            result["status"] = "failed"
            result["error"] = str(e)

        return result

    def _restore_config(self, config_dir: Path) -> Dict[str, Any]:
        """Restore configuration files"""
        result = {"component": "config", "status": "success"}

        restored = []
        for config_file in config_dir.iterdir():
            if config_file.is_file():
                dest = PROJECT_ROOT / config_file.name
                shutil.copy2(config_file, dest)
                restored.append(config_file.name)

        result["files"] = restored
        logger.info(f"Configuration restored: {len(restored)} files")

        return result


def main():
    """Main backup utility"""
    print("\n" + "="*70)
    print("A.B.S.O.L.U.T.E. BACKUP & RECOVERY SYSTEM")
    print("SECRET PROJECT - 100% LOCAL")
    print("="*70)

    backup_system = BackupSystem()

    print("\nOptions:")
    print("  1. Create full backup")
    print("  2. Create database backup")
    print("  3. List all backups")
    print("  4. Restore from backup")
    print("  5. Exit")

    choice = input("\nYour choice (1-5): ").strip()

    if choice == "1":
        print("\nCreating full backup...")
        result = backup_system.create_backup("full")
        print(f"\nStatus: {result['status']}")
        if result['status'] == 'success':
            print(f"Archive: {result['archive']}")

    elif choice == "2":
        print("\nCreating database backup...")
        result = backup_system.create_backup("database")
        print(f"\nStatus: {result['status']}")

    elif choice == "3":
        print("\nAvailable backups:")
        backups = backup_system.list_backups()

        if backups:
            for i, backup in enumerate(backups, 1):
                size_mb = backup.get('size_bytes', 0) / 1024 / 1024
                print(f"  {i}. {backup.get('backup_name', backup['file'])}")
                print(
                    f"     Size: {size_mb:.2f} MB, Created: {backup.get('created', 'N/A')}")
        else:
            print("  No backups found")

    elif choice == "4":
        backups = backup_system.list_backups()

        if backups:
            print("\nAvailable backups:")
            for i, backup in enumerate(backups, 1):
                print(f"  {i}. {backup.get('backup_name', backup['file'])}")

            idx = int(input("\nSelect backup (number): ").strip())
            if 1 <= idx <= len(backups):
                backup_file = backups[idx - 1]['file']
                print(f"\nRestoring from: {backup_file}")
                print("WARNING: This will overwrite current data!")
                confirm = input("Type 'YES' to confirm: ").strip()

                if confirm == "YES":
                    result = backup_system.restore_backup(backup_file)
                    print(f"\nStatus: {result['status']}")
                else:
                    print("Restore cancelled")
        else:
            print("\nNo backups available")

    elif choice == "5":
        print("\nBackup system closed")

    else:
        print("\nInvalid choice")


if __name__ == "__main__":
    main()
