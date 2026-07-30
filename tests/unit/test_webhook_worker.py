"""Tests for webhook_queue + webhook_worker — no network, no external deps."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent.parent))


# ---------------------------------------------------------------------------
# TestWebhookQueue
# ---------------------------------------------------------------------------

class TestWebhookQueue(unittest.TestCase):

    def _cleanup_db(self, path: str) -> None:
        for ext in ("", "-shm", "-wal"):
            p = path + ext
            if os.path.exists(p):
                try:
                    os.unlink(p)
                except OSError:
                    pass

    def _make_queue(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        from api.utils.webhook_queue import WebhookQueue
        q = WebhookQueue(db_path=tmp.name)
        self.addCleanup(self._cleanup_db, tmp.name)
        return q

    def test_enqueue_returns_id(self):
        q = self._make_queue()
        eid = q.enqueue("key.created", "dk_abc", {"name": "test"}, "https://example.com/hook")
        self.assertIsInstance(eid, int)
        self.assertGreater(eid, 0)

    def test_enqueue_appears_in_pending(self):
        q = self._make_queue()
        q.enqueue("key.created", "dk_abc", {"x": 1}, "https://example.com/hook")
        pending = q.get_pending()
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["event_type"], "key.created")

    def test_multiple_events_in_pending(self):
        q = self._make_queue()
        q.enqueue("a", "k1", {}, "https://h1.example.com/")
        q.enqueue("b", "k2", {}, "https://h2.example.com/")
        q.enqueue("c", "k3", {}, "https://h3.example.com/")
        self.assertEqual(len(q.get_pending()), 3)

    def test_mark_delivered_removes_from_pending(self):
        q = self._make_queue()
        eid = q.enqueue("x", "k", {}, "https://example.com/")
        q.mark_delivered(eid)
        self.assertEqual(len(q.get_pending()), 0)

    def test_mark_failed_removes_from_pending(self):
        q = self._make_queue()
        eid = q.enqueue("x", "k", {}, "https://example.com/")
        q.mark_failed(eid, "timeout")
        self.assertEqual(len(q.get_pending()), 0)

    def test_schedule_retry_keeps_pending_after_delay(self):
        q = self._make_queue()
        eid = q.enqueue("x", "k", {}, "https://example.com/")
        # Schedule retry 1 hour from now — should NOT appear in pending
        q.schedule_retry(eid, delay_seconds=3600)
        pending = q.get_pending()
        # Incremented retry_count means it won't be scheduled immediately
        self.assertEqual(len(pending), 0)

    def test_schedule_retry_zero_delay_reappears(self):
        q = self._make_queue()
        eid = q.enqueue("x", "k", {}, "https://example.com/")
        q.schedule_retry(eid, delay_seconds=0)
        # retry_count=1, next_retry_at=now → should reappear
        pending = q.get_pending()
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["retry_count"], 1)

    def test_stats_initial_all_zero(self):
        q = self._make_queue()
        s = q.stats()
        self.assertEqual(s["pending"], 0)
        self.assertEqual(s["delivered"], 0)
        self.assertEqual(s["failed"], 0)

    def test_stats_after_operations(self):
        q = self._make_queue()
        e1 = q.enqueue("a", "k1", {}, "https://a.example.com/")
        e2 = q.enqueue("b", "k2", {}, "https://b.example.com/")
        e3 = q.enqueue("c", "k3", {}, "https://c.example.com/")
        q.mark_delivered(e1)
        q.mark_failed(e3, "err")
        s = q.stats()
        self.assertEqual(s["pending"], 1)
        self.assertEqual(s["delivered"], 1)
        self.assertEqual(s["failed"], 1)

    def test_payload_stored_as_json(self):
        q = self._make_queue()
        payload = {"event": "test", "value": 42, "flag": True}
        eid = q.enqueue("test.event", "k", payload, "https://example.com/")
        events = q.all_events()
        stored = json.loads(events[0]["payload"])
        self.assertEqual(stored, payload)

    def test_webhook_secret_stored(self):
        q = self._make_queue()
        q.enqueue("x", "k", {}, "https://example.com/", webhook_secret="secret123")
        events = q.all_events()
        self.assertEqual(events[0]["webhook_secret"], "secret123")

    def test_max_retries_not_in_pending(self):
        q = self._make_queue()
        eid = q.enqueue("x", "k", {}, "https://example.com/")
        # Exhaust retries
        for _ in range(3):
            q.schedule_retry(eid, delay_seconds=0)
        # retry_count = 3 = MAX_RETRIES, should not appear
        pending = q.get_pending()
        self.assertEqual(len(pending), 0)


# ---------------------------------------------------------------------------
# TestWebhookSigning
# ---------------------------------------------------------------------------

class TestWebhookSigning(unittest.TestCase):

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).parent.parent.parent))

    def test_sign_payload_returns_hex(self):
        from api.workers.webhook_worker import sign_payload
        sig = sign_payload(b'{"event":"test"}', "my-secret")
        self.assertIsInstance(sig, str)
        self.assertEqual(len(sig), 64)

    def test_sign_payload_matches_hmac_stdlib(self):
        from api.workers.webhook_worker import sign_payload
        payload = b'{"event":"key.created"}'
        secret = "super-secret"
        expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        self.assertEqual(sign_payload(payload, secret), expected)

    def test_sign_payload_different_secrets_differ(self):
        from api.workers.webhook_worker import sign_payload
        payload = b'{"test": 1}'
        self.assertNotEqual(
            sign_payload(payload, "secret-a"),
            sign_payload(payload, "secret-b"),
        )

    def test_build_headers_with_secret(self):
        from api.workers.webhook_worker import build_headers
        headers = build_headers("key.created", 42, b'{"x":1}', "mysecret")
        self.assertIn("X-AQOE-Signature", headers)
        self.assertTrue(headers["X-AQOE-Signature"].startswith("sha256="))
        self.assertEqual(headers["X-AQOE-Event"], "key.created")
        self.assertEqual(headers["X-AQOE-Delivery"], "42")

    def test_build_headers_without_secret(self):
        from api.workers.webhook_worker import build_headers
        headers = build_headers("key.created", 42, b'{"x":1}', None)
        self.assertNotIn("X-AQOE-Signature", headers)
        self.assertIn("X-AQOE-Event", headers)


# ---------------------------------------------------------------------------
# TestWebhookDelivery
# ---------------------------------------------------------------------------

class TestWebhookDelivery(unittest.TestCase):

    def _make_event(self, **kwargs):
        base = {
            "id": 1,
            "event_type": "key.created",
            "key_id": "dk_abc123",
            "webhook_url": "https://example.com/hook",
            "webhook_secret": "secret",
            "payload": json.dumps({"name": "test"}),
            "retry_count": 0,
            "created_at": "2026-06-02T10:00:00+00:00",
        }
        base.update(kwargs)
        return base

    def test_deliver_success_returns_true(self):
        from api.workers.webhook_worker import deliver_event
        import urllib.request

        mock_resp = MagicMock()
        mock_resp.getcode.return_value = 200
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)

        with patch("urllib.request.urlopen", return_value=mock_resp):
            result = deliver_event(self._make_event())
        self.assertTrue(result)

    def test_deliver_http_error_returns_false(self):
        from api.workers.webhook_worker import deliver_event
        import urllib.error

        err = urllib.error.HTTPError(
            url="https://example.com/hook",
            code=500,
            msg="Server Error",
            hdrs=MagicMock(),
            fp=None,
        )
        with patch("urllib.request.urlopen", side_effect=err):
            result = deliver_event(self._make_event())
        self.assertFalse(result)

    def test_deliver_connection_error_returns_false(self):
        from api.workers.webhook_worker import deliver_event
        import urllib.error

        err = urllib.error.URLError("connection refused")
        with patch("urllib.request.urlopen", side_effect=err):
            result = deliver_event(self._make_event())
        self.assertFalse(result)

    def test_deliver_sends_signature_header(self):
        from api.workers.webhook_worker import deliver_event
        import urllib.request

        mock_resp = MagicMock()
        mock_resp.getcode.return_value = 200
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)

        captured_reqs = []

        def fake_urlopen(req, timeout=None):
            captured_reqs.append(req)
            return mock_resp

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            deliver_event(self._make_event(webhook_secret="my-secret"))

        self.assertEqual(len(captured_reqs), 1)
        sig = captured_reqs[0].get_header("X-aqoe-signature")
        self.assertIsNotNone(sig)
        self.assertTrue(sig.startswith("sha256="))

    def test_deliver_201_returns_true(self):
        from api.workers.webhook_worker import deliver_event

        mock_resp = MagicMock()
        mock_resp.getcode.return_value = 201
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)

        with patch("urllib.request.urlopen", return_value=mock_resp):
            result = deliver_event(self._make_event())
        self.assertTrue(result)


# ---------------------------------------------------------------------------
# TestWebhookProcessBatch
# ---------------------------------------------------------------------------

class TestWebhookProcessBatch(unittest.TestCase):

    def _cleanup_db(self, path: str) -> None:
        for ext in ("", "-shm", "-wal"):
            p = path + ext
            if os.path.exists(p):
                try:
                    os.unlink(p)
                except OSError:
                    pass

    def _make_queue(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        from api.utils.webhook_queue import WebhookQueue
        q = WebhookQueue(db_path=tmp.name)
        self.addCleanup(self._cleanup_db, tmp.name)
        return q

    def test_process_batch_empty_returns_zero(self):
        from api.workers.webhook_worker import process_batch
        q = self._make_queue()
        n = process_batch(q)
        self.assertEqual(n, 0)

    def test_process_batch_success_marks_delivered(self):
        from api.workers.webhook_worker import process_batch

        q = self._make_queue()
        q.enqueue("test", "k", {}, "https://example.com/")

        mock_resp = MagicMock()
        mock_resp.getcode.return_value = 200
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)

        with patch("urllib.request.urlopen", return_value=mock_resp):
            n = process_batch(q)

        self.assertEqual(n, 1)
        self.assertEqual(q.stats()["delivered"], 1)
        self.assertEqual(q.stats()["pending"], 0)

    def test_process_batch_failure_schedules_retry(self):
        from api.workers.webhook_worker import process_batch
        import urllib.error

        q = self._make_queue()
        q.enqueue("test", "k", {}, "https://example.com/")

        err = urllib.error.URLError("timeout")
        with patch("urllib.request.urlopen", side_effect=err):
            n = process_batch(q)

        self.assertEqual(n, 1)
        # retry_count=1, next_retry_at=30s → not in immediate pending
        stats = q.stats()
        # Still pending (scheduled for retry) — not failed yet
        self.assertEqual(stats["failed"], 0)

    def test_process_batch_max_retries_marks_failed(self):
        from api.workers.webhook_worker import process_batch
        import urllib.error
        from api.utils.webhook_queue import WebhookQueue

        q = self._make_queue()
        eid = q.enqueue("test", "k", {}, "https://example.com/")
        # Exhaust retries (MAX_RETRIES - 1 times via schedule_retry)
        for _ in range(WebhookQueue.MAX_RETRIES - 1):
            q.schedule_retry(eid, delay_seconds=0)

        err = urllib.error.URLError("timeout")
        with patch("urllib.request.urlopen", side_effect=err):
            n = process_batch(q)

        self.assertEqual(n, 1)
        self.assertEqual(q.stats()["failed"], 1)

    def test_run_worker_limited_iterations(self):
        from api.workers.webhook_worker import run_worker

        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        self.addCleanup(self._cleanup_db, tmp.name)

        # Should complete without hanging (no events, 2 iterations)
        run_worker(db_path=tmp.name, poll_interval=0, max_iterations=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
