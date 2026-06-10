from __future__ import annotations

import re
from typing import Any


def _to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(str(item) for item in value).strip()
    return str(value).strip()


def _format_matched_queries(paper: dict[str, Any]) -> str:
    matched_queries = paper.get("matched_queries")
    if not isinstance(matched_queries, list):
        return "暂无"

    queries = [
        query.strip()
        for query in matched_queries
        if isinstance(query, str) and query.strip()
    ]
    if not queries:
        return "暂无"

    return "\n".join(f"  - {query}" for query in queries)


def _shorten_summary(summary: str, max_chars: int = 500) -> str:
    normalized_summary = re.sub(r"\s+", " ", summary).strip()
    if len(normalized_summary) <= max_chars:
        return normalized_summary

    return normalized_summary[:max_chars].rstrip() + "..."


def _format_rrf_score(value: Any) -> str:
    if isinstance(value, (int, float)):
        return f"{float(value):.6f}"
    return _to_text(value) or "暂无"


def format_single_paper_markdown(
    paper: dict[str, Any],
    index: int | None = None,
) -> str:
    title = _to_text(paper.get("title")) or "未命名论文"
    authors = _to_text(paper.get("authors")) or "暂无作者信息"
    published = _to_text(paper.get("published")) or "暂无发表时间"
    url = _to_text(paper.get("url")) or "暂无链接"
    rrf_score = _format_rrf_score(paper.get("rrf_score"))
    summary = _shorten_summary(_to_text(paper.get("summary"))) or "暂无摘要"

    heading = f"## 第 {index} 篇：{title}" if index is not None else f"## {title}"
    return "\n".join(
        [
            heading,
            "",
            f"- 作者：{authors}",
            f"- 发表时间：{published}",
            f"- 链接：{url}",
            f"- RRF 分数：{rrf_score}",
            "",
            "摘要：",
            summary,
        ]
    )


def _format_query_plan(query_plan: dict[str, Any]) -> str:
    keyword_queries = query_plan.get("keyword_queries")
    if not isinstance(keyword_queries, list):
        keyword_queries = []

    queries = [
        query.strip()
        for query in keyword_queries
        if isinstance(query, str) and query.strip()
    ]
    if not queries:
        return "暂无"

    return "\n".join(f"{index}. {query}" for index, query in enumerate(queries, start=1))


def _format_query_stats(query_stats: Any) -> str:
    if not isinstance(query_stats, list) or not query_stats:
        return "暂无"

    lines: list[str] = []
    for stat in query_stats:
        if not isinstance(stat, dict):
            continue

        query = _to_text(stat.get("query")) or "暂无"
        status = _to_text(stat.get("status")) or "暂无"
        if status == "success":
            status = "成功"
        elif status == "failed":
            status = "失败"
        paper_count = _to_text(stat.get("paper_count")) or "0"
        error = _to_text(stat.get("error"))
        line = f"- {query}：{status}，返回 {paper_count} 篇"
        if error:
            line += f"，错误：{error}"
        lines.append(line)

    return "\n".join(lines) if lines else "暂无"


def format_search_result_markdown(result: dict[str, Any]) -> str:
    user_query = _to_text(result.get("user_query")) or "暂无"
    query_plan = result.get("query_plan")
    if not isinstance(query_plan, dict):
        query_plan = {}

    normalized_topic = _to_text(query_plan.get("normalized_topic")) or "暂无"
    semantic_intent = _to_text(query_plan.get("semantic_intent")) or "暂无"
    research_context = _to_text(query_plan.get("research_context")) or "暂无"
    domain_context = _to_text(query_plan.get("domain_context")) or "暂无"
    core_keywords = _to_text(query_plan.get("core_keywords")) or "暂无"
    raw_paper_count = _to_text(result.get("raw_paper_count")) or "0"
    deduped_paper_count = _to_text(result.get("deduped_paper_count")) or "0"
    selected_papers = result.get("selected_papers")
    if not isinstance(selected_papers, list):
        selected_papers = []

    lines = [
        "# 学术检索结果",
        "",
        f"**用户输入：** {user_query}",
        f"**规范化主题：** {normalized_topic}",
        f"**语义意图：** {semantic_intent}",
        f"**研究语境：** {research_context}",
        f"**领域语境：** {domain_context}",
        f"**核心关键词：** {core_keywords}",
        f"**原始召回论文数：** {raw_paper_count}",
        f"**去重后论文数：** {deduped_paper_count}",
        f"**入选论文数：** {len(selected_papers)}",
        "",
        "## 检索计划",
        "",
        _format_query_plan(query_plan),
        "",
        "## 检索统计",
        "",
        _format_query_stats(result.get("query_stats")),
        "",
    ]

    if not selected_papers:
        lines.extend(
            [
                "## 入选论文",
                "",
                "本次检索没有选出论文。",
            ]
        )
        return "\n".join(lines)

    lines.extend(["## 入选论文", ""])
    for fallback_index, paper in enumerate(selected_papers, start=1):
        if not isinstance(paper, dict):
            continue

        rank = paper.get("rank")
        rank_text = _to_text(rank) or str(fallback_index)
        title = _to_text(paper.get("title")) or "未命名论文"
        authors = _to_text(paper.get("authors")) or "暂无作者信息"
        published = _to_text(paper.get("published")) or "暂无发表时间"
        url = _to_text(paper.get("url")) or "暂无链接"
        rrf_score = _format_rrf_score(paper.get("rrf_score"))
        summary = _shorten_summary(_to_text(paper.get("summary"))) or "暂无摘要"
        matched_queries = _format_matched_queries(paper)

        lines.extend(
            [
                f"### {rank_text}. {title}",
                "",
                f"- **作者：** {authors}",
                f"- **发表时间：** {published}",
                f"- **链接：** {url}",
                f"- **RRF 分数：** {rrf_score}",
                "- **匹配查询：**",
                matched_queries,
                "",
                "**摘要：**",
                summary,
                "",
                "---",
                "",
            ]
        )

    return "\n".join(lines).rstrip()
