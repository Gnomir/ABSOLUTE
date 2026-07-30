"""
Local Fallback Database System for High Availability

This module implements a local fallback database system that ensures high availability
and seamless failover when the primary database becomes unavailable.
"""
import hashlib
import sqlite3
import threading
import time
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path
import shutil
from contextlib import contextmanager


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

logger = logging.getLogger(__name__)

class LocalFallbackDB:
    """
    Local fallback database implementation using SQLite for high availability.
    """
    
    def __init__(self, db_path: str = "local_fallback.db"):
        """Auto-generated docstring by HoloMisha Omega."""
        self.db_path = Path(db_path)
        self.lock = threading.RLock()
        self.connection_pool = {}
        self._initialize_database()
        
    def _initialize_database(self):
        """Initialize the local fallback database with required tables."""
        with self.get_connection() as conn:
            # Create tables for all critical data
            conn.execute("""
                CREATE TABLE IF NOT EXISTS clients (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_uuid TEXT UNIQUE NOT NULL,
                    company_name TEXT NOT NULL,
                    contact_person TEXT,
                    email TEXT NOT NULL,
                    api_key TEXT UNIQUE NOT NULL,
                    max_concurrent_agents INTEGER DEFAULT 12,
                    subscription_type TEXT DEFAULT 'basic',
                    subscription_start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    subscription_end_date TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_license_check TIMESTAMP,
                    integrity_checksum TEXT,
                    threat_detection_enabled BOOLEAN DEFAULT 1,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS agents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id INTEGER,
                    agent_uuid TEXT UNIQUE NOT NULL,
                    agent_name TEXT NOT NULL,
                    status TEXT DEFAULT 'idle',
                    ip_address TEXT,
                    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_verification TIMESTAMP,
                    verification_results TEXT,
                    threat_level INTEGER DEFAULT 0,
                    is_compromised BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    integrity_monitored BOOLEAN DEFAULT 1,
                    self_protection_enabled BOOLEAN DEFAULT 1,
                    last_self_check TIMESTAMP,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP,
                    FOREIGN KEY (client_id) REFERENCES clients (id)
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS verification_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id INTEGER,
                    client_id INTEGER,
                    project_hash TEXT NOT NULL,
                    verification_status TEXT NOT NULL,
                    proof_metadata TEXT,
                    complexity_units REAL,
                    verification_duration_ms INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    anomaly_score REAL DEFAULT 0.0000,
                    threat_indicators TEXT,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP,
                    FOREIGN KEY (agent_id) REFERENCES agents (id),
                    FOREIGN KEY (client_id) REFERENCES clients (id)
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS security_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id INTEGER,
                    client_id INTEGER,
                    event_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    description TEXT,
                    event_data TEXT,
                    resolved BOOLEAN DEFAULT 0,
                    resolution_notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP,
                    FOREIGN KEY (agent_id) REFERENCES agents (id),
                    FOREIGN KEY (client_id) REFERENCES clients (id)
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    status TEXT NOT NULL DEFAULT 'active',
                    first_name TEXT,
                    last_name TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_login TIMESTAMP,
                    two_factor_enabled BOOLEAN DEFAULT 0,
                    password_reset_token TEXT,
                    password_reset_expires TIMESTAMP,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_config (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    config_key TEXT UNIQUE NOT NULL,
                    config_value TEXT,
                    config_type TEXT DEFAULT 'string',
                    description TEXT,
                    category TEXT DEFAULT 'general',
                    is_sensitive BOOLEAN DEFAULT 0,
                    is_dynamic BOOLEAN DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS website_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    setting_key TEXT NOT NULL,
                    setting_value TEXT,
                    setting_type TEXT DEFAULT 'string',
                    description TEXT,
                    client_id INTEGER,
                    is_active BOOLEAN DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP,
                    FOREIGN KEY (client_id) REFERENCES clients (id),
                    UNIQUE(setting_key, client_id)
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS repositories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL,
                    status TEXT DEFAULT 'active',
                    description TEXT,
                    client_id INTEGER,
                    last_commit_hash TEXT,
                    last_commit_timestamp TIMESTAMP,
                    branch TEXT DEFAULT 'main',
                    url TEXT,
                    is_public BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP,
                    FOREIGN KEY (client_id) REFERENCES clients (id)
                )
            """)
            
            # Table to track sync operations
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sync_operations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    operation_type TEXT NOT NULL,
                    table_name TEXT NOT NULL,
                    record_id INTEGER,
                    operation_data TEXT,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    completed_at TIMESTAMP,
                    error_message TEXT
                )
            """)
            
            # Add digital_specnaz_agents table to match primary schema
            conn.execute("""
                CREATE TABLE IF NOT EXISTS digital_specnaz_agents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_type TEXT UNIQUE NOT NULL,
                    specialty TEXT NOT NULL,
                    description TEXT,
                    is_core BOOLEAN DEFAULT 1,
                    status TEXT DEFAULT 'standby',
                    tasks_completed INTEGER DEFAULT 0,
                    efficiency REAL DEFAULT 1.0000,
                    linear_math_certainty REAL DEFAULT 1.0000,
                    last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP
                )
            """)
            
            # Add linear_math_operations table to match primary schema
            conn.execute("""
                CREATE TABLE IF NOT EXISTS linear_math_operations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    operation_type TEXT NOT NULL,
                    complexity_theoretical TEXT DEFAULT 'O(sqrt(N))',
                    complexity_actual REAL,
                    duration_ms REAL,
                    success BOOLEAN DEFAULT 1,
                    mathematical_certainty REAL DEFAULT 1.0000,
                    client_id INTEGER,
                    agent_id INTEGER,
                    metadata TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP
                )
            """)
            
            # Add website_content table to match primary schema
            conn.execute("""
                CREATE TABLE IF NOT EXISTS website_content (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content_type TEXT NOT NULL,
                    content_key TEXT NOT NULL,
                    title TEXT,
                    content TEXT,
                    metadata TEXT,
                    is_published BOOLEAN DEFAULT 1,
                    published_at TIMESTAMP,
                    author_id INTEGER,
                    client_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP,
                    UNIQUE(content_key, client_id)
                )
            """)
            
            # Add security_hardening table to match primary schema
            conn.execute("""
                CREATE TABLE IF NOT EXISTS security_hardening (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    temper_level INTEGER NOT NULL,
                    parameter_name TEXT NOT NULL,
                    parameter_value TEXT,
                    description TEXT,
                    is_active BOOLEAN DEFAULT 1,
                    compliance_standard TEXT,
                    pqc_compliant BOOLEAN DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP
                )
            """)
            
            # Add security_audit table to match primary schema
            conn.execute("""
                CREATE TABLE IF NOT EXISTS security_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    audit_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    temper_level INTEGER,
                    pqc_compliance BOOLEAN DEFAULT 0,
                    vulnerabilities_found INTEGER DEFAULT 0,
                    security_score INTEGER DEFAULT 100,
                    audit_results TEXT,
                    auditor_user_id INTEGER,
                    findings_description TEXT,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP
                )
            """)
            
            # Add system_metrics table to match primary schema
            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    metric_type TEXT NOT NULL,
                    metric_value REAL NOT NULL,
                    unit TEXT,
                    client_id INTEGER,
                    agent_id INTEGER,
                    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    sync_status TEXT DEFAULT 'pending',
                    last_sync TIMESTAMP
                )
            """)
            
            # Create indexes
            conn.execute("CREATE INDEX IF NOT EXISTS idx_clients_api_key ON clients(api_key)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_agents_client_id ON agents(client_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_agents_status ON agents(status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_verification_results_client_id ON verification_results(client_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_security_events_client_id ON security_events(client_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_system_users_username ON system_users(username)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sync_operations_status ON sync_operations(status)")
            
            # Additional indexes for new tables
            conn.execute("CREATE INDEX IF NOT EXISTS idx_system_config_category ON system_config(category)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_system_config_is_dynamic ON system_config(is_dynamic)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_website_settings_client_id ON website_settings(client_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_repositories_client_id ON repositories(client_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_repositories_status ON repositories(status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_linear_math_operations_client_id ON linear_math_operations(client_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_linear_math_operations_created_at ON linear_math_operations(created_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_system_metrics_client_id ON system_metrics(client_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_system_metrics_metric_type ON system_metrics(metric_type)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_system_metrics_recorded_at ON system_metrics(recorded_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_website_content_client_id ON website_content(client_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_website_content_content_type ON website_content(content_type)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_security_events_event_type ON security_events(event_type)")
            
            conn.commit()
    
    @contextmanager
    def get_connection(self):
        """Get a thread-safe database connection."""
        thread_id = threading.get_ident()
        if thread_id not in self.connection_pool:
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self.connection_pool[thread_id] = conn
        else:
            conn = self.connection_pool[thread_id]
        
        try:
            yield conn
        finally:
            conn.rollback()  # Don't commit here, let the caller handle transactions
    
    def execute_query(self, query: str, params: tuple = (), fetch: bool = False) -> Optional[List[sqlite3.Row]]:
        """Execute a query safely with locking."""
        with self.lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)
                
                if fetch:
                    result = cursor.fetchall()
                    conn.commit()
                    return result
                
                conn.commit()
                return None
    
    def insert_or_update(self, table: str, data: Dict[str, Any], where_clause: str = None, where_params: tuple = None) -> int:
        """Insert or update a record in the local database."""
        with self.lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                # Prepare column names and placeholders
                columns = list(data.keys())
                placeholders = ['?' for _ in columns]
                
                if where_clause:
                    # Update operation
                    set_clause = ', '.join([f"{col} = ?" for col in columns])
                    query = f"UPDATE {table} SET {set_clause} WHERE {where_clause}"
                    params = list(data.values()) + list(where_params)
                    cursor.execute(query, params)
                else:
                    # Insert operation
                    columns_str = ', '.join(columns)
                    placeholders_str = ', '.join(placeholders)
                    query = f"INSERT INTO {table} ({columns_str}) VALUES ({placeholders_str})"
                    cursor.execute(query, list(data.values()))
                
                conn.commit()
                return cursor.lastrowid
    
    def get_records(self, table: str, where_clause: str = None, where_params: tuple = None, limit: int = None) -> List[Dict[str, Any]]:
        """Retrieve records from the local database."""
        query = f"SELECT * FROM {table}"
        params = ()
        
        if where_clause:
            query += f" WHERE {where_clause}"
            params = where_params or ()
        
        if limit:
            query += f" LIMIT {limit}"
        
        result = self.execute_query(query, params, fetch=True)
        if result:
            return [dict(row) for row in result]
        return []
    
    def delete_records(self, table: str, where_clause: str, where_params: tuple) -> int:
        """Delete records from the local database."""
        query = f"DELETE FROM {table} WHERE {where_clause}"
        with self.lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, where_params)
                affected_rows = cursor.rowcount
                conn.commit()
                return affected_rows
    
    def mark_for_sync(self, table: str, record_ids: List[int]):
        """Mark records for synchronization with primary database."""
        if not record_ids:
            return
            
        with self.lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                placeholders = ','.join(['?' for _ in record_ids])
                query = f"UPDATE {table} SET sync_status = 'pending', last_sync = ? WHERE id IN ({placeholders})"
                params = [datetime.utcnow().isoformat()] + record_ids
                cursor.execute(query, params)
                conn.commit()
    
    def get_pending_sync_records(self, table: str) -> List[Dict[str, Any]]:
        """Get records that are pending synchronization."""
        return self.get_records(table, "sync_status = ?", ("pending",))
    
    def mark_sync_complete(self, table: str, record_id: int):
        """Mark a record as synchronized."""
        with self.lock:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    f"UPDATE {table} SET sync_status = 'synced', last_sync = ? WHERE id = ?",
                    (datetime.utcnow().isoformat(), record_id)
                )
                conn.commit()
    
    def backup_database(self, backup_path: str = None) -> str:
        """Create a backup of the local database."""
        if not backup_path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = f"local_fallback_backup_{timestamp}.db"
        
        with self.lock:
            # Close connections before backup
            for conn in self.connection_pool.values():
                conn.close()
            self.connection_pool.clear()
            
            # Copy the database file
            shutil.copy2(str(self.db_path), backup_path)
            
            # Reinitialize connections
            self._initialize_database()
        
        logger.info(f"Local fallback database backed up to: {backup_path}")
        return backup_path
    
    def restore_from_backup(self, backup_path: str):
        """Restore the local database from a backup."""
        with self.lock:
            # Close connections before restore
            for conn in self.connection_pool.values():
                conn.close()
            self.connection_pool.clear()
            
            # Copy the backup file to the main database
            shutil.copy2(backup_path, str(self.db_path))
            
            # Reinitialize connections
            self._initialize_database()
        
        logger.info(f"Local fallback database restored from: {backup_path}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about the local database."""
        stats = {}
        tables = [
            'clients', 'agents', 'verification_results', 'security_events', 
            'system_users', 'system_config', 'website_settings', 'repositories'
        ]
        
        for table in tables:
            count = self.execute_query(
                f"SELECT COUNT(*) as count FROM {table}", 
                fetch=True
            )
            if count:
                stats[table] = count[0]['count']
        
        # Count pending sync records
        pending_sync = 0
        for table in tables:
            pending = self.execute_query(
                f"SELECT COUNT(*) as count FROM {table} WHERE sync_status = 'pending'", 
                fetch=True
            )
            if pending:
                pending_sync += pending[0]['count']
        
        stats['pending_sync'] = pending_sync
        stats['db_size_mb'] = round(self.db_path.stat().st_size / (1024 * 1024), 2)
        stats['last_backup'] = None  # Would need to track this separately
        
        return stats
