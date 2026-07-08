from __future__ import annotations


def execute_safe_action(action: str) -> str:
    return f"safe executed: {action}"


def execute_change(action: str) -> str:
    return f"change executed: {action}"


def dry_run_apply(action: str) -> str:
    return f"dry-run: {action}"
