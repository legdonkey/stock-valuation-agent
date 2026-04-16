# 股票估值分析 Agent

基于 LangChain + LangGraph 构建的智能股票估值分析 Agent，整合财报、研报、新闻、K线等多维度数据，对 A 股股票进行全面估值分析。

## 功能概览

| 维度 | 能力 | 工具 |
|------|------|------|
| **基本面** | 实时行情、PE/PB/市值、财务指标 | `get_stock_info` `get_financial_indicators` |
| **估值模型** | PE/PB历史百分位、简易DCF、同行对比 | `analyze_valuation` `compare_peers` |
| **技术面** | MA/MACD/RSI/KDJ/布林带、趋势判断、支撑阻力位 | `analyze_technical` |
| **情绪面** | 新闻关键词打分、量价关系分析、综合情绪评级 | `analyze_sentiment` |
| **消息面** | 新闻搜索、研报搜索 | `search_stock_news` `search_research_reports` |
| **行情数据** | 日K/周K/月K/60分钟K线 | `get_kline_data` |

## 架构

```
用户输入
  │
  ▼
┌─────────────────────────────────────────────┐
│  LangGraph ReAct Agent                      │
│  ┌─────────┐  ┌──────────┐  ┌───────────┐  │
│  │ GLM-5.1 │──│ LangGraph│──│  9 Tools  │  │
│  │  (LLM)  │  │  (ReAct) │  │           │  │
│  └─────────┘  └──────────┘  └───────────┘  │
└─────────────────────────────────────────────┘
        │                │
        ▼                ▼
┌──────────────┐  ┌──────────────────────┐
│ 智谱 BigModel │  │   数据源             │
│   API        │  │ ├ 腾讯行情 API        │
│              │  │ ├ 新浪财经 K线 API    │
│              │  │ └ 东方财富搜索 API    │
└──────────────┘  └──────────────────────┘
```

## 项目结构

```
stock/
├── CLAUDE.md               # 项目配置
├── Plans.md                # 任务管理
├── pyproject.toml          # Python 项目配置（uv + hatchling）
├── .env                    # 环境变量（API Key 等）
├── report/                 # 自动生成的分析报告（Markdown）
├── src/
│   └── agent/
│       ├── __init__.py
│       ├── main.py         # 入口（交互式 REPL）
│       ├── graph.py        # Agent 定义（create_react_agent）
│       ├── prompts/
│       │   ├── __init__.py
│       │   └── system.py   # 系统 Prompt
│       └── tools/
│           ├── __init__.py         # 工具注册
│           ├── http_client.py      # 统一 HTTP 客户端
│           ├── stock_info.py       # 股票行情 + 财务指标
│           ├── market_data.py      # K线行情数据
│           ├── news.py             # 新闻 + 研报搜索
│           ├── technical.py        # 技术面分析（MA/MACD/RSI/KDJ/布林带）
│           ├── valuation.py        # 估值模型（PE百分位/DCF/同行对比）
│           └── sentiment.py        # 情绪分析（新闻打分/量价关系）
└── tests/                  # 测试
```

## 快速开始

### 1. 安装依赖

```bash
# 需要 Python 3.12 ~ 3.14
uv sync
```

### 2. 配置环境变量

创建 `.env` 文件：

```env
OPENAI_API_KEY=你的API Key
OPENAI_API_BASE=https://open.bigmodel.cn/api/paas/v4/
LLM_MODEL=GLM-5.1
```

> 当前默认使用智谱 BigModel 的 GLM-5.1 模型，也支持任何 OpenAI 兼容接口。

### 3. 运行

```bash
uv run python -m agent.main
```

### 使用示例

```
你> 全面分析一下贵州茅台
  [工具调用] get_stock_info: ...
  [工具调用] analyze_valuation: ...
  [工具调用] analyze_technical: ...
  [工具调用] analyze_sentiment: ...
Agent> 【贵州茅台综合估值分析报告】...
  📄 报告已保存: report/2026-04-16_600519.md

你> 对比茅台、五粮液、泸州老窖的估值
  [工具调用] compare_peers: ...
Agent> 【同行业估值对比（3只）】...
  📄 报告已保存: report/2026-04-16_000858_000568.md

你> 帮我看看600519最近有什么新闻
  [工具调用] search_stock_news: ...
Agent> 【600519近期新闻】...
  📄 报告已保存: report/2026-04-16_600519.md
```

### 报告自动保存

每次对话完成后，分析报告会自动保存到 `report/` 目录，格式为 Markdown。

**文件名规则**：`YYYY-MM-DD_股票代码或关键词.md`

| 输入示例 | 生成文件名 |
|---------|-----------|
| `全面分析一下贵州茅台600519` | `2026-04-16_600519.md` |
| `对比000858和000568` | `2026-04-16_000858_000568.md` |
| `茅台和五粮液哪个更值得买` | `2026-04-16_茅台和五粮液.md` |

**报告内容包含**：生成时间、用户提问、工具调用记录、分析结果、免责声明。

## 技术实现要点

### 数据源策略

| 数据源 | 接入方式 | 用途 |
|--------|---------|------|
| 腾讯行情 API | urllib + GBK 解码 | 实时行情、PE/PB/市值 |
| 新浪财经 API | urllib + JSON | K线数据（日/周/月/60分钟） |
| 东方财富搜索 API | subprocess + curl | 新闻搜索、研报搜索 |

> 东方财富 API 存在 TLS 指纹检测，Python 原生 HTTP 库会被拦截，因此通过 subprocess 调用 curl 绕过。

### 纯 Python 技术指标

所有技术指标（MA、EMA、MACD、RSI、KDJ、布林带）均为纯 Python 实现，不依赖 numpy/pandas，保持轻量。

### 估值模型

- **PE/PB 历史百分位**：基于近36个月月K线数据推算历史PE区间
- **简易 DCF**：基于当前 EPS，分保守(5%)、中性(10%)、乐观(15%)三种增长率，10%折现率 + 3%永续增长
- **同行对比**：多股票 PE/PB 横向对比，判断相对高估/低估

## 功能更新时间线

| 时间 | 版本 | 更新内容 |
|------|------|---------|
| 2025-04 | v0.1.0-alpha | 项目初始化，uv + pyproject.toml 项目管理，LangChain + LangGraph 框架选型 |
| 2025-04 | v0.1.0-beta1 | 数据源接入：腾讯行情（实时行情/PE/PB/市值）、新浪K线（日/周/月/60分钟）、东方财富（新闻/研报搜索） |
| 2025-04 | v0.1.0-beta2 | 技术面分析：MA(5/10/20/60)、MACD(12,26,9)、RSI(14 Wilder平滑)、KDJ(9,3,3)、布林带(20,2)、趋势判断、支撑/阻力位 |
| 2025-04 | v0.1.0-beta3 | 估值模型：PE/PB历史百分位（36个月）、简易DCF（3种增长率）、同行对比（多股票PE/PB横向分析）、ROE推算 |
| 2025-04 | v0.1.0-beta4 | 情绪分析：新闻关键词打分（正面/负面）、量价关系分析（放量/缩量）、综合情绪评级 |
| 2025-04 | v0.1.0-rc1 | 整合输出：Agent 自动编排多工具调用、交互式问答、多股票对比分析、综合估值报告生成 |
| 2025-04 | v0.1.0 | 智谱 GLM-5.1 接入，端到端验证通过 |
| 2025-04 | v0.1.1 | 报告自动保存：分析结果自动导出为 Markdown 文件到 report/ 目录，文件名含日期和股票代码 |

## 依赖

- **Python** >= 3.12, < 3.15
- **LangChain** >= 0.3
- **LangGraph** >= 0.3
- **langchain-openai** >= 0.3
- **python-dotenv** >= 1.0

## 免责声明

本项目仅供学习和研究使用，所有分析结果仅供参考，不构成任何投资建议。投资有风险，入市需谨慎。
