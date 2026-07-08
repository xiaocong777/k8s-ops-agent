from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from celery import shared_task

from k8s_ops_agent.agents.diagnoser import analyze
from k8s_ops_agent.agents.executor import execute
from k8s_ops_agent.agents.router import decide_route
from k8s_ops_agent.config import Settings
from k8s_ops_agent.graph.state import AgentState
from k8s_ops_agent.infrastructure.audit_logger import (
    add_action_record,
    append_task_log,
    create_task,
    get_task,
    normalize_task_id,
    update_task,
)
from k8s_ops_agent.infrastructure.circuit_breaker import get_circuit_breaker
from k8s_ops_agent.infrastructure.postgres_client import get_session, init_db
from k8s_ops_agent.infrastructure.redis_client import publish_task_event
from k8s_ops_agent.k8s.safety import classify_safety
from k8s_ops_agent.tools.dryrun import dry_run_action


settings = Settings()


async def _emit(task_id: str, step: str, message: str, level: str = "info", payload: dict | None = None) -> None:
    normalized_task_id = normalize_task_id(task_id)
    await publish_task_event(
        normalized_task_id, {"step": step, "level": level, "message": message, "payload": payload or {}}
    )


@shared_task(name="k8s_ops_agent.process_task")
def process_task(task_id: str, query: str, user_ip: str | None = None, session_id: str | None = None) -> dict:
    asyncio.run(_process_task(task_id, query, user_ip, session_id))
    return {"task_id": task_id}


@shared_task(name="k8s_ops_agent.resume_task")
def resume_task(task_id: str, approved: bool, reason: str | None = None) -> dict:
    asyncio.run(_resume_task(task_id, approved, reason))
    return {"task_id": task_id}


async def _process_task(task_id: str, query: str, user_ip: str | None = None, session_id: str | None = None) -> None:
    task_id = normalize_task_id(task_id)
    await init_db()
    async with get_session() as session:
        if not await get_task(session, task_id):
            await create_task(session, task_id=task_id, query=query, user_ip=user_ip, session_id=session_id)
            await append_task_log(session, task_id, "init", "task created")

        route = decide_route(query)
        state: AgentState = {
            "user_query": query,
            "session_id": session_id or "",
            "task_id": task_id,
            "user_ip": user_ip or "",
            "route_decision": route["route_decision"],
            "route_reason": route["route_reason"],
            "retry_count": 0,
            "max_retries": settings.max_retry_count,
            "is_halted": False,
            "halt_reason": None,
            "execution_timeline": [],
            "execution_results": [],
            "suggested_actions": [],
            "needs_human_input": False,
            "human_approval": None,
            "verification_status": "pending",
            "error": None,
        }
        state["execution_timeline"].append({"step": "route", "ts": datetime.utcnow().isoformat(), "detail": route["route_reason"]})

        await update_task(
            session,
            task_id,
            route_decision=state["route_decision"],
            status="active",
            state_json=state,
        )
        await append_task_log(session, task_id, "router", "route_decision", payload=route)
        await _emit(task_id, "router", "route_decision", payload=route)

        if route["route_decision"] == "chat":
            state["diagnosis"] = f"assistant reply: {query}"
            state["verification_status"] = "success"
            state["needs_human_input"] = False
            await _finish_success(session, task_id, state, "chat auto answer")
            return

        diag = analyze(query)
        state.update(diag)
        state["execution_timeline"].append(
            {"step": "diagnose", "ts": datetime.utcnow().isoformat(), "detail": "collect cluster state"}
        )
        await _log_cluster_snapshot(session, task_id, diag.get("cluster_snapshot", {}))
        await append_task_log(session, task_id, "diagnose", state["diagnosis"])
        await _emit(task_id, "diagnose", state["diagnosis"], payload=diag)

        await update_task(session, task_id, route_decision=state["route_decision"], state_json=state)

        actions = state.get("suggested_actions", [])
        if not actions:
            await _finish_success(session, task_id, state, "no action required")
            return

        await _execute_actions(session, task_id, actions, state, route_decision=route["route_decision"])


async def _log_cluster_snapshot(session: Any, task_id: str, snapshot: dict) -> None:
    if not snapshot:
        return

    tool_map = {
        "pods": "k8s.get_pods",
        "nodes": "k8s.get_nodes",
        "events": "k8s.get_events",
        "logs": "k8s.get_logs",
    }
    for key, tool_name in tool_map.items():
        items = snapshot.get(key, [])
        if not isinstance(items, list):
            continue
        payload = {"tool": tool_name, "items": items}
        message = f"{tool_name} returned {len(items)} item(s)"
        await append_task_log(session, task_id, "tool_call", message, payload=payload)
        await _emit(task_id, "tool_call", message, payload=payload)


async def _execute_actions(
    session: Any,
    task_id: str,
    actions: list[dict],
    state: AgentState,
    route_decision: str,
    approval_granted: bool = False,
) -> None:
    for action in actions:
        safety = classify_safety(
            str(action["action"]),
            str(action.get("resource_kind", action.get("kind", ""))),
            str(action.get("scope", "single")),
        )
        action["safety"] = safety
        if safety == "dangerous":
            action["dry_run"] = dry_run_action(
                str(action["action"]),
                str(action.get("resource", "")),
                str(action.get("namespace", "default")),
            )
        breaker_scope = f"k8s.write:{action['action']}"
        if safety != "safe" and not get_circuit_breaker(breaker_scope).allow_request():
            state["verification_status"] = "halted"
            state["is_halted"] = True
            state["halt_reason"] = f"circuit breaker open for {breaker_scope}"
            await update_task(
                session,
                task_id,
                status="halted",
                state_json=state,
                halt_reason=state["halt_reason"],
                error_summary=state["halt_reason"],
            )
            await append_task_log(session, task_id, "circuit_breaker", state["halt_reason"], level="warning", payload=action)
            await _emit(task_id, "circuit_breaker", state["halt_reason"], level="warning", payload=action)
            return
        await add_action_record(
            session,
            task_id=task_id,
            action_type=str(action["action"]),
            resource=str(action.get("resource", "")),
            safety_level=safety,
            namespace=str(action.get("namespace", "")),
            status="queued",
            dry_run_result=str(action.get("dry_run")) if action.get("dry_run") else None,
        )
        state["execution_timeline"].append({"step": "plan", "ts": datetime.utcnow().isoformat(), "detail": f"{safety}:{action}"})
        await append_task_log(session, task_id, "planner", f"action planned: {action}", payload=action)
        await _emit(task_id, "planner", f"action planned: {action}")

        if safety == "safe" or approval_granted:
            result = execute(action, safety="safe")
            state["execution_results"].append(result)
            message = "safe action executed" if safety == "safe" else "approved action executed"
            await append_task_log(session, task_id, "execute", message, payload=result)
            await _emit(task_id, "execute", message, payload=result)
            continue

        # non-safe action requires human confirmation
        state["needs_human_input"] = True
        state["verification_status"] = "pending"
        state["human_approval"] = None
        state["approval_token"] = task_id
        state["route_decision"] = route_decision
        state["error"] = f"awaiting approval for {safety} action"
        await update_task(
            session,
            task_id,
            status="waiting_approval",
            state_json=state,
            route_decision=state["route_decision"],
            risk_level=safety,
            error_summary=state["error"],
        )
        await append_task_log(session, task_id, "approval", "waiting for approval", payload=action)
        await _emit(task_id, "approval", "waiting for approval", payload=action)
        return

    await _finish_success(session, task_id, state, "all actions executed")


async def _resume_task(task_id: str, approved: bool, reason: str | None = None) -> None:
    task_id = normalize_task_id(task_id)
    await init_db()
    async with get_session() as session:
        record = await get_task(session, task_id)
        if not record:
            return
        state = record.state_json or {}
        if not isinstance(state, dict):
            state = {}
        if approved is False:
            state["human_approval"] = "rejected"
            state["needs_human_input"] = False
            state["verification_status"] = "halted"
            state["is_halted"] = True
            state["halt_reason"] = reason or "user rejected"
            await update_task(
                session,
                task_id,
                status="halted",
                state_json=state,
                halt_reason=state["halt_reason"],
                final_approver="operator",
                error_summary=state["halt_reason"],
            )
            await append_task_log(session, task_id, "approval", "user rejected", payload={"reason": reason})
            await _emit(task_id, "approval", "user rejected", payload={"reason": reason})
            return

        state["human_approval"] = "approved"
        state["needs_human_input"] = False
        await update_task(session, task_id, final_approver="operator", status="active", state_json=state)
        await append_task_log(session, task_id, "approval", "user approved", payload={"reason": reason})
        await _emit(task_id, "approval", "user approved", payload={"reason": reason})
        # mark resume and execute remaining planned action
        actions = state.get("suggested_actions", [])
        if not actions:
            await _finish_success(session, task_id, state, "approved but no actions")
            return

        state["execution_timeline"].append({"step": "resume", "ts": datetime.utcnow().isoformat(), "detail": "approval granted"})
        await update_task(session, task_id, state_json=state)
        await _execute_actions(
            session,
            task_id,
            actions,
            state,
            route_decision=record.route_decision or "execute",
            approval_granted=True,
        )


async def _finish_success(session: Any, task_id: str, state: dict, message: str) -> None:
    task_id = normalize_task_id(task_id)
    state["verification_status"] = "success"
    state["needs_human_input"] = False
    await update_task(
        session,
        task_id,
        status="success",
        state_json=state,
        risk_level="safe",
        route_decision=state.get("route_decision"),
        error_summary=None,
    )
    await append_task_log(session, task_id, "result", message)
    await _emit(task_id, "result", message)
