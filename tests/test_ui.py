from __future__ import annotations

from k8s_ops_agent.ui.i18n import normalize_language, t
from k8s_ops_agent.ui.view_models import build_approval_summary, get_progress_value, get_status_meta


def test_get_status_meta_for_waiting_approval() -> None:
    meta = get_status_meta("waiting_approval")

    assert meta["label"] == "Waiting Approval"
    assert meta["tone"] == "warning"
    assert meta["accent"] == "#ff9f43"


def test_get_status_meta_localizes_waiting_approval_label() -> None:
    meta = get_status_meta("waiting_approval", language="zh")

    assert meta["label"] == "等待审批"
    assert "需要人工确认" in meta["description"]


def test_get_progress_value_matches_status() -> None:
    assert get_progress_value("pending") == 20
    assert get_progress_value("active") == 55
    assert get_progress_value("waiting_approval") == 75
    assert get_progress_value("success") == 100
    assert get_progress_value("failed") == 100


def test_language_normalization_and_translation_lookup() -> None:
    assert normalize_language("zh-CN") == "zh"
    assert normalize_language("english") == "en"
    assert t("zh", "app.title") == "K8s 运维 Agent"
    assert t("en", "app.title") == "K8s-Ops Agent"


def test_build_approval_summary_prefers_halt_reason_and_route() -> None:
    status = {
        "status": "waiting_approval",
        "route_decision": "execute",
        "halt_reason": "delete pod requires approval",
    }
    logs = {
        "items": [
            {
                "step": "approval",
                "message": "waiting for approval",
                "payload": {
                    "action": "delete",
                    "resource": "pod/web-0",
                    "namespace": "default",
                    "safety": "dangerous",
                },
            }
        ]
    }

    summary = build_approval_summary(status, logs)

    assert "delete pod requires approval" in summary
    assert "Action: delete" in summary
    assert "Resource: pod/web-0" in summary
    assert "Risk: dangerous" in summary
