from __future__ import annotations

import json
from typing import Any

import requests

from arxiv_feishu_agent.config import get_settings


def _clean_string_list(value: Any, limit: int | None = None) -> list[str]:
    if not isinstance(value, list):
        return []

    cleaned_items: list[str] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, str):
            continue

        cleaned_item = item.strip()
        if not cleaned_item or cleaned_item in seen:
            continue

        seen.add(cleaned_item)
        cleaned_items.append(cleaned_item)

        if limit is not None and len(cleaned_items) >= limit:
            break

    return cleaned_items


def _clean_text(value: Any, default: str) -> str:
    if not isinstance(value, str) or not value.strip():
        return default
    return value.strip()


def _normalize_query_specificity(value: Any) -> str:
    if not isinstance(value, str):
        return "medium"

    specificity = value.strip().lower()
    if specificity not in {"broad", "medium", "specific"}:
        return "medium"

    return specificity


def _extract_json_object(text: str) -> dict[str, Any] | None:
    stripped_text = text.strip()
    if not stripped_text:
        return None

    try:
        payload = json.loads(stripped_text)
    except json.JSONDecodeError:
        payload = None

    if isinstance(payload, dict):
        return payload

    start_index = stripped_text.find("{")
    end_index = stripped_text.rfind("}")
    if start_index == -1 or end_index == -1 or end_index <= start_index:
        return None

    try:
        extracted_payload = json.loads(stripped_text[start_index : end_index + 1])
    except json.JSONDecodeError:
        return None

    if not isinstance(extracted_payload, dict):
        return None

    return extracted_payload


def _fallback_plan(
    user_query: str,
    max_queries: int,
    reason: str,
) -> dict[str, Any]:
    query = user_query.strip()
    keyword_queries = [query] if query and max_queries > 0 else []
    return {
        "need_rewrite": False,
        "query_specificity": "medium",
        "semantic_intent": query,
        "research_context": "unknown",
        "domain_context": [],
        "is_interdisciplinary": False,
        "core_keywords": [query] if query else [],
        "normalized_topic": query,
        "keyword_queries": keyword_queries[:max_queries],
        "include_keywords": [],
        "exclude_keywords": [],
        "source": "fallback",
        "reason": reason,
    }


def _normalize_plan(
    raw: dict[str, Any],
    user_query: str,
    max_queries: int,
) -> dict[str, Any]:
    keyword_queries = _clean_string_list(raw.get("keyword_queries"), max_queries)
    if not keyword_queries:
        return _fallback_plan(
            user_query=user_query,
            max_queries=max_queries,
            reason="LLM 输出中没有可用的 keyword_queries。",
        )

    semantic_intent = _clean_text(raw.get("semantic_intent"), user_query)
    research_context = _clean_text(raw.get("research_context"), "unknown")
    normalized_topic = _clean_text(raw.get("normalized_topic"), user_query)
    reason = _clean_text(raw.get("reason"), "LLM 已生成检索规划。")

    return {
        "need_rewrite": bool(raw.get("need_rewrite")),
        "query_specificity": _normalize_query_specificity(
            raw.get("query_specificity")
        ),
        "semantic_intent": semantic_intent,
        "research_context": research_context,
        "domain_context": _clean_string_list(raw.get("domain_context")),
        "is_interdisciplinary": bool(raw.get("is_interdisciplinary")),
        "core_keywords": _clean_string_list(raw.get("core_keywords")),
        "normalized_topic": normalized_topic,
        "keyword_queries": keyword_queries,
        "include_keywords": _clean_string_list(raw.get("include_keywords")),
        "exclude_keywords": _clean_string_list(raw.get("exclude_keywords")),
        "source": "llm",
        "reason": reason,
    }


def _build_system_prompt(max_queries: int) -> str:
    return (
        "你是一个面向 arXiv 检索的语义学术检索意图规划器。"
        "你的任务不是简单扩写关键词，而是根据用户输入的语义和上下文，"
        "判断用户真正想找什么研究内容。"
        "不要依赖硬编码学科列表，也不要把用户输入机械映射到固定领域。"
        "你需要识别用户真实的检索意图、问题所处的研究语境、相关领域语境标签，"
        "并判断该问题是否涉及跨领域研究。"
        "如果用户输入很短、口语化、模糊或过宽，需要根据语义把它收敛成更具体的学术检索主题。"
        "如果用户输入已经是正式英文检索短语，请保留原意，不要过度改写。"
        "请生成适合 arXiv MCP 检索的英文 keyword queries。"
        "每条 query 尽量包含具体任务、方法、问题、研究对象或应用场景，避免过宽。"
        f"最多生成 {max_queries} 条 keyword_queries。"
        "每条 keyword query 不超过 12 个英文词。"
        "不要生成复杂 arXiv DSL。"
        "不要输出 markdown。"
        "只输出合法 JSON object。"
        "JSON 必须包含这些字段："
        "need_rewrite, query_specificity, semantic_intent, research_context, "
        "domain_context, is_interdisciplinary, core_keywords, normalized_topic, "
        "keyword_queries, include_keywords, exclude_keywords, reason。"
        "query_specificity 只能是 broad、medium 或 specific。"
        "domain_context 必须是根据用户语义推断出的自由领域或语境标签列表，不是固定枚举。"
        "include_keywords 应保留对匹配很重要的关键词。"
        "exclude_keywords 应列出容易造成误召回的方向。"
        "除 JSON 外不要输出任何额外文字。"
    )


def plan_queries(
    user_query: str,
    max_queries: int = 5,
) -> dict[str, Any]:
    if not user_query.strip():
        return _fallback_plan(
            user_query=user_query,
            max_queries=max_queries,
            reason="用户输入为空。",
        )

    safe_max_queries = max(1, max_queries)
    try:
        settings = get_settings()
    except Exception as exc:
        return _fallback_plan(
            user_query=user_query,
            max_queries=safe_max_queries,
            reason=f"加载 LLM 配置失败：{exc}",
        )

    if not settings.deepseek_api_key:
        return _fallback_plan(
            user_query=user_query,
            max_queries=safe_max_queries,
            reason="DeepSeek API key 未配置。",
        )

    url = settings.deepseek_base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.deepseek_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.deepseek_model,
        "temperature": 0.2,
        "messages": [
            {
                "role": "system",
                "content": _build_system_prompt(safe_max_queries),
            },
            {
                "role": "user",
                "content": user_query,
            },
        ],
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
    except requests.RequestException as exc:
        return _fallback_plan(
            user_query=user_query,
            max_queries=safe_max_queries,
            reason=f"LLM 请求失败：{exc}",
        )

    if response.status_code != 200:
        return _fallback_plan(
            user_query=user_query,
            max_queries=safe_max_queries,
            reason=f"LLM 请求返回 HTTP {response.status_code}。",
        )

    try:
        response_payload = response.json()
    except ValueError:
        return _fallback_plan(
            user_query=user_query,
            max_queries=safe_max_queries,
            reason="LLM 响应不是合法 JSON。",
        )

    choices = response_payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return _fallback_plan(
            user_query=user_query,
            max_queries=safe_max_queries,
            reason="LLM 响应中没有 choices。",
        )

    first_choice = choices[0]
    if not isinstance(first_choice, dict):
        return _fallback_plan(
            user_query=user_query,
            max_queries=safe_max_queries,
            reason="LLM 响应中的 choice 不是对象。",
        )

    message = first_choice.get("message")
    if not isinstance(message, dict):
        return _fallback_plan(
            user_query=user_query,
            max_queries=safe_max_queries,
            reason="LLM 响应中没有 message 对象。",
        )

    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        return _fallback_plan(
            user_query=user_query,
            max_queries=safe_max_queries,
            reason="LLM 响应内容为空。",
        )

    raw_plan = _extract_json_object(content)
    if raw_plan is None:
        return _fallback_plan(
            user_query=user_query,
            max_queries=safe_max_queries,
            reason="LLM 响应内容中没有合法 JSON object。",
        )

    return _normalize_plan(
        raw=raw_plan,
        user_query=user_query,
        max_queries=safe_max_queries,
    )
