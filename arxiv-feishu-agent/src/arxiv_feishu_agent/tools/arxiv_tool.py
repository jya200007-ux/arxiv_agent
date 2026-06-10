from __future__ import annotations

import json
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain_core.tools import tool

from arxiv_feishu_agent.config import get_settings
from arxiv_feishu_agent.retrieval.multi_retriever import run_multi_topic_retrieval


MCP_PROTOCOL_VERSION = "2024-11-05"
RATE_LIMIT_BACKOFF_SECONDS = [5 * 60, 15 * 60]
PROJECT_ROOT = Path(__file__).resolve().parents[3]
CACHE_FILE = PROJECT_ROOT / "data" / "arxiv_search_cache.json"


def _resolve_project_path(path: Path) -> Path:
    if path.is_absolute():
        return path
    return PROJECT_ROOT / path


def _resolve_arxiv_mcp_process() -> tuple[list[str], str | None]:
    command = shutil.which("arxiv-mcp-server")
    if command:
        return [command], None

    local_exe = PROJECT_ROOT / ".venv" / "Scripts" / "arxiv-mcp-server.exe"
    if local_exe.exists():
        return [str(local_exe)], None

    settings = get_settings()
    server_dir = _resolve_project_path(settings.arxiv_mcp_server_dir)
    uv_command = shutil.which(settings.arxiv_mcp_command)
    if uv_command and server_dir.exists():
        return [uv_command, *settings.arxiv_mcp_arg_list], str(server_dir)

    return ["arxiv-mcp-server"], None


def _is_rate_limit_error(message: str) -> bool:
    lowered = message.lower()
    return "rate limiting" in lowered or "rate limit" in lowered or "429" in lowered


def _save_cache(query: str, max_results: int, papers: list[dict[str, str]]) -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "query": query,
        "max_results": max_results,
        "papers": papers,
    }
    CACHE_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _load_cache() -> list[dict[str, str]]:
    if not CACHE_FILE.exists():
        return []
    try:
        payload = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    papers = payload.get("papers", [])
    if not isinstance(papers, list):
        return []
    return papers


def _send_jsonrpc(process: subprocess.Popen[str], payload: dict[str, Any]) -> None:
    if process.stdin is None:
        raise RuntimeError("arxiv-mcp-server stdin is not available")
    process.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
    process.stdin.flush()


def _read_jsonrpc(process: subprocess.Popen[str]) -> dict[str, Any]:
    if process.stdout is None:
        raise RuntimeError("arxiv-mcp-server stdout is not available")

    while True:
        line = process.stdout.readline()
        if line == "":
            stderr = process.stderr.read() if process.stderr else ""
            raise RuntimeError(f"arxiv-mcp-server exited unexpectedly: {stderr}")

        line = line.strip()
        if not line:
            continue

        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue

        if "method" in message and "id" not in message:
            continue

        if "error" in message:
            raise RuntimeError(f"MCP error: {message['error']}")

        return message


def _extract_text_content(response: dict[str, Any]) -> str:
    result = response.get("result", {})
    content = result.get("content", [])
    if not content:
        return ""
    return str(content[0].get("text", "")).strip()


def _extract_papers_from_mcp_response(response: dict[str, Any]) -> list[dict[str, Any]]:
    text = _extract_text_content(response)
    if not text:
        return []

    if text.startswith("Error:"):
        raise RuntimeError(text)

    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Failed to parse MCP search response as JSON: {text}") from exc

    if isinstance(payload, dict):
        papers = payload.get("papers", [])
    elif isinstance(payload, list):
        papers = payload
    else:
        papers = []

    if not isinstance(papers, list):
        return []

    return papers


def _paper_abs_url(paper: dict[str, Any]) -> str:
    arxiv_id = str(paper.get("id") or paper.get("paper_id") or "").strip()
    if arxiv_id:
        return f"https://arxiv.org/abs/{arxiv_id}"

    url = str(paper.get("url") or paper.get("entry_url") or "").strip()
    if "/pdf/" in url:
        return url.replace("/pdf/", "/abs/").removesuffix(".pdf")
    return url


def _normalize_paper(paper: dict[str, Any]) -> dict[str, str]:
    authors = paper.get("authors", "")
    if isinstance(authors, list):
        authors_text = ", ".join(str(author) for author in authors)
    else:
        authors_text = str(authors)

    return {
        "title": str(paper.get("title", "")).strip(),
        "authors": authors_text,
        "summary": str(paper.get("summary") or paper.get("abstract") or "").strip(),
        "url": _paper_abs_url(paper),
        "published": str(paper.get("published", "")).strip(),
    }


def _call_search_papers_once(query: str, max_results: int) -> list[dict[str, str]]:
    args, cwd = _resolve_arxiv_mcp_process()
    process = subprocess.Popen(
        args,
        cwd=cwd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        bufsize=1,
    )

    try:
        _send_jsonrpc(
            process,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {},
                    "clientInfo": {
                        "name": "arxiv-feishu-agent",
                        "version": "0.1.0",
                    },
                },
            },
        )
        _read_jsonrpc(process)

        _send_jsonrpc(
            process,
            {
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
                "params": {},
            },
        )

        _send_jsonrpc(
            process,
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "search_papers",
                    "arguments": {
                        "query": query,
                        "max_results": max_results,
                        "sort_by": "date",
                        "sort_order": "descending",
                    },
                },
            },
        )
        response = _read_jsonrpc(process)
        papers = _extract_papers_from_mcp_response(response)
        return [_normalize_paper(paper) for paper in papers]
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


def _search_with_backoff(query: str, max_results: int) -> list[dict[str, str]]:
    for attempt in range(len(RATE_LIMIT_BACKOFF_SECONDS) + 1):
        try:
            papers = _call_search_papers_once(query=query, max_results=max_results)
            if papers:
                _save_cache(query=query, max_results=max_results, papers=papers)
            return papers
        except RuntimeError as exc:
            message = str(exc)
            if _is_rate_limit_error(message) and attempt < len(RATE_LIMIT_BACKOFF_SECONDS):
                wait_seconds = RATE_LIMIT_BACKOFF_SECONDS[attempt]
                print(
                    "arXiv rate limit detected. "
                    f"Waiting {wait_seconds // 60} minutes before retry "
                    f"{attempt + 1}/{len(RATE_LIMIT_BACKOFF_SECONDS)}..."
                )
                time.sleep(wait_seconds)
                continue
            if _is_rate_limit_error(message):
                cached_papers = _load_cache()
                if cached_papers:
                    print("arXiv is still rate limiting. Using cached search results.")
                    return cached_papers[:max_results]
                print("arXiv is still rate limiting and no cache is available.")
                return []
            raise

    return []


@tool
def search_arxiv_papers(
    query: str = "search OR retrieval OR ranking",
    max_results: int = 3,
) -> list[dict[str, Any]]:
    """Search recent arXiv papers through arxiv-mcp-server.

    The tool first tries multi-topic retrieval when `config/topics.yaml` exists.
    If that configuration is absent or fails, it falls back to a single query.
    arXiv rate limits are handled with 5-minute and 15-minute backoff, then a
    local cache fallback.
    """
    settings = get_settings()
    topics_config_path = _resolve_project_path(settings.topics_config_path)
    if topics_config_path.exists():
        try:
            papers = run_multi_topic_retrieval(
                topics_config_path=topics_config_path,
                cache_dir=_resolve_project_path(settings.retrieval_cache_dir),
                report_dir=_resolve_project_path(settings.retrieval_report_dir),
                search_func=_call_search_papers_once,
            )
            if papers:
                _save_cache(query="multi-topic", max_results=len(papers), papers=papers)
                return papers
        except Exception as exc:
            print(
                "Multi-query retrieval failed, falling back to single-query "
                f"search: {exc}"
            )

    return _search_with_backoff(query=query, max_results=max_results)
