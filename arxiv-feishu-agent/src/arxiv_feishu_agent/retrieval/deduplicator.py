from __future__ import annotations

import re
from typing import Any


def extract_arxiv_id(url: str) -> str:
    normalized_url = url.strip()
    if not normalized_url:
        return ""

    match = re.search(r"arxiv\.org/(?:abs|pdf)/([^/?#]+)", normalized_url)
    if not match:
        return ""

    return match.group(1).removesuffix(".pdf").strip()


def normalize_title(title: str) -> str:
    normalized_title = title.strip().lower().replace("\n", " ")
    return re.sub(r"\s+", " ", normalized_title).strip()


def normalize_url(url: str) -> str:
    return url.strip().rstrip("/")


def get_dedup_key(paper: dict[str, Any]) -> str:
    url = normalize_url(str(paper.get("url", "")))
    arxiv_id = extract_arxiv_id(url)
    if arxiv_id:
        return f"arxiv:{arxiv_id}"
    if url:
        return f"url:{url}"

    title = normalize_title(str(paper.get("title", "")))
    if title:
        return f"title:{title}"

    return ""


def _coerce_matched_queries(value: Any) -> list[str]:
    if isinstance(value, str):
        query = value.strip()
        return [query] if query else []

    if not isinstance(value, list):
        return []

    queries: list[str] = []
    for item in value:
        if isinstance(item, str) and item.strip():
            queries.append(item.strip())
    return queries


def merge_matched_queries(existing: dict[str, Any], incoming: dict[str, Any]) -> None:
    merged_queries: list[str] = []
    seen: set[str] = set()
    for query in (
        _coerce_matched_queries(existing.get("matched_queries"))
        + _coerce_matched_queries(incoming.get("matched_queries"))
    ):
        if query in seen:
            continue
        seen.add(query)
        merged_queries.append(query)

    existing["matched_queries"] = merged_queries


def deduplicate_papers(papers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped_papers: list[dict[str, Any]] = []
    seen: dict[str, dict[str, Any]] = {}

    for paper in papers:
        if not isinstance(paper, dict):
            continue

        key = get_dedup_key(paper)
        if not key:
            deduped_papers.append(paper)
            continue

        if key in seen:
            merge_matched_queries(seen[key], paper)
            continue

        seen[key] = paper
        deduped_papers.append(paper)

    return deduped_papers
