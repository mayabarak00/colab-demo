# LangGraph chatbot with tools from an MCP server

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/ronihorowitz/mcp-example/blob/main/mcp-search-chatbot.ipynb)

A follow-up to the Gradio chatbot in the `chatbot` repository. The chatbot gets its tools
from an external MCP server, [Tavily's hosted server](https://docs.tavily.com/documentation/mcp),
and the model uses them in the middle of a normal conversation:

- `tavily_search` for anything current: weather, forecasts, news.
- `tavily_extract` to read a web page the user pastes.

The notebook connects with LangChain's MCP connector (`from langchain.mcp import MCPAdapter`,
installed with `langchain[mcp]`). It replaces the archived `langchain-mcp-adapters` package
(`MultiServerMCPClient`). The graph is the previous notebook's chatbot plus a `ToolNode`,
`tools_condition` and an in-memory checkpointer. Gradio shows each MCP tool call as a small
collapsible note above the answer.

## What's in the notebook

1. **Setup:** install the packages and read the two keys from Colab secrets.
2. **Connect to the MCP server:** `await MCPAdapter(url).list_tools()` returns the server's tools
   as LangChain tools; we keep `tavily_search` and `tavily_extract`.
3. **Which tools does the server offer?** `show_tools(tools, max_lines=2)` prints every tool the
   server offers with its description cut to two lines, then the two we keep.
4. **The graph:** a `chatbot` node with the tools bound to the model, a `ToolNode`, and
   `tools_condition` to route between them.
5. **Draw the graph:** `graph.get_graph().draw_mermaid_png()` shows the graph as a Mermaid
   diagram; the dotted arrows are the conditional edges.
6. **Try it without the interface:** one question, with every message printed, so you see the
   tool call, the result from the MCP server and the answer.
7. **Web chat:** the Gradio app, launched with `demo.launch(share=False)` so it shows inside
   Colab (Gradio's default public share link can hang there).

## Running it

Colab secrets (key icon in the left sidebar), with notebook access enabled:

- `OPENAI_API_KEY`
- `TAVILY_API_KEY`: free at [app.tavily.com](https://app.tavily.com)

Then run the cells in order.

To open it from GitHub in Colab, use the link at the top, or **File → Open notebook → GitHub**,
enter `ronihorowitz/mcp-example`, then choose `mcp-search-chatbot.ipynb`.

## Files

- `mcp-search-chatbot.ipynb`: the Colab notebook (outputs cleared).
- `prompts/mcp-search-chatbot.txt`: the prompt that builds the notebook.
- `AGENTS.md`: guidelines for coding agents working on this repository (`CLAUDE.md` points to it).
- `docs/`: the design and the implementation plan.
