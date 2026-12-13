# Story analysis and graph sketch

Written before the implementation prompt. Source: Homework-MCP-LangSmith-Library-Scout.docx.

| Story detail | Implementation requirement |
|---|---|
| Repository owner/name | Review that exact public repository; never silently substitute another. |
| Name only | Resolve through MCP search, state selected owner/name; ask if ambiguous. |
| Four requested topics | Purpose, main code components, latest release version/date plus news/security, exact licence. |
| Links at the end | Cite evidence URLs, not invented citations or wiki home pages without supporting evidence. |
| MIT or Apache-2.0 only | Any other licence, unknown/conflicting licence => Avoid (explain uncertainty). |
| Release in last year | Use today's date in system message; verify release date, not commit date. Older/no verified release => Avoid. |
| Dan changes binary verdict | Allowed and active but pre-1.0 or unresolved security problem => Try first; otherwise Adopt. Avoid gates take precedence. |
| Maximum 200 words, verdict first | Keep every complete review, including sources, within 200 whitespace-separated words. |
| Follow-ups | MessagesState + checkpointer, same thread_id within a conversation. |
| Private/nonexistent | Public MCP access cannot distinguish inaccessible private from missing. Admit inability; do not invent review facts. |
| Libraries only | Refuse unrelated requests without calling research tools. |
| Dan wants tool/time/cost detail | Tracing on for every run in library-scout; inspect actual traces. |
| Idea of opening PRs withdrawn | No writes, PRs or bug-fix actions. |
| Six developers, Pita Labs, dog Bamba, mailman, train | Background; train explains short output, others do not change policy. |

State: messages (reducer appends messages). Checkpointer: InMemorySaver, conversations survive follow-up calls in one runtime; restarting Colab loses memory. Metadata identifies case, prompt revision and thread. No need for custom model tools or arbitrary repository execution.

```mermaid
flowchart TD
  START --> chatbot
  chatbot -. tool_calls .-> tools
  tools --> chatbot
  chatbot -. final_answer .-> END
```

The async chatbot sends today's system instruction + accumulated messages to the tool-bound model. ToolNode executes only selected server-discovered tools. tools_condition routes each model reply. A 32-step recursion limit and timeouts bound each request.

Planned tools: DeepWiki read_wiki_structure (small component outline), ask_wiki_question (targeted public-repo facts); Tavily tavily_search (identity/releases/news/security), tavily_extract (read original evidence). Exclude read_wiki_contents (entire wiki/context cost) and Tavily crawl/map/research (unneeded breadth). Confirm exact names/descriptions through real list_tools discovery; never create substitute tools if missing.
