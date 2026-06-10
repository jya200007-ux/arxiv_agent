# 这个模块定义了一个名为 `send_to_feishu_group` 的工具函数，
# 用于通过 Feishu 群机器人 Webhook 向 Feishu 群发送文本消息。

from __future__ import annotations

import httpx
from langchain_core.tools import tool

from arxiv_feishu_agent.config import get_settings


SUCCESS_MESSAGE = "\u6d88\u606f\u5df2\u6210\u529f\u63a8\u9001\u81f3\u98de\u4e66\u7fa4"


@tool
def send_to_feishu_group(message: str) -> str:
    """Send a text message to a Feishu group through a custom bot webhook.

    Args:
        message: The text content to send to the Feishu group.

    Returns:
        SUCCESS_MESSAGE when the webhook call succeeds; otherwise a concrete
        error message describing why the push failed.
    """
    settings = get_settings()
    webhook_url = settings.feishu_webhook_url

    if not webhook_url:
        return "Push failed: FEISHU_WEBHOOK_URL is not configured in .env"

    payload = {
        "msg_type": "text",
        "content": {
            "text": message,
        },
    }

    try:
        response = httpx.post(webhook_url, json=payload, timeout=20.0)
        response.raise_for_status()
        result = response.json()
    except httpx.HTTPStatusError as exc:
        return (
            "Push failed: Feishu webhook returned HTTP "
            f"{exc.response.status_code}: {exc.response.text}"
        )
    except httpx.RequestError as exc:
        return f"Push failed: request to Feishu webhook failed: {exc}"
    except ValueError:
        return f"Push failed: Feishu webhook returned non-JSON response: {response.text}"

    if result.get("code", 0) != 0:
        return f"Push failed: Feishu returned an error: {result}"

    return SUCCESS_MESSAGE
