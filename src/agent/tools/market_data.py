"""K 线行情数据工具

数据来源：新浪财经 K 线接口
"""

from langchain_core.tools import tool

from agent.tools.http_client import fetch_json

# 新浪 K 线 API 的周期参数映射
_PERIOD_MAP = {
    "daily": 240,    # 日K
    "weekly": 1200,  # 周K
    "monthly": 7200, # 月K
    "60min": 60,     # 60分钟K
}


@tool
def get_kline_data(symbol: str, period: str = "daily", count: int = 30) -> str:
    """获取股票 K 线行情数据，包括日期、开盘价、收盘价、最高价、最低价、成交量。

    Args:
        symbol: 股票代码，如 "600519"
        period: K 线周期，可选 "daily"（日K）、"weekly"（周K）、"monthly"（月K）、"60min"
        count: 返回的 K 线数量，默认 30 根
    """
    try:
        scale = _PERIOD_MAP.get(period, 240)
        prefix = "sh" if symbol.startswith("6") else "sz"
        url = (
            f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
            f"CN_MarketData.getKLineData?"
            f"symbol={prefix}{symbol}&scale={scale}&ma=no&datalen={count}"
        )
        data = fetch_json(
            url,
            headers={"Referer": "https://finance.sina.com.cn"},
        )

        if not data:
            return f"未获取到 {symbol} 的 K 线数据。"

        period_name = {"daily": "日K", "weekly": "周K", "monthly": "月K", "60min": "60分钟K"}.get(period, period)
        lines = [f"【{symbol} 近{len(data)}根{period_name}线数据】"]
        lines.append(f"{'日期':<12} {'开盘':>8} {'最高':>8} {'最低':>8} {'收盘':>8} {'成交量':>10}")
        lines.append("-" * 62)
        for row in data:
            lines.append(
                f"{row['day']:<12} {row['open']:>8} {row['high']:>8} "
                f"{row['low']:>8} {row['close']:>8} {int(row['volume']):>10}"
            )

        # 添加简要统计
        closes = [float(r["close"]) for r in data]
        highs = [float(r["high"]) for r in data]
        lows = [float(r["low"]) for r in data]
        lines.append("-" * 62)
        lines.append(f"区间最高: {max(highs)}  区间最低: {min(lows)}")
        lines.append(f"期末收盘: {closes[-1]}  期初收盘: {closes[0]}")
        change_pct = (closes[-1] - closes[0]) / closes[0] * 100
        lines.append(f"区间涨跌幅: {change_pct:+.2f}%")

        return "\n".join(lines)
    except Exception as e:
        return f"获取 {symbol} K线数据失败: {e}"
