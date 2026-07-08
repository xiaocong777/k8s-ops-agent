from __future__ import annotations

from k8s_ops_agent.config import Settings
from k8s_ops_agent.infrastructure.cluster_registry import list_clusters


def test_list_clusters_parses_configured_clusters() -> None:
    settings = Settings(
        clusters="prod:Production:prod-context;stage:Staging:stage-context",
        cluster_id="stage",
    )

    clusters = list_clusters(settings)

    assert clusters == [
        {"cluster_id": "prod", "name": "Production", "context": "prod-context", "is_current": False},
        {"cluster_id": "stage", "name": "Staging", "context": "stage-context", "is_current": True},
    ]


def test_list_clusters_falls_back_to_default_cluster() -> None:
    settings = Settings(cluster_id="default", cluster_name="Docker Desktop", k8s_context="docker-desktop")

    assert list_clusters(settings) == [
        {
            "cluster_id": "default",
            "name": "Docker Desktop",
            "context": "docker-desktop",
            "is_current": True,
        }
    ]
