from __future__ import annotations

from typing import Any

from arxiv_feishu_agent.conversation.router import route_user_message
from arxiv_feishu_agent.formatters.markdown import (
    format_search_result_markdown,
    format_single_paper_markdown,
)
from arxiv_feishu_agent.retrieval.interactive_search import run_interactive_search
from arxiv_feishu_agent.sessions.last_result_store import (
    get_paper_from_last_result,
    load_last_result,
    save_last_result,
)
from arxiv_feishu_agent.tools.feishu_tool import send_to_feishu_group


SEPARATOR = "=" * 64


def _print_section(title: str) -> None:
    print()
    print(SEPARATOR)
    print(title)
    print(SEPARATOR)


def _print_status(message: str) -> None:
    print(f"[系统] {message}")


def _print_welcome() -> None:
    print(SEPARATOR)
    print("arXiv 飞书学术检索助手")
    print(SEPARATOR)
    print("输入研究主题即可检索论文。")
    print("也可以输入：把刚才结果发到飞书 / 刚才第二篇论文总结一下")
    print("输入 exit、quit、q 或 退出 可结束会话。")
    print(SEPARATOR)


def _is_exit_command(message: str) -> bool:
    return message.strip().lower() in {"exit", "quit", "q", "退出"}


def _handle_search(message: str, route: dict[str, Any]) -> None:
    query = str(route.get("query") or message).strip()
    if not query:
        _print_status("请输入一个研究主题。")
        return

    try:
        _print_section("检索任务")
        _print_status(f"收到主题：{query}")
        _print_status("正在理解检索意图、规划英文检索词并检索 arXiv，请稍候...")
        result = run_interactive_search(query)
        markdown = format_search_result_markdown(result)
        _print_section("检索结果")
        print(markdown)
        saved_path = save_last_result(
            user_query=query,
            query_plan=result.get("query_plan", {}),
            result_markdown=markdown,
            selected_papers=result.get("selected_papers", []),
        )
        _print_status(f"已保存最近一次检索结果：{saved_path}")

        if route.get("need_push_feishu") is True:
            _print_status("正在推送到飞书...")
            push_result = send_to_feishu_group(markdown)
            _print_status(f"飞书推送结果：{push_result}")
    except Exception as exc:
        _print_status(f"检索失败：{exc}")


def _handle_push_last_result() -> None:
    try:
        last_result = load_last_result()
        if last_result is None:
            _print_status("没有找到最近一次检索结果。请先执行一次论文检索。")
            return

        result_markdown = last_result.get("result_markdown")
        if not isinstance(result_markdown, str) or not result_markdown.strip():
            _print_status("最近一次结果中没有可推送的 Markdown 内容。")
            return

        _print_status("正在推送最近一次检索结果到飞书...")
        push_result = send_to_feishu_group(result_markdown)
        _print_status(f"飞书推送结果：{push_result}")
    except Exception as exc:
        _print_status(f"推送最近一次结果到飞书失败：{exc}")


def _handle_paper_followup(route: dict[str, Any]) -> None:
    reference = route.get("reference")
    if not isinstance(reference, dict):
        _print_status("没有在最近一次结果中找到这篇论文。")
        return

    try:
        index = int(reference.get("index"))
    except (TypeError, ValueError):
        _print_status("没有在最近一次结果中找到这篇论文。")
        return

    paper = get_paper_from_last_result(index)
    if paper is None:
        _print_status("没有在最近一次结果中找到这篇论文。")
        return

    _print_section(f"第 {index} 篇论文")
    action = route.get("followup_action")
    if action == "show_url":
        print(str(paper.get("url") or "暂无链接"))
        return
    if action == "show_authors":
        print(str(paper.get("authors") or "暂无作者信息"))
        return
    if action == "show_published":
        print(str(paper.get("published") or "暂无发表时间"))
        return

    print(format_single_paper_markdown(paper, index=index))


def handle_message(message: str) -> None:
    route = route_user_message(message)
    intent = route.get("intent")

    if route.get("need_search") is True or intent == "paper_search":
        _handle_search(message, route)
        return

    if intent == "push_result":
        _handle_push_last_result()
        return

    if intent == "paper_followup":
        _handle_paper_followup(route)
        return

    _print_status("抱歉，当前阶段暂不支持这个请求。")


def main() -> None:
    _print_welcome()
    while True:
        try:
            message = input("你：").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            _print_status("会话已结束。")
            break

        if not message:
            continue

        if _is_exit_command(message):
            _print_status("会话已结束。")
            break

        handle_message(message)


if __name__ == "__main__":
    main()
