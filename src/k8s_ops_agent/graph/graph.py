from __future__ import annotations

from typing import Dict

from .state import AgentState
from .nodes import diagnose_node, execute_node, route_query_node


def run_graph(query: str, existing_state: Dict[str, object] | None = None) -> AgentState:
    state: AgentState = dict(existing_state or {})  # type: ignore[assignment]
    route = route_query_node(query)
    state.update(route)

    if state["route_decision"] == "chat":
        state["diagnosis"] = f"assistant reply: {query}"
        state["verification_status"] = "success"
        state["needs_human_input"] = False
        return state

    if state["route_decision"] == "diagnose":
        state.update(diagnose_node(query))
        state["verification_status"] = "pending"
        state["needs_human_input"] = False
        return state

    # route execute
    state["needs_human_input"] = False
    diagnosis = diagnose_node(query)
    if diagnosis["suggested_actions"]:
        state.update(diagnosis)
        action = diagnosis["suggested_actions"][0]
        result = execute_node(action["safety"], action)
        state.setdefault("execution_results", []).append(result)
        state["verification_status"] = result["result"]
        state["needs_human_input"] = result["result"] == "waiting_approval"
        return state

    state["diagnosis"] = "no action required"
    state["verification_status"] = "success"
    return state
