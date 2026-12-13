# LangGraph Observability with LangSmith

Examples for the agents course that show how to trace a LangGraph agent with LangSmith and read its runs in the LangSmith UI.

## Running in Google Colab

Add these secrets in Colab (the key icon in the left sidebar) and give the notebook access to them:

- `OPENAI_API_KEY`
- `LANGSMITH_API_KEY` (create one at https://smith.langchain.com, under Settings → API Keys)

## Notebooks

| Notebook | What it shows | |
|---|---|---|
| [langsmith-tracing.ipynb](langsmith-tracing.ipynb) | Turn on LangSmith tracing for a small LangGraph travel agent with tools, then read its traces: the trace tree, model inputs and outputs, tool calls, latency, tokens, threads and a failed tool call. | [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/ronihorowitz/langgraph-observability/blob/main/langsmith-tracing.ipynb) |
