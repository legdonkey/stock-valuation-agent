"""新闻与研报工具

数据来源：
- 东方财富搜索 API（个股相关新闻，通过 curl）
- 新浪财经（财经要闻）
"""

import json
import re
import subprocess

from langchain_core.tools import tool


def _search_eastmoney_news(keyword: str, page_size: int = 5) -> list[dict]:
    """通过东方财富搜索 API 获取个股新闻。
    使用 curl 绕过 TLS 指纹检测。
    """
    import urllib.parse
    param = json.dumps({
        "uid": "",
        "keyword": keyword,
        "type": ["cmsArticleWebOld"],
        "client": "web",
        "clientType": "web",
        "clientVersion": "curr",
        "param": {
            "cmsArticleWebOld": {
                "searchScope": "default",
                "sort": "default",
                "pageIndex": 1,
                "pageSize": page_size,
                "preTag": "",
                "postTag": "",
            }
        },
    }, ensure_ascii=False)
    encoded = urllib.parse.quote(param)
    url = f"https://search-api-web.eastmoney.com/search/jsonp?cb=jQuery&param={encoded}"

    result = subprocess.run(
        ["curl", "-s", url, "-H", "Referer: https://so.eastmoney.com", "--connect-timeout", "10"],
        capture_output=True, text=True, timeout=15,
    )
    text = result.stdout
    if "(" not in text:
        return []
    json_str = text[text.index("(") + 1 : text.rindex(")")]
    data = json.loads(json_str)
    articles = data.get("result", {}).get("cmsArticleWebOld", [])
    if isinstance(articles, list):
        return articles
    return []


def _clean_html(text: str) -> str:
    """去除 HTML 标签。"""
    return re.sub(r"<[^>]+>", "", text)


@tool
def search_stock_news(symbol: str, limit: int = 5) -> str:
    """搜索与指定股票相关的最新新闻资讯。

    Args:
        symbol: 股票代码，如 "600519"
        limit: 返回新闻条数，默认 5 条
    """
    try:
        articles = _search_eastmoney_news(symbol, page_size=limit)
        if not articles:
            return f"未找到与 {symbol} 相关的新闻。"

        lines = [f"【{symbol} 相关新闻（共{len(articles)}条）】\n"]
        for i, article in enumerate(articles, 1):
            title = _clean_html(article.get("title", "无标题"))
            date = article.get("date", "")
            source = article.get("mediaName", "")
            content = _clean_html(article.get("content", ""))[:120]
            lines.append(f"{i}. [{date}] {title}")
            lines.append(f"   来源: {source}")
            lines.append(f"   摘要: {content}...")
            lines.append("")

        return "\n".join(lines)
    except Exception as e:
        return f"搜索 {symbol} 新闻失败: {e}"


@tool
def search_research_reports(symbol: str, limit: int = 3) -> str:
    """搜索与指定股票相关的券商研报信息。

    Args:
        symbol: 股票代码，如 "600519"
        limit: 返回研报条数，默认 3 条
    """
    try:
        # 东方财富搜索中的研报信息也会出现在新闻搜索中
        articles = _search_eastmoney_news(f"{symbol} 研报", page_size=limit)
        if not articles:
            return f"未找到与 {symbol} 相关的研报信息。可尝试搜索新闻获取分析师观点。"

        lines = [f"【{symbol} 相关研报/分析（共{len(articles)}条）】\n"]
        for i, article in enumerate(articles, 1):
            title = _clean_html(article.get("title", "无标题"))
            date = article.get("date", "")
            source = article.get("mediaName", "")
            content = _clean_html(article.get("content", ""))[:150]
            lines.append(f"{i}. [{date}] {title}")
            lines.append(f"   来源: {source}")
            lines.append(f"   摘要: {content}...")
            lines.append("")

        return "\n".join(lines)
    except Exception as e:
        return f"搜索 {symbol} 研报失败: {e}"
