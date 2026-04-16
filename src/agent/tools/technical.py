"""技术面分析工具

基于 K 线数据计算技术指标：MA、MACD、RSI、KDJ、布林带。
纯 Python 实现，不依赖 pandas/numpy。
"""

from langchain_core.tools import tool

from agent.tools.http_client import fetch_json


def _fetch_kline(symbol: str, count: int = 120) -> list[dict]:
    """获取日K线原始数据。"""
    prefix = "sh" if symbol.startswith("6") else "sz"
    url = (
        f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
        f"CN_MarketData.getKLineData?"
        f"symbol={prefix}{symbol}&scale=240&ma=no&datalen={count}"
    )
    return fetch_json(url, headers={"Referer": "https://finance.sina.com.cn"})


def _ema(values: list[float], period: int) -> list[float]:
    """指数移动平均线。"""
    result = [values[0]]
    k = 2 / (period + 1)
    for v in values[1:]:
        result.append(v * k + result[-1] * (1 - k))
    return result


def _calc_ma(closes: list[float], periods: list[int]) -> dict[int, list[float | None]]:
    """简单移动平均线。"""
    ma = {}
    for p in periods:
        line = []
        for i in range(len(closes)):
            if i < p - 1:
                line.append(None)
            else:
                line.append(sum(closes[i - p + 1 : i + 1]) / p)
        ma[p] = line
    return ma


def _calc_macd(
    closes: list[float], fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[list[float], list[float], list[float]]:
    """MACD 指标：DIF, DEA, MACD柱。"""
    ema_fast = _ema(closes, fast)
    ema_slow = _ema(closes, slow)
    dif = [f - s for f, s in zip(ema_fast, ema_slow)]
    dea = _ema(dif, signal)
    macd_bar = [(d - e) * 2 for d, e in zip(dif, dea)]
    return dif, dea, macd_bar


def _calc_rsi(closes: list[float], period: int = 14) -> list[float | None]:
    """RSI 相对强弱指标（Wilder 平滑法）。"""
    result: list[float | None] = [None]
    deltas = []
    avg_gain = 0.0
    avg_loss = 0.0
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gain = max(diff, 0)
        loss = max(-diff, 0)
        deltas.append((gain, loss))
        if i < period:
            result.append(None)
        elif i == period:
            avg_gain = sum(g for g, _ in deltas) / period
            avg_loss = sum(l for _, l in deltas) / period
            if avg_loss == 0:
                result.append(100.0)
            else:
                result.append(100 - 100 / (1 + avg_gain / avg_loss))
        else:
            avg_gain = (avg_gain * (period - 1) + gain) / period
            avg_loss = (avg_loss * (period - 1) + loss) / period
            if avg_loss == 0:
                result.append(100.0)
            else:
                result.append(100 - 100 / (1 + avg_gain / avg_loss))
    return result


def _calc_kdj(
    highs: list[float], lows: list[float], closes: list[float], period: int = 9
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    """KDJ 随机指标。"""
    k_vals: list[float | None] = []
    d_vals: list[float | None] = []
    j_vals: list[float | None] = []
    prev_k, prev_d = 50.0, 50.0
    for i in range(len(closes)):
        if i < period - 1:
            k_vals.append(None)
            d_vals.append(None)
            j_vals.append(None)
            continue
        h_max = max(highs[i - period + 1 : i + 1])
        l_min = min(lows[i - period + 1 : i + 1])
        if h_max == l_min:
            rsv = 50.0
        else:
            rsv = (closes[i] - l_min) / (h_max - l_min) * 100
        k = 2 / 3 * prev_k + 1 / 3 * rsv
        d = 2 / 3 * prev_d + 1 / 3 * k
        j = 3 * k - 2 * d
        k_vals.append(round(k, 2))
        d_vals.append(round(d, 2))
        j_vals.append(round(j, 2))
        prev_k, prev_d = k, d
    return k_vals, d_vals, j_vals


def _calc_boll(
    closes: list[float], period: int = 20, multiplier: float = 2.0
) -> tuple[list[float | None], list[float | None], list[float | None]]:
    """布林带：中轨(MA)、上轨、下轨。"""
    mid: list[float | None] = []
    upper: list[float | None] = []
    lower: list[float | None] = []
    for i in range(len(closes)):
        if i < period - 1:
            mid.append(None)
            upper.append(None)
            lower.append(None)
        else:
            window = closes[i - period + 1 : i + 1]
            ma = sum(window) / period
            std = (sum((x - ma) ** 2 for x in window) / period) ** 0.5
            mid.append(round(ma, 2))
            upper.append(round(ma + multiplier * std, 2))
            lower.append(round(ma - multiplier * std, 2))
    return mid, upper, lower


def _trend_description(ma5: float | None, ma10: float | None, ma20: float | None,
                        ma60: float | None, price: float) -> str:
    """根据均线排列判断趋势。"""
    avail = [(n, v) for n, v in [("MA5", ma5), ("MA10", ma10), ("MA20", ma20), ("MA60", ma60)] if v is not None]
    if len(avail) < 2:
        return "数据不足，无法判断趋势"
    values = [v for _, v in avail]
    if all(values[i] >= values[i + 1] for i in range(len(values) - 1)) and price >= values[0]:
        return "多头排列（强势上涨趋势）"
    if all(values[i] <= values[i + 1] for i in range(len(values) - 1)) and price <= values[0]:
        return "空头排列（弱势下跌趋势）"
    if price > values[0]:
        return "短期偏多，中长期趋势不明确"
    return "短期偏空，注意均线支撑/压力"


@tool
def analyze_technical(symbol: str) -> str:
    """对股票进行技术面分析，计算 MA均线、MACD、RSI、KDJ、布林带等指标，
    并给出趋势判断和支撑/阻力位参考。

    Args:
        symbol: 股票代码，如 "600519"
    """
    try:
        raw = _fetch_kline(symbol, count=120)
        if not raw or len(raw) < 30:
            return f"{symbol} K线数据不足，无法进行技术分析。"

        closes = [float(r["close"]) for r in raw]
        highs = [float(r["high"]) for r in raw]
        lows = [float(r["low"]) for r in raw]
        latest = closes[-1]
        n = len(closes)

        # --- 均线 ---
        ma = _calc_ma(closes, [5, 10, 20, 60])
        ma5, ma10, ma20, ma60 = ma[5][-1], ma[10][-1], ma[20][-1], ma[60][-1] if n >= 60 else None

        # --- MACD ---
        dif, dea, macd_bar = _calc_macd(closes)

        # --- RSI ---
        rsi_14 = _calc_rsi(closes, 14)

        # --- KDJ ---
        k_vals, d_vals, j_vals = _calc_kdj(highs, lows, closes)

        # --- 布林带 ---
        boll_mid, boll_upper, boll_lower = _calc_boll(closes)

        # --- 组装输出 ---
        lines = [f"【{symbol} 技术面分析】（基于近{n}个交易日数据）\n"]

        # 均线
        lines.append("═══ 均线系统 ═══")
        lines.append(f"  MA5:  {ma5:.2f}  {'▲' if latest > ma5 else '▼'} 价格{'站上' if latest > ma5 else '跌破'}5日均线")
        lines.append(f"  MA10: {ma10:.2f}  {'▲' if latest > ma10 else '▼'} 价格{'站上' if latest > ma10 else '跌破'}10日均线")
        lines.append(f"  MA20: {ma20:.2f}  {'▲' if latest > ma20 else '▼'} 价格{'站上' if latest > ma20 else '跌破'}20日均线")
        if ma60 is not None:
            lines.append(f"  MA60: {ma60:.2f}  {'▲' if latest > ma60 else '▼'} 价格{'站上' if latest > ma60 else '跌破'}60日均线")
        trend = _trend_description(ma5, ma10, ma20, ma60, latest)
        lines.append(f"  趋势判断: {trend}")

        # MACD
        lines.append("\n═══ MACD ═══")
        lines.append(f"  DIF:  {dif[-1]:.3f}")
        lines.append(f"  DEA:  {dea[-1]:.3f}")
        lines.append(f"  MACD柱: {macd_bar[-1]:.3f}")
        if dif[-1] > dea[-1] and dif[-2] <= dea[-2]:
            lines.append("  信号: 金叉（看多信号）")
        elif dif[-1] < dea[-1] and dif[-2] >= dea[-2]:
            lines.append("  信号: 死叉（看空信号）")
        elif dif[-1] > dea[-1]:
            lines.append("  信号: DIF在DEA上方运行（多头趋势延续）")
        else:
            lines.append("  信号: DIF在DEA下方运行（空头趋势延续）")

        # RSI
        lines.append("\n═══ RSI(14) ═══")
        rsi_val = rsi_14[-1]
        if rsi_val is not None:
            lines.append(f"  RSI: {rsi_val:.2f}")
            if rsi_val > 80:
                lines.append("  信号: 超买区间（>80），注意回调风险")
            elif rsi_val > 70:
                lines.append("  信号: 偏强区间（70-80），多头占优但需警惕")
            elif rsi_val < 20:
                lines.append("  信号: 超卖区间（<20），可能存在反弹机会")
            elif rsi_val < 30:
                lines.append("  信号: 偏弱区间（20-30），空头占优但接近超卖")
            else:
                lines.append("  信号: 中性区间（30-70）")

        # KDJ
        lines.append("\n═══ KDJ(9,3,3) ═══")
        k_v, d_v, j_v = k_vals[-1], d_vals[-1], j_vals[-1]
        if k_v is not None:
            lines.append(f"  K: {k_v}  D: {d_v}  J: {j_v}")
            if j_v is not None and j_v > 100:
                lines.append("  信号: J值超买（>100），短线可能回调")
            elif j_v is not None and j_v < 0:
                lines.append("  信号: J值超卖（<0），短线可能反弹")
            elif k_v > d_v:
                lines.append("  信号: K线在D线上方，短线偏多")
            else:
                lines.append("  信号: K线在D线下方，短线偏空")

        # 布林带
        lines.append("\n═══ 布林带(20,2) ═══")
        b_mid, b_up, b_low = boll_mid[-1], boll_upper[-1], boll_lower[-1]
        if b_mid is not None:
            lines.append(f"  上轨: {b_up}  中轨: {b_mid}  下轨: {b_low}")
            width_pct = (b_up - b_low) / b_mid * 100
            lines.append(f"  带宽: {width_pct:.2f}%")
            if latest > b_up:
                lines.append("  信号: 价格突破上轨，强势但注意超买回落")
            elif latest < b_low:
                lines.append("  信号: 价格跌破下轨，弱势但注意超卖反弹")
            elif latest > b_mid:
                lines.append("  信号: 价格在中轨上方运行，偏多格局")
            else:
                lines.append("  信号: 价格在中轨下方运行，偏空格局")

        # 支撑/阻力
        lines.append("\n═══ 关键价位参考 ═══")
        support_levels = sorted(
            set(v for v in [ma10, ma20, ma60, b_low, b_mid] if v is not None and v < latest),
            reverse=True,
        )
        resist_levels = sorted(
            set(v for v in [ma5, ma10, ma20, b_up, max(highs[-20:])] if v is not None and v > latest),
        )
        if support_levels:
            lines.append(f"  支撑位: {', '.join(f'{v:.2f}' for v in support_levels[:3])}")
        if resist_levels:
            lines.append(f"  阻力位: {', '.join(f'{v:.2f}' for v in resist_levels[:3])}")

        return "\n".join(lines)
    except Exception as e:
        return f"技术分析 {symbol} 失败: {e}"
