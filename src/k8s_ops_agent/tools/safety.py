from __future__ import annotations

from typing import Literal

SafetyLevel = Literal["safe", "caution", "dangerous"]

SAFE_ACTIONS = {"get", "describe", "logs", "top", "events", "list", "watch"}
CAUTION_ACTIONS = {"scale", "rollout", "rollout_restart", "rollout_undo", "restart", "undo"}
DANGEROUS_ACTIONS = {"delete", "patch", "taint", "cordon", "drain", "apply"}
DANGEROUS_RESOURCES = {"namespace", "node", "persistentvolume", "persistentvolumeclaim"}
DANGEROUS_SCOPES = {"all", "cluster", "global"}


def classify_action(action_type: str, resource_kind: str = "", scope: str = "single") -> SafetyLevel:
    action = action_type.strip().lower().replace(" ", "_")
    resource = resource_kind.strip().lower()
    normalized_scope = scope.strip().lower()

    if action in DANGEROUS_ACTIONS:
        return "dangerous"
    if resource in DANGEROUS_RESOURCES and action not in SAFE_ACTIONS:
        return "dangerous"
    if normalized_scope in DANGEROUS_SCOPES and action not in SAFE_ACTIONS:
        return "dangerous"
    if action in CAUTION_ACTIONS:
        return "caution"
    return "safe"


def is_dangerous(action: str) -> bool:
    return classify_action(action) == "dangerous"


def is_caution(action: str) -> bool:
    return classify_action(action) == "caution"
