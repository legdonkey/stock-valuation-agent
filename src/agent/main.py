"""股票估值分析 Agent 入口"""

import os
import re
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from agent.graph import create_agent

# 报告输出目录
REPORT_DIR = Path(__file__).resolve().parent.parent.parent / "report"


def _build_filename(query: str) -> str:
    """根据用户输入生成报告文件名。
    尝试从输入中提取股票代码，否则取前几个汉字。
    格式: YYYY-MM-DD_股票代码或关键词.md
    """
    today = datetime.now().strftime("%Y-%m-%d")

    # 提取6位股票代码（不依赖 \b，因为中文字符和数字之间没有 word boundary）
    codes = re.findall(r"(?<!\d)(\d{6})(?!\d)", query)
    if codes:
        suffix = "_".join(codes)
    else:
        # 提取前几个中文字符作为关键词
        chinese = re.findall(r"[\u4e00-\u9fff]+", query)
        if chinese:
            suffix = chinese[0][:6]
        else:
            suffix = "report"

    return f"{today}_{suffix}.md"


def _save_report(query: str, content: str, tool_logs: list[str]) -> None:
    """将报告保存为 markdown 文件。"""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    filename = _build_filename(query)
    filepath = REPORT_DIR / filename

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    md_parts = [
        f"# 股票估值分析报告",
        f"> 生成时间：{now}",
        f"> 用户提问：{query}",
        "",
    ]

    if tool_logs:
        md_parts.append("## 工具调用记录")
        md_parts.extend(f"- {log}" for log in tool_logs)
        md_parts.append("")

    md_parts.append("## 分析结果")
    md_parts.append("")
    md_parts.append(content)
    md_parts.append("")
    md_parts.append("---")
    md_parts.append("*本报告由股票估值分析 Agent 自动生成，仅供参考，不构成投资建议。*")

    filepath.write_text("\n".join(md_parts), encoding="utf-8")
    print(f"  📄 报告已保存: {filepath.relative_to(REPORT_DIR.parent)}")


def main():
    load_dotenv()

    if not os.environ.get("OPENAI_API_KEY"):
        print("错误：请在 .env 文件中配置 API Key")
        print("智谱 BigModel 示例：")
        print("  OPENAI_API_KEY=你的智谱API Key")
        print("  OPENAI_API_BASE=https://open.bigmodel.cn/api/paas/v4/")
        print("  LLM_MODEL=glm-4-flash")
        return

    agent = create_agent()
    print("股票估值分析 Agent 已启动，输入 'quit' 退出。\n")

    while True:
        try:
            query = input("你> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见！")
            break

        if not query:
            continue
        if query.lower() in ("quit", "exit", "q"):
            print("再见！")
            break

        final_content = ""
        tool_logs = []

        for chunk in agent.stream(
            {"messages": [{"role": "user", "content": query}]},
            stream_mode="updates",
        ):
            for node_name, node_output in chunk.items():
                if node_name == "agent":
                    last_msg = node_output["messages"][-1]
                    if hasattr(last_msg, "content") and last_msg.content:
                        final_content = last_msg.content
                        print(f"\nAgent> {last_msg.content}")
                elif node_name == "tools":
                    for msg in node_output["messages"]:
                        log = f"{msg.name}: {msg.content[:80]}..."
                        tool_logs.append(log)
                        print(f"  [工具调用] {log}")

        if final_content:
            _save_report(query, final_content, tool_logs)

        print()


if __name__ == "__main__":
    main()
