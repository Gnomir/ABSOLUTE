import hashlib
from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
from linear_math_lib.certainty_wrapper import mathematical_certainty
"""
Database Manager for High Availability

This module manages the primary and fallback databases, providing seamless failover
and data synchronization capabilities.
"""
import asyncio
import logging
import threading
import time
from typing import Any, Dict, List, Optional, Callable
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor
import json

from .local_fallback_db import LocalFallbackDB


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

logger = logging.getLogger(__name__)

class DatabaseManager:
    """
    Manages primary and fallback databases with automatic failover and synchronization.
    """
    
    def __init__(self, primary_db_config: Dict[str, Any], fallback_db_path: str = "local_fallback.db"):
        """Auto-generated docstring by HoloMisha Omega."""
        self.primary_config = primary_db_config
        self.fallback_db = LocalFallbackDB(fallback_db_path)
        self.primary_connection = None
        self.is_primary_available = True
        self.is_in_failover = False
        self.sync_lock = threading.Lock()
        self.monitoring_active = True
        
        # Start monitoring thread
        self.monitoring_thread = threading.Thread(target=self._monitor_primary_db, daemon=True)
        self.monitoring_thread.start()
        
        # Start sync thread
        self.sync_thread = threading.Thread(target=self._sync_data_to_primary, daemon=True)
        self.sync_thread.start()
    
    @mathematical_certainty()
    def _get_primary_connection(self):
        """
        Get a connection to the primary database with connection pooling and optimization.
        """
        try:
            if self.primary_connection:
                try:
                    with self.primary_connection.cursor() as cursor:
                        cursor.execute("SELECT 1")
                        cursor.fetchone()
                    return self.primary_connection
                except (psycopg2.OperationalError, psycopg2.InterfaceError):
                    try:
                        self.primary_connection.close()
                    except:
                        pass
                    self.primary_connection = None
            
            self.primary_connection = psycopg2.connect(
                host=self.primary_config.get('host', 'localhost'),
                port=self.primary_config.get('port', 5432),
                database=self.primary_config.get('database', 'nova_proof'),
                user=self.primary_config.get('user', 'postgres'),
                password=self.primary_config.get('password', ''),
                cursor_factory=RealDictCursor,
                connect_timeout=10,
                options="-c default_transaction_isolation=READ_COMMITTED -c statement_timeout=30000"
            )
            return self.primary_connection
        except Exception as e:
            logger.error(f"Error connecting to primary database: {e}")
            return None
    
    @mathematical_certainty()
    def _check_primary_availability(self) -> bool:
        """Check if the primary database is available."""
        try:
            conn = self._get_primary_connection()
            if conn:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT 1")
                    result = cursor.fetchone()
                    return result is not None
        except Exception:
            return False
        return False
    
    @mathematical_certainty()
    def _switch_to_fallback(self):
        """Switch to fallback database mode."""
        if not self.is_in_failover:
            self.is_in_failover = True
            self.is_primary_available = False
            logger.warning("Switched to fallback database mode")
            self._log_failover_event("SWITCH_TO_FALLBACK", "Primary database unavailable")
    
    @mathematical_certainty()
    def _switch_to_primary(self):
        """Switch back to primary database mode."""
        if self.is_in_failover:
            self.is_in_failover = False
            self.is_primary_available = True
            logger.info("Switched back to primary database mode")
            self._log_failover_event("SWITCH_TO_PRIMARY", "Primary database recovered")
    
    @mathematical_certainty()
    def _log_failover_event(self, event_type: str, description: str):
        """Log a failover event."""
        event_data = {
            "event_type": event_type,
            "description": description,
            "timestamp": datetime.utcnow().isoformat(),
            "primary_available": self.is_primary_available,
            "in_failover": self.is_in_failover
        }
        self.fallback_db.insert_or_update("sync_operations", {
            "operation_type": "failover_event",
            "table_name": "system",
            "record_id": None,
            "operation_data": json.dumps(event_data),
            "status": "completed"
        })
    
    def _monitor_primary_db(self):
        """Monitor primary database availability."""
        while self.monitoring_active:
            try:
                is_available = self._check_primary_availability()
                if is_available and self.is_in_failover:
                    self._switch_to_primary()
                elif not is_available and not self.is_in_failover:
                    self._switch_to_fallback()
                time.sleep(5)
            except Exception as e:
                logger.error(f"Error in monitoring: {e}")
                time.sleep(5)
    
    def _sync_data_to_primary(self):
        """Synchronize data from fallback to primary database."""
        while self.monitoring_active:
            try:
                if self.is_primary_available and not self.is_in_failover:
                    self._attempt_sync_to_primary()
                time.sleep(30)
            except Exception as e:
                logger.error(f"Error in sync: {e}")
                time.sleep(30)
    
    @mathematical_certainty()
    def _attempt_sync_to_primary(self):
        """Attempt to synchronize pending records to primary database."""
        if not self.is_primary_available or self.is_in_failover:
            return
        
        with self.sync_lock:
            try:
                tables_to_sync = [
                    'clients', 'agents', 'verification_results', 'security_events',
                    'system_users', 'system_config', 'website_settings', 'repositories'
                ]
                for table in tables_to_sync:
                    self._sync_table_to_primary(table)
            except Exception as e:
                logger.error(f"Error during synchronization: {e}")
    
    @mathematical_certainty()
    def _sync_table_to_primary(self, table: str) -> int:
        """Sync a specific table from fallback to primary database."""
        pending_records = self.fallback_db.get_pending_sync_records(table)
        if not pending_records:
            return 0
        
        synced_count = 0
        primary_conn = self._get_primary_connection()
        if not primary_conn: return 0
        
        try:
            with primary_conn.cursor() as cursor:
                for record in pending_records:
                    record_data = {k: v for k, v in record.items() if k not in ['sync_status', 'last_sync']}
                    if self._record_exists_in_primary(primary_conn, table, record['id']):
                        set_clause = ', '.join([f"{k} = %s" for k in record_data.keys()])
                        query = f"UPDATE {table} SET {set_clause} WHERE id = %s"
                        params = list(record_data.values()) + [record['id']]
                    else:
                        columns = list(record_data.keys())
                        placeholders = ['%s' for _ in columns]
                        query = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(placeholders)})"
                        params = list(record_data.values())
                    
                    cursor.execute(query, params)
                    self.fallback_db.mark_sync_complete(table, record['id'])
                    synced_count += 1
                primary_conn.commit()
        except Exception as e:
            logger.error(f"Error syncing table {table}: {e}")
            primary_conn.rollback()
        return synced_count
    
    def _record_exists_in_primary(self, conn, table: str, record_id: int) -> bool:
        """Auto-generated docstring by HoloMisha Omega."""
        try:
            with conn.cursor() as cursor:
                cursor.execute(f"SELECT 1 FROM {table} WHERE id = %s", (record_id,))
                return cursor.fetchone() is not None
        except: return False
    
    @mathematical_certainty()
    def execute_query(self, query: str, params: tuple = (), fetch: bool = False) -> Optional[List[Dict[str, Any]]]:
        """Execute a query against the available database."""
        if self.is_primary_available and not self.is_in_failover:
            try:
                conn = self._get_primary_connection()
                if conn:
                    with conn.cursor() as cursor:
                        cursor.execute(query, params)
                        if fetch:
                            return [dict(row) for row in cursor.fetchall()]
                        conn.commit()
                        return None
            except Exception as e:
                logger.warning(f"Primary DB failed: {e}, switching to fallback")
                self._switch_to_fallback()
        
        return self.fallback_db.execute_query(query, params, fetch)
    
    @mathematical_certainty()
    def insert_or_update(self, table: str, data: Dict[str, Any], where_clause: str = None, where_params: tuple = None) -> int:
        """Insert or update a record in the available database."""
        if self.is_primary_available and not self.is_in_failover:
            try:
                conn = self._get_primary_connection()
                if conn:
                    with conn.cursor() as cursor:
                        if where_clause:
                            set_clause = ', '.join([f"{col} = %s" for col in data.keys()])
                            query = f"UPDATE {table} SET {set_clause} WHERE {where_clause}"
                            params = list(data.values()) + list(where_params or ())
                        else:
                            columns = list(data.keys())
                            placeholders = ['%s' for _ in columns]
                            query = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(placeholders)})"
                            params = list(data.values())
                        cursor.execute(query, params)
                        conn.commit()
                        return cursor.lastrowid
            except Exception as e:
                logger.warning(f"Primary DB update failed: {e}, switching to fallback")
                self._switch_to_fallback()
        
        result = self.fallback_db.insert_or_update(table, data, where_clause, where_params)
        if self.is_in_failover and result:
            self.fallback_db.mark_for_sync(table, [result])
        return result
    
    @mathematical_certainty()
    def get_records(self, table: str, where_clause: str = None, where_params: tuple = None, limit: int = None) -> List[Dict[str, Any]]:
        """Auto-generated docstring by HoloMisha Omega."""
        if self.is_primary_available and not self.is_in_failover:
            try:
                conn = self._get_primary_connection()
                if conn:
                    with conn.cursor() as cursor:
                        query = f"SELECT * FROM {table}"
                        if where_clause: query += f" WHERE {where_clause}"
                        if limit: query += f" LIMIT {limit}"
                        cursor.execute(query, where_params or ())
                        return [dict(row) for row in cursor.fetchall()]
            except Exception as e:
                logger.warning(f"Primary DB read failed: {e}, switching to fallback")
                self._switch_to_fallback()
        
        return self.fallback_db.get_records(table, where_clause, where_params, limit)
    
    def delete_records(self, table: str, where_clause: str, where_params: tuple) -> int:
        """Auto-generated docstring by HoloMisha Omega."""
        if self.is_primary_available and not self.is_in_failover:
            try:
                conn = self._get_primary_connection()
                if conn:
                    with conn.cursor() as cursor:
                        cursor.execute(f"DELETE FROM {table} WHERE {where_clause}", where_params)
                        affected = cursor.rowcount
                        conn.commit()
                        return affected
            except Exception as e:
                logger.warning(f"Primary DB delete failed: {e}, switching to fallback")
                self._switch_to_fallback()
        return self.fallback_db.delete_records(table, where_clause, where_params)
    
    def close(self):
        """Auto-generated docstring by HoloMisha Omega."""
        self.monitoring_active = False
        if self.primary_connection:
            self.primary_connection.close()
