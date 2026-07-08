from __future__ import annotations

import uuid

import pytest

from k8s_ops_agent.infrastructure.audit_logger import get_task, list_action_records, list_task_logs
from k8s_ops_agent.infrastructure.circuit_breaker import get_circuit_breaker, reset_circuit_breakers
from k8s_ops_agent.infrastructure.postgres_client import get_session
from k8s_ops_agent.tasks import _process_task, _resume_task


@pytest.mark.asyncio
async def test_process_task_logs_safe_read_tool_calls(monkeypatch) -> None:
    task_id = str(uuid.uuid4())

    def fake_analyze(query: str) -> dict:
        return {
            "diagnosis": "pod web-0 is CrashLoopBackOff; latest event BackOff",
            "cluster_snapshot": {
                "namespace": "default",
                "pods": [{"name": "web-0", "status": "CrashLoopBackOff", "restarts": 4}],
                "nodes": [{"name": "docker-desktop", "ready": "True"}],
                "events": [{"reason": "BackOff", "message": "restart back-off"}],
                "logs": [{"pod": "web-0", "line": "database connection refused"}],
            },
            "suggested_actions": [],
        }

    monkeypatch.setattr("k8s_ops_agent.tasks.analyze", fake_analyze)

    await _process_task(task_id, "pod web-0 crashloopbackoff error")

    async with get_session() as session:
        logs = await list_task_logs(session, task_id=task_id, limit=50)

    tool_logs = [log for log in logs if log.step == "tool_call"]
    assert [log.message for log in tool_logs] == [
        "k8s.get_pods returned 1 item(s)",
        "k8s.get_nodes returned 1 item(s)",
        "k8s.get_events returned 1 item(s)",
        "k8s.get_logs returned 1 item(s)",
    ]
    assert tool_logs[0].payload_json["items"][0]["name"] == "web-0"


@pytest.mark.asyncio
async def test_approval_resume_executes_caution_action(monkeypatch) -> None:
    task_id = str(uuid.uuid4())

    def fake_analyze(query: str) -> dict:
        return {
            "diagnosis": "restart deployment app",
            "cluster_snapshot": {},
            "suggested_actions": [
                {"action": "rollout restart", "resource": "deployment/app", "namespace": "default"},
            ],
        }

    monkeypatch.setattr("k8s_ops_agent.tasks.analyze", fake_analyze)

    await _process_task(task_id, "restart deployment app")
    await _resume_task(task_id, approved=True, reason="operator approved")

    async with get_session() as session:
        record = await get_task(session, task_id)
        logs = await list_task_logs(session, task_id=task_id, limit=100)

    assert record is not None
    assert record.status == "success"
    assert any(log.step == "execute" and "approved action executed" in log.message for log in logs)


@pytest.mark.asyncio
async def test_resume_task_accepts_uppercase_task_id(monkeypatch) -> None:
    task_id = str(uuid.uuid4())

    def fake_analyze(query: str) -> dict:
        return {
            "diagnosis": "restart deployment app",
            "cluster_snapshot": {},
            "suggested_actions": [
                {"action": "rollout restart", "resource": "deployment/app", "namespace": "default"},
            ],
        }

    monkeypatch.setattr("k8s_ops_agent.tasks.analyze", fake_analyze)

    await _process_task(task_id, "restart deployment app")
    await _resume_task(task_id.upper(), approved=True, reason="operator approved")

    async with get_session() as session:
        record = await get_task(session, task_id)

    assert record is not None
    assert record.status == "success"


@pytest.mark.asyncio
async def test_dangerous_action_waits_with_dry_run_payload(monkeypatch) -> None:
    task_id = str(uuid.uuid4())

    def fake_analyze(query: str) -> dict:
        return {
            "diagnosis": "delete pod requested",
            "cluster_snapshot": {},
            "suggested_actions": [
                {"action": "delete", "resource": "pod/web-0", "namespace": "default", "resource_kind": "Pod"},
            ],
        }

    monkeypatch.setattr("k8s_ops_agent.tasks.analyze", fake_analyze)

    await _process_task(task_id, "delete pod web-0")

    async with get_session() as session:
        record = await get_task(session, task_id)
        logs = await list_task_logs(session, task_id=task_id, limit=100)
        actions = await list_action_records(session, task_id=task_id, limit=100)

    approval_log = next(log for log in logs if log.step == "approval")
    assert record is not None
    assert record.status == "waiting_approval"
    assert approval_log.payload_json["dry_run"]["command"].endswith("--dry-run=server")
    assert actions[0].dry_run_result is not None
    assert "--dry-run=server" in actions[0].dry_run_result


@pytest.mark.asyncio
async def test_open_circuit_breaker_halts_write_action(monkeypatch) -> None:
    reset_circuit_breakers()
    breaker = get_circuit_breaker("k8s.write:delete", failure_threshold=1)
    breaker.record_failure()
    task_id = str(uuid.uuid4())

    def fake_analyze(query: str) -> dict:
        return {
            "diagnosis": "delete pod requested",
            "cluster_snapshot": {},
            "suggested_actions": [
                {"action": "delete", "resource": "pod/web-0", "namespace": "default", "resource_kind": "Pod"},
            ],
        }

    monkeypatch.setattr("k8s_ops_agent.tasks.analyze", fake_analyze)

    await _process_task(task_id, "delete pod web-0")

    async with get_session() as session:
        record = await get_task(session, task_id)
        logs = await list_task_logs(session, task_id=task_id, limit=100)

    reset_circuit_breakers()
    assert record is not None
    assert record.status == "halted"
    assert any(log.step == "circuit_breaker" for log in logs)
