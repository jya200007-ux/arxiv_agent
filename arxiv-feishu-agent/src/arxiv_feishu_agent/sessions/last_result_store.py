from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


def get_project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def get_last_result_path() -> Path:
    return get_project_root() / "data" / "sessions" / "last_result.json"


def has_last_result() -> bool:
    return get_last_result_path().exists()


def load_last_result() -> dict[str, Any] | None:
    last_result_path = get_last_result_path()
    if not last_result_path.exists():
        return None

    try:
        payload = json.loads(last_result_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    if not isinstance(payload, dict):
        return None

    return payload


def _ensure_paper_ranks(
    selected_papers: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    ranked_papers: list[dict[str, Any]] = []
    for index, paper in enumerate(selected_papers, start=1):
        ranked_paper = paper.copy()
        if "rank" not in ranked_paper:
            ranked_paper["rank"] = index
        ranked_papers.append(ranked_paper)
    return ranked_papers


def save_last_result(
    user_query: str,
    query_plan: dict[str, Any],
    result_markdown: str,
    selected_papers: list[dict[str, Any]],
) -> Path:
    now = datetime.now()
    last_result_path = get_last_result_path()
    last_result_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "session_id": now.strftime("%Y-%m-%d-%H-%M-%S"),
        "user_query": user_query,
        "query_plan": query_plan,
        "result_markdown": result_markdown,
        "selected_papers": _ensure_paper_ranks(selected_papers),
        "created_at": now.isoformat(timespec="seconds"),
    }
    last_result_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return last_result_path


def get_paper_from_last_result(index: int) -> dict[str, Any] | None:
    if index < 1:
        return None

    last_result = load_last_result()
    if last_result is None:
        return None

    selected_papers = last_result.get("selected_papers")
    if not isinstance(selected_papers, list):
        return None

    paper_index = index - 1
    if paper_index >= len(selected_papers):
        return None

    paper = selected_papers[paper_index]
    if not isinstance(paper, dict):
        return None

    return paper
