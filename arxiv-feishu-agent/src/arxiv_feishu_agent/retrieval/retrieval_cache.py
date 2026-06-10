from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def make_safe_filename_part(value: str, max_length: int = 80) -> str:
    safe_value = value.strip().lower().replace(" ", "_")
    safe_value = re.sub(r"[^a-z0-9_-]", "_", safe_value)
    safe_value = re.sub(r"_+", "_", safe_value).strip("_")
    return (safe_value or "empty")[:max_length]


def make_cache_path(
    cache_dir: Path,
    date_str: str,
    topic_name: str,
    query: str,
    max_results: int,
) -> Path:
    safe_topic = make_safe_filename_part(topic_name)
    safe_query = make_safe_filename_part(query)
    filename = f"{safe_topic}__{safe_query}__{max_results}.json"
    return cache_dir / date_str / filename


def load_query_cache(
    cache_dir: Path,
    date_str: str,
    topic_name: str,
    query: str,
    max_results: int,
) -> list[dict[str, Any]] | None:
    cache_path = make_cache_path(cache_dir, date_str, topic_name, query, max_results)
    if not cache_path.exists():
        return None

    try:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    if not isinstance(payload, dict):
        return None

    papers = payload.get("papers")
    if not isinstance(papers, list):
        return None

    return papers


def save_query_cache(
    cache_dir: Path,
    date_str: str,
    topic_name: str,
    query: str,
    max_results: int,
    papers: list[dict[str, Any]],
) -> Path:
    cache_path = make_cache_path(cache_dir, date_str, topic_name, query, max_results)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "date": date_str,
        "topic": topic_name,
        "query": query,
        "max_results": max_results,
        "papers": papers,
    }
    cache_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return cache_path
