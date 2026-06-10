from __future__ import annotations

import re
from typing import Any


def _contains_any(text: str, keywords: list[str]) -> bool:
    lowered_text = text.lower()
    return any(keyword.lower() in lowered_text for keyword in keywords)


def _extract_paper_index(text: str) -> int | None:
    chinese_number_map = {
        "一": 1,
        "二": 2,
        "三": 3,
        "四": 4,
        "五": 5,
    }

    chinese_match = re.search(r"第?\s*([一二三四五])\s*篇", text)
    if chinese_match:
        return chinese_number_map.get(chinese_match.group(1))

    digit_match = re.search(r"第?\s*([1-5])\s*篇", text)
    if digit_match:
        return int(digit_match.group(1))

    return None


def _base_route(
    intent: str,
    need_search: bool,
    need_push_feishu: bool,
    query: str,
    reference: dict[str, Any] | None,
    followup_action: str | None,
    reason: str,
) -> dict[str, Any]:
    return {
        "intent": intent,
        "need_search": need_search,
        "need_push_feishu": need_push_feishu,
        "need_email": False,
        "query": query,
        "reference": reference,
        "followup_action": followup_action,
        "reason": reason,
    }


def _get_followup_action(message: str) -> str:
    if _contains_any(message, ["链接"]):
        return "show_url"
    if _contains_any(message, ["作者"]):
        return "show_authors"
    if _contains_any(message, ["时间", "发表"]):
        return "show_published"
    return "summarize"


def route_user_message(message: str) -> dict[str, Any]:
    cleaned_message = message.strip()
    if not cleaned_message:
        return _base_route(
            intent="unsupported_or_clarify",
            need_search=False,
            need_push_feishu=False,
            query="",
            reference=None,
            followup_action=None,
            reason="User message is empty.",
        )

    push_keywords = ["飞书", "推送", "发到群", "发到飞书"]
    last_result_keywords = ["刚才", "上次", "上一轮", "这份", "这个结果", "结果"]
    if _contains_any(cleaned_message, push_keywords) and _contains_any(
        cleaned_message,
        last_result_keywords,
    ):
        return _base_route(
            intent="push_result",
            need_search=False,
            need_push_feishu=True,
            query="",
            reference={"type": "last_result"},
            followup_action=None,
            reason="User asks to push the last result to Feishu.",
        )

    paper_index = _extract_paper_index(cleaned_message)
    followup_keywords = ["总结", "讲", "链接", "作者", "时间", "发表"]
    if paper_index is not None and _contains_any(cleaned_message, followup_keywords):
        return _base_route(
            intent="paper_followup",
            need_search=False,
            need_push_feishu=False,
            query="",
            reference={"type": "last_result_paper", "index": paper_index},
            followup_action=_get_followup_action(cleaned_message),
            reason="User asks a follow-up question about a paper from the last result.",
        )

    search_keywords = ["找", "推荐", "搜索", "检索", "论文", "paper", "arxiv"]
    if _contains_any(cleaned_message, search_keywords):
        return _base_route(
            intent="paper_search",
            need_search=True,
            need_push_feishu=_contains_any(cleaned_message, push_keywords),
            query=cleaned_message,
            reference=None,
            followup_action=None,
            reason="User asks to search for papers.",
        )

    return _base_route(
        intent="paper_search",
        need_search=True,
        need_push_feishu=False,
        query=cleaned_message,
        reference=None,
        followup_action=None,
        reason="Default to paper search.",
    )
