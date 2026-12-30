# Agency Agents

Multi-agent collaboration framework — autonomous Agent system built on LLM APIs.

## Features

- **BaseAgent** — Abstract base with shared context management
- **SearchAgent** — Information retrieval with scored results
- **CoderAgent** — Code generation + code review
- **AnalystAgent** — Statistical analysis (sum / mean)
- **ToolRegistry** — Centralized tool registration and lookup
- **OrchestratorRunner** — Parallel/serial multi-agent execution
- **GitHub Actions CI** — Tests on Python 3.10/3.11/3.12 + ruff linting
- **Codecov coverage** — Tracks test coverage per PR

## Quick Start

```bash
git clone https://github.com/styleeye88/agentic-agents.git
cd agentic-agents
pip install -e ".[dev]"
pytest -v
python examples/example.py
```

## Project Structure

```
agentic-agents/
├── agents/                 # Core agent implementations
│   ├── __init__.py
│   ├── base.py             # BaseAgent abstract class
│   ├── search_agent.py     # Search & retrieval agent
│   ├── coder_agent.py      # Code generation & review
│   └── analyst_agent.py    # Statistical analysis
├── tools/                  # Tool registry
│   ├── __init__.py
│   └── registry.py
├── orchestrator/           # Multi-agent scheduler
│   ├── __init__.py
│   └── runner.py
├── examples/               # Usage examples
│   ├── __init__.py
│   └── example.py
├── tests/                  # Unit tests (7 passing)
├── .github/workflows/      # GitHub Actions (CI + Coverage)
├── pyproject.toml
├── requirements.txt
└── README.md
```

## Running Locally

```bash
# Install
pip install -e ".[dev]"

# Run tests
pytest -v

# Run linter
ruff check .

# Run example
python examples/example.py
```

## 锦澜控股任务桌面应用

独立的 Electron 桌面应用位于 `apps/jinlan-task/`：

```bash
cd apps/jinlan-task
npm install
npm start
```

## 锦澜控股任务智能体

在仓库中通过 `JinlanTaskAgent` 管理锦澜集团任务：

```python
from agents import JinlanTaskAgent

agent = JinlanTaskAgent()
print(agent.run({
    "action": "create",
    "title": "集团年度战略规划终稿",
    "department": "战略发展部",
    "owner": "张明",
    "due_date": "2026-12-31",
    "status": "progress",
}))
print(agent.run({"action": "summary"}))
```

智能体默认将台账保存在用户目录 `~/.jinlan-task/ledger.json`，也可以通过
`JinlanTaskAgent(storage_path="...")` 指定位置。支持 `register_entity`、
`register_trademark`、`link_trademark`、`ledger` 等操作，任务可关联营业执照主体
和商标；关联运营任务前需先登记主体与商标的运营关系。

运营任务可同步为 GitHub Issue（本地台账是主数据，不会自动从 Issue 拉取变更）。
设置 `GITHUB_TOKEN`（需要目标仓库 Issues 写入权限）和 `GITHUB_REPOSITORY=owner/repo`，
然后调用 `agent.run({"action": "sync_task_to_github", "task_id": "1"})`；
`sync_all_to_github` 可同步所有任务。也可在初始化时传入
`auto_sync_github=True`，让新任务及已关联 Issue 的状态更新自动同步。

## License

MIT
