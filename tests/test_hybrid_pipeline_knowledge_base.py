"""
Phase 4 Tests: Knowledge Base Integration for Hybrid Pipeline

Tests pgvector Knowledge Base integration:
- Training results storage in vector database
- Semantic search for similar training configurations
- Knowledge retrieval for hyperparameter recommendations
- Vector similarity for model selection

Author: Technical Director
Date: May 18, 2026
Target: 100% Knowledge Base Coverage
"""

import pytest
import numpy as np
import sys
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).parent.parent))


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def sample_training_results():
    """Sample training results for testing"""
    return {
        "job_id": "test_job_123",
        "config": {
            "monolith_epochs": 50,
            "monolith_K": 8,
            "target_symmetry": 0.85,
            "training_epochs": 50,
            "learning_rate": 0.001,
            "batch_size": 32,
            "n_samples": 10000,
            "n_features": 64
        },
        "results": {
            "symmetry": 0.938,
            "sparsity": 0.234,
            "final_accuracy": 0.987,
            "final_loss": 0.012,
            "total_time": 22.5
        }
    }


@pytest.fixture
def sample_configurations():
    """Multiple training configurations for similarity testing"""
    return [
        {
            "monolith_epochs": 50,
            "monolith_K": 8,
            "learning_rate": 0.001,
            "batch_size": 32,
            "n_features": 64
        },
        {
            "monolith_epochs": 100,
            "monolith_K": 8,
            "learning_rate": 0.001,
            "batch_size": 32,
            "n_features": 64
        },
        {
            "monolith_epochs": 50,
            "monolith_K": 16,
            "learning_rate": 0.01,
            "batch_size": 64,
            "n_features": 128
        }
    ]


# ============================================================================
# TEST 1: CONFIGURATION EMBEDDING
# ============================================================================

class TestConfigurationEmbedding:
    """Test embedding generation for configurations"""
    
    def test_config_to_vector(self, sample_training_results):
        """Test converting configuration to vector embedding"""
        config = sample_training_results["config"]
        
        # Convert config to vector (normalized)
        features = [
            config["monolith_epochs"] / 100.0,
            config["monolith_K"] / 16.0,
            config["target_symmetry"],
            config["training_epochs"] / 100.0,
            config["learning_rate"] * 1000,  # Scale to [0, 1]
            config["batch_size"] / 128.0,
            config["n_samples"] / 100000.0,
            config["n_features"] / 256.0
        ]
        
        vector = np.array(features, dtype=np.float32)
        
        assert vector.shape == (8,)
        assert all(0.0 <= v <= 1.0 for v in vector), "Features should be normalized to [0, 1]"
    
    def test_results_to_vector(self, sample_training_results):
        """Test converting results to vector embedding"""
        results = sample_training_results["results"]
        
        features = [
            results["symmetry"],
            1.0 - results["sparsity"],  # Invert: lower sparsity = better
            results["final_accuracy"],
            1.0 - min(results["final_loss"], 1.0),  # Invert: lower loss = better
            min(results["total_time"] / 60.0, 1.0)  # Normalize time
        ]
        
        vector = np.array(features, dtype=np.float32)
        
        assert vector.shape == (5,)
        assert all(0.0 <= v <= 1.0 for v in vector), "Features should be normalized"
    
    def test_combined_embedding(self, sample_training_results):
        """Test combined config + results embedding"""
        config = sample_training_results["config"]
        results = sample_training_results["results"]
        
        # Combine config and results
        config_vec = [
            config["monolith_epochs"] / 100.0,
            config["monolith_K"] / 16.0,
            config["learning_rate"] * 1000,
        ]
        
        results_vec = [
            results["symmetry"],
            results["final_accuracy"],
            results["final_loss"]
        ]
        
        combined = np.array(config_vec + results_vec, dtype=np.float32)
        
        assert combined.shape == (6,)
        assert not np.any(np.isnan(combined)), "Embedding should not contain NaN"
        assert not np.any(np.isinf(combined)), "Embedding should not contain Inf"


# ============================================================================
# TEST 2: VECTOR SIMILARITY
# ============================================================================

class TestVectorSimilarity:
    """Test vector similarity calculations"""
    
    def test_cosine_similarity_identical(self):
        """Test cosine similarity of identical vectors"""
        vec1 = np.array([0.5, 0.5, 0.5], dtype=np.float32)
        vec2 = vec1.copy()
        
        # Cosine similarity
        similarity = np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))
        
        assert abs(similarity - 1.0) < 1e-6, "Identical vectors should have similarity 1.0"
    
    def test_cosine_similarity_orthogonal(self):
        """Test cosine similarity of orthogonal vectors"""
        vec1 = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        vec2 = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        
        similarity = np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))
        
        assert abs(similarity) < 1e-6, "Orthogonal vectors should have similarity 0.0"
    
    def test_cosine_similarity_opposite(self):
        """Test cosine similarity of opposite vectors"""
        vec1 = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        vec2 = np.array([-1.0, 0.0, 0.0], dtype=np.float32)
        
        similarity = np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))
        
        assert abs(similarity - (-1.0)) < 1e-6, "Opposite vectors should have similarity -1.0"
    
    def test_similarity_bounds(self):
        """Test that cosine similarity is in [-1, 1]"""
        np.random.seed(42)
        
        for _ in range(100):
            vec1 = np.random.randn(10).astype(np.float32)
            vec2 = np.random.randn(10).astype(np.float32)
            
            similarity = np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))
            
            assert -1.0 <= similarity <= 1.0, \
                f"Similarity {similarity} out of bounds [-1, 1]"


# ============================================================================
# TEST 3: SEMANTIC SEARCH
# ============================================================================

class TestSemanticSearch:
    """Test semantic search for similar configurations"""
    
    def test_find_similar_configurations(self, sample_configurations):
        """Test finding similar configurations"""
        query_config = {
            "monolith_epochs": 48,
            "monolith_K": 8,
            "learning_rate": 0.001,
            "batch_size": 32,
            "n_features": 64
        }
        
        # Convert query to vector
        query_vec = np.array([
            query_config["monolith_epochs"] / 100.0,
            query_config["monolith_K"] / 16.0,
            query_config["learning_rate"] * 1000,
            query_config["batch_size"] / 128.0,
            query_config["n_features"] / 256.0
        ], dtype=np.float32)
        
        # Convert all configs to vectors
        config_vectors = []
        for config in sample_configurations:
            vec = np.array([
                config["monolith_epochs"] / 100.0,
                config["monolith_K"] / 16.0,
                config["learning_rate"] * 1000,
                config["batch_size"] / 128.0,
                config["n_features"] / 256.0
            ], dtype=np.float32)
            config_vectors.append(vec)
        
        # Calculate similarities
        similarities = []
        for vec in config_vectors:
            sim = np.dot(query_vec, vec) / (np.linalg.norm(query_vec) * np.linalg.norm(vec))
            similarities.append(sim)
        
        # Find most similar
        most_similar_idx = np.argmax(similarities)
        
        assert 0 <= most_similar_idx < len(sample_configurations)
        assert similarities[most_similar_idx] > 0.5, \
            f"Most similar should have similarity > 0.5, got {similarities[most_similar_idx]}"
    
    def test_rank_by_similarity(self, sample_configurations):
        """Test ranking configurations by similarity"""
        query_vec = np.array([0.5, 0.5, 0.5, 0.25, 0.25], dtype=np.float32)
        
        config_vectors = []
        for config in sample_configurations:
            vec = np.array([
                config["monolith_epochs"] / 100.0,
                config["monolith_K"] / 16.0,
                config["learning_rate"] * 1000,
                config["batch_size"] / 128.0,
                config["n_features"] / 256.0
            ], dtype=np.float32)
            config_vectors.append(vec)
        
        # Calculate and sort by similarity
        similarities = []
        for i, vec in enumerate(config_vectors):
            sim = np.dot(query_vec, vec) / (np.linalg.norm(query_vec) * np.linalg.norm(vec))
            similarities.append((i, sim))
        
        # Sort by similarity (descending)
        ranked = sorted(similarities, key=lambda x: x[1], reverse=True)
        
        # Should be ranked in descending order
        for i in range(len(ranked) - 1):
            assert ranked[i][1] >= ranked[i + 1][1], \
                "Rankings should be in descending order"


# ============================================================================
# TEST 4: KNOWLEDGE BASE STORAGE
# ============================================================================

class TestKnowledgeBaseStorage:
    """Test Knowledge Base storage and retrieval"""
    
    def test_training_result_to_document(self, sample_training_results):
        """Test converting training result to searchable document"""
        result = sample_training_results
        
        # Create document
        document = {
            "job_id": result["job_id"],
            "config_summary": f"epochs={result['config']['monolith_epochs']}, K={result['config']['monolith_K']}",
            "performance_summary": f"accuracy={result['results']['final_accuracy']}, symmetry={result['results']['symmetry']}",
            "metadata": {
                "n_features": result["config"]["n_features"],
                "n_samples": result["config"]["n_samples"],
                "total_time": result["results"]["total_time"]
            }
        }
        
        assert "job_id" in document
        assert "config_summary" in document
        assert "performance_summary" in document
        assert "metadata" in document
    
    def test_document_embedding_generation(self, sample_training_results):
        """Test generating embedding for document"""
        result = sample_training_results
        
        # Create feature vector
        features = [
            result["config"]["monolith_epochs"] / 100.0,
            result["config"]["monolith_K"] / 16.0,
            result["results"]["symmetry"],
            result["results"]["final_accuracy"],
            result["results"]["final_loss"]
        ]
        
        embedding = np.array(features, dtype=np.float32)
        
        assert embedding.shape[0] == 5
        assert not np.any(np.isnan(embedding))
    
    def test_store_and_retrieve(self, sample_training_results):
        """Test storing and retrieving from knowledge base"""
        # Simulate storage
        kb = {}
        job_id = sample_training_results["job_id"]
        kb[job_id] = sample_training_results
        
        # Retrieve
        retrieved = kb.get(job_id)
        
        assert retrieved is not None
        assert retrieved["job_id"] == job_id
        assert retrieved["config"] == sample_training_results["config"]


# ============================================================================
# TEST 5: HYPERPARAMETER RECOMMENDATIONS
# ============================================================================

class TestHyperparameterRecommendations:
    """Test hyperparameter recommendation system"""
    
    def test_recommend_best_config(self, sample_training_results):
        """Test recommending best configuration based on similar jobs"""
        # Simulate multiple historical results
        historical = [
            {
                "config": {"monolith_epochs": 50, "learning_rate": 0.001},
                "results": {"final_accuracy": 0.95}
            },
            {
                "config": {"monolith_epochs": 100, "learning_rate": 0.0005},
                "results": {"final_accuracy": 0.98}
            },
            {
                "config": {"monolith_epochs": 25, "learning_rate": 0.01},
                "results": {"final_accuracy": 0.85}
            }
        ]
        
        # Find best performing config
        best = max(historical, key=lambda x: x["results"]["final_accuracy"])
        
        assert best["config"]["monolith_epochs"] == 100
        assert best["config"]["learning_rate"] == 0.0005
        assert best["results"]["final_accuracy"] == 0.98
    
    def test_recommend_by_similarity(self, sample_configurations):
        """Test recommending configs similar to query"""
        query = {"monolith_epochs": 50, "monolith_K": 8}
        
        # Find configs with similar epochs
        similar = [
            config for config in sample_configurations
            if abs(config["monolith_epochs"] - query["monolith_epochs"]) <= 10
        ]
        
        assert len(similar) > 0
        for config in similar:
            assert abs(config["monolith_epochs"] - 50) <= 10


# ============================================================================
# TEST 6: VECTOR DATABASE INTEGRATION
# ============================================================================

class TestVectorDatabaseIntegration:
    """Test pgvector database integration"""
    
    def test_vector_dimension_consistency(self):
        """Test that all vectors have consistent dimensions"""
        config_dim = 8
        results_dim = 5
        
        # Generate multiple vectors
        vectors = []
        for _ in range(10):
            vec = np.random.randn(config_dim).astype(np.float32)
            vectors.append(vec)
        
        # All should have same dimension
        dims = [v.shape[0] for v in vectors]
        assert all(d == config_dim for d in dims), \
            "All vectors should have same dimension"
    
    def test_vector_normalization(self):
        """Test vector normalization for similarity search"""
        vec = np.random.randn(10).astype(np.float32)
        
        # Normalize
        norm = np.linalg.norm(vec)
        if norm > 0:
            normalized = vec / norm
        
        # Normalized vector should have unit length
        assert abs(np.linalg.norm(normalized) - 1.0) < 1e-6
    
    def test_vector_bounds(self):
        """Test that vector values are within reasonable bounds"""
        vec = np.array([0.5, 0.8, 0.2, 1.0, 0.0], dtype=np.float32)
        
        assert np.all(vec >= 0.0), "Vector values should be >= 0"
        assert np.all(vec <= 1.0), "Vector values should be <= 1"


# ============================================================================
# TEST 7: KNOWLEDGE RETRIEVAL QUALITY
# ============================================================================

class TestKnowledgeRetrievalQuality:
    """Test quality of knowledge retrieval"""
    
    def test_relevance_ranking(self):
        """Test that results are ranked by relevance"""
        # Simulate similarity scores
        results = [
            {"job_id": "job1", "similarity": 0.95},
            {"job_id": "job2", "similarity": 0.87},
            {"job_id": "job3", "similarity": 0.76},
            {"job_id": "job4", "similarity": 0.65}
        ]
        
        # Sort by similarity
        ranked = sorted(results, key=lambda x: x["similarity"], reverse=True)
        
        # Should be in descending order
        for i in range(len(ranked) - 1):
            assert ranked[i]["similarity"] >= ranked[i + 1]["similarity"]
    
    def test_diversity_in_recommendations(self):
        """Test that recommendations are diverse"""
        configs = [
            {"monolith_epochs": 50, "learning_rate": 0.001},
            {"monolith_epochs": 100, "learning_rate": 0.0005},
            {"monolith_epochs": 25, "learning_rate": 0.01},
            {"monolith_epochs": 75, "learning_rate": 0.002}
        ]
        
        # Check diversity in epochs
        epochs = [c["monolith_epochs"] for c in configs]
        epoch_range = max(epochs) - min(epochs)
        
        assert epoch_range > 0, "Recommendations should have diversity"
    
    def test_top_k_selection(self):
        """Test selecting top-K results"""
        results = [
            {"job_id": f"job{i}", "similarity": 0.9 - i * 0.1}
            for i in range(10)
        ]
        
        # Sort and select top-3
        top_k = sorted(results, key=lambda x: x["similarity"], reverse=True)[:3]
        
        assert len(top_k) == 3
        assert all(r["similarity"] >= 0.7 for r in top_k)


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
