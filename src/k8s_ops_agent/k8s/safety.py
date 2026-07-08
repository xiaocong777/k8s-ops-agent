from __future__ import annotations

from k8s_ops_agent.tools.safety import SafetyLevel, classify_action


def classify_safety(action_type: str, resource_kind: str = "", scope: str = "single") -> SafetyLevel:
    return classify_action(action_type, resource_kind, scope)
