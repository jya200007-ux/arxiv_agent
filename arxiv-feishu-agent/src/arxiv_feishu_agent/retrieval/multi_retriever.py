from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from arxiv_feishu_agent.retrieval.deduplicator import deduplicate_papers
from arxiv_feishu_agent.retrieval.query_builder import build_queries
from arxiv_feishu_agent.retrieval.retrieval_cache import (
    load_query_cache,
    save_query_cache,
)
from arxiv_feishu_agent.retrieval.retrieval_report import save_retrieval_report
from arxiv_feishu_agent.retrieval.topic_loader import (
    get_enabled_topics,
    get_retrieval_settings,
    load_topics_config,
)


def _today_str() -> str:
    return datetime.now().date().isoformat()


def _normalize_search_results(
    papers: list[dict[str, Any]],
    query: str,
) -> list[dict[str, Any]]:
    normalized_papers: list[dict[str, Any]] = []
    for paper in papers:
        if not isinstance(paper, dict):
            continue

        normalized_paper = paper.copy()
        matched_queries = normalized_paper.get("matched_queries", [])
        if isinstance(matched_queries, str):
            matched_query_list = [matched_queries.strip()] if matched_queries.strip() else []
        elif isinstance(matched_queries, list):
            matched_query_list = [
                item.strip()
                for item in matched_queries
                if isinstance(item, str) and item.strip()
            ]
        else:
            matched_query_list = []

        if query not in matched_query_list:
            matched_query_list.append(query)
        normalized_paper["matched_queries"] = matched_query_list
        normalized_papers.append(normalized_paper)

    return normalized_papers


def _search_one_query_with_retry(
    query: str,
    max_results: int,
    search_func: Callable[[str, int], list[dict[str, Any]]],
    max_retries: int,
) -> tuple[list[dict[str, Any]], str]:
    attempts = max(0, max_retries) + 1
    for attempt in range(attempts):
        try:
            papers = search_func(query, max_results)
            if isinstance(papers, list):
                return papers, "success"
            print(
                "Warning: search_func returned a non-list result "
                f"for query {query!r} on attempt {attempt + 1}/{attempts}."
            )
        except Exception as exc:
            print(
                "Warning: search_func failed "
                f"for query {query!r} on attempt {attempt + 1}/{attempts}: {exc}"
            )

        if attempt < attempts - 1:
            time.sleep(2)

    return [], "failed"


def _to_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _to_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _to_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    return default


def run_multi_topic_retrieval(
    topics_config_path: Path,
    cache_dir: Path,
    report_dir: Path,
    search_func: Callable[[str, int], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    config = load_topics_config(topics_config_path)
    if not config:
        return []

    retrieval_settings = get_retrieval_settings(config)
    enabled_topics = get_enabled_topics(config)
    if not enabled_topics:
        return []

    date_str = _today_str()
    report: dict[str, Any] = {"date": date_str, "topics": []}
    all_selected_papers: list[dict[str, Any]] = []

    for topic in enabled_topics:
        try:
            topic_name = str(topic["name"])
            display_name = str(topic.get("display_name", topic_name))
            max_queries = _to_int(retrieval_settings.get("max_queries_per_topic"), 5)
            max_results = _to_int(retrieval_settings.get("max_results_per_query"), 10)
            sleep_seconds = _to_float(retrieval_settings.get("sleep_seconds"), 3.0)
            max_retries = _to_int(retrieval_settings.get("max_retries"), 2)
            cache_enabled = _to_bool(retrieval_settings.get("cache_enabled"), True)
            queries = build_queries(topic, max_queries)

            raw_papers: list[dict[str, Any]] = []
            query_stats: list[dict[str, Any]] = []

            for query in queries:
                papers: list[dict[str, Any]] = []
                cache_hit = False
                status = "success"

                if cache_enabled:
                    cached_papers = load_query_cache(
                        cache_dir=cache_dir,
                        date_str=date_str,
                        topic_name=topic_name,
                        query=query,
                        max_results=max_results,
                    )
                    if cached_papers is not None:
                        papers = cached_papers
                        cache_hit = True

                if not cache_hit:
                    papers, status = _search_one_query_with_retry(
                        query=query,
                        max_results=max_results,
                        search_func=search_func,
                        max_retries=max_retries,
                    )
                    if status == "success" and cache_enabled:
                        try:
                            save_query_cache(
                                cache_dir=cache_dir,
                                date_str=date_str,
                                topic_name=topic_name,
                                query=query,
                                max_results=max_results,
                                papers=papers,
                            )
                        except Exception as exc:
                            print(
                                "Warning: failed to save query cache "
                                f"for query {query!r}: {exc}"
                            )
                    time.sleep(max(0.0, sleep_seconds))

                normalized_papers = _normalize_search_results(papers, query)
                raw_papers.extend(normalized_papers)
                query_stats.append(
                    {
                        "query": query,
                        "paper_count": len(papers),
                        "cache_hit": cache_hit,
                        "status": status,
                    }
                )

            deduped_papers = deduplicate_papers(raw_papers)
            final_top_k = _to_int(topic.get("final_top_k"), 5)
            selected_papers = deduped_papers[: max(0, final_top_k)]
            all_selected_papers.extend(selected_papers)

            cache_hit_query_count = sum(
                1 for stat in query_stats if stat.get("cache_hit") is True
            )
            failed_query_count = sum(
                1 for stat in query_stats if stat.get("status") == "failed"
            )
            topic_report = {
                "name": topic_name,
                "display_name": display_name,
                "configured_query_count": len(topic.get("queries", [])),
                "executed_query_count": len(queries),
                "cache_hit_query_count": cache_hit_query_count,
                "real_request_query_count": len(query_stats) - cache_hit_query_count,
                "failed_query_count": failed_query_count,
                "raw_paper_count": len(raw_papers),
                "deduped_paper_count": len(deduped_papers),
                "duplicate_count": len(raw_papers) - len(deduped_papers),
                "selected_paper_count": len(selected_papers),
                "query_stats": query_stats,
                "selected_papers": [
                    {
                        "title": paper.get("title", ""),
                        "url": paper.get("url", ""),
                        "matched_queries": paper.get("matched_queries", []),
                    }
                    for paper in selected_papers
                ],
            }
            report["topics"].append(topic_report)
        except Exception as exc:
            print(f"Warning: failed to process topic {topic!r}: {exc}")

    try:
        save_retrieval_report(report_dir=report_dir, report=report, date_str=date_str)
    except Exception as exc:
        print(f"Warning: failed to save retrieval report: {exc}")

    return all_selected_papers
