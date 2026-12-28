# %pip install -q langgraph langchain langchain-openai langgraph-checkpoint-postgres "psycopg[binary,pool]"
import os
from dataclasses import dataclass
from datetime import date

import psycopg
from google.colab import userdata
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

os.environ["OPENAI_API_KEY"] = userdata.get("OPENAI_API_KEY")
DB_URI = userdata.get("SUPABASE_DB_URI")

# The connection to Supabase, as in class. The tables go into their own schema, dinner_homework.
with psycopg.connect(DB_URI, autocommit=True) as conn:
    conn.execute("create schema if not exists dinner_homework")

pool = ConnectionPool(
    DB_URI,
    open=True,
    min_size=1,
    max_size=4,
    check=ConnectionPool.check_connection,
    kwargs={
        "autocommit": True,
        "prepare_threshold": 0,
        "row_factory": dict_row,
        "options": "-c search_path=dinner_homework",
    },
)

checkpointer = PostgresSaver(pool)   # one conversation, by thread_id
checkpointer.setup()
store = PostgresStore(pool)          # long-term memory; no index=, so no embeddings
store.setup()

# Row level security with no policies: the public API key can't read anyone's memories.
with pool.connection() as conn:
    for row in conn.execute("select tablename from pg_tables where schemaname = 'dinner_homework'").fetchall():
        conn.execute(f"alter table dinner_homework.{row['tablename']} enable row level security")


@dataclass
class Context:
    family_id: str    # whose memories
    today: date       # the date of this conversation


# ... your tools, nodes and graph:
# builder = StateGraph(State, context_schema=Context)
# graph = builder.compile(checkpointer=checkpointer, store=store)


def ask(text, thread_id, family_id, today):
    """Send one message, and print the answer."""
    result = graph.invoke({"messages": [HumanMessage(text)]},
                          {"configurable": {"thread_id": thread_id}},
                          context=Context(family_id=family_id, today=today))
    print(f"[{family_id}, {today}] {text}\n  -> {result['messages'][-1].text}\n")


def show_store(family_id):
    """Print everything the Store holds about a family."""
    for item in store.search((family_id,), limit=1000):
        print(item.namespace, item.key, item.value)


def clear_store(family_id):
    """Delete everything the Store holds about a family. Use it before a new run of the tests."""
    for item in store.search((family_id,), limit=1000):
        store.delete(item.namespace, item.key)
