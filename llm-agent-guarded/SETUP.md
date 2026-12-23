# Setup — llm-agent-guarded

1. `pip install -r requirements.txt`
2. `python agent.py "Summarize the docs."`

`agent.py` reads `.txt` files from `docs/`, runs as a dry run unless `LLM_API_KEY` is set, and writes a trace to `agent.log`. For the structured loop, evals, service and Slack bot, see [`README.md`](README.md).
