# Course guidelines

This repository contains observability examples for an agents course, using LangSmith. The goal is to teach students the basics of tracing: turn it on, run a small LangGraph agent, and read what happened in the LangSmith UI. Students open the notebooks in Google Colab straight from this GitHub repository.

- Keep the examples simple, clear, and focused on the mechanism being taught: tracing basics. Do not add `@traceable`, feedback, datasets or evaluation unless asked.
- The traced app is a new, small LangGraph agent with tools and a multi-turn conversation, built so its traces are worth looking at: several LLM calls, tool calls with their inputs and outputs, and a growing message list. Students should be able to follow each step of the agent in the trace tree.
- Always generate the code as a Google Colab-compatible Jupyter notebook (`.ipynb`), in Python, with all code inline and outputs cleared. Include any setup and dependency installation (`%pip install ...`) needed to run it in Colab. Do not add Python helper files or scripts.
- Use OpenAI models through LangChain.
- Read `OPENAI_API_KEY` and `LANGSMITH_API_KEY` from Colab secrets (`from google.colab import userdata`) and set them as environment variables. Turn tracing on with `LANGSMITH_TRACING=true` and name the run's project with `LANGSMITH_PROJECT`. Never print or commit keys. The repository is public.
- Explain in markdown cells what students should look for in the LangSmith UI after each run (the trace tree, each node, the LLM inputs and outputs, tool calls, latency and token counts).
- In every notebook, draw the graph right after building it, as a Mermaid diagram: `display(Image(graph.get_graph().draw_mermaid_png()))`, with a short markdown cell before it. It is rendered by mermaid.ink, so it needs internet access.
- If a notebook uses Gradio, launch it with `demo.launch(share=False)`. In Colab, Gradio's default public share link (gradio.live) can make the launch cell hang forever without showing the app; `share=False` shows it through Colab's own connection.
- Keep a prompt for each notebook in `prompts/<notebook-name>.txt`, in step with the notebook: when the notebook changes, update its prompt.
- Keep `README.md` listing every notebook with an "Open in Colab" link of the form `https://colab.research.google.com/github/ronihorowitz/langgraph-observability/blob/main/<notebook>.ipynb`.
- Always commit completed code changes and push them to the remote GitHub repository (`origin`, branch `main`), so Colab picks up the latest version.
