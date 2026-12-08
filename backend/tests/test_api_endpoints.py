import json
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from main import app
from src.api.v1.evaluation import MAX_AUDIO_BYTES
from src.services.v2.evaluation_service import EvaluationService


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_health_endpoint_and_security_headers(client, monkeypatch):
    monkeypatch.setenv("REQUIRE_USER_API_KEY", "true")
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "requires_api_key": True}
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_require_user_api_key_blocks_server_fallback(client, monkeypatch):
    monkeypatch.setenv("REQUIRE_USER_API_KEY", "true")
    monkeypatch.setenv("GOOGLE_API_KEY", "server-key-should-not-be-used")

    response = client.get("/api/questions/v1/jam")
    assert response.status_code == 401
    assert "Settings" in response.json()["detail"]


def test_missing_api_key_returns_401(client, monkeypatch):
    monkeypatch.setenv("REQUIRE_USER_API_KEY", "false")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    response = client.get("/api/questions/v1/jam")
    assert response.status_code == 401


def test_evaluate_jam_streams_ndjson(client):
    async def fake_stream(question: str, user_answer: str):
        yield json.dumps({"type": "answer", "value": user_answer})
        yield json.dumps({"type": "token", "value": "- **Clarity:** Great opening."})
        yield json.dumps({"type": "token", "value": " Clear structure."})

    mock_service = MagicMock()
    mock_service.transcribe = AsyncMock(return_value="Remote work improves focus.")
    mock_service.stream_jam_feedback = fake_stream
    app.dependency_overrides[EvaluationService] = lambda: mock_service

    response = client.post(
        "/api/evaluation/v1/jam",
        data={"question": "Remote work tradeoffs"},
        files={"user_answer_audio": ("recording.webm", b"fake-audio-bytes", "audio/webm")},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")

    chunks = [json.loads(line) for line in response.text.strip().splitlines()]
    assert chunks == [
        {"type": "answer", "value": "Remote work improves focus."},
        {"type": "token", "value": "- **Clarity:** Great opening."},
        {"type": "token", "value": " Clear structure."},
    ]


def test_evaluate_jam_rejects_empty_audio(client):
    mock_service = MagicMock()
    app.dependency_overrides[EvaluationService] = lambda: mock_service

    response = client.post(
        "/api/evaluation/v1/jam",
        data={"question": "Topic"},
        files={"user_answer_audio": ("recording.webm", b"", "audio/webm")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_evaluate_jam_rejects_oversized_audio(client):
    mock_service = MagicMock()
    app.dependency_overrides[EvaluationService] = lambda: mock_service

    oversized = b"0" * (MAX_AUDIO_BYTES + 1)
    response = client.post(
        "/api/evaluation/v1/jam",
        data={"question": "Topic"},
        files={"user_answer_audio": ("recording.webm", oversized, "audio/webm")},
    )
    assert response.status_code == 413
    assert "10 MB" in response.json()["detail"]


def test_evaluate_jumble_endpoint(client):
    service = EvaluationService(llm_service=AsyncMock(), media_service=AsyncMock())
    app.dependency_overrides[EvaluationService] = lambda: service

    response = client.post(
        "/api/evaluation/v1/jumble",
        json={
            "user_answers": ["hello world", "foo bar"],
            "correct_answers": ["hello world", "foo baz"],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["results"]) == 2
    assert body["results"][0]["is_exact"] is True
    assert body["results"][1]["is_exact"] is False
