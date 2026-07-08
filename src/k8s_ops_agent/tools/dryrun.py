from __future__ import annotations


def dry_run_action(action: str, resource: str, namespace: str = "default") -> dict[str, str]:
    return {
        "resource": resource,
        "namespace": namespace,
        "action": action,
        "impact": "simulated impact summary",
        "command": f"kubectl {action} {resource} -n {namespace} --dry-run=server",
    }
