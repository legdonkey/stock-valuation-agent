"""Agent 工具集 — 数据获取与分析"""

from agent.tools.market_data import get_kline_data
from agent.tools.news import search_research_reports, search_stock_news
from agent.tools.sentiment import analyze_sentiment
from agent.tools.stock_info import get_financial_indicators, get_stock_info
from agent.tools.technical import analyze_technical
from agent.tools.valuation import analyze_valuation, compare_peers

ALL_TOOLS = [
    # 数据获取
    get_stock_info,
    get_financial_indicators,
    get_kline_data,
    search_stock_news,
    search_research_reports,
    # 分析能力
    analyze_technical,
    analyze_valuation,
    compare_peers,
    analyze_sentiment,
]
