from __future__ import annotations

from k8s_ops_agent.graph.diagnosis_rules import diagnose_workload


def test_diagnoses_crash_loop_backoff() -> None:
    result = diagnose_workload(
        {
            "pods": [{"name": "web-0", "status": "CrashLoopBackOff", "restarts": 5}],
            "events": [{"reason": "BackOff", "message": "Back-off restarting failed container"}],
            "logs": [{"pod": "web-0", "line": "database connection refused"}],
        }
    )

    assert result["reason"] == "CrashLoopBackOff"
    assert "web-0" in result["summary"]
    assert result["suggested_actions"][0]["action"] == "get_pod_logs"


def test_diagnoses_image_pull_backoff() -> None:
    result = diagnose_workload(
        {
            "pods": [{"name": "api-0", "status": "ImagePullBackOff", "restarts": 0}],
            "events": [{"reason": "Failed", "message": "Failed to pull image private/app:v1"}],
            "logs": [],
        }
    )

    assert result["reason"] == "ImagePullBackOff"
    assert "image" in result["summary"].lower()
    assert result["risk_hint"] == "safe"


def test_diagnoses_pending_pod() -> None:
    result = diagnose_workload(
        {
            "pods": [{"name": "worker-0", "status": "Pending", "restarts": 0}],
            "events": [{"reason": "FailedScheduling", "message": "0/1 nodes are available: insufficient cpu"}],
            "logs": [],
        }
    )

    assert result["reason"] == "Pending"
    assert "scheduling" in result["summary"].lower()
    assert result["suggested_actions"][0]["action"] == "get_events"
