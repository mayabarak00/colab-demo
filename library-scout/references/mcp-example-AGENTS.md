# Course guidelines

This repository contains a LangGraph chatbot for an agents course whose tools come from an external MCP server (Tavily's hosted web-search server). The goal is to teach students how MCP tools plug into a LangGraph chatbot and get used naturally in a conversation. Students use an MCP server here; they do not build one.

- Keep the example simple, clear, and focused on the mechanism being taught: connect to the server, get the tools, let the model call them.
- Always generate the code as a Google Colab-compatible Jupyter notebook (`.ipynb`), with all code inline and outputs cleared. Include any setup and dependency installation needed to run it in Colab. Do not add Python helper files or scripts.
- Use LangChain's MCP connector, `from langchain.mcp import MCPAdapter` (installed with `langchain[mcp]`), not the archived `langchain-mcp-adapters` package.
- Read `OPENAI_API_KEY` and `TAVILY_API_KEY` from Colab secrets. Never print or commit keys, and never print the Tavily server URL (it contains the key). The repository is public.
- Keep the structure of the course's Gradio chatbot: an explicit `StateGraph`, an in-memory checkpointer, `gr.ChatInterface`, and `request.session_hash` as the `thread_id`.
- After connecting to the server, list its tools with `show_tools(tools, max_lines=2)`: every tool the server offers, with its description cut to at most two lines, then the tools we keep. The model reads these descriptions to decide when to call a tool, so students should see them.
- Draw the graph right after building it, as a Mermaid diagram: `display(Image(graph.get_graph().draw_mermaid_png()))`, with a short markdown cell before it. It is rendered by mermaid.ink, so it needs internet access.
- Launch Gradio with `demo.launch(share=False)`. In Colab, Gradio's default public share link (gradio.live) can make the launch cell hang forever without showing the app; `share=False` shows it through Colab's own connection.
- Keep `prompts/mcp-search-chatbot.txt` in step with the notebook: when the notebook changes, update the prompt.
- Always commit completed code changes and push them to the remote GitHub repository.
