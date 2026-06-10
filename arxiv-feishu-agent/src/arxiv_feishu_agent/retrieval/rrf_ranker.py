from __future__ import annotations

from typing import Any


def compute_rrf_score(
    retrieval_sources: list[dict[str, Any]],
    k: int = 20,
) -> float:
    score = 0.0
    for source in retrieval_sources:
        if not isinstance(source, dict):
            continue

        try:
            rank = int(source.get("rank"))
        except (TypeError, ValueError):
            continue

        if rank <= 0:
            continue

        score += 1 / (k + rank)

    return score


def rank_papers_by_rrf(
    papers: list[dict[str, Any]],
    k: int = 20,
) -> list[dict[str, Any]]:
    ranked_papers: list[tuple[int, dict[str, Any]]] = []
    for index, paper in enumerate(papers):
        if not isinstance(paper, dict):
            continue

        ranked_paper = paper.copy()
        retrieval_sources = ranked_paper.get("retrieval_sources")
        if isinstance(retrieval_sources, list):
            ranked_paper["rrf_score"] = compute_rrf_score(retrieval_sources, k=k)
        else:
            ranked_paper["rrf_score"] = 0.0

        ranked_papers.append((index, ranked_paper))

    ranked_papers.sort(key=lambda item: (-item[1]["rrf_score"], item[0]))
    return [paper for _, paper in ranked_papers]


def select_top_k(
    papers: list[dict[str, Any]],
    top_k: int,
) -> list[dict[str, Any]]:
    if top_k <= 0:
        return []

    return papers[:top_k]
