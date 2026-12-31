"""Single trusted local chef session, not browser-selected identity or role."""
from contextlib import ExitStack
import atexit
import os
import threading
from pathlib import Path
from course_agent import Session, build_agent, ask, review, MODEL_NAME,turn_actions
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
    if os.environ.get('LANGSMITH_API_KEY'):
        os.environ.setdefault('LANGSMITH_TRACING','true')
        os.environ.setdefault('LANGSMITH_PROJECT','souschef-ops-demo')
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
    from app import DB,init
    from scheduling import ScheduleBridge
    from kitchen_mcp_client import KitchenMCPClient
    init()
    kitchen = KitchenMCPClient(DB)
    summary = kitchen.read_workspace
    graph = build_agent(ChatOpenAI(model=MODEL_NAME, temperature=0, timeout=45, max_retries=1,max_tokens=900),
                        store, saver, SESSION, index.search, summary,ScheduleBridge(SESSION))
    RUNTIME = (graph, store, backend)
    return RUNTIME


def handle(data, approval=False):
    with LOCK:
        graph, store, backend = runtime()
        thread = str(data.get('thread', '')).strip()
        if not thread or len(thread) > 100:
            raise ValueError('נדרש מזהה שיחה תקין')
        if approval:
            result = review(graph, SESSION, thread, data.get('approved'),data.get('review_token'))
        else:
            message = str(data.get('message', '')).strip()
            if not message or len(message) > 6000:
                raise ValueError('נדרשת הודעה באורך עד 6000 תווים')
            result = ask(graph, SESSION, thread, message)
        pending = [x.value for x in result.get('__interrupt__', [])]
        texts = [m.content for m in result.get('messages', []) if m.type == 'ai' and m.content]
        return {'text': texts[-1] if texts and not pending else '', 'pending': pending,
                'backend': backend, 'thread': thread,'actions':turn_actions(result),
                **workspace_view(store)}


def workspace_view(store=None):
    """Actual scheduling records remain visible even after an AI/Store failure."""
    from app import snapshot
    view=snapshot()
    store=store or (RUNTIME[1] if RUNTIME else None)
    try:
        drafts=[x.value for x in store.search(('chef',SESSION.workspace,SESSION.user,'drafts'),limit=20)] if store else []
        draft_error=None
    except Exception:
        drafts=[]
        draft_error='לא ניתן לטעון טיוטות כרגע; סידור העבודה להלן מעודכן'
    shifts={s['id']:s for s in view['shifts']}
    for draft in drafts:
        if draft.get('shift_id') in shifts:
            draft['shift']=shifts[draft['shift_id']]
            if draft['shift']['status']!='מאושרת':
                draft['status']='requires_reapproval'
    from session_memory import recent_episodes,active_rules
    try: memory={'episodes':recent_episodes(store,SESSION),'rules':active_rules(store,SESSION)} if store else {'episodes':[],'rules':[]}
    except Exception: memory={'episodes':[],'rules':[]}
    return {'drafts':drafts,'draft_error':draft_error,'shifts':view['shifts'],'employees':view['employees'],**memory}


def finish(data):
    from course_agent import finish_session
    with LOCK:
        graph,store,backend=runtime()
        thread=str(data.get('thread','')).strip()
        if not thread or len(thread)>100:raise ValueError('נדרש מזהה שיחה תקין')
        return {**finish_session(graph,store,SESSION,thread),'backend':backend,**workspace_view(store)}


def saved_shift_review(data,confirm=False):
    """Review earlier planning-only drafts in place; never copy form fields by hand."""
    import re
    from scheduling import ScheduleBridge,normalize_shift
    with LOCK:
        _,store,backend=runtime()
        if SESSION.role!='chef':
            raise ValueError('רק השף רשאי לאשר שיבוץ')
        id=str(data.get('id',''))
        if not re.fullmatch('[a-f0-9]{64}',id):
            raise ValueError('מזהה טיוטה אינו תקין')
        ns=('chef',SESSION.workspace,SESSION.user,'drafts')
        item=store.get(ns,id)
        if not item or item.value.get('kind')!='draft_shift':
            raise ValueError('טיוטת המשמרת לא נמצאה')
        preview_ns=('chef',SESSION.workspace,SESSION.user,'schedule_reviews')
        bridge=ScheduleBridge(SESSION)
        if not confirm:
            existing=bridge.find_existing(id)
            if existing:
                if normalize_shift(item.value.get('payload',{}))!=normalize_shift(existing):
                    raise ValueError('קיימת משמרת שונה עבור הטיוטה; נדרשת בדיקה')
                store.put(ns,id,{**item.value,'status':'scheduled' if existing['status']=='מאושרת' else 'requires_reapproval',
                                 'shift_id':existing['id'],'shift':existing,'notice':'המשמרת מופיעה בסידור העבודה'})
                return {'pending':[],'text':'המשמרת כבר נוצרה ומופיעה בסידור העבודה','backend':backend,**workspace_view(store)}
            if item.value.get('status')!='reviewed_draft':
                raise ValueError('הטיוטה כבר טופלה; בדקו את סידור העבודה')
            plan=bridge.prepare(item.value['payload'],id)
            store.put(preview_ns,id,plan)
            return {'preview':plan,'backend':backend,**workspace_view(store)}
        plan=store.get(preview_ns,id)
        if not plan or plan.value['fingerprint']!=data.get('review_token'):
            raise ValueError('האישור אינו מתאים להצעה; יש לבדוק את הפרטים מחדש')
        if normalize_shift(item.value.get('payload',{}))!=plan.value['payload']:
            raise ValueError('הטיוטה השתנתה; נדרש אישור מחדש')
        if data.get('approved') is False:
            store.delete(preview_ns,id)
            return {'pending':[],'text':'ההצעה נדחתה; לא נוצרה משמרת','backend':backend,**workspace_view(store)}
        if data.get('approved') is not True:
            raise ValueError('נדרש אישור מפורש של השף')
        shift=bridge.approve(plan.value)
        updated={**item.value,'status':'scheduled' if shift['status']=='מאושרת' else 'requires_reapproval',
                 'shift_id':shift['id'],'shift':shift,'notice':'המשמרת מופיעה בסידור העבודה'}
        store.put(ns,id,updated)
        return {'scheduled_shift':shift,'pending':[],'text':'המשמרת מופיעה בסידור העבודה: '+shift['status'],
                'backend':backend,**workspace_view(store)}
