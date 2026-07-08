from __future__ import annotations

from contextlib import asynccontextmanager
from unittest.mock import patch

from fastapi.testclient import TestClient


def test_chat_returns_task_id(client: TestClient) -> None:
    with patch("k8s_ops_agent.api.routes.celery_app.send_task"):
        response = client.post("/api/v1/chat", json={"query": "hello", "session_id": "s1"})
    assert response.status_code == 200
    assert "task_id" in response.json()


def test_cluster_switcher_lists_default_cluster(client: TestClient) -> None:
    response = client.get("/api/v1/cluster/switcher")

    assert response.status_code == 200
    assert response.json()["clusters"][0]["cluster_id"] == "default"


def test_status_logs_and_cancel_accept_uppercase_task_id(client: TestClient) -> None:
    with patch("k8s_ops_agent.api.routes.celery_app.send_task"):
        create_response = client.post("/api/v1/chat", json={"query": "hello", "session_id": "s1"})
    assert create_response.status_code == 200

    task_id = create_response.json()["task_id"]
    uppercase_task_id = task_id.upper()

    status_response = client.get(f"/api/v1/status/{uppercase_task_id}")
    assert status_response.status_code == 200
    assert status_response.json()["task_id"] == task_id

    logs_response = client.get(f"/api/v1/logs/{uppercase_task_id}")
    assert logs_response.status_code == 200
    assert logs_response.json()["task_id"] == task_id
    assert logs_response.json()["total"] >= 1

    cancel_response = client.post(f"/api/v1/cancel/{uppercase_task_id}")
    assert cancel_response.status_code == 200
    assert cancel_response.json()["task_id"] == task_id


def test_sse_stream_endpoint_returns_event_stream(client: TestClient) -> None:
    @asynccontextmanager
    async def fake_task_event_stream(task_id: str):  # type: ignore[no-untyped-def]
        async def _generator():
            if False:
                yield {}

        yield _generator()

    with patch("k8s_ops_agent.api.sse.task_event_stream", fake_task_event_stream):
        with client.stream("GET", "/api/v1/stream/demo-task") as response:
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("text/event-stream")
