from __future__ import annotations

import asyncio
import json
import traceback
from typing import Any

from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

from arxiv_feishu_agent.config import get_settings
from arxiv_feishu_agent.tools import (
    process_papers_with_llm,
    search_arxiv_papers,
    send_to_feishu_group,
)


DAILY_PUSH_INSTRUCTION = (
    "\u8bf7\u5e2e\u6211\u641c\u7d22\u6700\u65b0\u7684\u5173\u4e8e"
    "\u4fe1\u606f\u68c0\u7d22\u7684 arXiv \u8bba\u6587\uff0c"
    "\u6574\u7406\u540e\u53d1\u9001\u5230\u98de\u4e66\u7fa4\u3002"
)


def _safe_print(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=True, default=str))


def build_agent() -> Any:
    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.deepseek_model,
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        temperature=0,
    )
    tools = [
        search_arxiv_papers,
        process_papers_with_llm,
        send_to_feishu_group,
    ]
    return create_react_agent(llm, tools)


async def run_daily_push() -> Any | None:
    """Run the daily arXiv search, LLM processing, and Feishu push workflow."""
    try:
        agent = build_agent()
        print("Starting daily arXiv Feishu push workflow...")
        result = await agent.ainvoke({"messages": [("user", DAILY_PUSH_INSTRUCTION)]})
        print("Daily push workflow finished.")
        _safe_print(result)
        return result
    except Exception as exc:
        print(f"Daily push workflow failed: {exc}")
        traceback.print_exc()
        return None


def run_daily_push_sync() -> Any | None:
    """Synchronous wrapper for schedulers and command-line entry points."""
    try:
        return asyncio.run(run_daily_push())
    except Exception as exc:
        print(f"Daily push sync wrapper failed: {exc}")
        traceback.print_exc()
        return None
