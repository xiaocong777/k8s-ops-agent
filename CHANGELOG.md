# Changelog

采用 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/) 格式。

## [0.1.0] - 2026-07-08

### 新增

- FastAPI 异步任务提交与状态查询 API
- Celery + Redis 异步任务执行管道
- SSE 实时事件流 + WebSocket 备用通道
- LangGraph 三路由 Agent 框架（chat → diagnose → execute）
- 安全三级分级（safe/caution/dangerous）+ 人工审批流
- 熔断器（按 scope 隔离，可配置阈值和恢复时间）
- 规则引擎诊断（CrashLoopBackOff / ImagePullBackOff / Pending）
- 多集群配置解析
- Streamlit 深色模式运维控制台 + 中英双语 i18n
- PostgreSQL 持久化（任务状态、操作日志、审计记录）
- Docker Compose 5 服务编排（含健康检查）
- Pytest 异步测试套件
- K8s 只读工具（Pods / Nodes / Events / Logs）
