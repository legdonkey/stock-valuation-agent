"""情绪分析工具

通过以下维度评估市场情绪：
1. 新闻情绪打分（基于关键词 + 标题分析）
2. 量价关系分析（成交量变化 vs 价格变化）
3. 资金流向（大单/散户净买入）
"""

from langchain_core.tools import tool

from agent.tools.http_client import fetch_json, fetch_url
from agent.tools.news import _search_eastmoney_news, _clean_html


# 情绪关键词字典
_POSITIVE_KEYWORDS = [
    "利好", "上涨", "增长", "盈利", "突破", "新高", "看好", "买入",
    "增持", "超预期", "大涨", "回升", "反弹", "景气", "加速",
    "订单", "扩产", "分红", "回购", "牛市",
]
_NEGATIVE_KEYWORDS = [
    "利空", "下跌", "亏损", "减持", "减少", "风险", "暴跌", "跌破",
    "低迷", "下滑", "调查", "处罚", "退市", "暂停", "警告",
    "失联", "违规", "诉讼", "熊市", "爆雷",
]


def _score_text(text: str) -> tuple[int, list[str]]:
    """对文本进行情绪打分。返回 (分数, 命中的关键词)。
    正面+1，负面-1，中性0。
    """
    score = 0
    hits = []
    for kw in _POSITIVE_KEYWORDS:
        if kw in text:
            score += 1
            hits.append(f"+{kw}")
    for kw in _NEGATIVE_KEYWORDS:
        if kw in text:
            score -= 1
            hits.append(f"-{kw}")
    return score, hits


def _analyze_volume_price(symbol: str) -> dict:
    """分析近期量价关系。"""
    prefix = "sh" if symbol.startswith("6") else "sz"
    url = (
        f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
        f"CN_MarketData.getKLineData?"
        f"symbol={prefix}{symbol}&scale=240&ma=no&datalen=20"
    )
    data = fetch_json(url, headers={"Referer": "https://finance.sina.com.cn"})
    if not data or len(data) < 5:
        return {}

    closes = [float(r["close"]) for r in data]
    volumes = [int(r["volume"]) for r in data]

    # 近5日 vs 前5日均量
    recent_vol = sum(volumes[-5:]) / 5
    prev_vol = sum(volumes[-10:-5]) / 5 if len(volumes) >= 10 else recent_vol

    # 近5日涨跌幅
    price_change_5d = (closes[-1] - closes[-6]) / closes[-6] * 100 if len(closes) >= 6 else 0
    price_change_10d = (closes[-1] - closes[-11]) / closes[-11] * 100 if len(closes) >= 11 else 0

    vol_change = (recent_vol - prev_vol) / prev_vol * 100 if prev_vol > 0 else 0

    return {
        "近5日涨跌幅": round(price_change_5d, 2),
        "近10日涨跌幅": round(price_change_10d, 2),
        "近5日均量": int(recent_vol),
        "前5日均量": int(prev_vol),
        "量变化%": round(vol_change, 2),
        "最新成交量": volumes[-1],
        "最新收盘价": closes[-1],
    }


@tool
def analyze_sentiment(symbol: str) -> str:
    """对股票进行市场情绪综合分析，包括：
    1. 新闻情绪打分（正面/负面关键词分析）
    2. 量价关系分析（量能变化 + 价格趋势）
    3. 综合情绪评级

    Args:
        symbol: 股票代码，如 "600519"
    """
    try:
        lines = [f"【{symbol} 市场情绪分析】\n"]

        # --- 1. 新闻情绪 ---
        articles = _search_eastmoney_news(symbol, page_size=10)
        total_score = 0
        all_hits = []
        article_scores = []

        if articles:
            lines.append("═══ 新闻情绪分析 ═══")
            for article in articles:
                title = _clean_html(article.get("title", ""))
                content = _clean_html(article.get("content", ""))
                text = title + " " + content
                score, hits = _score_text(text)
                total_score += score
                all_hits.extend(hits)
                emoji = "🟢" if score > 0 else ("🔴" if score < 0 else "⚪")
                article_scores.append((emoji, score, title[:40]))

            for emoji, score, title in article_scores[:6]:
                lines.append(f"  {emoji} [{score:+d}] {title}")

            lines.append(f"\n  新闻情绪总分: {total_score:+d}（基于{len(articles)}条新闻）")
            if all_hits:
                pos = [h for h in all_hits if h.startswith("+")]
                neg = [h for h in all_hits if h.startswith("-")]
                if pos:
                    lines.append(f"  正面关键词: {', '.join(list(set(pos))[:5])}")
                if neg:
                    lines.append(f"  负面关键词: {', '.join(list(set(neg))[:5])}")

            if total_score >= 3:
                news_sentiment = "偏乐观"
            elif total_score <= -3:
                news_sentiment = "偏悲观"
            else:
                news_sentiment = "中性"
            lines.append(f"  新闻情绪: {news_sentiment}")
        else:
            lines.append("═══ 新闻情绪分析 ═══")
            lines.append("  未获取到相关新闻")
            news_sentiment = "无数据"

        # --- 2. 量价关系 ---
        vp = _analyze_volume_price(symbol)
        if vp:
            lines.append(f"\n═══ 量价关系分析 ═══")
            lines.append(f"  近5日涨跌幅: {vp['近5日涨跌幅']:+.2f}%")
            lines.append(f"  近10日涨跌幅: {vp['近10日涨跌幅']:+.2f}%")
            lines.append(f"  近5日均量: {vp['近5日均量']:,}  前5日均量: {vp['前5日均量']:,}")
            lines.append(f"  量能变化: {vp['量变化%']:+.1f}%")

            # 量价配合分析
            price_up = vp["近5日涨跌幅"] > 0
            vol_up = vp["量变化%"] > 10

            if price_up and vol_up:
                vp_signal = "放量上涨（多头积极，资金流入）"
            elif price_up and not vol_up:
                vp_signal = "缩量上涨（上涨动力不足，需关注持续性）"
            elif not price_up and vol_up:
                vp_signal = "放量下跌（恐慌抛售，空头主导）"
            else:
                vp_signal = "缩量下跌（惜售观望，等待方向选择）"
            lines.append(f"  量价信号: {vp_signal}")
        else:
            vp_signal = "无数据"

        # --- 3. 综合情绪评级 ---
        lines.append(f"\n═══ 综合情绪评级 ═══")
        # 打分：新闻情绪 + 量价关系
        composite = 0
        if total_score >= 3:
            composite += 2
        elif total_score >= 1:
            composite += 1
        elif total_score <= -3:
            composite -= 2
        elif total_score <= -1:
            composite -= 1

        if vp:
            if vp["近5日涨跌幅"] > 2 and vp["量变化%"] > 10:
                composite += 2
            elif vp["近5日涨跌幅"] > 0:
                composite += 1
            elif vp["近5日涨跌幅"] < -2 and vp["量变化%"] > 10:
                composite -= 2
            elif vp["近5日涨跌幅"] < 0:
                composite -= 1

        if composite >= 3:
            rating = "强烈看多 🟢🟢🟢"
        elif composite >= 2:
            rating = "偏多 🟢🟢"
        elif composite >= 1:
            rating = "略偏多 🟢"
        elif composite <= -3:
            rating = "强烈看空 🔴🔴🔴"
        elif composite <= -2:
            rating = "偏空 🔴🔴"
        elif composite <= -1:
            rating = "略偏空 🔴"
        else:
            rating = "中性 ⚪"

        lines.append(f"  综合评分: {composite:+d}")
        lines.append(f"  情绪评级: {rating}")
        lines.append(f"  ⚠️ 情绪分析基于公开信息和量价关系，仅反映短期市场情绪，不代表投资建议")

        return "\n".join(lines)
    except Exception as e:
        return f"情绪分析 {symbol} 失败: {e}"
