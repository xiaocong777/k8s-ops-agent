from __future__ import annotations

from pathlib import Path

import yaml


def test_compose_has_required_services_and_health_checks() -> None:
    compose = yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]

    assert {"redis", "postgres", "api", "worker", "streamlit"}.issubset(services)
    assert "healthcheck" in services["redis"]
    assert "healthcheck" in services["postgres"]
    assert services["api"]["depends_on"]["redis"]["condition"] == "service_healthy"
    assert services["api"]["depends_on"]["postgres"]["condition"] == "service_healthy"


def test_compose_api_and_worker_share_postgres_database_url() -> None:
    compose = yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8"))
    api_env = set(compose["services"]["api"]["environment"])
    worker_env = set(compose["services"]["worker"]["environment"])
    database_url = "DATABASE_URL=postgresql+psycopg://k8s_ops:k8s_ops@postgres:5432/k8s_ops_agent"

    assert database_url in api_env
    assert database_url in worker_env
    assert "k8s_ops_data" in compose["volumes"]
