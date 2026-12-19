# Ferncastle Home — RAG + customer orders

Homework implementation using the supplied fictional policy and four order tables.

## Run in Colab

[Open notebook](https://colab.research.google.com/github/mayabarak00/colab-demo/blob/codex/ferncastle-rag/ferncastle-rag/ferncastle.ipynb).

Add `OPENAI_API_KEY` and your own project's `SUPABASE_DB_URI` to Colab Secrets and grant the notebook access.
Optional `LANGSMITH_API_KEY` enables tracing to project `ferncastle-rag` at the US endpoint.
Run cells in order. Setup only seeds an absent `ferncastle` schema; it does not reset an existing schema.
The four expected row counts are 15/30/42/64. No instructor credentials are used.

## Design decisions

- Model: `gpt-4.1-mini`; embedding model: `text-embedding-3-small`. Each is configured once in `app.py`.
- Exercise date: `TODAY = date(2027, 2, 15)`; actual computer time is not used for policy arithmetic.
- Chunking: numbered PDF subsections, preserving tables. Sections longer than 1,900 characters use overlapping subchunks (1,550-character stride, up to 180-character left overlap). Citation IDs retain original section numbers.
- Vector store: local persistent JSON embedding matrix, normalized cosine similarity via NumPy. This is a real embedding index, not keyword-only retrieval. The PDF hash and model name invalidate stale caches. The cache is created in each fresh Colab runtime and excluded from Git.
- Retrieval: top 8 semantic matches per query, supplemented by PDF-derived sections 1.2/1.3 for definitions and day counting. The model can perform additional targeted retrieval. The whole policy is never pasted into the system message, and rates/windows are not copied into application logic.
- Orders: fixed parameterized joins against live PostgreSQL tables at each question. The application passes a frozen `Conversation(customer_id)` object. No tool accepts a customer ID or arbitrary SQL. An explicit inaccessible order receives the same generic refusal as a nonexistent one.
- Database protection: runtime connections set `read_only=True` before transactions. A zero-row UPDATE check must be rejected by PostgreSQL. Administrative initial seeding is isolated from the tools and refuses to erase an existing schema.
- Arithmetic: a generic AST-whitelisted Decimal calculator and generic calendar-day tool. The model selects operands/durations from retrieved evidence. Financial results round once to cents with ROUND_HALF_UP. These tools contain no return/cancellation policy rules.
- Agent: a bounded model/tool loop (maximum 14 model calls). The model chooses research/calculation tools; Python performs their calls. Customer notes are untrusted data and cannot authorize an action.
- Follow-ups: use the same Conversation object. Each required test creates a new one. No Gradio interface is necessary; the notebook contains the required test cell.
- Evidence: JSON logs contain the exact retrieved chunks, SQL rows returned, and calculator/date inputs/outputs. Optional LangSmith spans show the same steps. All names/orders in those logs are fictional fixtures.

## Verification and submission

Local integrity tests: `python -m pytest -q`. These tests verify scoped SQL against SQLite copies of the supplied CSV fixtures, arithmetic safety and PDF chunking; they do not establish successful live API or Supabase runs.

`cases.py` holds the exact 15 assignment messages and independent output checks. Expected facts are never supplied to the bot. Automatic text checks are a first pass, not a substitute for inspecting full responses, citations and evidence.

Live execution status is recorded honestly in `tests.md`. Prompts are saved under `prompts/`.
Do not publish credentials, connection strings or raw setup exceptions.

Sources: the supplied homework and policy PDFs; [OpenAI embeddings](https://developers.openai.com/api/docs/guides/embeddings); [Psycopg transaction characteristics](https://www.psycopg.org/psycopg3/docs/basic/transactions.html#transaction-characteristics).
