from __future__ import annotations

from k8s_ops_agent.config import Settings


def list_clusters(settings: Settings) -> list[dict[str, str | bool | None]]:
    if settings.clusters.strip():
        clusters: list[dict[str, str | bool | None]] = []
        for entry in settings.clusters.split(";"):
            cluster_id, name, context = (part.strip() for part in entry.split(":", 2))
            clusters.append(
                {
                    "cluster_id": cluster_id,
                    "name": name,
                    "context": context,
                    "is_current": cluster_id == settings.cluster_id,
                }
            )
        return clusters

    return [
        {
            "cluster_id": settings.cluster_id,
            "name": settings.cluster_name,
            "context": settings.k8s_context,
            "is_current": True,
        }
    ]
