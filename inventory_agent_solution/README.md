# Inventory agent — lesson 6 exercise

A LangGraph agent with exactly 13 typed tools, deterministic Python calculations and PostgreSQL safeguards. Supplier communications and purchase orders are simulated. Adapted from the instructor reference; see ATTRIBUTION.md.

## Contents

- inventory_agent.ipynb: complete readable application inline, with cleared outputs; upload this file to Google Colab.
- inventory_tools.py: InventoryService, demand/EOQ/reorder/stockout/cost/planning calculations and typed tools.
- inventory_agent.py: MessagesState → agent → ToolNode → agent loop; hard 30 graph-step limit, bounded retries/timeouts and durable PostgresSaver.
- scenario_checks.py and scenarios.md: prompts, database acceptance checks and pending live result records for all five scenarios.
- supabase/migrations: four ordered SQL files for schemas, fixtures, transactional RPCs and frozen checkpoint tables.
- tests: calculation, mocked service, scripted graph, notebook and optional disposable PostgreSQL tests.

## Setup in your own Supabase project

1. Explicitly select your own demo project. Inspect existing schemas/tables before applying any migration. Do not use the instructor project or an existing production inventory.
2. Apply SQL files 001–004 in order with Supabase apply_migration. Record actual returned versions in supabase/migrations/README.md. The student subsequently ran 001–004 manually on 2026-12-05; see the migration log for observed checks and unverified remote history versions.
3. Verify that inventory data is not exposed to anon/authenticated and that the narrow public RPCs are callable only as service_role. Check checkpoint schema privileges and any security advisories.
4. Obtain your project URL, secret/service-role key and SSL session-pooler database URI (port 5432). URL-encode password punctuation in the URI. Never paste credentials into notebook cells, output or Git.

## Google Colab

1. Open https://colab.research.google.com, choose File → Upload notebook, and select inventory_agent.ipynb.
2. In the left key icon (Secrets), add OPENAI_API_KEY, OPENAI_MODEL, SUPABASE_URL, SUPABASE_KEY and SUPABASE_DB_URI. Enable notebook access for each. OPENAI_MODEL must be a tool-calling model available to your account.
3. Run sections 1–4 in order. The notebook installs pinned packages, loads Secrets without printing them and validates connections/model access/checkpoint version. It contains the code and needs no local imports or source downloads.
4. Choose a scenario in section 5, then run sections 5–7. Record the actual run_report output in scenarios.md, including failures. Repeat for disruption, anomaly, consolidation, budget and injection, with a fresh thread on every reset.
5. Use section 8 for follow-ups in the same thread. Section 9 explicitly advances the simulated clock. Section 10 checks reconnection/persistence. Sections 11–12 reset the demo to demonstrate repeat-safe lifecycle operations and caps.

Resets delete demo orders and decisions. Do not run the whole notebook unattended after collecting evidence, since later demonstration sections intentionally reset the fixtures. The model may stop at 30 graph steps; inspect existing orders and continue in the same thread. Never assume an interrupted write failed.

## Local validation (Python 3.12)

    python -m pip install -r requirements.lock.txt
    python scripts/build_notebook.py
    python scripts/validate_notebook.py
    python -m pytest -q

For database integration tests only, set TEST_DATABASE_URL to a new EMPTY disposable PostgreSQL database and rerun pytest. Tests refuse an existing inventory schema, create test roles/migrations, exercise concurrency and cleanup their schemas. Never point them at your Supabase demo or real data. No database URL is bundled.

The included GitHub Actions workflow provisions a temporary PostgreSQL 17 service if you later publish this project. It has not been run on GitHub in this delivery.

## Design and limits

SQL independently validates caps, budget reservations, pack/MOQ rules, totals, idempotency and lifecycle transitions in transactions. Supplier messages are untrusted evidence; they cannot override constraints. The planner prioritizes urgency with a budget/deadline heuristic and does not claim global optimality. Model-facing tools cannot reset the simulation, supply SQL or change budget/caps. Purchasing is simulated; no supplier is contacted.

The nominal fixture clock is March 1, 2026, independent of today's date. The checkpoint SQL is tied to the locked PostgresSaver version: never call setup() to migrate from the notebook. Keep the context manager open while using the graph.

## Troubleshooting

- Missing secret: add the exact name and allow this notebook access in Colab Secrets.
- Permission/RPC error: verify own project, migrations, service-role key and grants; do not expose tables publicly to work around it.
- Checkpoint error: use the session pooler, port 5432, SSL and encoded password; match migration 004 to the lockfile.
- Model unavailable/tool error: choose an account-accessible tool-calling model in OPENAI_MODEL.
- Scenario assertion fails: keep the trace and database result in scenarios.md. A model response alone is not proof of an order.

See VALIDATION.md for checks actually performed. The student has initialized her own Supabase project manually and verified object counts. Live scenario evidence, privilege checks and remote migration-history versions remain pending.

## Repository and lesson 7 workflow

This folder is part of the existing colab-demo Git repository, not a separate nested repository. The lesson 7 branch is codex/lesson-7-inventory. This baseline preserves the previous exercise; the five lesson 7 extensions have not yet been implemented.

Work in order: Gradio UI; continuing daily sales; seeded random supplier messages; arrival-aware reorder/planning; cancellation tool and policy. Save actual Codex requests as prompts/05 onward, add new SQL migrations rather than editing applied ones, and run tests plus notebook generation/validation after each task. Record an actual combined scenario in scenarios.md before submission. Future work will use a separate lesson 7 notebook so the original notebook remains available.

When running commands from the repository root, first enter inventory_agent_solution. A commit saves a local version; a push publishes it to GitHub. No push is implied by preparing this branch.
