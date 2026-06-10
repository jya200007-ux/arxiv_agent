from __future__ import annotations

from dotenv import load_dotenv

from arxiv_feishu_agent.config import get_settings
from arxiv_feishu_agent.scheduler import run_scheduler


WELCOME_BANNER = (
    "=== arXiv \u8bba\u6587\u63a8\u9001\u52a9\u624b\u542f\u52a8 ==="
)


def _mask_webhook_url(webhook_url: str) -> str:
    if not webhook_url:
        return "not configured"
    visible_length = min(8, len(webhook_url))
    return f"...{webhook_url[-visible_length:]}"


def _print_config_status() -> None:
    settings = get_settings()
    print(WELCOME_BANNER)
    print(f"Search query: {settings.arxiv_query}")
    print(f"Push time: {settings.daily_run_time}")
    print(f"Feishu webhook: {_mask_webhook_url(settings.feishu_webhook_url)}")


def main() -> None:
    load_dotenv()
    _print_config_status()

    try:
        run_scheduler()
    except KeyboardInterrupt:
        print("Received Ctrl+C. Exiting arXiv Feishu agent gracefully.")


if __name__ == "__main__":
    main()
