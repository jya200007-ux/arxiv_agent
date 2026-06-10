from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


DEFAULT_RETRIEVAL_SETTINGS: dict[str, Any] = {
    "max_queries_per_topic": 5,
    "max_results_per_query": 10,
    "sleep_seconds": 3,
    "max_retries": 2,
    "cache_enabled": True,
}


def load_topics_config(config_path: Path) -> dict[str, Any]:
    if not config_path.exists():
        return {}

    try:
        content = config_path.read_text(encoding="utf-8")
        payload = yaml.safe_load(content)
    except (OSError, yaml.YAMLError) as exc:
        print(f"Warning: failed to load topics config from {config_path}: {exc}")
        return {}

    if payload is None:
        return {}
    if not isinstance(payload, dict):
        return {}

    return payload


def get_retrieval_settings(config: dict[str, Any]) -> dict[str, Any]:
    settings = DEFAULT_RETRIEVAL_SETTINGS.copy()
    user_settings = config.get("retrieval", {})

    if isinstance(user_settings, dict):
        settings.update(user_settings)

    return settings


def get_enabled_topics(config: dict[str, Any]) -> list[dict[str, Any]]:
    topics = config.get("topics", [])
    if not isinstance(topics, list):
        return []

    enabled_topics: list[dict[str, Any]] = []
    for topic in topics:
        if not isinstance(topic, dict):
            continue
        if topic.get("enabled") is not True:
            continue
        if not topic.get("name"):
            continue

        queries = topic.get("queries")
        if not isinstance(queries, list) or not queries:
            continue

        enabled_topics.append(topic)

    return enabled_topics
