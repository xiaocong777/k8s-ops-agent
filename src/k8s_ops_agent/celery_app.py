from __future__ import annotations

from celery import Celery

from k8s_ops_agent.config import Settings

settings = Settings()

celery_app = Celery(
    "k8s_ops_agent",
    broker=settings.task_broker_url,
    backend=settings.task_result_backend,
    include=["k8s_ops_agent.tasks"],
)

celery_app.conf.task_default_queue = "k8s_ops_tasks"
celery_app.conf.task_serializer = "json"
celery_app.conf.result_serializer = "json"
celery_app.conf.accept_content = ["json"]
celery_app.conf.timezone = "Asia/Shanghai"
celery_app.conf.task_ignore_result = True
