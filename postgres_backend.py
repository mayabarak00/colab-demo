"""Dedicated project schema. Never reuse dinner homework tables or expose secrets."""
from contextlib import contextmanager
import os


@contextmanager
def connect_backend():
    import psycopg
    from psycopg import sql
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool
    from langgraph.store.postgres import PostgresStore
    from langgraph.checkpoint.postgres import PostgresSaver
    uri = os.environ.get('SUPABASE_DB_URI')
    if not uri:
        raise RuntimeError('Set SUPABASE_DB_URI in environment or Colab Secrets')
    pool = None
    try:
        with psycopg.connect(uri, autocommit=True, connect_timeout=15) as conn:
            conn.execute('create schema if not exists chef_ops')
        pool = ConnectionPool(uri, min_size=1, max_size=4, kwargs={'autocommit': True,
            'prepare_threshold': 0, 'row_factory': dict_row, 'connect_timeout': 15,
            'options': '-c search_path=chef_ops'})
        pool.wait(timeout=30)
        store, saver = PostgresStore(pool), PostgresSaver(pool)
        store.setup(); saver.setup()
        with pool.connection() as conn:
            for row in conn.execute("select tablename from pg_tables where schemaname='chef_ops'"):
                conn.execute(sql.SQL('alter table {}.{} enable row level security').format(
                    sql.Identifier('chef_ops'), sql.Identifier(row['tablename'])))
    except Exception:
        if pool:
            pool.close()
        raise RuntimeError('Chef database setup failed. Check project status and secret; connection details are hidden.') from None
    try:
        yield store, saver
    finally:
        pool.close()
