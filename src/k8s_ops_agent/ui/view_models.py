from __future__ import annotations

from typing import Any, Mapping

from k8s_ops_agent.ui.i18n import t

STATUS_META: dict[str, dict[str, str]] = {
    "pending": {
        "tone": "queued",
        "accent": "#f5c451",
    },
    "running": {
        "tone": "active",
        "accent": "#4f8cff",
    },
    "waiting_approval": {
        "tone": "warning",
        "accent": "#ff9f43",
    },
    "success": {
        "tone": "success",
        "accent": "#22c55e",
    },
    "failed": {
        "tone": "danger",
        "accent": "#ff5d73",
    },
    "cancelled": {
        "tone": "muted",
        "accent": "#7c8599",
    },
}

PROGRESS_BY_STATUS = {
    "pending": 20,
    "running": 55,
    "waiting_approval": 75,
    "success": 100,
    "failed": 100,
    "cancelled": 100,
}


def canonical_status(status: str | None) -> str:
    value = (status or "pending").strip().lower()
    if value in {"active", "running"}:
        return "running"
    if value in {"halted", "failed", "error"}:
        return "failed"
    if value == "cancelled":
        return "cancelled"
    if value == "waiting_approval":
        return "waiting_approval"
    if value == "success":
        return "success"
    return "pending"


def get_status_meta(status: str | None, language: str = "en") -> dict[str, str]:
    key = canonical_status(status)
    base = dict(STATUS_META[key])
    base["label"] = t(language, f"status.{key}.label")
    base["description"] = t(language, f"status.{key}.description")
    return base


def get_progress_value(status: str | None) -> int:
    return PROGRESS_BY_STATUS[canonical_status(status)]


def extract_approval_payload(logs: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(logs, Mapping):
        return {}
    items = logs.get("items", [])
    if not isinstance(items, list):
        return {}

    for item in reversed(items):
        if not isinstance(item, Mapping):
            continue
        if item.get("step") != "approval":
            continue
        payload = item.get("payload")
        if isinstance(payload, Mapping):
            return dict(payload)
    return {}


def build_approval_summary(
    status: Mapping[str, Any] | None, logs: Mapping[str, Any] | None, language: str = "en"
) -> str:
    lines: list[str] = []

    if isinstance(status, Mapping):
        halt_reason = status.get("halt_reason")
        route_decision = status.get("route_decision")
        if halt_reason:
            lines.append(str(halt_reason))
        if route_decision:
            lines.append(f"{t(language, 'field.route')}: {route_decision}")

    payload = extract_approval_payload(logs)
    if payload:
        action = payload.get("action")
        resource = payload.get("resource")
        namespace = payload.get("namespace")
        safety = payload.get("safety")
        if action:
            lines.append(f"{t(language, 'field.action')}: {action}")
        if resource:
            lines.append(f"{t(language, 'field.resource')}: {resource}")
        if namespace:
            lines.append(f"{t(language, 'field.namespace')}: {namespace}")
        if safety:
            lines.append(f"{t(language, 'field.risk')}: {safety}")

    return "\n".join(lines)
