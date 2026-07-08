from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    llm_provider: str = "openai"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    streamlit_port: int = 8501

    redis_url: str = "redis://localhost:6379/0"
    task_broker_url: str = "redis://localhost:6379/1"
    task_result_backend: str = "redis://localhost:6379/2"

    database_url: str = "sqlite+aiosqlite:///./k8s_ops_agent.db"
    k8s_config_path: str | None = None
    k8s_context: str | None = None
    default_namespace: str = "default"
    cluster_id: str = "default"
    cluster_name: str = "Docker Desktop"
    clusters: str = ""

    auto_approve_safe: bool = True
    require_reason_for_dangerous: bool = True
    max_retry_count: int = 3
    approval_timeout_seconds: int = 600
    execution_timeout_seconds: int = 30

    model_config = SettingsConfigDict(env_file=".env", env_prefix="", env_file_encoding="utf-8")
