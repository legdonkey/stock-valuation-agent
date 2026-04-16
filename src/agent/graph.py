"""LangGraph Agent 定义"""

import os

from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

from agent.prompts.system import SYSTEM_PROMPT
from agent.tools import ALL_TOOLS


def create_agent(
    model_name: str | None = None,
    base_url: str | None = None,
):
    """创建股票估值分析 Agent。

    优先使用参数，其次读取环境变量，最后使用默认值。
    支持智谱 BigModel、OpenAI 等兼容接口。

    Args:
        model_name: 模型名称，默认读取 LLM_MODEL 环境变量
        base_url: API 地址，默认读取 OPENAI_API_BASE 环境变量
    """
    llm = ChatOpenAI(
        model=model_name or os.environ.get("LLM_MODEL", "glm-4-flash"),
        base_url=base_url or os.environ.get("OPENAI_API_BASE"),
    )
    agent = create_react_agent(
        model=llm,
        tools=ALL_TOOLS,
        prompt=SYSTEM_PROMPT,
    )
    return agent
