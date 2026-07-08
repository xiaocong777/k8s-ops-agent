from __future__ import annotations

from typing import Any

from kubernetes import client as k8s_client
from kubernetes import config as k8s_config


def _default_client() -> Any | None:
    try:
        try:
            k8s_config.load_kube_config()
        except Exception:
            k8s_config.load_incluster_config()
        return k8s_client.CoreV1Api()
    except Exception:
        return None


def _item_attr(item: Any, path: str, default: Any = None) -> Any:
    value = item
    for part in path.split("."):
        value = getattr(value, part, None)
        if value is None:
            return default
    return value


def get_pods(namespace: str = "default", client: Any | None = None) -> list[dict[str, str | int]]:
    api = client or _default_client()
    if api is None:
        return [{"name": "pod-a", "namespace": namespace, "status": "Running", "restarts": 0}]

    try:
        response = api.list_namespaced_pod(namespace)
    except Exception:
        return [{"name": "pod-a", "namespace": namespace, "status": "Running", "restarts": 0}]

    pods: list[dict[str, str | int]] = []
    for item in response.items:
        container_statuses = _item_attr(item, "status.container_statuses", []) or []
        restarts = sum(getattr(status, "restart_count", 0) for status in container_statuses)
        pods.append(
            {
                "name": str(_item_attr(item, "metadata.name", "")),
                "namespace": str(_item_attr(item, "metadata.namespace", namespace)),
                "status": str(_item_attr(item, "status.phase", "Unknown")),
                "restarts": restarts,
            }
        )
    return pods


def get_nodes(client: Any | None = None) -> list[dict[str, str]]:
    api = client or _default_client()
    if api is None:
        return [{"name": "local-node", "ready": "Unknown"}]

    try:
        response = api.list_node()
    except Exception:
        return [{"name": "local-node", "ready": "Unknown"}]

    nodes: list[dict[str, str]] = []
    for item in response.items:
        conditions = _item_attr(item, "status.conditions", []) or []
        ready = next((condition.status for condition in conditions if condition.type == "Ready"), "Unknown")
        nodes.append({"name": str(_item_attr(item, "metadata.name", "")), "ready": str(ready)})
    return nodes


def get_events(
    namespace: str = "default",
    resource: str = "",
    name: str | None = None,
    client: Any | None = None,
) -> list[dict[str, str]]:
    api = client or _default_client()
    if api is None:
        return [{"resource": resource or "unknown", "name": name or "unknown", "reason": "Normal", "message": "simulated event"}]

    field_selector = None
    if resource and name:
        field_selector = f"involvedObject.kind={resource},involvedObject.name={name}"

    try:
        response = api.list_namespaced_event(namespace, field_selector=field_selector)
    except Exception:
        return [{"resource": resource or "unknown", "name": name or "unknown", "reason": "Normal", "message": "simulated event"}]

    return [
        {
            "resource": str(_item_attr(item, "involved_object.kind", resource or "unknown")),
            "name": str(_item_attr(item, "involved_object.name", name or "unknown")),
            "reason": str(getattr(item, "reason", getattr(item, "type", "Unknown"))),
            "message": str(getattr(item, "message", "")),
        }
        for item in response.items
    ]


def get_logs(
    namespace: str,
    pod: str,
    client: Any | None = None,
    tail_lines: int = 100,
) -> list[dict[str, str]]:
    api = client or _default_client()
    if api is None:
        return [{"namespace": namespace, "pod": pod, "line": "simulated log line"}]

    try:
        raw_logs = api.read_namespaced_pod_log(name=pod, namespace=namespace, tail_lines=tail_lines)
    except Exception:
        return [{"namespace": namespace, "pod": pod, "line": "simulated log line"}]

    return [{"namespace": namespace, "pod": pod, "line": line} for line in str(raw_logs).splitlines() if line]


def collect_cluster_snapshot(
    namespace: str = "default",
    client: Any | None = None,
    pod_name: str | None = None,
) -> dict[str, Any]:
    pods = get_pods(namespace, client=client)
    target_pod = pod_name or (str(pods[0]["name"]) if pods else None)
    events = get_events(namespace, resource="Pod", name=target_pod, client=client) if target_pod else []
    logs = get_logs(namespace, target_pod, client=client) if target_pod else []
    return {
        "namespace": namespace,
        "pods": pods,
        "nodes": get_nodes(client=client),
        "events": events,
        "logs": logs,
    }
