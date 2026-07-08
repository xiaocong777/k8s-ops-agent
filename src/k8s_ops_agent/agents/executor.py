from __future__ import annotations

from k8s_ops_agent.graph.nodes import execute_node


def execute(action: dict, safety: str = "safe") -> dict[str, object]:
    return execute_node(safety, action)
