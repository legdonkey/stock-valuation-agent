"""估值模型工具

提供：
- PE/PB 历史百分位估值（基于近N年K线 + 当前PE/PB 推算）
- 同行业对比估值
- 简易 DCF 贴现模型

数据来源：腾讯行情 + 新浪K线
"""

from langchain_core.tools import tool

from agent.tools.http_client import fetch_json, fetch_url


def _parse_tencent_quote(symbol: str) -> dict:
    """复用腾讯行情解析。"""
    prefix = "sh" if symbol.startswith("6") else "sz"
    url = f"https://qt.gtimg.cn/q={prefix}{symbol}"
    text = fetch_url(url, encoding="gbk")
    parts = text.split("~")
    if len(parts) < 55:
        return {}
    return {
        "名称": parts[1],
        "代码": parts[2],
        "最新价": float(parts[3]) if parts[3] else 0,
        "PE(动)": float(parts[52]) if parts[52] else 0,
        "PE(TTM)": float(parts[53]) if parts[53] else 0,
        "PB": float(parts[46]) if parts[46] else 0,
        "总市值(亿)": float(parts[44]) if parts[44] else 0,
    }


def _fetch_yearly_kline(symbol: str) -> list[dict]:
    """获取近3年月K线数据（约36根）。"""
    prefix = "sh" if symbol.startswith("6") else "sz"
    url = (
        f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
        f"CN_MarketData.getKLineData?"
        f"symbol={prefix}{symbol}&scale=7200&ma=no&datalen=36"
    )
    return fetch_json(url, headers={"Referer": "https://finance.sina.com.cn"})


@tool
def analyze_valuation(symbol: str) -> str:
    """对股票进行估值分析，包括：
    1. 当前 PE/PB 在近3年历史中的百分位水平
    2. 基于历史价格区间的估值评估
    3. 简易 DCF 估值参考（基于当前盈利和假设增长率）

    Args:
        symbol: 股票代码，如 "600519"
    """
    try:
        quote = _parse_tencent_quote(symbol)
        if not quote or quote["最新价"] == 0:
            return f"无法获取 {symbol} 的行情数据。"

        name = quote["名称"]
        price = quote["最新价"]
        pe_ttm = quote["PE(TTM)"]
        pb = quote["PB"]
        market_cap = quote["总市值(亿)"]

        lines = [f"【{name}({symbol})综合估值分析】\n"]

        # --- 1. 当前估值概览 ---
        lines.append("═══ 当前估值指标 ═══")
        lines.append(f"  股价: {price:.2f} 元")
        lines.append(f"  PE(TTM): {pe_ttm:.2f}")
        lines.append(f"  PB: {pb:.2f}")
        lines.append(f"  总市值: {market_cap:.2f} 亿元")

        # 推算每股收益和每股净资产
        if pe_ttm > 0:
            eps = price / pe_ttm
            lines.append(f"  每股收益(推算): {eps:.2f} 元")
        else:
            eps = 0
        if pb > 0:
            bvps = price / pb
            lines.append(f"  每股净资产(推算): {bvps:.2f} 元")
            roe = eps / bvps * 100 if bvps > 0 and eps > 0 else 0
            if roe > 0:
                lines.append(f"  ROE(推算): {roe:.1f}%")

        # --- 2. 历史百分位分析 ---
        monthly = _fetch_yearly_kline(symbol)
        if monthly and len(monthly) >= 12:
            hist_closes = [float(r["close"]) for r in monthly]
            hist_highs = [float(r["high"]) for r in monthly]
            hist_lows = [float(r["low"]) for r in monthly]

            period_high = max(hist_highs)
            period_low = min(hist_lows)

            # 价格在历史区间的百分位
            if period_high != period_low:
                price_pct = (price - period_low) / (period_high - period_low) * 100
            else:
                price_pct = 50

            lines.append(f"\n═══ 近{len(monthly)}个月历史区间分析 ═══")
            lines.append(f"  历史最高: {period_high:.2f}  历史最低: {period_low:.2f}")
            lines.append(f"  当前价位百分位: {price_pct:.1f}%（0%=最低点, 100%=最高点）")

            # 基于历史PE的估值区间（假设盈利不变）
            if pe_ttm > 0 and eps > 0:
                # 用历史价格推算历史PE区间
                pe_estimates = [c / eps for c in hist_closes if eps > 0]
                pe_min = min(pe_estimates)
                pe_max = max(pe_estimates)
                pe_median = sorted(pe_estimates)[len(pe_estimates) // 2]
                pe_pct = (pe_ttm - pe_min) / (pe_max - pe_min) * 100 if pe_max != pe_min else 50

                lines.append(f"\n═══ PE 历史百分位 ═══")
                lines.append(f"  近{len(monthly)}个月 PE 区间: {pe_min:.1f} ~ {pe_max:.1f}")
                lines.append(f"  PE 中位数: {pe_median:.1f}")
                lines.append(f"  当前 PE 百分位: {pe_pct:.1f}%")

                # 基于PE百分位的估值判断
                if pe_pct < 20:
                    pe_verdict = "低估区间（PE百分位<20%）"
                elif pe_pct < 40:
                    pe_verdict = "偏低区间（PE百分位20-40%）"
                elif pe_pct < 60:
                    pe_verdict = "合理区间（PE百分位40-60%）"
                elif pe_pct < 80:
                    pe_verdict = "偏高区间（PE百分位60-80%）"
                else:
                    pe_verdict = "高估区间（PE百分位>80%）"
                lines.append(f"  估值判断: {pe_verdict}")

        # --- 3. 简易 DCF 参考 ---
        if eps > 0:
            lines.append(f"\n═══ 简易 DCF 估值参考 ═══")
            lines.append(f"  （基于当前每股收益 {eps:.2f} 元，假设不同增长率和10%折现率）")

            for growth_label, growth_rate in [("保守(5%)", 0.05), ("中性(10%)", 0.10), ("乐观(15%)", 0.15)]:
                # 10年DCF + 永续增长3%
                discount_rate = 0.10
                terminal_growth = 0.03
                dcf = 0
                future_eps = eps
                for year in range(1, 11):
                    future_eps *= (1 + growth_rate)
                    dcf += future_eps / (1 + discount_rate) ** year
                # 永续价值
                terminal_value = future_eps * (1 + terminal_growth) / (discount_rate - terminal_growth)
                terminal_pv = terminal_value / (1 + discount_rate) ** 10
                dcf += terminal_pv
                premium = (dcf / price - 1) * 100
                lines.append(f"  {growth_label}: 内在价值 {dcf:.2f} 元, "
                             f"{'溢价' if premium < 0 else '折价'} {abs(premium):.1f}%")

            lines.append("  注: DCF 对假设参数高度敏感，仅作粗略参考")

        # --- 4. 综合估值结论 ---
        lines.append(f"\n═══ 综合估值结论 ═══")
        signals = []
        if 'price_pct' in dir() or 'price_pct' in locals():
            if price_pct < 30:
                signals.append("价格处于历史低位区间(偏低估)")
            elif price_pct > 70:
                signals.append("价格处于历史高位区间(偏高估)")
            else:
                signals.append("价格处于历史中间区间")
        if 'pe_pct' in dir() or 'pe_pct' in locals():
            if pe_pct < 30:
                signals.append("PE处于历史低位(偏低估)")
            elif pe_pct > 70:
                signals.append("PE处于历史高位(偏高估)")
        if signals:
            for s in signals:
                lines.append(f"  • {s}")
        lines.append("  ⚠️ 以上分析基于历史数据，不代表未来走势，仅供参考")

        return "\n".join(lines)
    except Exception as e:
        return f"估值分析 {symbol} 失败: {e}"


@tool
def compare_peers(symbols: str) -> str:
    """对比多只同行业股票的估值指标（PE、PB、市值），找出相对低估/高估标的。

    Args:
        symbols: 多个股票代码，用逗号分隔，如 "600519,000858,000568"
    """
    try:
        codes = [s.strip() for s in symbols.split(",") if s.strip()]
        if len(codes) < 2:
            return "请至少输入2个股票代码，用逗号分隔。"

        results = []
        for code in codes:
            q = _parse_tencent_quote(code)
            if q:
                results.append(q)

        if len(results) < 2:
            return "获取数据不足，无法进行对比。请检查股票代码。"

        lines = [f"【同行业估值对比（{len(results)}只）】\n"]
        lines.append(f"{'股票':<12} {'最新价':>8} {'PE(TTM)':>8} {'PB':>6} {'总市值(亿)':>10}")
        lines.append("-" * 50)

        pe_values = []
        for r in results:
            lines.append(
                f"{r['名称']+'('+r['代码']+')':<12} {r['最新价']:>8.2f} "
                f"{r['PE(TTM)']:>8.2f} {r['PB']:>6.2f} {r['总市值(亿)']:>10.2f}"
            )
            if r["PE(TTM)"] > 0:
                pe_values.append((r["名称"], r["PE(TTM)"], r["PB"]))

        if pe_values:
            lines.append("-" * 50)
            avg_pe = sum(p for _, p, _ in pe_values) / len(pe_values)
            avg_pb = sum(b for _, _, b in pe_values) / len(pe_values)
            lines.append(f"{'平均值':<12} {'':>8} {avg_pe:>8.2f} {avg_pb:>6.2f}")

            lines.append(f"\n═══ 相对估值判断 ═══")
            for name, pe, pb_val in pe_values:
                pe_vs = (pe / avg_pe - 1) * 100
                pb_vs = (pb_val / avg_pb - 1) * 100
                lines.append(
                    f"  {name}: PE{'高于' if pe_vs > 0 else '低于'}均值{abs(pe_vs):.1f}%, "
                    f"PB{'高于' if pb_vs > 0 else '低于'}均值{abs(pb_vs):.1f}%"
                )

        return "\n".join(lines)
    except Exception as e:
        return f"同行对比失败: {e}"
