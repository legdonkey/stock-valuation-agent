# 股票估值分析 Agent

## Project Overview
整合财报、研报、新闻、K线数据，分析股票当前估值水平的 AI Agent。

## Tech Stack
- Language: Python 3.12+
- Package Manager: uv
- Agent Framework: TBD (LangChain / LangGraph / custom)
- Data Sources: 财报数据、研报、新闻、K线行情

## Project Structure
```
stock/
├── CLAUDE.md           # 项目配置
├── Plans.md            # 任务管理
├── pyproject.toml      # Python 项目配置
├── src/
│   └── agent/          # Agent 核心代码
│       ├── __init__.py
│       ├── main.py     # 入口
│       ├── tools/      # Agent 工具（数据获取等）
│       └── prompts/    # Prompt 模板
├── tests/              # 测试
└── data/               # 本地数据缓存
```

## Commands
```bash
# 安装依赖
uv sync

# 运行
uv run python -m agent.main

# 测试
uv run pytest
```

## Rules
- 使用中文注释和文档
- 遵循 PEP 8 代码规范
- Agent 工具函数需有清晰的 docstring
- 敏感信息（API Key 等）通过 .env 管理，不提交到 git
