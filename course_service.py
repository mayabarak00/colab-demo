"""Single trusted local chef session, not browser-selected identity or role."""
from contextlib import ExitStack
import atexit
import os
import threading
from pathlib import Path
from course_agent import Session, build_agent, ask, review, MODEL_NAME
from retrieval import TrainingIndex, EMBEDDING_MODEL

LOCK = threading.RLock()
STACK = ExitStack()
atexit.register(STACK.close)
RUNTIME = None
SESSION = Session()


def runtime():
    global RUNTIME
    if RUNTIME is not None:
        return RUNTIME
    if not os.environ.get('OPENAI_API_KEY'):
        raise ValueError('להפעלת הסוכן יש להגדיר OPENAI_API_KEY בסביבה ולהפעיל מחדש. אין להדביק מפתח בצ׳אט.')
    from langchain_openai import ChatOpenAI, OpenAIEmbeddings
    if os.environ.get('SUPABASE_DB_URI'):
        from postgres_backend import connect_backend
        store, saver = STACK.enter_context(connect_backend())
        backend = 'PostgresStore + PostgresSaver / chef_ops'
    else:
        from langgraph.store.memory import InMemoryStore
        from langgraph.checkpoint.memory import InMemorySaver
        store, saver = InMemoryStore(), InMemorySaver()
        backend = 'זיכרון זמני בלבד — נמחק בסגירת השרת'
    index = TrainingIndex(store, SESSION.workspace, Path(__file__).parent/'knowledge',
                          OpenAIEmbeddings(model=EMBEDDING_MODEL, request_timeout=30))
    if not store.get(index.namespace, 'manifest'):
        index.index()
    from app import records
    summary = lambda: {k: records(k) for k in ('employee', 'shift', 'event')}
    graph = build_agent(ChatOpenAI(model=MODEL_NAME, temperature=0, timeout=45, max_retries=1),
                        store, saver, SESSION, index.search, summary)
    RUNTIME = (graph, store, backend)
    return RUNTIME


def handle(data, approval=False):
    with LOCK:
        graph, store, backend = runtime()
        thread = str(data.get('thread', '')).strip()
        if not thread or len(thread) > 100:
            raise ValueError('נדרש מזהה שיחה תקין')
        if approval:
            result = review(graph, SESSION, thread, data.get('approved'))
        else:
            message = str(data.get('message', '')).strip()
            if not message or len(message) > 6000:
                raise ValueError('נדרשת הודעה באורך עד 6000 תווים')
            result = ask(graph, SESSION, thread, message)
        pending = [x.value for x in result.get('__interrupt__', [])]
        texts = [m.content for m in result.get('messages', []) if m.type == 'ai' and m.content]
        return {'text': texts[-1] if texts and not pending else '', 'pending': pending,
                'backend': backend, 'thread': thread,
                'drafts': [x.value for x in store.search(('chef', SESSION.workspace, SESSION.user, 'drafts'), limit=20)]}
