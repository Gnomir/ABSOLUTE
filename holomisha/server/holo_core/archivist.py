import hashlib
import json
import logging
import sqlite3
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
import re
from datetime import datetime, timedelta
import pickle
import zlib
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
try:
    from ...hwid_generator import get_hwid
except ImportError:
    # Fallback for when running within the server package
    try:
        from hwid_generator import get_hwid
    except ImportError:
        # Mock function if the module is not available
        def get_hwid():
            import uuid
            return str(uuid.uuid4())


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(\u221aN)"
_archivist_logger = logging.getLogger(__name__)


class AdvancedSemanticMemoryDatabase:
    """Advanced database for storing semantic memory, file hashes, and vector embeddings"""
    
    def __init__(self, db_path: str = None, encryption_key: bytes = None):
        # Use absolute path to ensure database file can be accessed
        if db_path is None:
            import os
            db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "database", "archivist.db")
        self.db_path = db_path
        self.encryption_key = encryption_key or self._generate_encryption_key()
        self.cipher_suite = Fernet(self.encryption_key)
        self.vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
        self._init_database()
    
    def _generate_encryption_key(self) -> bytes:
        """Generate a secure encryption key"""
        password = get_hwid().encode()  # Use HWID as base for key
        salt = b'salt_2026_archivist_security'  # Fixed salt for consistency
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password))
        return key
    
    def _encrypt_data(self, data: str) -> bytes:
        """Encrypt sensitive data before storing"""
        compressed_data = zlib.compress(data.encode('utf-8'))
        encrypted_data = self.cipher_suite.encrypt(compressed_data)
        return encrypted_data
    
    def _decrypt_data(self, encrypted_data: bytes) -> str:
        """Decrypt sensitive data after retrieving"""
        decrypted_data = self.cipher_suite.decrypt(encrypted_data)
        decompressed_data = zlib.decompress(decrypted_data)
        return decompressed_data.decode('utf-8')
    
    def _init_database(self):
        """Initialize the database if it doesn't exist"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create file_hashes table to store SHA-256 hashes and analysis results
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS file_hashes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_hash TEXT UNIQUE NOT NULL,
                original_filename TEXT,
                analysis_result BLOB,
                detected_vulnerabilities BLOB,
                semantic_vector BLOB,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                hwid TEXT,
                session_id TEXT,
                file_size INTEGER,
                content_type TEXT,
                risk_score REAL DEFAULT 0.0,
                last_accessed DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create session_history table to track user sessions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS session_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT UNIQUE NOT NULL,
                hwid TEXT NOT NULL,
                start_time DATETIME DEFAULT CURRENT_TIMESTAMP,
                end_time DATETIME,
                actions_taken BLOB,
                outcomes BLOB,
                total_risk_score REAL DEFAULT 0.0,
                security_level TEXT DEFAULT 'low'
            )
        """)
        
        # Create anomaly_correlations table to store correlations between sessions
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS anomaly_correlations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hash1 TEXT NOT NULL,
                hash2 TEXT NOT NULL,
                correlation_type TEXT,
                similarity_score REAL,
                semantic_similarity REAL,
                temporal_distance REAL,
                description TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create upsell_opportunities table to store business logic
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS upsell_opportunities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hwid TEXT NOT NULL,
                opportunity_type TEXT,
                description BLOB,
                discount_percentage INTEGER DEFAULT 0,
                priority_score REAL DEFAULT 1.0,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                redeemed BOOLEAN DEFAULT FALSE,
                expiry_date DATETIME
            )
        """)
        
        # Create knowledge_graph table for semantic relationships
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS knowledge_graph (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_hash TEXT NOT NULL,
                predicate TEXT NOT NULL,
                object_hash TEXT NOT NULL,
                confidence_score REAL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create threat_intelligence table for security intelligence
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS threat_intelligence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                indicator_hash TEXT NOT NULL,
                indicator_type TEXT,
                severity_level TEXT,
                description BLOB,
                first_seen DATETIME,
                last_seen DATETIME,
                associated_campaigns TEXT,
                tlp_level TEXT DEFAULT 'AMBER'
            )
        """)
        
        # Create indexes for better performance
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_file_hash ON file_hashes(file_hash)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_hwid ON file_hashes(hwid)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON file_hashes(timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_risk_score ON file_hashes(risk_score)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_session_hwid ON session_history(hwid)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_expiry_date ON upsell_opportunities(expiry_date)")
        
        conn.commit()
        conn.close()
    
    def store_file_hash(self, file_content: str, filename: str, analysis_result: str, 
                       detected_vulnerabilities: List[str], session_id: str, 
                       content_type: str = "unknown", risk_score: float = 0.0) -> str:
        """Store SHA-256 hash of file content with analysis results and semantic vectors"""
        file_hash = hashlib.sha256(file_content.encode()).hexdigest()
        hwid = get_hwid()
        file_size = len(file_content.encode('utf-8'))
        
        # Create semantic vector from content
        try:
            tfidf_vector = self.vectorizer.fit_transform([file_content])
            semantic_vector = pickle.dumps(tfidf_vector.toarray())
        except:
            semantic_vector = pickle.dumps(np.array([]))  # Empty vector on error
        
        # Encrypt sensitive data
        encrypted_analysis = self._encrypt_data(analysis_result)
        encrypted_vulnerabilities = self._encrypt_data(json.dumps(detected_vulnerabilities))
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO file_hashes 
            (file_hash, original_filename, analysis_result, detected_vulnerabilities, 
             semantic_vector, hwid, session_id, file_size, content_type, risk_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (file_hash, filename, encrypted_analysis, encrypted_vulnerabilities, 
              sqlite3.Binary(semantic_vector), hwid, session_id, file_size, content_type, risk_score))
        
        conn.commit()
        conn.close()
        
        return file_hash
    
    def get_file_analysis(self, file_hash: str) -> Optional[Dict[str, Any]]:
        """Retrieve analysis results for a given file hash"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT file_hash, original_filename, analysis_result, detected_vulnerabilities, 
                   semantic_vector, timestamp, file_size, content_type, risk_score
            FROM file_hashes 
            WHERE file_hash = ?
        """, (file_hash,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            try:
                decrypted_analysis = self._decrypt_data(row[2])
                decrypted_vulnerabilities = self._decrypt_data(row[3])
                semantic_vector = pickle.loads(row[4]) if row[4] else None
            except:
                # Handle decryption errors
                decrypted_analysis = "Decryption error occurred"
                decrypted_vulnerabilities = "[]"
                semantic_vector = None
            
            return {
                "file_hash": row[0],
                "original_filename": row[1],
                "analysis_result": decrypted_analysis,
                "detected_vulnerabilities": json.loads(decrypted_vulnerabilities),
                "semantic_vector": semantic_vector,
                "timestamp": row[5],
                "file_size": row[6],
                "content_type": row[7],
                "risk_score": row[8]
            }
        return None
    
    def get_file_history_by_hwid(self, hwid: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get file history for a specific HWID with semantic similarity"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT file_hash, original_filename, analysis_result, detected_vulnerabilities, 
                   semantic_vector, timestamp, file_size, content_type, risk_score
            FROM file_hashes 
            WHERE hwid = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (hwid, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        results = []
        for row in rows:
            try:
                decrypted_analysis = self._decrypt_data(row[2])
                decrypted_vulnerabilities = self._decrypt_data(row[3])
                semantic_vector = pickle.loads(row[4]) if row[4] else None
            except:
                decrypted_analysis = "Decryption error occurred"
                decrypted_vulnerabilities = "[]"
                semantic_vector = None
            
            results.append({
                "file_hash": row[0],
                "original_filename": row[1],
                "analysis_result": decrypted_analysis,
                "detected_vulnerabilities": json.loads(decrypted_vulnerabilities),
                "semantic_vector": semantic_vector,
                "timestamp": row[5],
                "file_size": row[6],
                "content_type": row[7],
                "risk_score": row[8]
            })
        
        return results
    
    def calculate_semantic_similarity(self, hash1: str, hash2: str) -> float:
        """Calculate semantic similarity between two files using their vectors"""
        file1 = self.get_file_analysis(hash1)
        file2 = self.get_file_analysis(hash2)
        
        if not file1 or not file2 or file1["semantic_vector"] is None or file2["semantic_vector"] is None:
            return 0.0
        
        try:
            vec1 = file1["semantic_vector"]
            vec2 = file2["semantic_vector"]
            
            if vec1.size == 0 or vec2.size == 0:
                return 0.0
            
            # Calculate cosine similarity
            similarity = cosine_similarity(vec1.reshape(1, -1), vec2.reshape(1, -1))[0][0]
            return float(similarity)
        except:
            return 0.0
    
    def find_similar_files(self, target_hash: str, threshold: float = 0.7, limit: int = 10) -> List[Dict[str, Any]]:
        """Find files similar to the target file based on semantic similarity"""
        target_file = self.get_file_analysis(target_hash)
        if not target_file:
            return []
        
        all_files = self.get_file_history_by_hwid(target_file.get("hwid", ""))
        similar_files = []
        
        for file_record in all_files:
            if file_record["file_hash"] == target_hash:
                continue  # Skip the target file itself
            
            similarity = self.calculate_semantic_similarity(target_hash, file_record["file_hash"])
            if similarity >= threshold:
                similar_files.append({
                    "file_hash": file_record["file_hash"],
                    "original_filename": file_record["original_filename"],
                    "similarity_score": similarity,
                    "timestamp": file_record["timestamp"],
                    "risk_score": file_record["risk_score"]
                })
        
        # Sort by similarity score descending
        similar_files.sort(key=lambda x: x["similarity_score"], reverse=True)
        return similar_files[:limit]
    
    def store_session(self, session_id: str, hwid: str, actions_taken: List[str], 
                     outcomes: List[str], total_risk_score: float = 0.0, 
                     security_level: str = "low"):
        """Store session information with risk assessment"""
        encrypted_actions = self._encrypt_data(json.dumps(actions_taken))
        encrypted_outcomes = self._encrypt_data(json.dumps(outcomes))
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO session_history 
            (session_id, hwid, actions_taken, outcomes, total_risk_score, security_level)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (session_id, hwid, encrypted_actions, encrypted_outcomes, total_risk_score, security_level))
        
        conn.commit()
        conn.close()
    
    def store_anomaly_correlation(self, hash1: str, hash2: str, correlation_type: str, 
                                 similarity_score: float, semantic_similarity: float, 
                                 temporal_distance: float, description: str):
        """Store correlation between two file hashes with multiple similarity metrics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO anomaly_correlations 
            (hash1, hash2, correlation_type, similarity_score, semantic_similarity, 
             temporal_distance, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (hash1, hash2, correlation_type, similarity_score, semantic_similarity, 
              temporal_distance, description))
        
        conn.commit()
        conn.close()
    
    def store_upsell_opportunity(self, hwid: str, opportunity_type: str, 
                                description: str, discount_percentage: int = 0,
                                priority_score: float = 1.0, days_valid: int = 30):
        """Store an upsell opportunity for a specific HWID with expiration"""
        encrypted_description = self._encrypt_data(description)
        expiry_date = datetime.now() + timedelta(days=days_valid)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO upsell_opportunities 
            (hwid, opportunity_type, description, discount_percentage, priority_score, expiry_date)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (hwid, opportunity_type, encrypted_description, discount_percentage, 
              priority_score, expiry_date))
        
        conn.commit()
        conn.close()
    
    def get_upsell_opportunities(self, hwid: str) -> List[Dict[str, Any]]:
        """Get available upsell opportunities for a specific HWID"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT opportunity_type, description, discount_percentage, priority_score, timestamp
            FROM upsell_opportunities 
            WHERE hwid = ? AND redeemed = FALSE AND expiry_date > ?
            ORDER BY priority_score DESC, timestamp DESC
        """, (hwid, datetime.now()))
        
        rows = cursor.fetchall()
        conn.close()
        
        results = []
        for row in rows:
            try:
                decrypted_description = self._decrypt_data(row[1])
            except:
                decrypted_description = "Description unavailable"
            
            results.append({
                "opportunity_type": row[0],
                "description": decrypted_description,
                "discount_percentage": row[2],
                "priority_score": row[3],
                "timestamp": row[4]
            })
        
        return results
    
    def store_knowledge_relationship(self, subject_hash: str, predicate: str, 
                                   object_hash: str, confidence_score: float = 0.8):
        """Store a relationship in the knowledge graph"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO knowledge_graph 
            (subject_hash, predicate, object_hash, confidence_score)
            VALUES (?, ?, ?, ?)
        """, (subject_hash, predicate, object_hash, confidence_score))
        
        conn.commit()
        conn.close()
    
    def get_related_files(self, target_hash: str, relationship_type: str = None) -> List[Dict[str, Any]]:
        """Get files related to the target file through the knowledge graph"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if relationship_type:
            cursor.execute("""
                SELECT kg.object_hash, kg.predicate, kg.confidence_score, fh.original_filename
                FROM knowledge_graph kg
                LEFT JOIN file_hashes fh ON kg.object_hash = fh.file_hash
                WHERE kg.subject_hash = ? AND kg.predicate = ?
                ORDER BY kg.confidence_score DESC
            """, (target_hash, relationship_type))
        else:
            cursor.execute("""
                SELECT kg.object_hash, kg.predicate, kg.confidence_score, fh.original_filename
                FROM knowledge_graph kg
                LEFT JOIN file_hashes fh ON kg.object_hash = fh.file_hash
                WHERE kg.subject_hash = ?
                ORDER BY kg.confidence_score DESC
            """, (target_hash,))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [
            {
                "related_hash": row[0],
                "relationship_type": row[1],
                "confidence_score": row[2],
                "filename": row[3]
            }
            for row in rows
        ]
    
    def store_threat_indicator(self, indicator_hash: str, indicator_type: str, 
                             severity_level: str, description: str, 
                             associated_campaigns: List[str] = None, tlp_level: str = "AMBER"):
        """Store a threat indicator in the intelligence database"""
        encrypted_description = self._encrypt_data(description)
        campaigns_str = json.dumps(associated_campaigns) if associated_campaigns else "[]"
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO threat_intelligence 
            (indicator_hash, indicator_type, severity_level, description, 
             first_seen, last_seen, associated_campaigns, tlp_level)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, ?, ?)
        """, (indicator_hash, indicator_type, severity_level, encrypted_description, 
              campaigns_str, tlp_level))
        
        conn.commit()
        conn.close()
    
    def get_threat_indicators(self, severity_threshold: str = "MEDIUM") -> List[Dict[str, Any]]:
        """Get threat indicators above a certain severity threshold"""
        severity_order = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
        min_severity_value = severity_order.get(severity_threshold.upper(), 2)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT indicator_hash, indicator_type, severity_level, description, 
                   first_seen, last_seen, associated_campaigns, tlp_level
            FROM threat_intelligence
            WHERE ? <= CASE severity_level
                WHEN 'LOW' THEN 1
                WHEN 'MEDIUM' THEN 2
                WHEN 'HIGH' THEN 3
                WHEN 'CRITICAL' THEN 4
                ELSE 0
            END
            ORDER BY 
                CASE severity_level
                    WHEN 'CRITICAL' THEN 1
                    WHEN 'HIGH' THEN 2
                    WHEN 'MEDIUM' THEN 3
                    WHEN 'LOW' THEN 4
                    ELSE 5
                END,
                last_seen DESC
        """, (min_severity_value,))
        
        rows = cursor.fetchall()
        conn.close()
        
        results = []
        for row in rows:
            try:
                decrypted_description = self._decrypt_data(row[3])
            except:
                decrypted_description = "Description unavailable"
            
            results.append({
                "indicator_hash": row[0],
                "indicator_type": row[1],
                "severity_level": row[2],
                "description": decrypted_description,
                "first_seen": row[4],
                "last_seen": row[5],
                "associated_campaigns": json.loads(row[6]),
                "tlp_level": row[7]
            })
        
        return results


class TheArchivist:
    """The Contextologist Agent - Advanced Semantic Memory & Strategic Intelligence"""
    
    def __init__(self):
        self.memory_db = AdvancedSemanticMemoryDatabase()
        self.current_session_id = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.session_start_time = datetime.now()
        self.risk_calculator = RiskAssessmentEngine()
        self.threat_analyzer = ThreatIntelligenceAnalyzer(self.memory_db)
    
    def calculate_file_hash(self, file_content: str) -> str:
        """Calculate SHA-256 hash of file content"""
        return hashlib.sha256(file_content.encode()).hexdigest()
    
    def check_file_history(self, file_content: str, filename: str = "unknown", 
                          content_type: str = "unknown") -> Dict[str, Any]:
        """Check if we've seen this file before and return comprehensive history info"""
        current_hash = self.calculate_file_hash(file_content)
        
        # Look up previous analysis for this hash
        previous_analysis = self.memory_db.get_file_analysis(current_hash)
        
        # Calculate risk score for the current content
        risk_score = self.risk_calculator.calculate_risk_score(file_content)
        
        if previous_analysis:
            # Calculate semantic similarity to previous version
            semantic_similarity = self.memory_db.calculate_semantic_similarity(current_hash, previous_analysis["file_hash"])
            
            # Find similar files
            similar_files = self.memory_db.find_similar_files(current_hash, threshold=0.6)
            
            # Get related files through knowledge graph
            related_files = self.memory_db.get_related_files(current_hash)
            
            return {
                "seen_before": True,
                "first_seen": previous_analysis["timestamp"],
                "previous_analysis": previous_analysis["analysis_result"],
                "previously_detected_vulnerabilities": previous_analysis["detected_vulnerabilities"],
                "file_hash": current_hash,
                "current_risk_score": risk_score,
                "semantic_similarity_to_previous": semantic_similarity,
                "similar_files": similar_files,
                "related_files": related_files,
                "content_type": previous_analysis.get("content_type", content_type)
            }
        else:
            # Find similar files even if this specific file is new
            similar_files = self.memory_db.find_similar_files(current_hash, threshold=0.6)
            
            return {
                "seen_before": False,
                "file_hash": current_hash,
                "current_risk_score": risk_score,
                "similar_files": similar_files,
                "content_type": content_type
            }
    
    def record_file_analysis(self, file_content: str, filename: str, analysis_result: str, 
                           detected_vulnerabilities: List[str], content_type: str = "unknown") -> Dict[str, Any]:
        """Record file analysis in memory database with advanced metadata"""
        risk_score = self.risk_calculator.calculate_risk_score(file_content, detected_vulnerabilities)
        
        file_hash = self.memory_db.store_file_hash(
            file_content, 
            filename, 
            analysis_result, 
            detected_vulnerabilities, 
            self.current_session_id,
            content_type,
            risk_score
        )
        
        # Analyze for threat indicators
        threat_indicators = self.threat_analyzer.analyze_content_for_threats(file_content)
        for indicator in threat_indicators:
            self.memory_db.store_threat_indicator(
                indicator["hash"],
                indicator["type"],
                indicator["severity"],
                indicator["description"],
                indicator.get("campaigns", []),
                indicator.get("tlp", "AMBER")
            )
        
        # Create knowledge graph relationships
        self._build_knowledge_graph(file_hash, detected_vulnerabilities, content_type)
        
        return {
            "file_hash": file_hash,
            "stored": True,
            "session_id": self.current_session_id,
            "risk_score": risk_score,
            "threat_indicators_found": len(threat_indicators),
            "relationships_created": len(detected_vulnerabilities)  # One relationship per vulnerability
        }
    
    def detect_advanced_anomalies(self, current_content: str, filename: str, 
                                content_type: str = "unknown") -> List[Dict[str, Any]]:
        """Detect advanced anomalies using semantic analysis and temporal patterns"""
        current_hash = self.calculate_file_hash(current_content)
        hwid = get_hwid()
        
        # Get file history for this HWID
        history = self.memory_db.get_file_history_by_hwid(hwid, limit=20)  # Limit for performance
        
        anomalies = []
        
        for historical_file in history:
            # Calculate semantic similarity
            semantic_similarity = self.memory_db.calculate_semantic_similarity(
                current_hash, historical_file["file_hash"]
            )
            
            # Calculate temporal distance in hours
            hist_time = datetime.fromisoformat(historical_file["timestamp"].replace('Z', '+00:00')) if 'Z' in historical_file["timestamp"] else datetime.fromisoformat(historical_file["timestamp"])
            temporal_distance = abs((datetime.now() - hist_time).total_seconds() / 3600)
            
            # Check for file reuse with changes
            if historical_file["file_hash"] != current_hash:
                # Same filename, different content
                if historical_file["original_filename"] == filename:
                    similarity_diff = abs(semantic_similarity - historical_file.get("semantic_similarity", 0))
                    
                    anomalies.append({
                        "type": "file_reuse_with_changes",
                        "description": f"File {filename} was previously analyzed but has changed",
                        "previous_hash": historical_file["file_hash"],
                        "current_hash": current_hash,
                        "previous_timestamp": historical_file["timestamp"],
                        "semantic_similarity": semantic_similarity,
                        "temporal_distance_hours": temporal_distance,
                        "similarity_change": similarity_diff,
                        "risk_impact": "HIGH" if similarity_diff > 0.3 else "MEDIUM"
                    })
                
                # Similar content patterns
                if semantic_similarity > 0.7:
                    anomalies.append({
                        "type": "content_pattern_repetition",
                        "description": f"Detected content pattern similar to {historical_file['original_filename']}",
                        "related_file_hash": historical_file["file_hash"],
                        "previous_timestamp": historical_file["timestamp"],
                        "semantic_similarity": semantic_similarity,
                        "temporal_distance_hours": temporal_distance,
                        "content_type_match": content_type == historical_file["content_type"]
                    })
        
        # Analyze for behavioral anomalies
        behavioral_anomalies = self._analyze_behavioral_anomalies(hwid, current_content, history)
        anomalies.extend(behavioral_anomalies)
        
        # Analyze for threat pattern anomalies
        threat_anomalies = self.threat_analyzer.detect_threat_pattern_anomalies(current_content)
        anomalies.extend(threat_anomalies)
        
        return anomalies
    
    def _analyze_behavioral_anomalies(self, hwid: str, current_content: str, history: List[Dict]) -> List[Dict[str, Any]]:
        """Analyze for behavioral anomalies based on user patterns"""
        anomalies = []
        
        if not history:
            return anomalies
        
        # Calculate average risk score
        avg_risk = sum(f["risk_score"] for f in history) / len(history)
        current_risk = self.risk_calculator.calculate_risk_score(current_content)
        
        if current_risk > avg_risk * 1.5:  # 50% higher than average
            anomalies.append({
                "type": "risk_score_spike",
                "description": f"Risk score ({current_risk:.2f}) significantly higher than user average ({avg_risk:.2f})",
                "current_risk_score": current_risk,
                "average_risk_score": avg_risk,
                "deviation_factor": current_risk / avg_risk if avg_risk > 0 else float('inf'),
                "severity": "HIGH"
            })
        
        # Check for unusual content types
        content_types = [f["content_type"] for f in history]
        if content_types and history[-1]["content_type"] != "unknown" and \
           history[-1]["content_type"] != self._infer_content_type(current_content):
            anomalies.append({
                "type": "content_type_shift",
                "description": "Unusual content type detected compared to recent activity",
                "previous_content_type": history[-1]["content_type"],
                "current_content_type": self._infer_content_type(current_content),
                "severity": "MEDIUM"
            })
        
        return anomalies
    
    def _infer_content_type(self, content: str) -> str:
        """Infer content type from content characteristics"""
        content_lower = content.lower()
        
        if any(keyword in content_lower for keyword in ["import", "def", "class", "async", "await", "pip"]):
            return "python_code"
        elif any(keyword in content_lower for keyword in ["function", "var", "let", "const", "npm"]):
            return "javascript_code"
        elif any(keyword in content_lower for keyword in ["<html", "<head", "<body", "<div", "css"]):
            return "web_content"
        elif any(keyword in content_lower for keyword in ["SELECT", "INSERT", "UPDATE", "DELETE", "FROM", "WHERE"]):
            return "database_query"
        elif any(keyword in content_lower for keyword in ["api", "endpoint", "route", "http", "rest"]):
            return "api_definition"
        else:
            return "general_document"
    
    def generate_strategic_upsell_logic(self, analysis_result: str, 
                                      detected_vulnerabilities: List[str], 
                                      content_type: str = "unknown") -> List[Dict[str, Any]]:
        """Generate strategic upsell opportunities based on comprehensive analysis"""
        upsells = []
        hwid = get_hwid()
        
        # Calculate context-specific scores
        context_score = self._calculate_context_score(analysis_result, detected_vulnerabilities, content_type)
        
        # Check for related services based on vulnerabilities and content
        if "database" in analysis_result.lower() or any("sql" in vuln.lower() for vuln in detected_vulnerabilities) or content_type == "database_query":
            priority_score = context_score * 1.2
            upsells.append({
                "opportunity_type": "database_security_audit",
                "description": "Detected database-related code with potential vulnerabilities. Would you like a comprehensive NIST PQC audit for your entire database node?",
                "discount_percentage": 20,
                "recommendation": "Full database security audit with NIST PQC compliance verification",
                "urgency": "HIGH",
                "priority_score": priority_score,
                "validity_days": 14
            })
        
        if "crypto" in analysis_result.lower() or any("encryption" in vuln.lower() for vuln in detected_vulnerabilities) or "crypto" in content_type:
            priority_score = context_score * 1.3
            upsells.append({
                "opportunity_type": "crypto_hardening_package",
                "description": "Detected cryptographic implementations with potential weaknesses. Recommend advanced crypto-hardening package with post-quantum algorithms.",
                "discount_percentage": 15,
                "recommendation": "Advanced crypto-hardening with post-quantum algorithms",
                "urgency": "HIGH",
                "priority_score": priority_score,
                "validity_days": 10
            })
        
        if "network" in analysis_result.lower() or any("auth" in vuln.lower() for vuln in detected_vulnerabilities) or "api" in content_type:
            priority_score = context_score * 1.1
            upsells.append({
                "opportunity_type": "network_security_assessment",
                "description": "Detected network-related code with potential security gaps. Would you like a comprehensive network security assessment with penetration testing?",
                "discount_percentage": 25,
                "recommendation": "Full network security assessment with penetration testing",
                "urgency": "MEDIUM",
                "priority_score": priority_score,
                "validity_days": 21
            })
        
        # Advanced strategic opportunities
        if len(detected_vulnerabilities) > 3:
            priority_score = context_score * 1.5
            upsells.append({
                "opportunity_type": "comprehensive_security_review",
                "description": f"Multiple vulnerabilities detected ({len(detected_vulnerabilities)}). Recommended comprehensive security review of your entire codebase.",
                "discount_percentage": 30,
                "recommendation": "Complete security review with remediation roadmap",
                "urgency": "CRITICAL",
                "priority_score": priority_score,
                "validity_days": 7
            })
        
        # Store upsell opportunities in database with priority scoring
        for upsell in upsells:
            self.memory_db.store_upsell_opportunity(
                hwid,
                upsell["opportunity_type"],
                upsell["description"],
                upsell["discount_percentage"],
                upsell["priority_score"],
                upsell["validity_days"]
            )
        
        return upsells
    
    def _calculate_context_score(self, analysis_result: str, detected_vulnerabilities: List[str], 
                               content_type: str) -> float:
        """Calculate a context score based on various factors"""
        score = 1.0
        
        # Boost score based on vulnerability count
        score += len(detected_vulnerabilities) * 0.1
        
        # Boost score based on content type importance
        important_types = ["database_query", "api_definition", "crypto"]
        if content_type in important_types:
            score += 0.3
        
        # Boost score based on specific keywords
        high_priority_keywords = ["critical", "severe", "exploit", "breach", "leak"]
        for keyword in high_priority_keywords:
            if keyword in analysis_result.lower():
                score += 0.2
        
        return min(score, 5.0)  # Cap at 5.0 for reasonable priority
    
    def _build_knowledge_graph(self, file_hash: str, detected_vulnerabilities: List[str], 
                              content_type: str):
        """Build knowledge graph relationships for the file"""
        for i, vulnerability in enumerate(detected_vulnerabilities):
            # Create relationship: file -> has_vulnerability -> vulnerability
            self.memory_db.store_knowledge_relationship(
                file_hash, 
                "has_vulnerability", 
                hashlib.sha256(vulnerability.encode()).hexdigest(),
                confidence_score=0.9
            )
            
            # Create relationship: vulnerability -> affects_content_type -> content_type
            self.memory_db.store_knowledge_relationship(
                hashlib.sha256(vulnerability.encode()).hexdigest(),
                "affects_content_type", 
                hashlib.sha256(content_type.encode()).hexdigest(),
                confidence_score=0.8
            )
    
    def hwid_audit(self) -> Dict[str, Any]:
        """Perform comprehensive audit of HWID history and changes"""
        hwid = get_hwid()
        
        # Get all sessions for this HWID
        conn = sqlite3.connect(self.memory_db.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT session_id, start_time, end_time, actions_taken, outcomes, total_risk_score, security_level
            FROM session_history 
            WHERE hwid = ?
            ORDER BY start_time DESC
        """, (hwid,))
        
        sessions = cursor.fetchall()
        conn.close()
        
        session_data = []
        total_risk_score = 0
        highest_security_level = "LOW"
        
        for session in sessions:
            try:
                decrypted_actions = self.memory_db._decrypt_data(session[3])
                decrypted_outcomes = self.memory_db._decrypt_data(session[4])
                actions_taken = json.loads(decrypted_actions) if decrypted_actions else []
                outcomes = json.loads(decrypted_outcomes) if decrypted_outcomes else []
            except:
                actions_taken = []
                outcomes = []
            
            session_risk = session[5] or 0
            total_risk_score += session_risk
            
            # Update highest security level
            session_level = session[6] or "LOW"
            level_values = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
            if level_values.get(session_level.upper(), 0) > level_values.get(highest_security_level.upper(), 0):
                highest_security_level = session_level
            
            session_data.append({
                "session_id": session[0],
                "start_time": session[1],
                "end_time": session[2],
                "actions_taken": actions_taken,
                "outcomes": outcomes,
                "total_risk_score": session_risk,
                "security_level": session_level
            })
        
        # Get available upsell opportunities
        upsell_opportunities = self.memory_db.get_upsell_opportunities(hwid)
        
        # Get threat indicators associated with this HWID
        threat_indicators = self.memory_db.get_threat_indicators(severity_threshold="MEDIUM")
        
        # Calculate behavioral patterns
        behavioral_insights = self._analyze_user_behavior_patterns(hwid, session_data)
        
        return {
            "hwid": hwid,
            "total_sessions": len(session_data),
            "session_history": session_data,
            "upsell_opportunities": upsell_opportunities,
            "total_risk_score": total_risk_score,
            "highest_security_level": highest_security_level,
            "threat_indicators": threat_indicators,
            "behavioral_insights": behavioral_insights
        }
    
    def _analyze_user_behavior_patterns(self, hwid: str, session_data: List[Dict]) -> Dict[str, Any]:
        """Analyze user behavior patterns for insights"""
        if not session_data:
            return {}
        
        # Calculate session frequency
        if len(session_data) > 1:
            first_session = datetime.fromisoformat(session_data[-1]["start_time"].replace('Z', '+00:00')) if 'Z' in session_data[-1]["start_time"] else datetime.fromisoformat(session_data[-1]["start_time"])
            last_session = datetime.fromisoformat(session_data[0]["start_time"].replace('Z', '+00:00')) if 'Z' in session_data[0]["start_time"] else datetime.fromisoformat(session_data[0]["start_time"])
            time_span = (last_session - first_session).days
            avg_sessions_per_day = len(session_data) / max(time_span, 1)
        else:
            avg_sessions_per_day = 1
        
        # Calculate risk trend
        recent_risks = [s["total_risk_score"] for s in session_data[:5] if "total_risk_score" in s]
        if len(recent_risks) > 1:
            current_avg = sum(recent_risks) / len(recent_risks)
            earlier_risks = [s["total_risk_score"] for s in session_data[5:10] if "total_risk_score" in s]
            earlier_avg = sum(earlier_risks) / max(len(earlier_risks), 1) if earlier_risks else current_avg
            risk_trend = "increasing" if current_avg > earlier_avg * 1.2 else "decreasing" if current_avg < earlier_avg * 0.8 else "stable"
        else:
            risk_trend = "insufficient_data"
        
        # Identify preferred content types
        all_actions = []
        for session in session_data:
            all_actions.extend(session.get("actions_taken", []))
        
        content_type_frequency = {}
        for action in all_actions:
            if "database" in action.lower():
                content_type_frequency["database"] = content_type_frequency.get("database", 0) + 1
            elif "security" in action.lower():
                content_type_frequency["security"] = content_type_frequency.get("security", 0) + 1
            elif "api" in action.lower():
                content_type_frequency["api"] = content_type_frequency.get("api", 0) + 1
        
        most_common_type = max(content_type_frequency, key=content_type_frequency.get) if content_type_frequency else "general"
        
        return {
            "activity_level": "high" if avg_sessions_per_day > 2 else "moderate" if avg_sessions_per_day > 0.5 else "low",
            "avg_sessions_per_day": avg_sessions_per_day,
            "risk_trend": risk_trend,
            "preferred_content_type": most_common_type,
            "engagement_score": min(avg_sessions_per_day * 10, 100)  # Scale to 0-100
        }
    
    def contextual_recommendations(self, current_input: str, content_type: str = "unknown") -> Dict[str, Any]:
        """Provide contextual recommendations based on current input and comprehensive history"""
        hwid = get_hwid()
        
        # Get recent history for this HWID
        history = self.memory_db.get_file_history_by_hwid(hwid, limit=10)
        
        recommendations = []
        
        # Look for patterns in the current input and historical data
        if "compare" in current_input.lower() or "difference" in current_input.lower():
            # Suggest comparison with previous analysis
            if len(history) > 0:
                recommendations.append({
                    "type": "comparison_suggestion",
                    "message": "Found previous analysis of similar files. Would you like to compare with past results?",
                    "action": "show_comparison_options",
                    "priority": "HIGH"
                })
        
        # Check for related services based on current context and history
        if "database" in current_input.lower() or content_type == "database_query":
            recommendations.append({
                "type": "service_suggestion",
                "message": "Detected database context. Previous analysis showed related vulnerabilities. Would you like a comprehensive database audit?",
                "discount": 20,
                "priority": "HIGH"
            })
        
        # Get personalized upsell opportunities
        upsells = self.memory_db.get_upsell_opportunities(hwid)
        for upsell in upsells:
            recommendations.append({
                "type": "personalized_upsell",
                "message": upsell["description"],
                "discount": upsell["discount_percentage"],
                "priority_score": upsell["priority_score"],
                "opportunity_type": upsell["opportunity_type"]
            })
        
        # Behavioral recommendations based on user patterns
        user_audit = self.hwid_audit()
        if user_audit.get("behavioral_insights", {}).get("risk_trend") == "increasing":
            recommendations.append({
                "type": "preventive_action",
                "message": "We noticed an increasing trend in risk scores. Consider scheduling a comprehensive security review.",
                "priority": "HIGH"
            })
        
        # Threat-based recommendations
        active_threats = self.memory_db.get_threat_indicators(severity_threshold="HIGH")
        if active_threats:
            recommendations.append({
                "type": "threat_alert",
                "message": f"Warning: {len(active_threats)} high-severity threats detected in recent analyses. Immediate action recommended.",
                "priority": "CRITICAL",
                "threat_details": active_threats[:3]  # Limit to top 3 threats
            })
        
        return {
            "recommendations": recommendations,
            "contextual_insights": len(recommendations) > 0,
            "historical_context_available": len(history) > 0,
            "personalization_score": len(recommendations) * 10  # Simple scoring
        }
    
    def process_input_context(self, input_text: str, file_content: str = None, 
                            filename: str = None, content_type: str = "unknown") -> Dict[str, Any]:
        """Process input and provide comprehensive contextual analysis"""
        result = {
            "input_processed": True,
            "context_found": False,
            "recommendations": [],
            "anomalies_detected": [],
            "upsell_opportunities": [],
            "risk_assessment": {},
            "threat_analysis": {},
            "semantic_insights": {}
        }
        
        # Determine content type if not provided
        if content_type == "unknown" and file_content:
            content_type = self._infer_content_type(file_content)
        
        # Check file history if file content is provided
        if file_content and filename:
            history_check = self.check_file_history(file_content, filename, content_type)
            result["file_history"] = history_check
            
            # Record the analysis if it's new or significantly changed
            if not history_check["seen_before"] or history_check.get("semantic_similarity_to_previous", 1.0) < 0.8:
                # This would normally come from the actual analysis
                dummy_analysis = f"Analysis of {filename} completed. Content type: {content_type}"
                dummy_vulnerabilities = ["Sample vulnerability detected"] if "vulnerability" in file_content.lower() else []
                
                record_result = self.record_file_analysis(file_content, filename, dummy_analysis, dummy_vulnerabilities, content_type)
                result["file_record"] = record_result
        
        # Detect advanced anomalies
        if file_content and filename:
            anomalies = self.detect_advanced_anomalies(file_content, filename, content_type)
            result["anomalies_detected"] = anomalies
        
        # Generate risk assessment
        if file_content:
            risk_score = self.risk_calculator.calculate_risk_score(file_content)
            result["risk_assessment"] = {
                "overall_score": risk_score,
                "risk_level": self.risk_calculator.get_risk_level(risk_score),
                "contributing_factors": self.risk_calculator.identify_risk_factors(file_content)
            }
        
        # Perform threat analysis
        if file_content:
            threat_results = self.threat_analyzer.analyze_content_for_threats(file_content)
            result["threat_analysis"] = {
                "threats_detected": len(threat_results),
                "highest_severity": max([t["severity"] for t in threat_results], default="NONE"),
                "threat_details": threat_results
            }
        
        # Generate contextual recommendations
        context_rec = self.contextual_recommendations(input_text, content_type)
        result["recommendations"] = context_rec["recommendations"]
        result["context_found"] = context_rec["contextual_insights"]
        
        # Generate strategic upsell opportunities based on full analysis
        if file_content:
            dummy_vulnerabilities = ["Potential security issue detected"] if "security" in input_text.lower() else []
            upsells = self.generate_strategic_upsell_logic(input_text, dummy_vulnerabilities, content_type)
            result["upsell_opportunities"] = upsells
        
        # Add semantic insights
        if file_content:
            current_hash = self.calculate_file_hash(file_content)
            similar_files = self.memory_db.find_similar_files(current_hash, threshold=0.6)
            result["semantic_insights"] = {
                "similar_files_count": len(similar_files),
                "top_similarities": similar_files[:5],
                "content_originality_score": 1.0 - (len(similar_files) * 0.1)  # Lower score for more similar files
            }
        
        return result


class RiskAssessmentEngine:
    """Advanced risk assessment engine for content analysis"""
    
    def __init__(self):
        self.risk_keywords = {
            "CRITICAL": ["root", "admin", "password", "secret", "private", "key", "token", "credential"],
            "HIGH": ["sql", "inject", "xss", "csrf", "auth", "login", "session", "cookie", "jwt"],
            "MEDIUM": ["debug", "console", "log", "print", "eval", "exec", "import", "system"],
            "LOW": ["comment", "todo", "fixme", "hack", "temp", "workaround"]
        }
        self.severity_weights = {"CRITICAL": 5.0, "HIGH": 3.0, "MEDIUM": 1.5, "LOW": 0.5}
    
    def calculate_risk_score(self, content: str, vulnerabilities: List[str] = None) -> float:
        """Calculate risk score based on content analysis"""
        score = 0.0
        content_lower = content.lower()
        
        # Score based on risk keywords
        for severity, keywords in self.risk_keywords.items():
            weight = self.severity_weights[severity]
            for keyword in keywords:
                if keyword in content_lower:
                    score += weight
        
        # Score based on known vulnerabilities
        if vulnerabilities:
            score += len(vulnerabilities) * 2.0  # Each vulnerability adds significant risk
        
        # Normalize score based on content length (longer content may have more risks)
        content_length_factor = min(len(content) / 1000, 2.0)  # Cap at 2.0
        score *= content_length_factor
        
        # Ensure score is within reasonable bounds
        return min(score, 100.0)
    
    def get_risk_level(self, risk_score: float) -> str:
        """Convert numerical risk score to categorical level"""
        if risk_score >= 20:
            return "CRITICAL"
        elif risk_score >= 10:
            return "HIGH"
        elif risk_score >= 5:
            return "MEDIUM"
        elif risk_score > 0:
            return "LOW"
        else:
            return "NONE"
    
    def identify_risk_factors(self, content: str) -> List[str]:
        """Identify specific risk factors in the content"""
        factors = []
        content_lower = content.lower()
        
        for severity, keywords in self.risk_keywords.items():
            for keyword in keywords:
                if keyword in content_lower:
                    factors.append(f"{severity}: {keyword}")
        
        # Remove duplicates while preserving order
        return list(dict.fromkeys(factors))


class ThreatIntelligenceAnalyzer:
    """Advanced threat intelligence analyzer"""
    
    def __init__(self, memory_db):
        self.memory_db = memory_db
        self.ioc_patterns = {
            "malware_hashes": r'\b[a-fA-F0-9]{32,64}\b',  # MD5, SHA-1, SHA-256
            "c2_domains": r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9][a-z0-9-]{0,61}[a-z0-9]',
            "ip_addresses": r'\b(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\b',
            "urls": r'https?://[^\s<>"{}|\\^`\[\]]+',
            "email_addresses": r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        }
        self.threat_keywords = [
            "exploit", "payload", "shellcode", "backdoor", "trojan", 
            "ransomware", "botnet", "ddos", "phishing", "keylogger",
            "rootkit", "spyware", "adware", "worm", "virus"
        ]
    
    def analyze_content_for_threats(self, content: str) -> List[Dict[str, str]]:
        """Analyze content for potential threat indicators"""
        threats = []
        content_lower = content.lower()
        
        # Check for IOC patterns
        import re
        for ioc_type, pattern in self.ioc_patterns.items():
            matches = re.findall(pattern, content)
            for match in matches:
                if ioc_type == "c2_domains" and self._is_suspicious_domain(match):
                    threats.append({
                        "type": "suspicious_domain",
                        "hash": hashlib.sha256(match.encode()).hexdigest(),
                        "severity": "HIGH",
                        "description": f"Suspicious domain found: {match}",
                        "tlp": "AMBER"
                    })
                elif ioc_type == "ip_addresses" and self._is_suspicious_ip(match):
                    threats.append({
                        "type": "suspicious_ip",
                        "hash": hashlib.sha256(match.encode()).hexdigest(),
                        "severity": "MEDIUM",
                        "description": f"Suspicious IP address found: {match}",
                        "tlp": "GREEN"
                    })
                elif ioc_type in ["malware_hashes", "urls"]:
                    threats.append({
                        "type": ioc_type,
                        "hash": hashlib.sha256(match.encode()).hexdigest(),
                        "severity": "HIGH" if ioc_type == "malware_hashes" else "MEDIUM",
                        "description": f"Potential {ioc_type.replace('_', ' ')} found: {match[:50]}...",
                        "tlp": "AMBER"
                    })
        
        # Check for threat keywords
        for keyword in self.threat_keywords:
            if keyword in content_lower:
                severity = "HIGH" if keyword in ["exploit", "backdoor", "ransomware", "rootkit"] else "MEDIUM"
                threats.append({
                    "type": "malware_keyword",
                    "hash": hashlib.sha256(keyword.encode()).hexdigest(),
                    "severity": severity,
                    "description": f"Threat keyword found: {keyword}",
                    "tlp": "AMBER"
                })
        
        # Check against known threat indicators in database
        for threat in threats:
            known_threats = self.memory_db.get_threat_indicators(severity_threshold="LOW")
            for known in known_threats:
                if known["indicator_hash"] == threat["hash"]:
                    threat["known_threat"] = True
                    threat["associated_campaigns"] = known["associated_campaigns"]
        
        return threats
    
    def _is_suspicious_domain(self, domain: str) -> bool:
        """Determine if a domain is suspicious"""
        # Domains with random-looking subdomains or suspicious TLDs
        suspicious_tlds = ['.tk', '.ml', '.ga', '.cf', '.bit']
        return any(domain.endswith(tld) for tld in suspicious_tlds) or len(domain.split('.')[0]) > 20
    
    def _is_suspicious_ip(self, ip: str) -> bool:
        """Determine if an IP address is suspicious"""
        # Private IPs aren't suspicious, but external IPs might be depending on context
        private_ranges = [
            ('10.', '10.255.255.255'),
            ('172.16.', '172.31.255.255'),
            ('192.168.', '192.168.255.255')
        ]
        
        # Check if it's not a private IP (which might be more suspicious in certain contexts)
        return not any(ip.startswith(rng[0]) for rng in private_ranges)
    
    def detect_threat_pattern_anomalies(self, content: str) -> List[Dict[str, Any]]:
        """Detect anomalies based on threat patterns"""
        anomalies = []
        threat_indicators = self.analyze_content_for_threats(content)
        
        if len(threat_indicators) > 3:  # More than 3 threat indicators
            anomalies.append({
                "type": "high_threat_density",
                "description": f"Unusually high number of threat indicators detected ({len(threat_indicators)})",
                "threat_count": len(threat_indicators),
                "severity": "CRITICAL"
            })
        
        # Check for known malicious patterns
        content_lower = content.lower()
        if any(pattern in content_lower for pattern in ["eval(", "exec(", "import os", "subprocess"]):
            if len([t for t in threat_indicators if t["severity"] in ["HIGH", "CRITICAL"]]) > 0:
                anomalies.append({
                    "type": "dangerous_pattern_with_threats",
                    "description": "Dangerous code patterns combined with threat indicators detected",
                    "severity": "CRITICAL"
                })
        
        return anomalies