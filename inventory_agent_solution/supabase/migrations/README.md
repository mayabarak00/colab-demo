# Migration application log

On 2026-12-05, the student ran files 001–004 manually in SQL Editor in her own newly created Supabase project (<your-project-ref>). Screenshots showed successful execution and the verification query below. This was a manual SQL Editor setup, not an apply_migration/CLI deployment; remote migration-history versions have NOT been verified or recorded. Do not rerun these files on the initialized project merely to register them.

| File | Remote history version | Observed status |
|---|---|---|
| 001_inventory_schema.sql | Not recorded | Manual execution succeeded; 11 inventory tables verified |
| 002_inventory_seed.sql | Not recorded | Manual execution succeeded; fixture counts not yet checked |
| 003_inventory_order_functions.sql | Not recorded | Manual execution succeeded; 6 expected public function names verified |
| 004_inventory_checkpoints.sql | Not recorded | Manual execution succeeded; 4 checkpoint tables and max internal version 9 verified |

The internal checkpoint version 9 is a PostgresSaver schema version, NOT a Supabase migration-history version. These checks establish the expected objects exist; they do not replace privilege, fixture, transaction, concurrency or live-agent tests.

All further database changes must be NEW migration files. For a new empty project, inspect existing tables and explicitly select your own project before applying 001–004 in order. Never use the instructor project. Use placeholders in shared configuration, never account credentials.

004 freezes PostgresSaver migrations for langgraph-checkpoint-postgres 3.2.1. Do not call saver.setup() from Colab. Tests use an empty disposable database via TEST_DATABASE_URL and must never target a real inventory project.

On 2026-12-06 migrations 005 (daily sales), 006 (seeded supplier messages) and 007 (cancellation) were applied in order through the existing student Colab database connection. Feature probes and the rolled-back live acceptance checks succeeded. These direct transactions did not register Supabase CLI migration-history versions. The original four migration files were preserved.
