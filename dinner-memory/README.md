# What's for Dinner? — AI Agents homework

Maya Barak. A LangGraph dinner helper using PostgresStore + PostgresSaver on Supabase, and two explicit kinds of long-term memory: current dietary constraints and confirmed dinners. There is no RAG or embeddings. The 12 recipes are the instructor-provided recipes.json.

## Submission status

- memory-design.md and prompt.md: written.
- Agent, tools, self-contained Colab notebook and eight ordered test cells: implemented.
- Nine offline tests: passed (scripted interpretations + in-memory persistence).
- Live OpenAI preflight: all eight scenarios passed after two fixes, using InMemoryStore. Authentic outputs are in evidence/live-model-preflight.ipynb; this does not prove Supabase persistence.
- Actual model + Supabase T1–T8, real restart between T5/T6 and required screenshot: **pending**.
- Public code: https://github.com/mayabarak00/colab-demo/tree/codex/dinner-memory/dinner-memory
- Public Colab source: https://colab.research.google.com/github/mayabarak00/colab-demo/blob/codex/dinner-memory/dinner-memory/dinner-memory.ipynb
- Working Drive notebook: https://colab.research.google.com/drive/1vt0LRBBzVtIor9YVTI1Gr18FZF9ATbCX (secret access approved; Supabase currently returns a tenant identification error).
- Reflection: records the observed first live-model failure and fixes; final Supabase observations are still pending.

## Run in Colab

Upload dinner-memory.ipynb to Google Colab. The notebook materializes the exact reviewed source files and recipe file itself, so it can run from a fresh session without a private download URL. Set OPENAI_API_KEY and SUPABASE_DB_URI in Colab Secrets and grant this notebook access manually. Follow A1–A4, B0–B6, then restart the session; rerun A1–A4 and continue C0–C3. Never clear the Store after T5. Save outputs to the notebook and attach the Supabase screenshot after T8.

The Supabase Session pooler connection is configured with prepare_threshold=0, autocommit and the dedicated dinner_homework schema, following the supplied starter. Row-level security is enabled on the schema's tables as in the starter. It does not give the public API access to family memories. The trusted application supplies family_id and today; prompts cannot select another family's namespace or checkpoints.

## Source layout

- dinner_agent.py: graph, memory tools, Python filtering and family-scoped helpers.
- colab_setup.py: secret loading, schema, PostgresStore and PostgresSaver setup.
- test_cases.py: exact eight test messages and explicit assertions on answers/Store.
- test_offline.py: no-network tests, including isolation, idempotency, pagination and the day-seven boundary.
- starter.py: original supplied starter, kept for reference; not imported by the solution.
- build_notebook.py: regenerates an **unexecuted** notebook; do not run it over a final notebook containing real outputs.

## Offline checks

Install requirements.txt, then run `python -m pytest test_offline.py -q`. These checks do not need secrets, do not call OpenAI and do not replace the required live Colab/Supabase test run. The model name appears in one source constant, MODEL_NAME, in dinner_agent.py.

## Scope and design

The language model interprets explicit current-message facts into validated operations. A ToolNode executes memory writes; then current memory is reloaded. The recipe tool reads the family's Store itself and filters in plain Python. The final answer is rendered from that tool's exact eligible recipe records, so a model cannot name a made-up or excluded dish in a dinner suggestion. There is no automatic grocery ordering. The optional inspection and deletion behavior is restricted to the current family; casual deletion cannot remove an active allergy.

The synthetic catalog is not a real allergy-safety system: its tags are incomplete ingredient data, and no cross-contact validation is provided. Family identity here is trusted application context, not a public authentication system. A deployment needs authentication and a permission layer before exposing the graph to untrusted callers.

## Discussion

An allergy is always read and applied by code and needs an explicit clinician-reported clearance to remove; a dislike has lower stakes. Hundreds of dinner records remain readable because pagination is explicit, although date-indexed structured queries would improve efficiency. Six stir-fries do not automatically imply a preference: repeated meals may reflect availability rather than liking, so a future preference feature should ask the family or use explicitly authorized inference.

## Secrets and evidence

Never commit keys, DB URIs, .env files, credentials or secret-bearing error tracebacks. Publish only synthetic homework memory rows. See memory-design.md for the schema and reflection.md for current evidence status.
