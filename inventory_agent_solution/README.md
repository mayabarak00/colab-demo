# Inventory agent — lesson 7

All five extensions are implemented: Hebrew Gradio manager UI, continuing daily sales, seeded supplier messages, arrival-aware planning and order cancellation. The same LangGraph agent uses 14 typed tools; Python calculates and PostgreSQL validates writes. Everything purchased/delivered is simulated.

## Run

Upload inventory_agent_lesson7.ipynb to Colab. Apply migrations 001–007 in order to your own empty demo project; on the initialized student project all seven have already been applied. Enable the five Colab Secrets listed in section 2. Run sections 1–6, choose a UI-only password, and use username maya. Keep the runtime and SESSION open. Section 7 contains an optional combined demo; its flag defaults to False because it resets demo data.

The repository is colab-demo; this project is its inventory_agent_solution folder. Work branch: codex/lesson-7-inventory. Local files and commits do not establish that GitHub was updated.

## Behavior

- Manager controls alone reset the shared demo, set a message seed and advance time. Browser state stores conversation/run identifiers only. Refresh recovers chat from PostgreSQL. The UI is a single-manager demonstration, not multi-tenant software.
- Advancing A to B receives arrivals before each day's sales and sells days A through B-1. B's arrivals are received, but B is not sold yet. All fixture products sell; unmet demand is recorded without negative stock. Repeating the date changes nothing; time can continue beyond March 15. Demand uses the latest rolling 90 days of recorded sales (stockouts can therefore bias sales-based estimates downward).
- Supplier events are deterministic by seed, supplier and date, independent of advance chunk size. Generated messages belong to the elapsed interval. Delay events also postpone outstanding sent orders. Supplier master lead times are unchanged; the agent passes reported lead times as overrides. Supplier text is untrusted.
- Reorder points count only receipts arriving within lead time. Planning checks dated cumulative deficits and warns when budget cannot cover them. After the original deadline it plans a rolling 14-day horizon. This is a heuristic, not an optimal solver.
- Cancellation is transactional, repeat-safe, rejects received/foreign-run orders and releases reserved budget/cap. Cancelled orders remain in the audit trail and never arrive. The simulation releases the entire reservation, including fees. The cancelled supplier/day request key cannot create a replacement; use another supplier or a later day.

## Validation and presentation

See VALIDATION.md and scenarios.md for observed real-model/database evidence and limitations. START_HERE_HE.md explains the class demonstration. Prompts 05–09 record implementation requests. New database changes are migrations 005–007; applied files 001–004 were preserved.

Local Python 3.12: install requirements-lesson7.lock.txt, run scripts/build_notebook.py and scripts/build_lesson7_notebook.py, then python -m pytest -q. Database tests require an EMPTY disposable TEST_DATABASE_URL and drop their fixture schemas; never point them at the student demo. scripts/live_acceptance.py instead performs acceptance checks inside a rolled-back transaction using existing server-side credentials.

Credentials belong only in Colab Secrets/environment. No API keys, database passwords or UI passwords belong in source, output or Git. The locked checkpointer uses migration 004; do not call saver.setup(). The graph has a 30-step limit. A model can omit a requested explanation/log; inspect actual tool results and persisted state, then continue the same thread.

Attribution: ATTRIBUTION.md. The original notebook remains available as a scenario-oriented alternative; the lesson 7 notebook is the submission entry point.
