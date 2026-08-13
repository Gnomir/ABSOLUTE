# -*- coding: utf-8 -*-
"""Tests for core/embedding_service.py's singleton locking.

2026-08-11: get_instance() acquires EmbeddingService._lock, then calls
cls() -> __init__(), which acquires the SAME lock again on the SAME
thread before the model is loaded. With a plain threading.Lock() (non-
reentrant), that second acquire deadlocks forever on every single first
call -- confirmed live: embed_text() hung 300s+ inside a fixed Docker
container even with the model already cached locally, while a raw
SentenceTransformer() call outside this class completed in under a
second. Fixed by switching to threading.RLock(), which the same thread
can re-acquire without blocking.

SentenceTransformer itself is mocked out (no model download / no
network dependency) -- these tests are about the locking structure, not
embedding quality.
"""
import sys
import threading
import types
from unittest import mock

import pytest


@pytest.fixture(autouse=True)
def _reset_singleton():
    """EmbeddingService is a process-wide singleton via class attributes --
    reset them around every test so tests don't leak state into each other."""
    import core.embedding_service as mod
    mod.EmbeddingService._instance = None
    mod.EmbeddingService._model = None
    mod.EmbeddingService._initialized = False
    yield
    mod.EmbeddingService._instance = None
    mod.EmbeddingService._model = None
    mod.EmbeddingService._initialized = False


@pytest.fixture
def mocked_sentence_transformer():
    """Stub sentence_transformers.SentenceTransformer so __init__ never
    tries to download or load a real model."""
    fake_model = mock.MagicMock()
    fake_model.encode.return_value = mock.MagicMock(
        tolist=lambda: [0.0] * 768
    )
    fake_module = types.ModuleType("sentence_transformers")
    fake_module.SentenceTransformer = mock.MagicMock(return_value=fake_model)
    with mock.patch.dict(sys.modules, {"sentence_transformers": fake_module}):
        yield fake_module.SentenceTransformer


class TestSingletonLockIsReentrant:
    """The actual bug: get_instance() -> _lock.acquire() -> cls() ->
    __init__() -> _lock.acquire() again, same thread. A non-reentrant
    Lock deadlocks here unconditionally, not just under contention."""

    def test_uses_rlock_not_plain_lock(self):
        import core.embedding_service as mod
        assert isinstance(mod.EmbeddingService._lock, type(threading.RLock())), (
            "EmbeddingService._lock must be an RLock -- get_instance() and "
            "__init__() both acquire it on the same call stack, on the same "
            "thread; a plain Lock() self-deadlocks on every first call"
        )

    def test_get_instance_completes_without_hanging(self, mocked_sentence_transformer):
        """Reproduces the exact reported symptom: first call to
        get_instance() must return promptly. Run in a background thread
        with a generous timeout so a regression back to a plain Lock
        fails the test instead of hanging the whole suite forever."""
        import core.embedding_service as mod

        result = {}

        def call():
            result["instance"] = mod.EmbeddingService.get_instance()

        t = threading.Thread(target=call, daemon=True)
        t.start()
        t.join(timeout=10.0)

        assert not t.is_alive(), (
            "get_instance() did not return within 10s -- this is exactly "
            "the double-acquire self-deadlock this test exists to catch"
        )
        assert "instance" in result
        assert result["instance"] is mod.EmbeddingService._instance

    def test_get_instance_is_a_true_singleton(self, mocked_sentence_transformer):
        import core.embedding_service as mod
        first = mod.EmbeddingService.get_instance()
        second = mod.EmbeddingService.get_instance()
        assert first is second
        assert mocked_sentence_transformer.call_count == 1

    def test_concurrent_first_calls_all_get_the_same_instance(self, mocked_sentence_transformer):
        """The other half of what this lock protects: concurrent
        first-time callers must not each construct their own model."""
        import core.embedding_service as mod

        instances = []
        lock = threading.Lock()

        def call():
            inst = mod.EmbeddingService.get_instance()
            with lock:
                instances.append(inst)

        threads = [threading.Thread(target=call) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10.0)

        assert all(not t.is_alive() for t in threads)
        assert len(instances) == 8
        assert len(set(id(i) for i in instances)) == 1
        assert mocked_sentence_transformer.call_count == 1


class TestEmbedTextAfterInit:

    def test_embed_text_returns_768_floats(self, mocked_sentence_transformer):
        import core.embedding_service as mod
        svc = mod.EmbeddingService.get_instance()
        emb = svc.embed_text("some lab query")
        assert len(emb) == 768

    def test_embed_text_before_init_raises(self):
        import core.embedding_service as mod
        svc = mod.EmbeddingService.__new__(mod.EmbeddingService)
        with pytest.raises(RuntimeError):
            svc.embed_text("x")
