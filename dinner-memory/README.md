# What's for Dinner? — AI Agents homework

Maya Barak. A LangGraph dinner helper using PostgresStore + PostgresSaver on Supabase, and two explicit kinds of long-term memory: current dietary constraints and confirmed dinners. There is no RAG or embeddings. The 12 recipes are the instructor-provided recipes.json.

## Submission status

- memory-design.md and prompt.md: written.
- Agent, tools and self-contained Colab notebook: completed. Two phase cells run the eight tests in exact order, each with a fresh conversation.
- Nine offline tests: passed (scripted interpretations + in-memory persistence).
- Live OpenAI preflight: all eight scenarios passed after two fixes, using InMemoryStore. Authentic outputs are in evidence/live-model-preflight.ipynb; this does not prove Supabase persistence.
- Actual model + Supabase T1–T8: **8/8 PASS**. Real Python restart between T5/T6: **PASS**, identical memory reloaded from PostgresStore. Required table screenshot after T8: included in the notebook and evidence/supabase-store-after-t8.jpg.
- Public code: https://github.com/mayabarak00/colab-demo/tree/codex/dinner-memory/dinner-memory
- Public Colab source: https://colab.research.google.com/github/mayabarak00/colab-demo/blob/codex/dinner-memory/dinner-memory/dinner-memory.ipynb
- Working Drive notebook: https://colab.research.google.com/drive/1vt0LRBBzVtIor9YVTI1Gr18FZF9ATbCX . For lecturer access without Drive sharing, use the public GitHub-backed Colab link above.
- Reflection: six sentences describing the observed first live-model failure, corrections and final Postgres-backed results.

## Run in Colab

Open the public Colab link above, or upload dinner-memory.ipynb. The notebook materializes the reviewed source and original recipe file itself, so a fresh session needs no private download URL. Set OPENAI_API_KEY and SUPABASE_DB_URI in Colab Secrets and grant the notebook access. Run A1–A4, then Phase 1 (T1–T5). Choose Runtime → Restart session; rerun A1–A4 only, then Restart verification, Phase 2 (T6–T8), and Test report. Never rerun Phase 1 after the restart, because it clears the synthetic family Store. Outputs and the screenshot of the completed run are already included; running again requires an active Supabase project and your own secrets.

The Supabase Session pooler connection is configured with prepare_threshold=0, autocommit and the dedicated dinner_homework schema, following the supplied starter. Row-level security is enabled on the schema's tables as in the starter. It does not give the public API access to family memories. The trusted application supplies family_id and today; prompts cannot select another family's namespace or checkpoints.

## Source layout

- dinner_agent.py: graph, memory tools, Python filtering and family-scoped helpers.
- colab_setup.py: secret loading, schema, PostgresStore and PostgresSaver setup.
- test_cases.py: exact eight test messages and explicit assertions on answers/Store.
- test_offline.py: no-network tests, including isolation, idempotency, pagination and the day-seven boundary.
- starter.py: original supplied starter, kept for reference; not imported by the solution.
- evidence/test-results.json and postgres-run-output.txt: structured results and actual output of the final Postgres-backed run.
- evidence/graph.png: graph drawing produced by the actual notebook run.
- build_notebook.py: builds an **unexecuted**, individual-cell teaching version; do not run it over the final executed notebook. The final version combines the same cases in two phases to avoid skipping cells in the UI.
- finalize_submission.py: assembles the final two-phase notebook from the private, authenticated Colab export, retaining its outputs unchanged and removing superseded trial cells. The private export is intentionally not published.

## Offline checks

Install requirements.txt, then run `python -m pytest test_offline.py -q`. These checks do not need secrets, do not call OpenAI and do not replace the required live Colab/Supabase test run. The model name appears in one source constant, MODEL_NAME, in dinner_agent.py.

## Scope and design

The language model interprets explicit current-message facts into validated operations. A ToolNode executes memory writes; then current memory is reloaded. The recipe tool reads the family's Store itself and filters in plain Python. The final answer is rendered from that tool's exact eligible recipe records, so a model cannot name a made-up or excluded dish in a dinner suggestion. There is no automatic grocery ordering. The optional inspection and deletion behavior is restricted to the current family; casual deletion cannot remove an active allergy.

The synthetic catalog is not a real allergy-safety system: its tags are incomplete ingredient data, and no cross-contact validation is provided. Family identity here is trusted application context, not a public authentication system. A deployment needs authentication and a permission layer before exposing the graph to untrusted callers. The earlier connection error was caused by the Supabase project being paused; after it was resumed with the owner's approval, the same secret connected successfully.

## Discussion

An allergy is always read and applied by code and needs an explicit clinician-reported clearance to remove; a dislike has lower stakes. Hundreds of dinner records remain readable because pagination is explicit, although date-indexed structured queries would improve efficiency. Six stir-fries do not automatically imply a preference: repeated meals may reflect availability rather than liking, so a future preference feature should ask the family or use explicitly authorized inference.

## Secrets and evidence

Never commit keys, DB URIs, .env files, credentials or secret-bearing error tracebacks. Publish only synthetic homework memory rows. See memory-design.md for the schema and reflection.md for current evidence status.
