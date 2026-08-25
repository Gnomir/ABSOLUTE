#!/usr/bin/env python3
"""
A.B.S.O.L.U.T.E. - Connection Pool Manager
Thread-safe SQLite connection pool with pre-warmed connections

Features:
- Pre-warmed connections with PRAGMA settings
- Thread-safe connection management
- Automatic connection recycling
- Performance monitoring
- Load balancing across connections

Author: Chief Architect
Date: 2026-04-13
"""

import sqlite3
import logging
import threading
import time
from typing import Optional, Dict, Any
from contextlib import contextmanager
from queue import Queue, Empty
from datetime import datetime

logger = logging.getLogger(__name__)


class ConnectionPool:
    """
    Thread-safe SQLite connection pool
    
    Manages a pool of pre-configured connections with:
    - WAL mode enabled
    - Foreign key enforcement
    - Performance monitoring
    - Automatic health checks
    """
    
    def __init__(self, 
                 db_path: str,
                 pool_size: int = 5,
                 max_overflow: int = 2,
                 pool_timeout: int = 30,
                 recycle_seconds: int = 3600):
        """
        Initialize connection pool
        
        Args:
            db_path: Path to SQLite database
            pool_size: Base number of connections to maintain
            max_overflow: Maximum overflow connections allowed
            pool_timeout: Timeout for getting connection from pool (seconds)
            recycle_seconds: Connection recycling interval (seconds)
        """
        self.db_path = db_path
        self.pool_size = pool_size
        self.max_overflow = max_overflow
        self.pool_timeout = pool_timeout
        self.recycle_seconds = recycle_seconds
        
        # Connection tracking
        self._pool: Queue = Queue(maxsize=pool_size + max_overflow)
        self._active_connections: Dict[int, Dict[str, Any]] = {}
        self._lock = threading.Lock()
        
        # Statistics
        self._stats = {
            'created': 0,
            'checked_out': 0,
            'checked_in': 0,
            'recycled': 0,
            'errors': 0,
            'created_at': datetime.now().isoformat()
        }
        
        # Initialize pool
        self._initialize_pool()
        
        logger.info(
            f"Connection pool initialized: {db_path} "
            f"(size={pool_size}, max_overflow={max_overflow})"
        )
    
    def _initialize_pool(self):
        """Create initial pool of pre-warmed connections"""
        logger.info(f"Pre-warming {self.pool_size} connections...")
        
        for i in range(self.pool_size):
            try:
                conn = self._create_connection()
                self._pool.put(conn)
                logger.debug(f"Connection {i+1}/{self.pool_size} ready")
            except Exception as e:
                logger.error(f"Failed to create connection {i+1}: {e}")
                raise
        
        logger.info(f"Connection pool ready ({self.pool_size} connections)")
    
    def _create_connection(self) -> sqlite3.Connection:
        """
        Create and configure a new SQLite connection
        
        Returns:
            Configured sqlite3.Connection
        """
        # CRITICAL: check_same_thread=False for thread pool usage
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        
        # Enable critical PRAGMAs
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA cache_size=-2000")  # 2MB cache
        conn.execute("PRAGMA synchronous=NORMAL")
        
        # Track connection
        with self._lock:
            self._active_connections[id(conn)] = {
                'created_at': time.time(),
                'last_used': time.time(),
                'use_count': 0
            }
            self._stats['created'] += 1
        
        logger.debug(f"New connection created: {id(conn)}")
        return conn
    
    def _should_recycle(self, conn: sqlite3.Connection) -> bool:
        """
        Check if connection should be recycled
        
        Args:
            conn: Connection to check
            
        Returns:
            True if connection should be recycled
        """
        conn_id = id(conn)
        
        with self._lock:
            if conn_id not in self._active_connections:
                return True
            
            conn_info = self._active_connections[conn_id]
            age = time.time() - conn_info['created_at']
            
            return age > self.recycle_seconds
    
    def get_connection(self) -> sqlite3.Connection:
        """
        Get a connection from the pool
        
        Returns:
            sqlite3.Connection
        
        Raises:
            TimeoutError: If no connection available within timeout
        """
        try:
            # Try to get existing connection
            conn = self._pool.get(timeout=self.pool_timeout)
            
            # Check if connection needs recycling
            if self._should_recycle(conn):
                logger.debug("Recycling old connection")
                conn.close()
                with self._lock:
                    self._stats['recycled'] += 1
                conn = self._create_connection()
            
            # Verify connection is healthy
            try:
                conn.execute("SELECT 1")
            except sqlite3.Error:
                logger.warning("Connection unhealthy, creating new one")
                conn.close()
                conn = self._create_connection()
            
            # Update stats
            conn_id = id(conn)
            with self._lock:
                if conn_id in self._active_connections:
                    info = self._active_connections[conn_id]
                    info['last_used'] = time.time()
                    info['use_count'] += 1
                self._stats['checked_out'] += 1
            
            logger.debug(f"Connection checked out: {id(conn)}")
            return conn
            
        except Empty:
            logger.error(
                f"Connection pool timeout after {self.pool_timeout}s "
                f"(active: {len(self._active_connections)})"
            )
            with self._lock:
                self._stats['errors'] += 1
            raise TimeoutError("Connection pool timeout")
        
        except Exception as e:
            logger.error(f"Error getting connection: {e}")
            with self._lock:
                self._stats['errors'] += 1
            raise
    
    def return_connection(self, conn: sqlite3.Connection):
        """
        Return a connection to the pool
        
        Args:
            conn: Connection to return
        """
        try:
            # Reset connection state
            try:
                conn.execute("ROLLBACK")  # Rollback any pending transactions
            except sqlite3.Error:
                pass  # No transaction to rollback
            
            # Return to pool if not overflowing
            if self._pool.qsize() < self.pool_size:
                self._pool.put(conn)
                with self._lock:
                    self._stats['checked_in'] += 1
                logger.debug(f"Connection returned: {id(conn)}")
            else:
                # Close excess connections
                conn.close()
                with self._lock:
                    if id(conn) in self._active_connections:
                        del self._active_connections[id(conn)]
                logger.debug(f"Excess connection closed: {id(conn)}")
                
        except Exception as e:
            logger.error(f"Error returning connection: {e}")
            conn.close()
            with self._lock:
                if id(conn) in self._active_connections:
                    del self._active_connections[id(conn)]
    
    @contextmanager
    def connection(self):
        """
        Context manager for automatic connection management
        
        Usage:
            with pool.connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT ...")
        """
        conn = self.get_connection()
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Transaction failed, rolled back: {e}")
            raise
        finally:
            self.return_connection(conn)
    
    @contextmanager
    def cursor(self):
        """
        Context manager for cursor with automatic connection management
        
        Usage:
            with pool.cursor() as cursor:
                cursor.execute("SELECT ...")
                result = cursor.fetchall()
        """
        with self.connection() as conn:
            yield conn.cursor()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get connection pool statistics"""
        with self._lock:
            return {
                **self._stats,
                'pool_size': self._pool.qsize(),
                'active_connections': len(self._active_connections),
                'db_path': self.db_path
            }
    
    def health_check(self) -> Dict[str, Any]:
        """
        Perform health check on all pool connections
        
        Returns:
            Health check results
        """
        results = {
            'healthy': 0,
            'unhealthy': 0,
            'details': []
        }
        
        # Get all connections for testing
        test_connections = []
        while not self._pool.empty():
            try:
                conn = self._pool.get_nowait()
                test_connections.append(conn)
            except Empty:
                break
        
        # Test each connection
        for conn in test_connections:
            conn_id = id(conn)
            try:
                conn.execute("SELECT 1")
                results['healthy'] += 1
                results['details'].append({
                    'id': conn_id,
                    'status': 'healthy'
                })
            except sqlite3.Error as e:
                results['unhealthy'] += 1
                results['details'].append({
                    'id': conn_id,
                    'status': 'unhealthy',
                    'error': str(e)
                })
                # Replace unhealthy connection
                conn.close()
                with self._lock:
                    if conn_id in self._active_connections:
                        del self._active_connections[conn_id]
                self._create_connection()
            
            # Return connection to pool
            self._pool.put(conn)
        
        logger.info(
            f"Health check: {results['healthy']} healthy, "
            f"{results['unhealthy']} unhealthy"
        )
        
        return results
    
    def close_all(self):
        """Close all connections in the pool"""
        logger.info("Closing all connections in pool...")
        
        closed = 0
        while not self._pool.empty():
            try:
                conn = self._pool.get_nowait()
                conn.close()
                closed += 1
            except Empty:
                break
        
        with self._lock:
            self._active_connections.clear()
        
        logger.info(f"Closed {closed} connections")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close_all()
        return False
    
    def __del__(self):
        """Cleanup on deletion"""
        try:
            self.close_all()
        except Exception:
            pass  # Ignore errors during cleanup


class MultiDatabasePool:
    """
    Manages connection pools for multiple databases
    
    Usage:
        pool_manager = MultiDatabasePool()
        pool_manager.add_pool('license', 'data/license_server.db')
        pool_manager.add_pool('business', 'data/realityforge.db')
        
        with pool_manager.get_pool('license').connection() as conn:
            # Use connection
            pass
    """
    
    def __init__(self):
        self._pools: Dict[str, ConnectionPool] = {}
        self._lock = threading.Lock()
    
    def add_pool(self, 
                 name: str, 
                 db_path: str, 
                 pool_size: int = 5,
                 **kwargs) -> ConnectionPool:
        """
        Add a connection pool
        
        Args:
            name: Pool name
            db_path: Database path
            pool_size: Pool size
            **kwargs: Additional ConnectionPool arguments
            
        Returns:
            Created ConnectionPool
        """
        with self._lock:
            if name in self._pools:
                raise ValueError(f"Pool '{name}' already exists")
            
            pool = ConnectionPool(db_path, pool_size, **kwargs)
            self._pools[name] = pool
            
            logger.info(f"Pool '{name}' added: {db_path}")
            return pool
    
    def get_pool(self, name: str) -> ConnectionPool:
        """
        Get a connection pool by name
        
        Args:
            name: Pool name
            
        Returns:
            ConnectionPool
        
        Raises:
            KeyError: If pool not found
        """
        with self._lock:
            if name not in self._pools:
                raise KeyError(f"Pool '{name}' not found")
            return self._pools[name]
    
    def get_all_stats(self) -> Dict[str, Any]:
        """Get statistics for all pools"""
        stats = {}
        with self._lock:
            for name, pool in self._pools.items():
                stats[name] = pool.get_stats()
        return stats
    
    def health_check_all(self) -> Dict[str, Any]:
        """Perform health check on all pools"""
        results = {}
        with self._lock:
            for name, pool in self._pools.items():
                results[name] = pool.health_check()
        return results
    
    def close_all(self):
        """Close all connection pools"""
        with self._lock:
            for name, pool in self._pools.items():
                logger.info(f"Closing pool '{name}'...")
                pool.close_all()
            self._pools.clear()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close_all()
        return False


# Convenience functions for easy usage
_default_pool_manager: Optional[MultiDatabasePool] = None


def initialize_pools(db_paths: Dict[str, str], pool_size: int = 5):
    """
    Initialize default connection pools
    
    Args:
        db_paths: Dictionary of {name: db_path}
        pool_size: Pool size for each database
    """
    global _default_pool_manager
    
    if _default_pool_manager is not None:
        logger.warning("Pools already initialized, closing old pools...")
        _default_pool_manager.close_all()
    
    _default_pool_manager = MultiDatabasePool()
    
    for name, db_path in db_paths.items():
        _default_pool_manager.add_pool(name, db_path, pool_size)
    
    logger.info(f"Default pools initialized: {list(db_paths.keys())}")


def get_pool(name: str) -> ConnectionPool:
    """Get default connection pool by name"""
    if _default_pool_manager is None:
        raise RuntimeError(
            "Pools not initialized. Call initialize_pools() first."
        )
    return _default_pool_manager.get_pool(name)


def close_all_pools():
    """Close all default connection pools"""
    global _default_pool_manager
    if _default_pool_manager:
        _default_pool_manager.close_all()
        _default_pool_manager = None
