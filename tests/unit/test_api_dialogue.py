import pytest
from fastapi.testclient import TestClient
from api.gateway import create_app

_KEY_A = {"X-License-Key": "UNLIMITED-TEST-KEY-DEV"}
# A second real key (E2E-REAL-TEST-KEY-0001) exists for live curl
# verification against the real container -- see test_two_keys_are_isolated's
# docstring for why it isn't used here.

@pytest.fixture
def client():
    app = create_app()
    return TestClient(app, headers={"Origin": "http://localhost:3000"})

def test_add_message_success(client):
    response = client.post(
        "/api/v1/dialogue/message",
        json={"tokens": [10, 20, 30, 40]},
        headers=_KEY_A,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "evicted_blocks" in data
    assert "active_tokens" in data
    assert data["active_tokens"] > 0

def test_add_message_empty(client):
    response = client.post(
        "/api/v1/dialogue/message",
        json={"tokens": []},
        headers=_KEY_A,
    )
    # Pydantic validates before reaching the endpoint? Wait, tokens is a List[int].
    # An empty list might pass Pydantic but get caught by our check.
    # Our endpoint raises 400 for empty tokens.
    assert response.status_code in (400, 422)

def test_generate_reply_success(client):
    # First, add a message to ensure memory has something
    client.post(
        "/api/v1/dialogue/message",
        json={"tokens": [1, 2, 3]},
        headers=_KEY_A,
    )

    response = client.post(
        "/api/v1/dialogue/reply",
        json={"max_new_tokens": 10},
        headers=_KEY_A,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "reply_tokens" in data
    assert len(data["reply_tokens"]) == 10

def test_missing_license_key_rejected(client):
    # K-123/K-125: /dialogue/* used to accept every caller with no
    # identity check at all -- now the license_checker middleware
    # rejects a missing X-License-Key before the handler ever runs.
    response = client.post(
        "/api/v1/dialogue/message",
        json={"tokens": [1, 2, 3]},
    )
    assert response.status_code == 401

# test_two_keys_are_isolated exercises get_agent()/_get_agent_lock()
# directly rather than through two full HTTP round trips with two real
# license keys. Reason: api/middleware/license_checker.py's Postgres
# fallback path breaks under pytest's TestClient specifically (a real,
# pre-existing, unrelated bug -- asyncpg connections are bound to the
# event loop they were created on, and TestClient gives each request a
# fresh loop in sync mode, so a second distinct key's lookup fails with
# "NoneType has no attribute 'send'"; live-confirmed this does NOT
# happen against the real deployed container, only inside TestClient).
# The auth wiring itself (does a request without X-License-Key get
# rejected) is already covered above by test_missing_license_key_rejected,
# and confirmed end-to-end with two real keys against the live
# container -- see K-125 in audit/findings/K.md. This test covers what
# actually needs a fast unit test: the isolation logic itself.
def test_two_keys_are_isolated():
    from api.routes.dialogue import get_agent, _agents

    _agents.clear()
    agent_a = get_agent("test-isolation-key-a")
    agent_b = get_agent("test-isolation-key-b")
    assert agent_a is not agent_b

    agent_a.add_message([1, 2, 3, 4, 5])
    agent_b.add_message([100, 200])

    assert agent_a.history_tokens == [1, 2, 3, 4, 5]
    assert agent_b.history_tokens == [100, 200]

    # Same key -> the same agent instance, with state carried forward.
    assert get_agent("test-isolation-key-a") is agent_a
    agent_a.add_message([6, 7])
    assert agent_a.history_tokens == [1, 2, 3, 4, 5, 6, 7]
    assert agent_b.history_tokens == [100, 200]  # untouched by A's second message
