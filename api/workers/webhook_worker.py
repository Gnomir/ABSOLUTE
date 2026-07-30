"""Webhook delivery worker — pure Python, no Docker, no external deps.

Run as a standalone process:
    python -m api.workers.webhook_worker
    python -m api.workers.webhook_worker --db data/webhooks.db --interval 10

Delivery contract:
  - POST to webhook_url with JSON payload
  - Header: X-AQOE-Signature: sha256=<HMAC-SHA256>
  - Header: X-AQOE-Event: <event_type>
  - Header: X-AQOE-Delivery: <event_id>
  - Retries: 3 attempts with delays [0s, 30s, 300s]
  - Timeout: 10 seconds per attempt
  - Status 2xx = delivered; anything else = retry / fail
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import logging
import time
import urllib.error
import urllib.request
from typing import Any

from api.utils.webhook_queue import WebhookQueue

_LOG = logging.getLogger("webhook_worker")
_DELIVERY_TIMEOUT = 10
_RETRY_DELAYS = (0, 30, 300)  # seconds after 1st, 2nd, 3rd failure


# ---------------------------------------------------------------------------
# Signing
# ---------------------------------------------------------------------------

def sign_payload(payload_bytes: bytes, secret: str) -> str:
    """Return hex HMAC-SHA256 of payload bytes using secret."""
    return hmac.new(secret.encode(), payload_bytes, hashlib.sha256).hexdigest()


def build_headers(
    event_type: str,
    event_id: int,
    payload_bytes: bytes,
    secret: str | None,
) -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "aqoe-webhook/1.0",
        "X-AQOE-Event": event_type,
        "X-AQOE-Delivery": str(event_id),
    }
    if secret:
        sig = sign_payload(payload_bytes, secret)
        headers["X-AQOE-Signature"] = f"sha256={sig}"
    return headers


# ---------------------------------------------------------------------------
# Delivery
# ---------------------------------------------------------------------------

def deliver_event(event: dict[str, Any]) -> bool:
    """Attempt one delivery. Returns True on success (2xx), False otherwise."""
    url = event["webhook_url"]
    payload_str = event["payload"]  # already a JSON string from the DB
    payload_bytes = payload_str.encode()

    # Wrap payload in an envelope for the receiver
    envelope = {
        "id":         event["id"],
        "event":      event["event_type"],
        "key_id":     event["key_id"],
        "created_at": event["created_at"],
        "data":       json.loads(payload_str),
    }
    body = json.dumps(envelope).encode()

    headers = build_headers(
        event["event_type"],
        event["id"],
        body,
        event.get("webhook_secret"),
    )

    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=_DELIVERY_TIMEOUT) as resp:
            status = resp.getcode()
            _LOG.info("Delivered event %d → %s [HTTP %d]", event["id"], url, status)
            return 200 <= status < 300
    except urllib.error.HTTPError as e:
        _LOG.warning("HTTP %d delivering event %d to %s", e.code, event["id"], url)
        return False
    except Exception as e:
        _LOG.warning("Error delivering event %d to %s: %s", event["id"], url, e)
        return False


# ---------------------------------------------------------------------------
# Worker loop
# ---------------------------------------------------------------------------

def process_batch(queue: WebhookQueue) -> int:
    """Process one batch of pending events. Returns number processed."""
    events = queue.get_pending(limit=50)
    if not events:
        return 0

    processed = 0
    for event in events:
        event_id = event["id"]
        retry_count = event.get("retry_count", 0)

        success = deliver_event(event)
        if success:
            queue.mark_delivered(event_id)
        else:
            if retry_count + 1 >= WebhookQueue.MAX_RETRIES:
                queue.mark_failed(event_id, "Max retries exceeded")
                _LOG.error("Event %d permanently failed after %d retries", event_id, WebhookQueue.MAX_RETRIES)
            else:
                delay = _RETRY_DELAYS[min(retry_count, len(_RETRY_DELAYS) - 1)]
                queue.schedule_retry(event_id, delay, error="Delivery failed")
                _LOG.info("Event %d scheduled for retry in %ds", event_id, delay)

        processed += 1

    return processed


def run_worker(
    db_path: str | None = None,
    poll_interval: int = 10,
    max_iterations: int | None = None,
) -> None:
    """Run the delivery worker loop.

    Args:
        db_path:        Path to SQLite DB (default: data/webhooks.db)
        poll_interval:  Seconds between polls (default: 10)
        max_iterations: Stop after N iterations (None = run forever; for testing)
    """
    queue = WebhookQueue(db_path)
    _LOG.info("Webhook worker started — polling every %ds", poll_interval)

    iteration = 0
    while max_iterations is None or iteration < max_iterations:
        try:
            n = process_batch(queue)
            if n > 0:
                stats = queue.stats()
                _LOG.info(
                    "Processed %d events — pending=%d delivered=%d failed=%d",
                    n, stats["pending"], stats["delivered"], stats["failed"],
                )
        except Exception as e:
            _LOG.error("Worker loop error: %s", e)

        iteration += 1
        if max_iterations is None or iteration < max_iterations:
            time.sleep(poll_interval)

    _LOG.info("Webhook worker stopped after %d iterations", iteration)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m api.workers.webhook_worker",
        description="AQOE webhook delivery worker",
    )
    p.add_argument("--db", default=None, help="SQLite DB path (default: data/webhooks.db)")
    p.add_argument("--interval", type=int, default=10, help="Poll interval in seconds (default: 10)")
    p.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return p


if __name__ == "__main__":
    args = _build_parser().parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    run_worker(db_path=args.db, poll_interval=args.interval)
