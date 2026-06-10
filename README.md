
## 项目介绍

`arxiv_agent` 是一个用于自动追踪 arXiv 最新论文的本地智能助手项目，适合需要长期关注某个研究方向的个人、实验室或技术团队使用。它可以按照预设主题定期检索 arXiv 论文，调用大模型生成中文摘要和简短解读，并把结果自动推送到飞书群，减少手动搜索、筛选和整理论文的重复工作。

项目整体由“论文检索服务”和“飞书推送 Agent”两部分组成：前者负责连接 arXiv 并提供标准化的 MCP 工具，后者负责编排检索、去重、缓存、LLM 解读和消息推送流程。你可以把它当作一个每日论文简报系统，也可以单独使用其中的 MCP Server，把 arXiv 检索能力接入其他支持 MCP 的 AI 客户端。

当前仓库包含两个子项目：

- `arxiv-mcp-server`：提供 arXiv 检索、下载、阅读、摘要、语义检索等 MCP 工具。
arxiv-server地址：https://github.com/blazickjp/arxiv-mcp-server
- `arxiv-feishu-agent`：基于 LangChain/LangGraph、DeepSeek 和飞书机器人，把 arXiv 论文整理成中文摘要并推送到飞书群。

典型使用方式是：`arxiv-feishu-agent` 调用本地的 `arxiv-mcp-server` 搜索论文，再调用 DeepSeek 生成中文解读，最后通过飞书群机器人发送消息。

## 目录结构

```text
arxiv_agent/
  arxiv-mcp-server/      # arXiv MCP 服务
  arxiv-feishu-agent/    # 飞书论文推送 Agent
```

## 环境要求

- Windows PowerShell
- Python 3.11 或更高版本
- `uv`
- DeepSeek API Key，或兼容 OpenAI API 的模型服务 Key
- 飞书群自定义机器人 Webhook

如果还没有安装 `uv`，请先参考 uv 官方文档安装，并确认命令可用：

```powershell
uv --version
```


## 配置

在 `arxiv-feishu-agent` 目录下创建 `.env`：

```powershell
cd  .env
```

写入以下配置，并替换为自己的值：

```env
DEEPSEEK_API_KEY=your_deepseek_api_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat

FEISHU_WEBHOOK_URL=your_feishu_bot_webhook_url
FEISHU_WEBHOOK_SECRET=

DAILY_RUN_TIME=09:00
TIMEZONE=Asia/Shanghai

ARXIV_MCP_SERVER_DIR=../arxiv-mcp-server
ARXIV_MCP_COMMAND=uv
ARXIV_MCP_ARGS=run,arxiv-mcp-server
```

常用配置说明：

| 配置项 | 说明 |
| --- | --- |
| `DEEPSEEK_API_KEY` | DeepSeek API Key。也兼容 `LLM_API_KEY`、`OPENROUTER_API_KEY`。 |
| `DEEPSEEK_BASE_URL` | 模型服务地址，默认是 `https://api.deepseek.com`。 |
| `DEEPSEEK_MODEL` | 模型名称，默认是 `deepseek-chat`。 |
| `FEISHU_WEBHOOK_URL` | 飞书群自定义机器人的 Webhook 地址。 |
| `FEISHU_WEBHOOK_SECRET` | 飞书机器人签名密钥，目前发送逻辑未使用签名，可留空。 |
| `DAILY_RUN_TIME` | 每日推送时间，例如 `09:00`。 |
| `ARXIV_MCP_SERVER_DIR` | 本地 `arxiv-mcp-server` 目录。 |
| `ARXIV_MCP_COMMAND` | 启动 MCP 服务所用命令，默认 `uv`。 |
| `ARXIV_MCP_ARGS` | 启动参数，逗号分隔，默认 `run,arxiv-mcp-server`。 |

## 配置检索主题

`arxiv-feishu-agent/config/topics.yaml` 用来配置每天检索哪些主题。

推荐格式如下：

```yaml
retrieval:
  max_queries_per_topic: 2
  max_results_per_query: 3
  sleep_seconds: 3
  max_retries: 1
  cache_enabled: true

topics:
  - name: rag
    display_name: RAG
    enabled: true
    queries:
      - retrieval augmented generation
      - agentic retrieval augmented generation
      - graph retrieval augmented generation
    final_top_k: 5

  - name: information_retrieval
    display_name: Information Retrieval
    enabled: false
    queries:
      - information retrieval
      - neural information retrieval
      - search engine ranking
    final_top_k: 5
```

字段说明：

| 字段 | 说明 |
| --- | --- |
| `max_queries_per_topic` | 每个主题最多执行多少条查询。 |
| `max_results_per_query` | 每条查询最多返回多少篇论文。 |
| `sleep_seconds` | 每次 arXiv 查询后的等待秒数，用于降低限流风险。 |
| `max_retries` | 单条查询失败后的重试次数。 |
| `cache_enabled` | 是否启用本地缓存。 |
| `enabled` | 只有 `true` 的主题会执行。 |
| `queries` | 英文检索词列表。 |
| `final_top_k` | 每个主题最终保留的论文数量。 |

检索缓存会写入：

```text
arxiv-feishu-agent/data/cache/arxiv/
```

每日检索报告会写入：

```text
arxiv-feishu-agent/data/reports/retrieval_report_YYYY-MM-DD.json
```

## 使用方式

### 方式一：启动每日定时推送

```powershell
cd D:arxiv_agent\arxiv-feishu-agent
.\.venv\Scripts\arxiv-feishu-agent.exe
```

程序启动后会：

1. 读取 `.env`。
2. 打印当前检索配置和飞书 Webhook 状态。
3. 注册每日定时任务。
4. 到 `DAILY_RUN_TIME` 时自动搜索论文、生成中文摘要并推送到飞书群。

程序会一直运行。停止时按 `Ctrl+C`。

### 方式二：立即测试一次每日推送流程

可以直接运行 scheduler 模块，它会在启动时立即执行一次：

```powershell
cd D:\arxiv_agent\arxiv-feishu-agent
.\.venv\Scripts\python.exe -m arxiv_feishu_agent.scheduler
```

这个命令适合首次配置后测试 API Key、MCP 服务和飞书 Webhook 是否都可用。

### 方式三：命令行交互检索

```powershell
cd D:\arxiv_agent\arxiv-feishu-agent
.\.venv\Scripts\arxiv-feishu-chat.exe
```

可以输入研究主题，例如：

```text
retrieval augmented generation evaluation
```

也可以在一次检索后继续请求：

```text
把刚才的结果发到飞书
刚才第二篇论文总结一下
```

注意：当前 `conversation/cli.py` 里的部分中文提示文本存在编码乱码。如果交互界面显示异常，优先使用“每日定时推送”或“立即测试一次每日推送流程”。


```



## arxiv-mcp-server 可用工具

`arxiv-mcp-server` 暴露的主要 MCP 工具包括：

| 工具 | 作用 |
| --- | --- |
| `search_papers` | 搜索 arXiv 论文。 |
| `download_paper` | 下载论文到本地。 |
| `read_paper` | 读取已下载论文内容。 |
| `list_papers` | 列出本地已下载论文。 |
| `get_abstract` | 获取论文摘要。 |
| `semantic_search` | 在本地论文集合中做语义检索。 |
| `reindex` | 重建本地语义索引。 |
| `citation_graph` | 生成引用关系图。 |
| `watch_topic` | 订阅研究主题。 |
| `check_alerts` | 检查订阅主题的新论文提醒。 |

## 常见问题


###  arXiv 查询被限流

项目已经内置了等待、重试和缓存 fallback。仍然频繁限流时，可以在 `config/topics.yaml` 中减少：

- `max_queries_per_topic`
- `max_results_per_query`

同时增大：

- `sleep_seconds`


## 安全提示

arXiv 论文内容来自外部，不能默认信任。把论文原文或摘要交给大模型处理时，可能遇到 prompt injection 风险。建议：

- 不要让模型根据论文内容直接执行本地命令。
- 对模型生成的行动建议保持人工复核。
- 在接入更多工具或自动化权限前，先限制 Agent 能访问的能力范围。
