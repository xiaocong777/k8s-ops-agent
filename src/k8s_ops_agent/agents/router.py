from __future__ import annotations

from k8s_ops_agent.graph.nodes import route_query_node


def decide_route(query: str) -> dict[str, str]:
    return route_query_node(query)
