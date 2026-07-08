from __future__ import annotations

import re
import uuid
from typing import Literal

from k8s_ops_agent.graph.diagnosis_rules import diagnose_workload
from k8s_ops_agent.tools.k8s_read import collect_cluster_snapshot

from .state import AgentState


def route_query_node(query: str) -> dict[str, str]:
    q = query.lower()
    if any(keyword in q for keyword in ["delete", "drain", "cordon", "apply", "patch", "删除", "隔离", "驱逐"]):
        return {"route_decision": "execute", "route_reason": "contains dangerous operation keyword"}
    if any(keyword in q for keyword in ["scale", "restart", "rollout", "undo", "扩缩容", "重启", "回滚"]):
        return {"route_decision": "execute", "route_reason": "contains mutable operation keyword"}
    if any(keyword in q for keyword in ["status", "pod", "node", "log", "状态", "日志", "节点"]):
        return {"route_decision": "diagnose", "route_reason": "diagnostic style request"}
    return {"route_decision": "chat", "route_reason": "general query"}


def diagnose_node(query: str) -> AgentState:
    q = query.lower()
    actions: list[dict] = []
    pod_name = _extract_pod_name(query)
    snapshot = collect_cluster_snapshot(pod_name=pod_name)
    rule_result = diagnose_workload(snapshot)
    actions.extend(rule_result.get("suggested_actions", []))
    if "pod" in q and "crash" in q:
        actions.append(
            {
                "id": str(uuid.uuid4()),
                "action": "get_pod_logs",
                "resource": "pods",
                "namespace": "default",
                "safety": "safe",
            }
        )
    if "error" in q:
        actions.append(
            {
                "id": str(uuid.uuid4()),
                "action": "get_events",
                "resource": "events",
                "namespace": "default",
                "safety": "safe",
            }
        )
    if "restart" in q or "重启" in q:
        actions.append(
            {
                "id": str(uuid.uuid4()),
                "action": "rollout restart",
                "resource": "deployment/app",
                "namespace": "default",
                "safety": "caution",
            }
        )
    return {
        "diagnosis": _summarize_diagnosis(query, snapshot, rule_result),
        "suggested_actions": actions,
        "cluster_snapshot": snapshot,
        "risk_hint": rule_result.get("risk_hint", "safe"),
        "diagnosis_reason": rule_result.get("reason"),
    }


def execute_node(safety: Literal["safe", "caution", "dangerous"], action: dict) -> dict[str, object]:
    if safety == "safe":
        return {
            "result": "executed",
            "action": action,
            "detail": "safe action executed automatically",
        }
    if safety == "caution":
        return {
            "result": "waiting_approval",
            "action": action,
            "detail": "caution action needs operator confirmation",
        }
    return {
        "result": "waiting_approval",
        "action": action,
        "detail": "dangerous action requires dry-run + confirmation",
    }


def _extract_pod_name(query: str) -> str | None:
    match = re.search(r"\bpod\s+([a-z0-9]([-a-z0-9]*[a-z0-9])?)", query, flags=re.IGNORECASE)
    return match.group(1) if match else None


def _summarize_diagnosis(query: str, snapshot: dict, rule_result: dict | None = None) -> str:
    pods = snapshot.get("pods", [])
    events = snapshot.get("events", [])
    logs = snapshot.get("logs", [])

    parts = [f"diagnosis completed for query: {query}"]
    if rule_result:
        parts.append(str(rule_result.get("summary", "")))
    if pods:
        pod = pods[0]
        parts.append(f"pod {pod.get('name')} is {pod.get('status')} with {pod.get('restarts')} restarts")
    if events:
        event = events[0]
        parts.append(f"latest event {event.get('reason')}: {event.get('message')}")
    if logs:
        parts.append(f"latest log: {logs[0].get('line')}")
    return "; ".join(parts)
