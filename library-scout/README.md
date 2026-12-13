# Library Scout

Lesson 8 homework: public library reviews with tools from DeepWiki and Tavily MCP servers,
an explicit async LangGraph tool loop, and LangSmith tracing in project `library-scout`.

Entry point: `library_scout.ipynb` (all code inline). Source: `scout.py`. Design: `story-map.md`.
Implementation request/revisions: `prompt.md`. Actual trace analysis: `traces.md`.

## Colab

[Open the executed notebook in Colab](https://colab.research.google.com/github/mayabarak00/colab-demo/blob/codex/lesson-8-library-scout/library-scout/library_scout.ipynb).
Add and enable OPENAI_API_KEY, TAVILY_API_KEY, LANGSMITH_API_KEY in Secrets.
Optional LANGSMITH_ENDPOINT overrides the verified US endpoint; optional LANGSMITH_WORKSPACE_ID.
Run cells in order. The required model is `openai:gpt-6-luna`; no silent model substitution.
Keep the MCP session and runtime open. Each test gets a fresh thread; follow-up reuses the first.
In-memory checkpointing survives follow-ups in that runtime, not a Colab restart.

Only four server-discovered tools are exposed: DeepWiki read_wiki_structure/ask_wiki_question and
Tavily tavily_search/tavily_extract. The notebook prints actual discovery lists and kept tools.
No repository code is downloaded/executed, no PRs opened, no private access requested.

Reviews begin with Adopt / Avoid / Try first and include purpose, architecture, releases,
security and licence with evidence links, <=200 words. Licence/release Avoid gates precede
Dan's pre-1.0/unfixed-security Try first rule. Unknown evidence is reported, not guessed.

## Submission status

Executed on 13 December 2026: five independent conversations, a same-thread follow-up, and
a trace-driven v2 retest. The notebook retains the actual tool lists, graph image, tool calls,
answers, metrics and public trace links. [Trace analysis A–D](traces.md) explains the results and limitations.
Four shared trace URLs were verified through the unauthenticated public API.
The original missing-repository format check is retained and explained; it is a checker limitation.
The source uses the final v2 policy. The notebook intentionally demonstrates v1 first, then applies
the trace-driven correction and reruns the original request. Do not rebuild the notebook to retain these outputs.
LangSmith is configured for this account's verified US endpoint; the early EU wording in the
notebook's setup prose is superseded by the executed configure cell and this instruction.

Public repository: [submission folder](https://github.com/mayabarak00/colab-demo/tree/codex/lesson-8-library-scout/library-scout).
Live working copy: [Google Drive Colab](https://colab.research.google.com/drive/14NV5wgtUVuSG_9L_AzeU9KuIYlFH33D1)
(owner access; use the public GitHub Colab link above for the lecturer).

## Local checks

Python 3.12: install requirements.txt in a fresh venv, run `python build_notebook.py` and
`python -m pytest -q`. Unit tests use test doubles; they do not establish real MCP/model/tracing success.

Course references: ronihorowitz/mcp-example and ronihorowitz/langgraph-observability.
Reference readmes/guidelines were read for compatibility; their notebooks were not represented as student work.
