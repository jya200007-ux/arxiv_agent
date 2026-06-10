#它把三个工具统一导出：所以在 agent.py 里可以直接写

from .arxiv_tool import search_arxiv_papers
from .deepseek_tool import process_papers_with_llm
from .feishu_tool import send_to_feishu_group

__all__ = [
    "search_arxiv_papers",
    "process_papers_with_llm",
    "send_to_feishu_group",
]



