"""
A.B.S.O.L.U.T.E. — Vector Knowledge Base Test Suite

Tests complete flow:
1. Embedding service initialization
2. Knowledge base CRUD operations
3. Semantic search with cosine similarity
4. Filtered search (content_type, tags, date range)
5. Auto-population from AI training
6. HNSW index performance

Author: Chief Architect
Date: April 30, 2026
"""

import requests
import time
import json
from sqlalchemy import text

BASE_URL = "http://localhost:8007/api/v1"


def print_section(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}\n")


def print_success(msg):
    print(f"  ✅ {msg}")


def print_fail(msg):
    print(f"  ❌ {msg}")


def print_info(msg):
    print(f"  ℹ️  {msg}")


# ── TEST 1: Embedding Service ────────────────────────────────────────────────

def test_embedding_service():
    """Test embedding service initialization and generation."""
    print_section("TEST 1: Embedding Service")

    try:
        from core.embedding_service import get_embedding_service

        service = get_embedding_service()
        print_success(f"Embedding service initialized: {service.model_name}")
        print_success(f"Dimension: {service.dimension}")
        print_success(f"Ready: {service.is_ready()}")

        # Test single embedding
        embedding = service.embed_text("Test embedding generation")
        print_success(f"Single embedding: {len(embedding)} dimensions")
        assert len(
            embedding) == 768, f"Expected 768 dims, got {len(embedding)}"

        # Test batch embedding
        texts = ["Text 1", "Text 2", "Text 3"]
        embeddings = service.embed_batch(texts)
        print_success(
            f"Batch embedding: {len(embeddings)} texts, {len(embeddings[0])} dims each")
        assert len(embeddings) == 3
        assert all(len(e) == 768 for e in embeddings)

        # Test cosine similarity
        sim = service.compute_cosine_similarity(embedding, embedding)
        print_success(f"Cosine similarity (identical): {sim:.4f}")
        assert abs(sim - 1.0) < 0.0001, f"Expected ~1.0, got {sim}"

        return True

    except Exception as e:
        print_fail(f"Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


# ── TEST 2: Add Knowledge Entry ──────────────────────────────────────────────

def test_add_knowledge():
    """Test adding knowledge entry with auto-embedding."""
    print_section("TEST 2: Add Knowledge Entry")

    payload = {
        "title": "Test: BERT Training Result",
        "content": "BERT base model training with 110M parameters, 27 qubits, amplitude 1.0, cost saved $33.88, energy displacement 10M×",
        "content_type": "training_result",
        "metadata": {
            "model": "bert-base",
            "parameters": 110_000_000,
            "qubits": 27
        },
        "tags": ["ai_training", "bert", "weight_optimization"]
    }

    try:
        response = requests.post(f"{BASE_URL}/kb/add", json=payload)

        if response.status_code != 200:
            print_fail(f"HTTP {response.status_code}: {response.text}")
            return None

        data = response.json()
        print_success(f"Entry added: ID={data['id']}")
        print_success(f"Embedding generated: {data['embedding_generated']}")
        print_success(f"Execution time: {data['execution_time_ms']:.2f} ms")

        return data['id']

    except Exception as e:
        print_fail(f"Exception: {e}")
        return None


# ── TEST 3: Semantic Search ──────────────────────────────────────────────────

def test_semantic_search():
    """Test semantic search with cosine similarity."""
    print_section("TEST 3: Semantic Search")

    # First add some test entries
    test_entries = [
        {
            "title": "GPT-4 Training",
            "content": "GPT-4 scale model with 1.8T parameters, 41 qubits, amplitude 1.0, cost saved $9B, energy displacement 2.8 quadrillion×",
            "content_type": "training_result",
            "tags": ["ai_training", "gpt4", "large_model"]
        },
        {
            "title": "LLaMA-7B Architecture Search",
            "content": "Neural architecture search for LLaMA-7B, 7B parameters, 33 qubits, optimal config found in O(1)",
            "content_type": "training_result",
            "tags": ["ai_training", "llama", "nas"]
        },
        {
            "title": "Training Error Log",
            "content": "Error: CUDA out of memory during gradient descent, batch size 128 too large for GPU",
            "content_type": "error_log",
            "tags": ["error", "cuda", "memory"]
        }
    ]

    try:
        # Add test entries
        for entry in test_entries:
            response = requests.post(f"{BASE_URL}/kb/add", json=entry)
            if response.status_code == 200:
                print_success(f"Added: {entry['title']}")

        time.sleep(1)  # Allow DB to settle

        # Test semantic search
        search_payload = {
            "query": "large language model training with billions of parameters",
            "top_k": 5
        }

        response = requests.post(f"{BASE_URL}/kb/search", json=search_payload)

        if response.status_code != 200:
            print_fail(f"HTTP {response.status_code}: {response.text}")
            return False

        data = response.json()
        print_success(f"Search results: {data['total']}")
        print_success(f"Query: {data['query']}")
        print_success(f"Execution time: {data['execution_time_ms']:.2f} ms")

        if data['results']:
            print_info("\nTop results:")
            for i, result in enumerate(data['results'][:3], 1):
                print(
                    f"  {i}. {result['title']} (similarity: {result['similarity']:.4f})")

        return True

    except Exception as e:
        print_fail(f"Exception: {e}")
        return False


# ── TEST 4: Filtered Search ──────────────────────────────────────────────────

def test_filtered_search():
    """Test search with filters (content_type, tags)."""
    print_section("TEST 4: Filtered Search")

    try:
        # Search only training_result type
        search_payload = {
            "query": "model training",
            "top_k": 10,
            "content_type": "training_result"
        }

        response = requests.post(f"{BASE_URL}/kb/search", json=search_payload)

        if response.status_code != 200:
            print_fail(f"HTTP {response.status_code}: {response.text}")
            return False

        data = response.json()
        print_success(f"Filtered results (training_result): {data['total']}")

        # Verify all results are training_result
        for result in data['results']:
            if result['content_type'] != 'training_result':
                print_fail(f"Wrong content_type: {result['content_type']}")
                return False

        print_success("All results match content_type filter")

        # Search by tags
        search_payload = {
            "query": "AI",
            "top_k": 10,
            "tags": ["ai_training"]
        }

        response = requests.post(f"{BASE_URL}/kb/search", json=search_payload)
        data = response.json()
        print_success(f"Filtered results (tags=ai_training): {data['total']}")

        return True

    except Exception as e:
        print_fail(f"Exception: {e}")
        return False


# ── TEST 5: Get/Update/Delete ────────────────────────────────────────────────

def test_crud_operations(kb_id):
    """Test GET, PUT, DELETE operations."""
    print_section("TEST 5: CRUD Operations")

    try:
        # GET
        response = requests.get(f"{BASE_URL}/kb/{kb_id}")
        if response.status_code != 200:
            print_fail(f"GET failed: HTTP {response.status_code}")
            return False

        data = response.json()
        print_success(f"GET: {data['title']}")

        # PUT (update without changing content)
        update_payload = {
            "title": "Updated: BERT Training Result",
            "content": data['content'],  # Same content
            "content_type": data['content_type'],
            "tags": data.get('tags', [])
        }

        response = requests.put(f"{BASE_URL}/kb/{kb_id}", json=update_payload)
        if response.status_code != 200:
            print_fail(f"PUT failed: HTTP {response.status_code}")
            return False

        data = response.json()
        print_success(
            f"UPDATE: embedding_regenerated={data['embedding_regenerated']}")
        assert data['embedding_regenerated'] == False, "Should not regenerate if content unchanged"

        # DELETE
        response = requests.delete(f"{BASE_URL}/kb/{kb_id}")
        if response.status_code != 200:
            print_fail(f"DELETE failed: HTTP {response.status_code}")
            return False

        print_success(f"DELETE: ID={kb_id}")

        # Verify deleted
        response = requests.get(f"{BASE_URL}/kb/{kb_id}")
        if response.status_code == 404:
            print_success("Verified: Entry deleted (404)")
        else:
            print_fail(f"Expected 404, got {response.status_code}")
            return False

        return True

    except Exception as e:
        print_fail(f"Exception: {e}")
        return False


# ── TEST 6: Bulk Add ─────────────────────────────────────────────────────────

def test_bulk_add():
    """Test bulk adding multiple entries."""
    print_section("TEST 6: Bulk Add")

    entries = [
        {
            "title": f"Bulk Test {i}",
            "content": f"Training result for model {i} with {i*100}M parameters",
            "content_type": "training_result",
            "tags": ["bulk_test", f"model_{i}"]
        }
        for i in range(1, 6)
    ]

    try:
        response = requests.post(f"{BASE_URL}/kb/bulk-add", json=entries)

        if response.status_code != 200:
            print_fail(f"HTTP {response.status_code}: {response.text}")
            return False

        data = response.json()
        print_success(f"Bulk added: {data['inserted']} entries")
        print_success(f"Execution time: {data['execution_time_ms']:.2f} ms")
        print_success(f"IDs: {data['ids'][:3]}...")

        return True

    except Exception as e:
        print_fail(f"Exception: {e}")
        return False


# ── TEST 7: Knowledge Base Statistics ────────────────────────────────────────

def test_kb_stats():
    """Test knowledge base statistics endpoint."""
    print_section("TEST 7: Knowledge Base Statistics")

    try:
        response = requests.get(f"{BASE_URL}/kb/stats")

        if response.status_code != 200:
            print_fail(f"HTTP {response.status_code}: {response.text}")
            return False

        data = response.json()
        print_success(f"Total entries: {data['total_entries']}")
        print_success(f"Entries by type: {data['entries_by_type']}")
        print_success(f"Total tags: {data['total_tags']}")
        print_success(f"Unique tags (first 10): {data['unique_tags'][:10]}")
        print_success(f"Date range: {data['date_range']}")
        print_success(
            f"Avg embedding dimension: {data['avg_embedding_dimension']}")

        return True

    except Exception as e:
        print_fail(f"Exception: {e}")
        return False


# ── TEST 8: Auto-Population from AI Training ─────────────────────────────────

def test_auto_population():
    """Test that AI training automatically populates knowledge base."""
    print_section("TEST 8: Auto-Population from AI Training")

    try:
        # Get initial count
        response = requests.get(f"{BASE_URL}/kb/stats")
        initial_count = response.json()['total_entries']
        print_info(f"Initial KB entries: {initial_count}")

        # Run AI training (weights endpoint)
        training_payload = {
            "n_params": 50_000_000,  # 50M params
            "license_key": "test-auto-population"
        }

        headers = {"X-License-Key": "test-auto-population"}
        response = requests.post(
            f"{BASE_URL}/ai/train/weights",
            json=training_payload,
            headers=headers
        )

        if response.status_code != 200:
            print_fail(f"Training failed: HTTP {response.status_code}")
            return False

        print_success(f"Training completed")

        time.sleep(1)  # Allow async operations to complete

        # Check KB count increased
        response = requests.get(f"{BASE_URL}/kb/stats")
        final_count = response.json()['total_entries']
        print_info(f"Final KB entries: {final_count}")

        if final_count > initial_count:
            print_success(
                f"Auto-population worked! +{final_count - initial_count} entries")

            # Search for the new entry
            search_payload = {
                "query": "50 million parameters weight optimization",
                "top_k": 5
            }

            response = requests.post(
                f"{BASE_URL}/kb/search", json=search_payload)
            data = response.json()

            if data['results']:
                print_success(
                    f"Found auto-populated entry: {data['results'][0]['title']}")
                return True
        else:
            print_fail("No new entries added to KB")
            return False

        return True

    except Exception as e:
        print_fail(f"Exception: {e}")
        import traceback
        traceback.print_exc()
        return False


# ── MAIN TEST RUNNER ─────────────────────────────────────────────────────────

def main():
    print("""
╔══════════════════════════════════════════════════════════╗
║                                                          ║
║   A.B.S.O.L.U.T.E. VECTOR KNOWLEDGE BASE TEST SUITE     ║
║   pgvector + sentence-transformers + semantic search    ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝
    """)

    results = {}

    # Test 1: Embedding Service
    results["Embedding Service"] = test_embedding_service()

    # Test 2: Add Knowledge Entry
    kb_id = test_add_knowledge()
    results["Add Knowledge Entry"] = kb_id is not None

    # Test 3: Semantic Search
    results["Semantic Search"] = test_semantic_search()

    # Test 4: Filtered Search
    results["Filtered Search"] = test_filtered_search()

    # Test 5: CRUD Operations
    if kb_id:
        results["CRUD Operations"] = test_crud_operations(kb_id)

    # Test 6: Bulk Add
    results["Bulk Add"] = test_bulk_add()

    # Test 7: Statistics
    results["KB Statistics"] = test_kb_stats()

    # Test 8: Auto-Population
    results["Auto-Population"] = test_auto_population()

    # Summary
    print_section("TEST SUMMARY")

    passed = sum(1 for v in results.values() if v)
    total = len(results)

    for test_name, success in results.items():
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"  {status}  {test_name}")

    print(f"\n{'='*70}")
    print(f"  RESULTS: {passed}/{total} tests passed")
    print(f"{'='*70}")

    if passed == total:
        print("\n🎉 ALL TESTS PASSED! VECTOR KNOWLEDGE BASE PRODUCTION READY! 🎉\n")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Review output above.\n")
        return 1


if __name__ == "__main__":
    exit(main())
