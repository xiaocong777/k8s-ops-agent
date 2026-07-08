from __future__ import annotations

from k8s_ops_agent.graph.nodes import diagnose_node


def analyze(query: str) -> dict:
    return diagnose_node(query)
