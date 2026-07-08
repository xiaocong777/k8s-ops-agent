from __future__ import annotations

import html
import os
import time
from typing import Any

import requests
import streamlit as st

from k8s_ops_agent.ui.i18n import normalize_language, t
from k8s_ops_agent.ui.view_models import (
    build_approval_summary,
    extract_approval_payload,
    get_progress_value,
    get_status_meta,
)

API_BASE = os.getenv("API_BASE", "http://localhost:8000")


def rerun() -> None:
    if hasattr(st, "rerun"):
        st.rerun()
    else:
        st.experimental_rerun()


def api_get(path: str, **params: Any) -> dict[str, Any] | list[dict[str, Any]]:
    response = requests.get(f"{API_BASE}{path}", params=params, timeout=10)
    response.raise_for_status()
    return response.json()


def api_post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    response = requests.post(f"{API_BASE}{path}", json=payload, timeout=10)
    response.raise_for_status()
    return response.json()


def submit_task(query: str) -> None:
    result = api_post("/api/v1/chat", {"query": query, "session_id": st.session_state["session_id"]})
    task_id = str(result["task_id"])
    if task_id not in st.session_state["tasks"]:
        st.session_state["tasks"].insert(0, task_id)
    st.session_state["selected_task"] = task_id


def get_language() -> str:
    return normalize_language(st.session_state.get("language", "zh"))


def inject_theme() -> None:
    st.markdown(
        """
        <style>
        :root {
          --bg: #0b1220;
          --bg-elevated: #121a2b;
          --bg-panel: #192235;
          --border: rgba(148, 163, 184, 0.18);
          --text: #e5edf7;
          --muted: #94a3b8;
          --danger: #ff5d73;
          --warning: #ff9f43;
          --active: #4f8cff;
          --success: #22c55e;
          --queued: #f5c451;
        }

        .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
          background: var(--bg);
          color: var(--text);
        }

        [data-testid="stSidebar"] {
          background: #0f1728;
          border-right: 1px solid var(--border);
        }

        [data-testid="stSidebar"] * {
          color: var(--text);
        }

        [data-testid="stMetric"], [data-testid="stDataFrame"] {
          background: transparent;
        }

        .ops-panel {
          background: linear-gradient(180deg, rgba(25, 34, 53, 0.98), rgba(13, 21, 35, 0.96));
          border: 1px solid var(--border);
          border-radius: 8px;
          padding: 18px 20px;
          box-shadow: 0 18px 40px rgba(0, 0, 0, 0.24);
        }

        .ops-header {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 16px;
          margin-bottom: 10px;
        }

        .ops-title {
          font-size: 26px;
          font-weight: 700;
          color: var(--text);
        }

        .ops-subtitle {
          font-size: 13px;
          color: var(--muted);
          margin-top: 4px;
        }

        .status-badge {
          display: inline-flex;
          align-items: center;
          gap: 8px;
          padding: 6px 12px;
          border-radius: 999px;
          font-size: 12px;
          font-weight: 700;
          letter-spacing: 0.04em;
          text-transform: uppercase;
          border: 1px solid currentColor;
        }

        .status-dot {
          width: 8px;
          height: 8px;
          border-radius: 50%;
          background: currentColor;
          box-shadow: 0 0 12px currentColor;
        }

        .meta-grid {
          display: grid;
          grid-template-columns: repeat(3, minmax(0, 1fr));
          gap: 12px;
          margin-top: 14px;
        }

        .meta-card {
          background: rgba(255, 255, 255, 0.025);
          border: 1px solid var(--border);
          border-radius: 8px;
          padding: 12px;
          min-height: 86px;
        }

        .meta-label {
          font-size: 11px;
          text-transform: uppercase;
          color: var(--muted);
          margin-bottom: 8px;
          letter-spacing: 0.05em;
        }

        .meta-value {
          font-size: 14px;
          color: var(--text);
          overflow-wrap: anywhere;
        }

        .section-label {
          font-size: 12px;
          text-transform: uppercase;
          letter-spacing: 0.05em;
          color: var(--muted);
          margin-bottom: 10px;
        }

        .approval-summary {
          border-left: 3px solid var(--warning);
          background: rgba(255, 159, 67, 0.08);
          padding: 12px 14px;
          border-radius: 6px;
          white-space: pre-wrap;
          color: var(--text);
          font-size: 14px;
          line-height: 1.5;
        }

        .empty-state {
          padding: 28px 18px;
          border: 1px dashed var(--border);
          border-radius: 8px;
          color: var(--muted);
          text-align: center;
          background: rgba(255, 255, 255, 0.02);
        }

        .log-step {
          color: var(--muted);
          font-size: 12px;
          text-transform: uppercase;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_status_badge(status: str, language: str) -> None:
    meta = get_status_meta(status, language=language)
    st.markdown(
        (
            f"<span class='status-badge' style='color: {meta['accent']};'>"
            f"<span class='status-dot'></span>{html.escape(meta['label'])}</span>"
        ),
        unsafe_allow_html=True,
    )


def render_status_panel(task_id: str, status: dict[str, Any], language: str) -> None:
    meta = get_status_meta(str(status.get("status", "pending")), language=language)
    progress_value = get_progress_value(str(status.get("status", "pending")))
    safe_task_id = html.escape(task_id)
    safe_route = html.escape(str(status.get("route_decision") or t(language, "task.not_decided")))
    safe_updated = html.escape(str(status.get("updated_at") or t(language, "task.na")))
    safe_detail = html.escape(meta["description"])

    st.markdown(
        (
            "<div class='ops-panel'>"
            "<div class='ops-header'>"
            "<div>"
            f"<div class='ops-title'>{html.escape(t(language, 'panel.title'))}</div>"
            f"<div class='ops-subtitle'>{html.escape(t(language, 'panel.subtitle'))}</div>"
            "</div>"
            "</div>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )
    header_left, header_right = st.columns([5, 1])
    with header_left:
        st.markdown(f"`{safe_task_id}`")
        render_status_badge(str(status.get("status", "pending")), language)
        st.caption(safe_detail)
    with header_right:
        if st.button(t(language, "button.refresh_task"), key=f"refresh_{task_id}", width="stretch"):
            rerun()

    st.progress(progress_value / 100.0, text=f"{meta['label']} {progress_value}%")
    st.markdown(
        (
            "<div class='meta-grid'>"
            f"<div class='meta-card'><div class='meta-label'>{html.escape(t(language, 'field.route'))}</div><div class='meta-value'>{safe_route}</div></div>"
            f"<div class='meta-card'><div class='meta-label'>{html.escape(t(language, 'field.updated'))}</div><div class='meta-value'>{safe_updated}</div></div>"
            f"<div class='meta-card'><div class='meta-label'>{html.escape(t(language, 'field.human_input'))}</div><div class='meta-value'>{html.escape(t(language, 'field.required') if status.get('needs_human_input') else t(language, 'field.not_required'))}</div></div>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def render_approval_body(task_id: str, status: dict[str, Any], logs: dict[str, Any], language: str) -> None:
    payload = extract_approval_payload(logs)
    summary = build_approval_summary(status, logs, language=language) or t(language, "approval.default_summary")

    st.markdown(f"### {t(language, 'approval.title')}")
    render_status_badge(str(status.get("status", "waiting_approval")), language)
    st.markdown(
        f"<div class='approval-summary'>{html.escape(summary)}</div>",
        unsafe_allow_html=True,
    )

    if payload.get("dry_run"):
        dry_run = payload["dry_run"]
        if isinstance(dry_run, dict) and dry_run.get("command"):
            st.caption(t(language, "approval.dry_run"))
            st.code(str(dry_run["command"]), language="bash")

    approve_col, reject_col = st.columns(2)
    with approve_col:
        if st.button(t(language, "button.approve"), key=f"approve_{task_id}", type="primary", width="stretch"):
            api_post(f"/api/v1/approve/{task_id}", {"approve": True, "acknowledge_risk": True})
            rerun()
    with reject_col:
        if st.button(t(language, "button.reject"), key=f"reject_{task_id}", width="stretch"):
            api_post(
                f"/api/v1/approve/{task_id}",
                {"approve": False, "acknowledge_risk": True, "reason": "operator rejected"},
            )
            rerun()


def render_approval_overlay(task_id: str, status: dict[str, Any], logs: dict[str, Any], language: str) -> None:
    if hasattr(st, "dialog"):

        @st.dialog(t(language, "approval.title"), width="large")
        def _approval_dialog() -> None:
            render_approval_body(task_id, status, logs, language)

        _approval_dialog()
        return

    st.markdown("---")
    render_approval_body(task_id, status, logs, language)


def render_logs(logs: dict[str, Any], language: str) -> None:
    st.markdown(f"<div class='section-label'>{html.escape(t(language, 'section.execution_timeline'))}</div>", unsafe_allow_html=True)
    items = logs.get("items", [])
    if not items:
        st.markdown(f"<div class='empty-state'>{html.escape(t(language, 'empty.logs'))}</div>", unsafe_allow_html=True)
        return

    for index, item in enumerate(items):
        label = f"{item['step']} - {item['message']}"
        with st.expander(label, expanded=index >= max(len(items) - 3, 0)):
            st.markdown(f"<div class='log-step'>{html.escape(item['step'])}</div>", unsafe_allow_html=True)
            st.json(item)


def render_task_detail(task_id: str, language: str) -> None:
    status = api_get(f"/api/v1/status/{task_id}")
    if not isinstance(status, dict):
        return

    logs = api_get(f"/api/v1/logs/{task_id}", limit=100)
    if not isinstance(logs, dict):
        logs = {"items": []}

    render_status_panel(task_id, status, language)

    actions_col, summary_col = st.columns([1, 2])
    with actions_col:
        if st.button(t(language, "button.cancel_task"), key=f"cancel_{task_id}", width="stretch"):
            api_post(f"/api/v1/cancel/{task_id}", {})
            rerun()
    with summary_col:
        st.markdown(f"<div class='section-label'>{html.escape(t(language, 'section.status_snapshot'))}</div>", unsafe_allow_html=True)
        st.json(status)

    if status.get("needs_human_input"):
        render_approval_overlay(task_id, status, logs, language)

    render_logs(logs, language)


def render_chat_tab(language: str) -> None:
    with st.form("chat_form", clear_on_submit=True):
        query = st.text_area(
            t(language, "input.query"),
            height=120,
            placeholder=t(language, "input.query_placeholder"),
        )
        submitted = st.form_submit_button(t(language, "button.submit_task"), type="primary")
    if submitted and query.strip():
        submit_task(query.strip())
        rerun()

    selected = st.session_state.get("selected_task")
    if selected:
        render_task_detail(selected, language)
    else:
        st.markdown(
            f"<div class='empty-state'>{html.escape(t(language, 'empty.task'))}</div>",
            unsafe_allow_html=True,
        )


def render_audit_tab(language: str) -> None:
    history = api_get("/api/v1/history", limit=50)
    if isinstance(history, list):
        st.markdown(f"<div class='section-label'>{html.escape(t(language, 'section.recent_tasks'))}</div>", unsafe_allow_html=True)
        st.dataframe(history, hide_index=True, width="stretch")


def render_cluster_tab(language: str) -> None:
    overview = api_get("/api/v1/cluster/overview")
    switcher = api_get("/api/v1/cluster/switcher")
    cols = st.columns(4)
    if isinstance(overview, dict):
        for index, key in enumerate(["pods", "nodes", "deployments", "alerting"]):
            cols[index].metric(key.upper(), overview.get(key, 0))
    if isinstance(switcher, dict):
        st.markdown(f"<div class='section-label'>{html.escape(t(language, 'section.cluster_switcher'))}</div>", unsafe_allow_html=True)
        st.dataframe(switcher["clusters"], hide_index=True, width="stretch")


def render_sidebar(language: str) -> None:
    with st.sidebar:
        st.markdown(f"## {t(language, 'sidebar.queue')}")
        if st.button(t(language, "sidebar.refresh"), width="stretch"):
            rerun()
        for task_id in st.session_state["tasks"][:10]:
            if st.button(task_id, key=f"task_{task_id}", width="stretch"):
                st.session_state["selected_task"] = task_id
                rerun()


def render_topbar(language: str) -> str:
    title_col, lang_col = st.columns([6, 1.6])
    with title_col:
        st.title(t(language, "app.title"))
        st.caption(t(language, "app.caption"))
    with lang_col:
        selected_language = st.radio(
            "Language",
            options=["zh", "en"],
            index=0 if language == "zh" else 1,
            horizontal=True,
            label_visibility="collapsed",
            format_func=lambda code: t(code, f"lang.{code}"),
            key="language_switcher",
        )
    normalized = normalize_language(selected_language)
    st.session_state["language"] = normalized
    return normalized


def main() -> None:
    st.set_page_config(page_title="K8s-Ops Agent", page_icon="K", layout="wide")
    st.session_state.setdefault("tasks", [])
    st.session_state.setdefault("session_id", "local-session")
    st.session_state.setdefault("selected_task", None)
    st.session_state.setdefault("language", "zh")

    inject_theme()
    language = render_topbar(get_language())

    render_sidebar(language)

    chat_tab, audit_tab, cluster_tab = st.tabs(
        [t(language, "tabs.operations"), t(language, "tabs.audit"), t(language, "tabs.cluster")]
    )
    with chat_tab:
        render_chat_tab(language)
    with audit_tab:
        render_audit_tab(language)
    with cluster_tab:
        render_cluster_tab(language)

    time.sleep(0.2)


main()
