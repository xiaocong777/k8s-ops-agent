from __future__ import annotations

from k8s_ops_agent.config import Settings


class KubernetesClient:
    def __init__(self) -> None:
        self.settings = Settings()

    def cluster_info(self) -> dict[str, str]:
        return {
            "api_server": "local-simulated",
            "default_namespace": self.settings.default_namespace,
        }
