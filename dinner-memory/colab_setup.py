"""Load secrets in Colab only. Never print connection strings or exception objects."""
import os
import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore

def connect_colab():
    from google.colab import userdata
    try:
        os.environ['OPENAI_API_KEY']=userdata.get('OPENAI_API_KEY')
        db_uri=userdata.get('SUPABASE_DB_URI')
    except Exception:
        raise RuntimeError('Enable access to OPENAI_API_KEY and SUPABASE_DB_URI for this notebook in Colab Secrets. Do not paste their values into a cell.') from None
    stage='initial-connect'
    try:
        with psycopg.connect(db_uri,autocommit=True,connect_timeout=15) as conn:
            conn.execute('create schema if not exists dinner_homework')
        pool=ConnectionPool(db_uri,open=True,min_size=1,max_size=4,check=ConnectionPool.check_connection,kwargs={'autocommit':True,'prepare_threshold':0,'row_factory':dict_row,'connect_timeout':15,'options':'-c search_path=dinner_homework'})
        stage='pool-wait'; pool.wait(timeout=30)
        stage='checkpointer-setup'; checkpointer=PostgresSaver(pool); checkpointer.setup()
        stage='store-setup'; store=PostgresStore(pool); store.setup()
        stage='rls-setup'
        with pool.connection() as conn:
            for row in conn.execute("select tablename from pg_tables where schemaname='dinner_homework'").fetchall():
                conn.execute(sql.SQL('alter table {}.{} enable row level security').format(sql.Identifier('dinner_homework'),sql.Identifier(row['tablename'])))
    except Exception as error:
        category=next((word for word in ['tenant','password authentication failed','timeout','permission denied','could not translate host','network is unreachable'] if word in str(error).lower()),'unclassified')
        raise RuntimeError(f'Supabase setup failed at {stage}: {type(error).__name__}, category={category}. Verify the active project and its Session pooler URI in the dashboard. No credentials are printed.') from None
    print('Connected: PostgresStore + PostgresSaver, schema dinner_homework. No embeddings.')
    return pool,store,checkpointer
