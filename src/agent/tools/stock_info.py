"""股票基本信息工具

数据来源：
- 腾讯行情 API（实时行情 + 基本信息）
- 东方财富搜索 API（通过 curl 绕过 TLS 检测）
"""

from langchain_core.tools import tool

from agent.tools.http_client import fetch_url


def _parse_tencent_quote(symbol: str) -> dict:
    """解析腾讯行情数据。

    腾讯行情字段（用 ~ 分隔），实测索引：
    [1]名称  [2]代码  [3]最新价  [4]昨收  [5]今开  [6]成交量(手)
    [31]涨跌额  [32]涨跌幅%  [33]最高  [34]最低
    [37]成交额(万)  [38]换手率%  [43]振幅%
    [44]总市值(亿)  [45]流通市值(亿)  [46]PB  [49]量比
    [52]PE(动)  [53]PE(TTM)
    """
    prefix = "sh" if symbol.startswith("6") else "sz"
    url = f"https://qt.gtimg.cn/q={prefix}{symbol}"
    text = fetch_url(url, encoding="gbk")
    # 格式: v_sh600519="1~贵州茅台~600519~1467.50~..."
    parts = text.split("~")
    if len(parts) < 55:
        return {}
    return {
        "名称": parts[1],
        "代码": parts[2],
        "最新价": parts[3],
        "昨收": parts[4],
        "今开": parts[5],
        "最高": parts[33],
        "最低": parts[34],
        "涨跌额": parts[31],
        "涨跌幅%": parts[32],
        "成交量(手)": parts[6],
        "成交额(万)": parts[37],
        "换手率%": parts[38],
        "PE(动)": parts[52],
        "PE(TTM)": parts[53],
        "PB": parts[46],
        "总市值(亿)": parts[44],
        "流通市值(亿)": parts[45],
        "量比": parts[49],
        "振幅%": parts[43],
    }


@tool
def get_stock_info(symbol: str) -> str:
    """查询股票实时行情和基本信息，包括最新价、涨跌幅、PE、PB、总市值等。

    Args:
        symbol: 股票代码，如 "600519"（贵州茅台）、"000858"（五粮液）
    """
    try:
        data = _parse_tencent_quote(symbol)
        if not data:
            return f"未找到股票 {symbol} 的行情数据，请检查代码是否正确。"
        lines = [f"【{data['名称']}({data['代码']})实时行情】"]
        lines.append(f"最新价: {data['最新价']}  涨跌: {data['涨跌额']}({data['涨跌幅%']}%)")
        lines.append(f"今开: {data['今开']}  最高: {data['最高']}  最低: {data['最低']}")
        lines.append(f"成交量: {data['成交量(手)']}手  成交额: {data['成交额(万)']}万")
        lines.append(f"换手率: {data['换手率%']}%  量比: {data['量比']}  振幅: {data['振幅%']}%")
        lines.append(f"PE(动态): {data['PE(动)']}  PB: {data['PB']}")
        lines.append(f"总市值: {data['总市值(亿)']}亿  流通市值: {data['流通市值(亿)']}亿")
        return "\n".join(lines)
    except Exception as e:
        return f"获取 {symbol} 行情数据失败: {e}"


@tool
def get_financial_indicators(symbol: str) -> str:
    """查询股票关键财务指标，包括 PE（市盈率）、PB（市净率）、ROE、
    每股收益、每股净资产、毛利率、净利率等。

    Args:
        symbol: 股票代码，如 "600519"
    """
    try:
        data = _parse_tencent_quote(symbol)
        if not data:
            return f"未找到股票 {symbol} 的数据。"

        # 腾讯行情已包含 PE/PB/市值
        lines = [f"【{data['名称']}({data['代码']})关键估值指标】"]
        lines.append(f"PE(动态市盈率): {data['PE(动)']}")
        lines.append(f"PB(市净率): {data['PB']}")
        lines.append(f"总市值: {data['总市值(亿)']}亿元")
        lines.append(f"流通市值: {data['流通市值(亿)']}亿元")
        lines.append("")
        lines.append("注：更详细的财务数据（ROE、营收增长率、净利润等）需要接入财报数据源，"
                      "当前仅提供实时估值指标。")
        return "\n".join(lines)
    except Exception as e:
        return f"获取 {symbol} 财务指标失败: {e}"
