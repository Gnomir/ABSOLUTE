"""
A.B.S.O.L.U.T.E. — Embedding Service for Vector Knowledge Base

Provides semantic embedding generation using sentence-transformers.
Singleton pattern ensures model is loaded once and reused across requests.

Model: all-mpnet-base-v2 (768 dimensions, 80MB, CPU-optimized)
  - Fast inference: ~50ms per text on CPU
  - Excellent semantic search quality
  - No GPU required

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Date: April 30, 2026
"""

import logging
import threading
from typing import List, Optional

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Singleton service for generating text embeddings using sentence-transformers.

    Thread-safe lazy initialization ensures model loads only once.
    All-mpnet-base-v2 provides optimal balance of quality, speed, and size.
    """

    _instance = None
    _model = None
    # RLock, not Lock: get_instance() acquires this lock and then calls
    # cls() -> __init__(), which acquires it again on the SAME thread.
    # A plain threading.Lock() is non-reentrant, so that second acquire
    # deadlocks forever on every first call -- confirmed live 2026-08-11
    # (embed_text() hung 300s+ inside a fixed Docker container even with
    # the model fully cached locally; raw SentenceTransformer() calls
    # outside this class completed in under a second).
    _lock = threading.RLock()
    _initialized = False

    @classmethod
    def get_instance(cls) -> 'EmbeddingService':
        """Get or create singleton instance (thread-safe)."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def __init__(self):
        """Initialize sentence-transformers model (lazy loading)."""
        # Double-checked locking in __init__ to prevent re-initialization
        if EmbeddingService._initialized:
            return

        with EmbeddingService._lock:
            if EmbeddingService._initialized:
                return

            try:
                logger.info(
                    "Loading sentence-transformers model: all-mpnet-base-v2...")
                from sentence_transformers import SentenceTransformer

                # all-mpnet-base-v2: 768 dims, 80MB, excellent quality
                self.model_name = "sentence-transformers/all-mpnet-base-v2"
                self.model = SentenceTransformer(self.model_name)
                self.dimension = 768

                # Warm up model with dummy inference
                _ = self.model.encode("warmup", convert_to_numpy=True)

                EmbeddingService._model = self.model
                EmbeddingService._initialized = True

                logger.info(
                    f"EmbeddingService initialized: {self.model_name}, "
                    f"{self.dimension} dimensions, ready for inference"
                )
            except Exception as e:
                logger.error(f"Failed to initialize EmbeddingService: {e}")
                raise

    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding for single text.

        Args:
            text: Input text to embed

        Returns:
            List of 768 floats representing semantic embedding
        """
        if not EmbeddingService._initialized:
            raise RuntimeError("EmbeddingService not initialized")

        try:
            embedding = self.model.encode(text, convert_to_numpy=True)
            return embedding.tolist()
        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            raise

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts (batch processing).

        Args:
            texts: List of input texts to embed

        Returns:
            List of embeddings, each with 768 floats
        """
        if not EmbeddingService._initialized:
            raise RuntimeError("EmbeddingService not initialized")

        try:
            # Batch encoding is more efficient than individual calls
            embeddings = self.model.encode(
                texts,
                convert_to_numpy=True,
                batch_size=32,  # Optimal batch size for CPU
                show_progress_bar=False
            )
            return embeddings.tolist()
        except Exception as e:
            logger.error(f"Failed to generate batch embeddings: {e}")
            raise

    def is_ready(self) -> bool:
        """Check if embedding service is initialized and ready."""
        return EmbeddingService._initialized

    @staticmethod
    def compute_cosine_similarity(embedding1: List[float], embedding2: List[float]) -> float:
        """
        Compute cosine similarity between two embeddings.

        Args:
            embedding1: First embedding vector
            embedding2: Second embedding vector

        Returns:
            Cosine similarity score (0.0 to 1.0)
        """
        import math

        if len(embedding1) != len(embedding2):
            raise ValueError(
                f"Embedding dimensions mismatch: {len(embedding1)} vs {len(embedding2)}")

        # Dot product
        dot_product = sum(a * b for a, b in zip(embedding1, embedding2))

        # Magnitudes
        magnitude1 = math.sqrt(sum(a * a for a in embedding1))
        magnitude2 = math.sqrt(sum(b * b for b in embedding2))

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)


# Module-level convenience function
def get_embedding_service() -> EmbeddingService:
    """Get embedding service singleton instance."""
    return EmbeddingService.get_instance()
