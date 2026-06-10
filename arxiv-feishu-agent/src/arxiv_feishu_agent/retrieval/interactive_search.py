from __future__ import annotations

from typing import Any

from arxiv_feishu_agent.retrieval.deduplicator import deduplicate_papers
from arxiv_feishu_agent.retrieval.query_planner import plan_queries
from arxiv_feishu_agent.retrieval.rrf_ranker import rank_papers_by_rrf, select_top_k
from arxiv_feishu_agent.tools.arxiv_tool import _call_search_papers_once


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _merge_string_list(existing: Any, value: str) -> list[str]:
    merged_items: list[str] = []
    seen: set[str] = set()

    if isinstance(existing, str):
        candidates = [existing]
    elif isinstance(existing, list):
        candidates = existing
    else:
        candidates = []

    for item in [*candidates, value]:
        if not isinstance(item, str):
            continue

        normalized_item = item.strip()
        if not normalized_item or normalized_item in seen:
            continue

        seen.add(normalized_item)
        merged_items.append(normalized_item)

    return merged_items


def _attach_retrieval_metadata(
    papers: list[dict[str, Any]],
    query: str,
) -> list[dict[str, Any]]:
    normalized_papers: list[dict[str, Any]] = []
    for rank, paper in enumerate(papers, start=1):
        if not isinstance(paper, dict):
            continue

        normalized_paper = paper.copy()
        normalized_paper["matched_queries"] = _merge_string_list(
            normalized_paper.get("matched_queries"),
            query,
        )

        retrieval_sources = normalized_paper.get("retrieval_sources")
        if not isinstance(retrieval_sources, list):
            retrieval_sources = []

        normalized_paper["retrieval_sources"] = [
            *retrieval_sources,
            {
                "source": "arxiv_mcp",
                "query": query,
                "rank": rank,
            },
        ]
        normalized_papers.append(normalized_paper)

    return normalized_papers


def _get_keyword_queries(
    query_plan: dict[str, Any],
    user_query: str,
) -> list[str]:
    raw_queries = query_plan.get("keyword_queries")
    if not isinstance(raw_queries, list):
        raw_queries = []

    queries: list[str] = []
    seen: set[str] = set()
    for raw_query in raw_queries:
        if not isinstance(raw_query, str):
            continue

        query = raw_query.strip()
        if not query or query in seen:
            continue

        seen.add(query)
        queries.append(query)

    if queries:
        return queries

    fallback_query = user_query.strip()
    return [fallback_query] if fallback_query else []


def _add_selected_ranks(papers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    selected_papers: list[dict[str, Any]] = []
    for rank, paper in enumerate(papers, start=1):
        selected_paper = paper.copy()
        selected_paper["rank"] = rank
        selected_papers.append(selected_paper)
    return selected_papers


def run_interactive_search(
    user_query: str,
    max_queries: int = 5,
    max_results_per_query: int = 10,
    top_k: int = 5,
    rrf_k: int = 20,
) -> dict[str, Any]:
    safe_max_queries = max(1, _safe_int(max_queries, 5))
    safe_max_results = max(1, _safe_int(max_results_per_query, 10))
    safe_top_k = max(0, _safe_int(top_k, 5))
    safe_rrf_k = max(1, _safe_int(rrf_k, 20))

    query_plan = plan_queries(user_query, max_queries=safe_max_queries)
    queries = _get_keyword_queries(query_plan, user_query)

    raw_papers: list[dict[str, Any]] = []
    query_stats: list[dict[str, Any]] = []
    for query in queries:
        try:
            papers = _call_search_papers_once(query, safe_max_results)
            if not isinstance(papers, list):
                papers = []

            raw_papers.extend(_attach_retrieval_metadata(papers, query))
            query_stats.append(
                {
                    "query": query,
                    "paper_count": len(papers),
                    "status": "success",
                    "error": "",
                }
            )
        except Exception as exc:
            query_stats.append(
                {
                    "query": query,
                    "paper_count": 0,
                    "status": "failed",
                    "error": str(exc),
                }
            )

    deduped_papers = deduplicate_papers(raw_papers)
    ranked_papers = rank_papers_by_rrf(deduped_papers, k=safe_rrf_k)
    selected_papers = _add_selected_ranks(select_top_k(ranked_papers, safe_top_k))

    return {
        "user_query": user_query,
        "query_plan": query_plan,
        "raw_paper_count": len(raw_papers),
        "deduped_paper_count": len(deduped_papers),
        "selected_papers": selected_papers,
        "all_ranked_papers": ranked_papers,
        "query_stats": query_stats,
    }
