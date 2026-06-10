# arxiv-feishu-agent

Daily arXiv paper push assistant for information retrieval papers.

Current implementation follows the files generated from your step-by-step
instructions:

```text
src/arxiv_feishu_agent/
  __init__.py
  config.py
  main.py
  scheduler.py
  agent.py
  tools/
    __init__.py
    arxiv_tool.py
    deepseek_tool.py
    feishu_tool.py
```

The earlier duplicate draft files have been removed:

```text
feishu.py
graph.py
mcp_client.py
prompts.py
runner.py
```

## Setup

```powershell
cd D:\langchain-projects\arxiv-feishu-agent
uv venv
.\.venv\Scripts\python.exe -m pip install -e .
Copy-Item .env.example .env
```

Fill `.env`:

```env
DEEPSEEK_API_KEY=your_deepseek_api_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
FEISHU_WEBHOOK_URL=your_feishu_bot_webhook_url
```

`FEISHU_WEBHOOK_URL` comes from a Feishu group custom bot. After creating a
group, add a custom bot and copy its webhook URL into `.env`.

## Run

```powershell
.\.venv\Scripts\arxiv-feishu-agent.exe
```

The app loads `.env`, prints the current config summary, and starts the
schedule loop. The daily job is scheduled for 09:00.

## Multi-query Retrieval Configuration

The project supports multi-query arXiv retrieval through `config/topics.yaml`.
The `retrieval` section controls global retrieval settings, and topics with
`enabled: true` will be executed. Each enabled topic can define multiple
`queries`; the system requests arXiv sequentially to reduce rate-limit risk.

For the same day and same query, cached results under `data/cache/arxiv/` are
used. Each run also writes a JSON report to
`data/reports/retrieval_report_YYYY-MM-DD.json`. If `config/topics.yaml` does
not exist, the app falls back to the original single-query `ARXIV_QUERY` logic.

Example:

```yaml
retrieval:
  max_queries_per_topic: 5
  max_results_per_query: 10
  sleep_seconds: 3
  max_retries: 2
  cache_enabled: true

topics:
  - name: rag
    display_name: RAG
    enabled: true
    queries:
      - retrieval augmented generation
      - agentic retrieval augmented generation
    final_top_k: 5
```
