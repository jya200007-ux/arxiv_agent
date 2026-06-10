from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    deepseek_api_key: str = Field(
        validation_alias=AliasChoices(
            "LLM_API_KEY",
            "OPENROUTER_API_KEY",
            "DEEPSEEK_API_KEY",
        )
    )
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com",
        validation_alias=AliasChoices("LLM_BASE_URL", "DEEPSEEK_BASE_URL"),
    )
    deepseek_model: str = Field(
        default="deepseek-chat",
        validation_alias=AliasChoices("MODEL_NAME", "DEEPSEEK_MODEL"),
    )

    feishu_webhook_url: str = Field(default="", alias="FEISHU_WEBHOOK_URL")
    feishu_webhook_secret: str | None = Field(
        default=None, alias="FEISHU_WEBHOOK_SECRET"
    )

    arxiv_query: str = Field(
        default=(
            '"information retrieval" OR "neural information retrieval" OR '
            '"retrieval augmented generation" OR "search engine" OR "ranking"'
        ),
        alias="ARXIV_QUERY",
    )
    arxiv_categories: str = Field(
        default="cs.IR,cs.CL,cs.AI,cs.LG", alias="ARXIV_CATEGORIES"
    )
    max_papers: int = Field(default=5, alias="MAX_PAPERS")
    days_back: int = Field(default=2, alias="DAYS_BACK")
    timezone: str = Field(default="Asia/Shanghai", alias="TIMEZONE")
    daily_run_time: str = Field(default="09:00", alias="DAILY_RUN_TIME")

    topics_config_path: Path = Field(
        default=Path("config/topics.yaml"), alias="TOPICS_CONFIG_PATH"
    )
    retrieval_cache_dir: Path = Field(
        default=Path("data/cache/arxiv"), alias="RETRIEVAL_CACHE_DIR"
    )
    retrieval_report_dir: Path = Field(
        default=Path("data/reports"), alias="RETRIEVAL_REPORT_DIR"
    )

    arxiv_mcp_server_dir: Path = Field(
        default=Path("../arxiv-mcp-server"), alias="ARXIV_MCP_SERVER_DIR"
    )
    arxiv_mcp_command: str = Field(default="uv", alias="ARXIV_MCP_COMMAND")
    arxiv_mcp_args: str = Field(
        default="run,arxiv-mcp-server", alias="ARXIV_MCP_ARGS"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )

    @property
    def arxiv_category_list(self) -> list[str]:
        return [item.strip() for item in self.arxiv_categories.split(",") if item.strip()]

    @property
    def arxiv_mcp_arg_list(self) -> list[str]:
        return [item.strip() for item in self.arxiv_mcp_args.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
