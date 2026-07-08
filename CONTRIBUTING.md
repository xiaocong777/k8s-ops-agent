# Contributing

欢迎贡献！以下是参与 K8s-Ops Agent 开发的指南。

## 开发环境

```bash
cp .env.example .env
uv sync --extra dev
```

## 代码规范

- Python 3.12+，类型提示必须使用 `from __future__ import annotations`
- 代码格式化：`uv run ruff format .`
- 代码检查：`uv run ruff check .`
- 行长度限制 100 字符

## 测试

```bash
# 运行全部测试
uv run pytest

# 运行特定测试
uv run pytest tests/test_graph.py -v

# 带覆盖率
uv run pytest --cov=src/k8s_ops_agent --cov-report=term-missing
```

## 提交流程

1. Fork 本仓库
2. 创建功能分支：`git checkout -b feat/your-feature`
3. 编写代码和测试
4. 确保测试通过：`uv run pytest`
5. 运行代码检查：`uv run ruff check .`
6. 提交 PR，描述变更内容和动机

## 项目约定

- 新功能需要补充对应测试
- 配置项统一放在 `config.py` 的 `Settings` 类中
- 任务状态用 `AgentState` TypedDict 传递
- 异步数据库操作通过 `get_session()` 获取 SQLAlchemy 会话
- 添加新 k8s 工具时需同时在 `tools/safety.py` 中注册安全级别
