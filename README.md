# K8s-Ops Agent

<p align="center">
  <strong>基于 LangGraph 的多 Agent Kubernetes 智能运维系统</strong><br>
  异步任务闭环 &middot; 安全分级 &middot; 人工审批 &middot; 实时事件流
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.12-blue" alt="Python 3.12">
  <img src="https://img.shields.io/badge/framework-LangGraph-orange" alt="LangGraph">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT License">
</p>

---

## 目录

- [动机](#动机)
- [系统架构](#系统架构)
- [目录结构](#目录结构)
- [核心设计决策](#核心设计决策)
- [快速启动](#快速启动)
- [API 文档](#api-文档)
- [当前状态与演进方向](#当前状态与演进方向)
- [License](#license)

---

## 动机

Kubernetes 运维面临三个核心矛盾：

1. **安全 vs 效率**：写操作风险高，但人工审批拖慢响应速度
2. **信息过载**：Pod 状态、Event、Log 分散在多个维度，排查链路长
3. **工具碎片化**：`kubectl`、Lens、Grafana、告警平台各自独立，缺乏统一编排

K8s-Ops Agent 尝试用一个 **Agent 编排框架** 来解决这些问题：
通过路由诊断-执行三阶段，在安全分级+人工审批的约束下，让 Agent 自主完成从问题发现到修复的闭环。

本项目目前处于 **框架验证阶段**，已跑通完整链路，但 Agent 决策层和 K8s 写操作仍为 stub 实现，详见[当前状态与演进方向](#当前状态与演进方向)。

---

## 系统架构

```mermaid
graph TD
    subgraph 用户入口
        UI[Streamlit 运维控制台]
        CLI[HTTP API 直接调用]
    end

    subgraph API 层
        FAST[FastAPI REST API]
        SSE[SSE 事件流]
        WS[WebSocket 事件流]
    end

    subgraph 任务引擎
        BROKER[(Redis 消息代理)]
        WORKER[Celery Worker]
    end

    subgraph Agent 编排
        ROUTE["Router<br/>关键词路由 → chat/diagnose/execute"]
        DIAG["Diagnoser<br/>收集集群快照 + 规则诊断"]
        EXEC["Executor<br/>安全分级 + 干运行 + 审批"]
    end

    subgraph 安全护栏
        SAFE["Safety Classifier<br/>safe / caution / dangerous"]
        CB["Circuit Breaker<br/>按 scope 隔离计数"]
        APPR["Approval Flow<br/>人工确认 + 原因审计"]
    end

    subgraph 持久层
        PG[(PostgreSQL<br/>任务状态 / 审计日志)]
    end

    subgraph K8s 交互
        READ["K8s Read<br/>Pods / Nodes / Events / Logs"]
        WRITE["K8s Write<br/>restart / scale / delete / patch"]
        DRYRUN["Dry Run<br/>kubectl --dry-run=server"]
    end

    UI --> FAST
    CLI --> FAST
    FAST --> SSE
    FAST --> WS
    FAST --> BROKER
    SSE --> PG
    WS --> PG
    BROKER --> WORKER
    WORKER --> ROUTE
    ROUTE --> DIAG
    ROUTE --> EXEC
    DIAG --> READ
    EXEC --> SAFE
    SAFE --> CB
    CB --> APPR
    APPR -->|approved| EXEC
    APPR -->|rejected| PG
    EXEC --> DRYRUN
    DRYRUN --> WRITE
    DIAG --> PG
    EXEC --> PG
    READ --> PG
```

**核心流程：**

1. 用户提交自然语言查询 → FastAPI 生成 `task_id`，投递到 Celery
2. Worker 消费任务 → Router 路由到 `chat` / `diagnose` / `execute`
3. Diagnose 模式：收集 Pod/Node/Event/Log 快照 → 规则引擎诊断 → 生成建议动作
4. Execute 模式：安全分级 → 熔断器检查 → 危险操作触发 dry-run + 人工审批
5. 全过程通过 **SSE/WebSocket 实时推送** 事件，落库审计

---

## 目录结构

```
k8s-ops-agent/
├── src/k8s_ops_agent/
│   ├── agents/              # Agent 入口（路由、诊断、执行）
│   │   ├── router.py         #   查询 → chat/diagnose/execute 路由
│   │   ├── diagnoser.py      #   诊断门面
│   │   └── executor.py       #   执行门面
│   ├── api/                 # FastAPI 接口层
│   │   ├── routes.py         #   REST API（/chat, /status, /logs, /approve, /cancel, /history）
│   │   ├── schemas.py        #   Pydantic 请求/响应模型
│   │   ├── sse.py            #   SSE 事件流端点
│   │   └── websocket.py      #   WebSocket 事件流端点
│   ├── graph/               # LangGraph 节点与状态
│   │   ├── state.py          #   AgentState TypedDict 定义
│   │   ├── nodes.py          #   路由/诊断/执行节点实现
│   │   ├── graph.py          #   图编排入口 run_graph()
│   │   └── diagnosis_rules.py #  规则引擎（CrashLoopBackOff / ImagePullBackOff / Pending）
│   ├── infrastructure/      # 基础设施
│   │   ├── postgres_client.py #  SQLAlchemy async 数据模型 + 会话
│   │   ├── redis_client.py   #   Redis 发布订阅 + 事件流
│   │   ├── audit_logger.py   #   任务 CRUD + 日志记录 + 动作审计
│   │   ├── circuit_breaker.py #  熔断器（按 scope 隔离、可配置阈值）
│   │   └── cluster_registry.py # 多集群配置解析
│   ├── tools/               # K8s 交互工具
│   │   ├── k8s_read.py       #   只读操作（get_pods, get_nodes, get_events, get_logs）
│   │   ├── k8s_write.py      #   写操作（stub）
│   │   ├── safety.py         #   安全分级器（safe/caution/dangerous 三级）
│   │   ├── dryrun.py         #   kubectl --dry-run=server 模拟
│   │   └── analysis.py       #   日志分析工具（stub）
│   ├── k8s/                 # K8s 客户端抽象
│   │   ├── client.py         #   KubernetesClient 封装
│   │   └── safety.py         #   安全门面
│   ├── ui/                  # Streamlit 运维控制台
│   │   ├── app.py            #   主页面（深色模式、任务提交、状态监控、审批操作）
│   │   ├── i18n.py           #   中英双语翻译表
│   │   └── view_models.py    #   状态映射、审批摘要提取
│   ├── config.py             # Pydantic Settings 配置中心
│   ├── celery_app.py         # Celery 应用工厂
│   ├── tasks.py              # Celery 异步任务（process_task / resume_task）
│   └── main.py               # FastAPI 应用入口
├── tests/                   # 测试套件
│   ├── test_api.py           #   API 端点测试
│   ├── test_tasks.py         #   异步任务流程测试
│   ├── test_tools.py         #   工具函数 + 熔断器测试
│   ├── test_graph.py         #   Agent 节点测试
│   ├── test_diagnosis_rules.py # 诊断规则测试
│   ├── test_cluster_registry.py # 集群注册测试
│   ├── test_deployment_config.py # Docker Compose 配置验证
│   └── conftest.py           #   Pytest fixture（TestClient）
├── scripts/                 # 辅助脚本
├── docs/                    # 文档
├── docker-compose.yml       # 5 服务编排（redis + postgres + api + worker + streamlit）
├── Dockerfile               # 单镜像构建
├── pyproject.toml           # 项目元数据 + 依赖 + Ruff/Pytest 配置
├── .env.example             # 环境变量模板
├── .gitignore
└── README.md
```

---

## 核心设计决策

### 1. 为什么用 Celery 而不是纯 async？

Kubernetes 操作（尤其是诊断时需要拉取大量 Pod/Event/Log）可能耗时数秒到数十秒。Celery 将长任务从 HTTP 请求线程中剥离，API 立即返回 `task_id`，前端通过 SSE 轮询进度。

**权衡**：增加了部署复杂度（需要 Redis + Worker），但避免了 FastAPI 线程池被长任务耗尽。

### 2. 安全分级体系

| 级别 | 条件 | 响应 |
|------|------|------|
| `safe` | `get`/`describe`/`logs` 等只读操作 | 自动执行 |
| `caution` | `scale`/`restart`/`rollout` 等可变操作 | 自动执行，记录审计 |
| `dangerous` | `delete`/`patch`/`drain` 或全局作用域 | **dry-run + 人工审批** |

### 3. 熔断器设计

```python
breaker = get_circuit_breaker("k8s.write:delete", failure_threshold=3)
# 同一个 scope 连续失败 3 次 → 熔断 60 秒 → 自动恢复
```

按 scope 隔离意味着 `delete` 的熔断不影响 `scale`，避免"一颗老鼠屎坏一锅粥"。

### 4. 审批流的异步 Human-in-the-Loop

- 危险操作触发 `waiting_approval` 状态
- 任务挂起，Celery 任务退出
- 用户通过 API/UI 调用 `/approve/{task_id}` → 触发新的 `resume_task`
- 审批附带 `reason` 字段，完整落库审计

### 5. 为什么是中英双语？

在实际运维场景中，同一团队可能包含不同语言背景的成员。i18n 模块设计为字典查找，后续可轻松扩展更多语言。

### 6. SSE vs WebSocket 双通道

- **SSE**：主事件流。单向、自动重连、HTTP 兼容性更好
- **WebSocket**：保留为双向通信备选（未来可用于实时交互式诊断）

---

## 快速启动

### 前置条件

- Python 3.12+
- Docker & Docker Compose（推荐）
- `uv` 包管理器（可选，也可用 pip）

### 本地开发

```bash
# 1. 配置环境变量
cp .env.example .env
# 编辑 .env 填入 OPENAI_API_KEY 等

# 2. 安装依赖
uv sync --extra dev

# 3. 启动 API
uv run uvicorn k8s_ops_agent.main:app --reload --port 8000

# 4. 另开终端，启动 Worker
uv run celery -A k8s_ops_agent.celery_app:celery_app worker -Q k8s_ops_tasks --loglevel=info

# 5. 另开终端，启动前端
uv run streamlit run src/k8s_ops_agent/ui/app.py
```

访问 `http://localhost:8000/docs` 查看 API 文档，`http://localhost:8501` 打开运维控制台。

### Docker Compose 一键启动

```bash
docker compose up --build
```

服务拓扑：

| 服务 | 端口 | 说明 |
|------|------|------|
| api | 8000 | FastAPI REST + SSE + WebSocket |
| worker | - | Celery 异步任务执行器 |
| streamlit | 8501 | 运维控制台 |
| redis | 6379 | 消息代理 + 事件发布 |
| postgres | 5432 | 任务状态 + 审计日志持久化 |

---

## API 文档

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/v1/chat` | 提交运维任务（自然语言查询） |
| `GET` | `/api/v1/status/{task_id}` | 查询任务状态 |
| `GET` | `/api/v1/logs/{task_id}` | 查询结构化任务日志 |
| `POST` | `/api/v1/approve/{task_id}` | 审批或拒绝危险操作 |
| `POST` | `/api/v1/cancel/{task_id}` | 取消任务 |
| `GET` | `/api/v1/history` | 历史任务列表 |
| `GET` | `/api/v1/cluster/overview` | 集群概览 |
| `GET` | `/api/v1/cluster/switcher` | 可用集群列表 |
| `GET` | `/api/v1/stream/{task_id}` | SSE 实时事件流 |
| `WS` | `/ws/v1/stream/{task_id}` | WebSocket 实时事件流 |

### 示例

```bash
# 提交诊断任务
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "pod web-0 crashloopbackoff error"}'

# 查看状态
curl http://localhost:8000/api/v1/status/{task_id}

# 审批危险操作
curl -X POST http://localhost:8000/api/v1/approve/{task_id} \
  -H "Content-Type: application/json" \
  -d '{"approve": true, "reason": "planned maintenance window"}'

# 监听实时事件流
curl http://localhost:8000/api/v1/stream/{task_id}
```

---

## 当前状态与演进方向

### ✅ 已完成

- [x] FastAPI 异步任务提交与状态查询（含大小写归一化）
- [x] Celery + Redis 异步任务管道
- [x] SSE 实时事件流 + WebSocket 备用通道
- [x] LangGraph 三路由框架（chat → diagnose → execute）
- [x] 关键词路由 + 规则引擎诊断（CrashLoopBackOff / ImagePullBackOff / Pending）
- [x] 安全三级分级（safe/caution/dangerous）
- [x] 人工审批流（approve/reject/reason，完整审计）
- [x] 熔断器（按 scope 隔离，可配置阈值和恢复时间）
- [x] 多集群配置解析
- [x] Docker Compose 5 服务编排（含健康检查）
- [x] Streamlit 深色模式运维控制台 + 中英双语
- [x] PostgreSQL 持久化（任务状态、操作日志、执行时间线）
- [x] Pytest 异步测试套件

### 🔶 Stub 实现（待接入真实逻辑）

| 模块 | 当前实现 | 计划方向 |
|------|----------|----------|
| `agents/router.py` | 关键词规则匹配 | 接入 LLM（GPT-4o / Qwen）做语义路由 |
| `agents/diagnoser.py` | 规则引擎诊断 | LLM + 上下文增强诊断 |
| `agents/executor.py` | 模拟执行结果 | 对接真实 K8s API 执行 |
| `tools/k8s_write.py` | 返回字符串 | 调用 `kubernetes` client 执行写操作 |
| `tools/analysis.py` | 计数返回 | LLM 驱动的日志分析与根因推断 |
| `tools/dryrun.py` | 拼接 kubectl 命令 | 执行真实 `--dry-run=server` |

### 🗺️ 路线图

- [ ] **LLM 驱动路由**：替换关键词匹配为 LLM 意图识别
- [ ] **多轮对话诊断**：Agent 可追问用户补充信息
- [ ] **RAG 知识库**：接入 Runbook/运维文档辅助诊断
- [ ] **K8s 写操作**：对接真实 API 执行 scale/restart/rollout
- [ ] **Prometheus/Grafana 集成**：指标驱动的告警诊断
- [ ] **Slack/钉钉集成**：审批通知推送
- [ ] **RBAC 权限**：按角色限制可执行操作

---

## License

MIT License - 详见 [LICENSE](./LICENSE)
