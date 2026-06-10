from __future__ import annotations

from typing import Any


def build_queries(topic: dict[str, Any], max_queries: int) -> list[str]:
    if max_queries <= 0:
        return []

    raw_queries = topic.get("queries", [])
    if not isinstance(raw_queries, list):
        return []

    seen: set[str] = set()
    queries: list[str] = []
    for raw_query in raw_queries:
        if not isinstance(raw_query, str):
            continue

        query = raw_query.strip()
        if not query or query in seen:
            continue

        seen.add(query)
        queries.append(query)

    return queries[:max_queries]
