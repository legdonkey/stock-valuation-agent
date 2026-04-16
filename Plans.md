# Plans — 股票估值分析 Agent

## Current Sprint

### Phase 1: 项目基础搭建
- [x] 初始化 Python 项目（uv + pyproject.toml）
- [x] 确定 Agent 框架选型（LangChain + LangGraph）
- [x] 搭建基础 Agent 骨架

### Phase 2: 数据源接入
- [x] 股票行情 + 财务指标工具（腾讯行情 API）
- [x] 研报数据获取工具（东方财富搜索 API）
- [x] 新闻数据获取工具（东方财富搜索 API）
- [x] K线行情数据获取工具（新浪财经 API）

### Phase 3: 分析能力
- [x] 技术面分析（MA/MACD/RSI/KDJ/布林带 + 趋势判断 + 支撑阻力位）
- [x] 估值模型（PE/PB历史百分位 + 简易DCF + 同行业对比）
- [x] 新闻情绪分析（关键词打分 + 量价关系 + 综合评级）
- [x] 基本面分析（ROE推算 + 每股收益/净资产推算）

### Phase 4: 整合输出
- [x] 综合估值报告生成（Agent自动调用多工具并整合）
- [x] 交互式问答
- [x] 多股票对比分析（compare_peers 工具）

## Backlog
- 行业板块分析
- 定时监控与提醒

## Archive
（已完成任务归档区）
