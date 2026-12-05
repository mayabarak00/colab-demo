# Validation — 2026-11-30

Isolated Python 3.12 environment, dependencies from requirements.lock.txt.

- 70 pytest tests passed in 5.61 seconds; 1 PostgreSQL integration module skipped (TEST_DATABASE_URL not configured).
- After replacing a dummy credential in a test with a clearly non-secret test string, its 11 tests passed again in 2.66 seconds.
- Notebook schema, AST and source synchronization passed for 79 cells; embedded code executes without project imports with a scripted model/fake database.
- Exactly 13 tools and a hard 30 graph-step limit verified.
- No saved notebook outputs or execution counts. Text scanned for OpenAI/Supabase key formats, JWT credentials and private-key markers; no matches.
- ZIP archive checked for corruption; virtual environments, caches and Git internals excluded.

## Live stages pending

No student Supabase migrations, remote version log, security advisor checks, real-model scenario runs or live PostgreSQL persistence/concurrency tests were performed. The provided database integration tests remain available for an EMPTY disposable test database. They must not target your live Supabase project.

Explicitly select your own Supabase demo project, inspect tables, apply migrations, record returned versions, and run all five scenarios plus lifecycle and reconnection demonstrations in Colab. Fill scenarios.md with actual results, including failures. Instructor reference results are not student execution evidence.

The prepared implementation is locally validated; the live submission requirements are still pending. Nothing was committed, pushed or uploaded to your accounts. See ATTRIBUTION.md for reference provenance.


## Student setup update — 2026-12-05

After this initial validation, the student manually ran migrations 001–004 in SQL Editor. Her screenshots showed successful execution and matching counts: inventory tables 11, checkpoint tables 4, expected public function names 6, and max internal checkpoint version 9. Supabase migration-history versions were not recorded. Fixture content, grants/RLS behavior, model access and end-to-end agent execution remain unverified. No credentials were provided in chat or added to source.
