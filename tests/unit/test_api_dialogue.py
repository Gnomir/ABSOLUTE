import pytest
from fastapi.testclient import TestClient
from api.gateway import create_app

@pytest.fixture
def client():
    app = create_app()
    return TestClient(app, headers={"Origin": "http://localhost:3000"})

def test_add_message_success(client):
    response = client.post(
        "/api/v1/dialogue/message",
        json={"tokens": [10, 20, 30, 40]}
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
        json={"tokens": []}
    )
    # Pydantic validates before reaching the endpoint? Wait, tokens is a List[int].
    # An empty list might pass Pydantic but get caught by our check.
    # Our endpoint raises 400 for empty tokens.
    assert response.status_code in (400, 422)

def test_generate_reply_success(client):
    # First, add a message to ensure memory has something
    client.post(
        "/api/v1/dialogue/message",
        json={"tokens": [1, 2, 3]}
    )
    
    response = client.post(
        "/api/v1/dialogue/reply",
        json={"max_new_tokens": 10}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "reply_tokens" in data
    assert len(data["reply_tokens"]) == 10
