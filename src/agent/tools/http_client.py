"""统一 HTTP 请求客户端

因东方财富等站点对 Python requests/httpx 有 TLS 指纹检测，
部分接口通过 subprocess 调用 curl 来绕过限制。
"""

import json
import subprocess
import urllib.request
from urllib.parse import urlencode


def fetch_url(url: str, headers: dict | None = None, encoding: str = "utf-8") -> str:
    """通过 urllib 发送 GET 请求并返回文本内容。"""
    hdrs = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    resp = urllib.request.urlopen(req, timeout=15)
    return resp.read().decode(encoding)


def fetch_json(url: str, headers: dict | None = None) -> dict | list:
    """通过 urllib 发送 GET 请求并返回 JSON。"""
    text = fetch_url(url, headers=headers)
    return json.loads(text)


def curl_jsonp(url: str, referer: str = "") -> dict:
    """通过 curl 请求 JSONP 接口，解析为 dict。
    用于东方财富等有 TLS 检测的站点。
    """
    cmd = ["curl", "-s", url, "--connect-timeout", "10"]
    if referer:
        cmd.extend(["-H", f"Referer: {referer}"])
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    text = result.stdout
    if "(" in text and text.rstrip().endswith(")"):
        json_str = text[text.index("(") + 1 : text.rindex(")")]
        return json.loads(json_str)
    return json.loads(text)
