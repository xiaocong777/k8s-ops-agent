from __future__ import annotations

from types import SimpleNamespace

from k8s_ops_agent.infrastructure.circuit_breaker import CircuitBreaker
from k8s_ops_agent.tools.k8s_read import collect_cluster_snapshot, get_events, get_logs, get_nodes, get_pods
from k8s_ops_agent.tools.dryrun import dry_run_action
from k8s_ops_agent.tools.safety import classify_action


class FakeCoreV1Api:
    def list_namespaced_pod(self, namespace: str) -> SimpleNamespace:
        return SimpleNamespace(
            items=[
                SimpleNamespace(
                    metadata=SimpleNamespace(name="web-0", namespace=namespace),
                    status=SimpleNamespace(
                        phase="CrashLoopBackOff",
                        container_statuses=[
                            SimpleNamespace(restart_count=4),
                        ],
                    ),
                )
            ]
        )

    def list_node(self) -> SimpleNamespace:
        return SimpleNamespace(
            items=[
                SimpleNamespace(
                    metadata=SimpleNamespace(name="docker-desktop"),
                    status=SimpleNamespace(
                        conditions=[
                            SimpleNamespace(type="Ready", status="True"),
                        ]
                    ),
                )
            ]
        )

    def list_namespaced_event(self, namespace: str, field_selector: str | None = None) -> SimpleNamespace:
        return SimpleNamespace(
            items=[
                SimpleNamespace(
                    involved_object=SimpleNamespace(kind="Pod", name="web-0"),
                    type="Warning",
                    reason="BackOff",
                    message="Back-off restarting failed container",
                    metadata=SimpleNamespace(namespace=namespace),
                )
            ]
        )

    def read_namespaced_pod_log(self, name: str, namespace: str, tail_lines: int = 100) -> str:
        return "Traceback: database connection refused"


def test_k8s_read_returns_pods() -> None:
    assert isinstance(get_pods(), list)


def test_k8s_read_normalizes_injected_client() -> None:
    client = FakeCoreV1Api()

    assert get_pods("default", client=client) == [
        {"name": "web-0", "namespace": "default", "status": "CrashLoopBackOff", "restarts": 4}
    ]
    assert get_nodes(client=client) == [{"name": "docker-desktop", "ready": "True"}]
    assert get_events("default", resource="Pod", name="web-0", client=client)[0]["reason"] == "BackOff"
    assert get_logs("default", "web-0", client=client)[0]["line"] == "Traceback: database connection refused"


def test_collect_cluster_snapshot_uses_safe_read_tools() -> None:
    snapshot = collect_cluster_snapshot("default", client=FakeCoreV1Api(), pod_name="web-0")

    assert snapshot["pods"][0]["name"] == "web-0"
    assert snapshot["events"][0]["reason"] == "BackOff"
    assert snapshot["logs"][0]["pod"] == "web-0"


def test_dryrun_contains_dry_run_command() -> None:
    payload = dry_run_action("delete", "deployment/app", "default")
    assert payload["command"].startswith("kubectl")


def test_classify_action_uses_action_resource_and_scope() -> None:
    assert classify_action("get", "Pod", "single") == "safe"
    assert classify_action("delete", "Pod", "single") == "dangerous"
    assert classify_action("delete", "Namespace", "single") == "dangerous"
    assert classify_action("scale", "Deployment", "single") == "caution"
    assert classify_action("delete", "Pod", "all") == "dangerous"


def test_circuit_breaker_opens_after_threshold() -> None:
    breaker = CircuitBreaker(scope="namespace-write", failure_threshold=2)

    assert breaker.allow_request() is True
    breaker.record_failure()
    assert breaker.allow_request() is True
    breaker.record_failure()
    assert breaker.allow_request() is False
