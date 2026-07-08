from __future__ import annotations

from k8s_ops_agent.agents.router import decide_route
from k8s_ops_agent.graph import nodes


def test_router_detects_execute() -> None:
    result = decide_route("请重启 deployment")
    assert result["route_decision"] in {"execute", "diagnose"}


def test_router_detects_chat() -> None:
    result = decide_route("你好")
    assert result["route_decision"] == "chat"


def test_diagnoser_includes_safe_read_observations(monkeypatch) -> None:
    def fake_snapshot(namespace: str = "default", pod_name: str | None = None) -> dict:
        return {
            "namespace": namespace,
            "pods": [{"name": "web-0", "namespace": namespace, "status": "CrashLoopBackOff", "restarts": 4}],
            "nodes": [{"name": "docker-desktop", "ready": "True"}],
            "events": [{"resource": "Pod", "name": "web-0", "reason": "BackOff", "message": "restart back-off"}],
            "logs": [{"namespace": namespace, "pod": pod_name or "web-0", "line": "database connection refused"}],
        }

    monkeypatch.setattr(nodes, "collect_cluster_snapshot", fake_snapshot, raising=False)

    result = nodes.diagnose_node("pod web-0 crashloopbackoff error")

    assert "web-0" in result["diagnosis"]
    assert "BackOff" in result["diagnosis"]
    assert result["cluster_snapshot"]["pods"][0]["restarts"] == 4
    assert result["suggested_actions"][0]["action"] == "get_pod_logs"
