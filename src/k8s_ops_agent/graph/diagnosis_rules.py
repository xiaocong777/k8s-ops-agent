from __future__ import annotations

import uuid
from typing import Any


def diagnose_workload(snapshot: dict[str, Any]) -> dict[str, Any]:
    pods = snapshot.get("pods", [])
    events = snapshot.get("events", [])
    logs = snapshot.get("logs", [])
    pod = pods[0] if pods else {}
    status = str(pod.get("status", "Unknown"))
    name = str(pod.get("name", "unknown"))
    event = events[0] if events else {}
    log = logs[0] if logs else {}

    if status == "CrashLoopBackOff":
        return {
            "reason": "CrashLoopBackOff",
            "summary": (
                f"Pod {name} is restarting repeatedly. "
                f"Latest event: {event.get('reason', 'unknown')}. Latest log: {log.get('line', 'no logs')}."
            ),
            "risk_hint": "safe",
            "suggested_actions": [_safe_action("get_pod_logs", "pods", name)],
        }
    if status == "ImagePullBackOff":
        return {
            "reason": "ImagePullBackOff",
            "summary": f"Pod {name} cannot pull its image. Latest event: {event.get('message', 'no event')}.",
            "risk_hint": "safe",
            "suggested_actions": [_safe_action("get_events", "events", name)],
        }
    if status == "Pending":
        return {
            "reason": "Pending",
            "summary": f"Pod {name} is pending, likely due to scheduling or capacity. {event.get('message', '')}",
            "risk_hint": "safe",
            "suggested_actions": [_safe_action("get_events", "events", name)],
        }
    return {
        "reason": status,
        "summary": f"Pod {name} status is {status}.",
        "risk_hint": "safe",
        "suggested_actions": [],
    }


def _safe_action(action: str, resource: str, name: str) -> dict[str, str]:
    return {
        "id": str(uuid.uuid4()),
        "action": action,
        "resource": resource,
        "resource_name": name,
        "namespace": "default",
        "safety": "safe",
    }
