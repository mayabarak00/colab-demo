"""Actual LangGraph + SQLite + HTTP scheduling integration, scripted model only."""
import copy
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import pytest
from langchain_core.messages import AIMessage
from langgraph.store.memory import InMemoryStore
from langgraph.checkpoint.memory import InMemorySaver
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
import course_service
from course_agent import Session,build_agent,ask,review
from scheduling import ScheduleBridge,digest


@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(app,'DB',tmp_path/'ops.sqlite3')
    monkeypatch.setattr(course_service,'RUNTIME',None)
    monkeypatch.setattr(course_service,'SESSION',Session())
    app.init()


def worker(qualified=True):
    e=app.operation('employee',{'name':'טבח בדיקת חיבור','department':'מטבח חם','experience':'דוגמה סינתטית'})
    if qualified:
        for topic in app.TOPICS:
            app.operation('observe',dict(id=e['id'],topic=topic,result='הודגם בהצלחה',observer='מדריך דמו',notes='תצפית מדומה לצורך בדיקת תוכנה'))
        e=app.operation('approve_employee',dict(id=e['id'],chef='שף דמו'))
    return e


def payload(e,**changes):
    return dict(employee_id=e['id'],department=e['department'],date='2027-01-05',start='08:00',end='16:00',**changes)


class Scripted:
    def __init__(self,args):
        self.answers=[AIMessage(content='',tool_calls=[{'name':'draft_shift','args':args,'id':'shift-proposal-1'}]),
                      AIMessage(content='תוצאת הפעולה מוצגת בסידור העבודה')]
    def bind_tools(self,tools): return self
    def invoke(self,messages): return self.answers.pop(0)


def graph_for(e,session=None,store=None):
    session=session or Session()
    store=store or InMemoryStore()
    saver=InMemorySaver()
    graph=build_agent(Scripted(payload(e)),store,saver,session,lambda q:[],
                      lambda:{'employee':app.records('employee'),'shift':app.records('shift')},ScheduleBridge(session))
    return graph,store,session,saver


def proposed(graph,session):
    result=ask(graph,session,'integration','הצע משמרת לעובד שנבחר בתרחיש הבדיקה')
    return result,result.get('__interrupt__',[None])[0].value['review_token'] if result.get('__interrupt__') else None


def audit_count():
    with app.connect() as c:
        return c.execute("SELECT count(*) FROM audit WHERE action LIKE '%הצעת סוכן%'").fetchone()[0]


def test_one_chef_review_creates_real_shift_and_audit():
    e=worker(); graph,store,session,_=graph_for(e)
    result,token=proposed(graph,session)
    assert result['__interrupt__'][0].value['proposals'][0]['scheduling']['effect']=='create_approved_shift'
    assert app.records('shift')==[]
    review(graph,session,'integration',True,token)
    row=app.snapshot()['shifts'][0]
    assert row['status']=='מאושרת' and row['employee_id']==e['id']
    assert row['employee_version']==e['version'] and row['approved_by']==session.user
    assert row['source']=='agent' and audit_count()==1
    saved=store.search(('chef',session.workspace,session.user,'drafts'))[0].value
    assert saved['status']=='scheduled' and saved['shift_id']==row['id']


def test_rejection_and_stale_browser_token_never_schedule():
    e=worker(); graph,_,session,_=graph_for(e)
    _,token=proposed(graph,session)
    with pytest.raises(ValueError): review(graph,session,'integration',True,'stale-token')
    assert app.records('shift')==[]
    review(graph,session,'integration',False,token)
    assert app.records('shift')==[] and audit_count()==0


def test_employee_changed_between_preview_and_approval_is_blocked():
    e=worker(); graph,_,session,_=graph_for(e)
    _,token=proposed(graph,session)
    app.operation('observe',dict(id=e['id'],topic=app.TOPICS[0],result='נדרש תרגול',observer='מדריך דמו',notes='שינוי מאז ההצעה'))
    result=review(graph,session,'integration',True,token)
    assert app.records('shift')==[]
    assert any('השתנו' in m.content for m in result['messages'] if m.type=='tool')


def test_new_conflict_after_preview_blocks_commit():
    e=worker(); graph,_,session,_=graph_for(e)
    _,token=proposed(graph,session)
    manual=app.operation('shift',payload(e))
    result=review(graph,session,'integration',True,token)
    assert len(app.records('shift'))==1 and app.records('shift')[0]['id']==manual['id']
    assert audit_count()==0
    assert any('חופפת' in m.content for m in result['messages'] if m.type=='tool')


@pytest.mark.parametrize('qualified,role',[(False,'chef'),(True,'trainer'),(True,'cook')])
def test_preflight_blocks_unqualified_worker_or_nonchef(qualified,role):
    e=worker(qualified); graph,_,session,_=graph_for(e,Session(role=role))
    result,token=proposed(graph,session)
    assert not result.get('__interrupt__') and token is None
    assert app.records('shift')==[]


def test_plan_tampering_scope_and_duplicate_retry():
    e=worker(); bridge=ScheduleBridge(Session())
    plan=bridge.prepare(payload(e),digest('one'))
    changed=copy.deepcopy(plan); changed['payload']['start']='09:00'
    with pytest.raises(ValueError): bridge.approve(changed)
    with pytest.raises(ValueError): ScheduleBridge(Session(user='other')).approve(plan)
    row=bridge.approve(plan)
    assert bridge.approve(plan)['id']==row['id']
    assert len(app.records('shift'))==1 and audit_count()==1
    app.operation('observe',dict(id=e['id'],topic=app.TOPICS[0],result='נדרש תרגול',observer='מדריך דמו',notes='נדרש אישור מחדש'))
    assert bridge.approve(plan)['status']=='נדרש אישור מחדש'
    assert app.snapshot()['shifts'][0]['status']=='נדרש אישור מחדש' and audit_count()==1


def test_concurrent_different_proposals_cannot_double_book():
    e=worker(); bridge=ScheduleBridge(Session())
    plans=[bridge.prepare(payload(e),digest(x)) for x in ('one','two')]
    def commit(plan):
        try: return bridge.approve(plan)['id']
        except ValueError: return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(commit,plans))
    assert sum(x is not None for x in results)==1
    assert len(app.records('shift'))==1 and audit_count()==1


def test_sql_commit_survives_store_failure_without_duplicate_on_resume(monkeypatch):
    e=worker(); graph,store,session,_=graph_for(e)
    _,token=proposed(graph,session)
    original=type(store).put
    failed=[False]
    def fail_once(self,ns,key,value,*args,**kwargs):
        if self is store and ns[-1]=='drafts' and not failed[0]:
            failed[0]=True
            raise RuntimeError('simulated Store failure after SQL commit')
        return original(self,ns,key,value,*args,**kwargs)
    monkeypatch.setattr(type(store),'put',fail_once)
    with pytest.raises(RuntimeError): review(graph,session,'integration',True,token)
    assert len(app.records('shift'))==1 and audit_count()==1
    review(graph,session,'integration',True,token)
    assert len(app.records('shift'))==1 and audit_count()==1


def test_prepared_plan_survives_graph_rebuild_before_approval():
    e=worker(); graph,store,session,saver=graph_for(e)
    _,token=proposed(graph,session)
    class FinalOnly:
        def bind_tools(self,tools): return self
        def invoke(self,messages): return AIMessage(content='המשמרת נוצרה')
    rebuilt=build_agent(FinalOnly(),store,saver,session,lambda q:[],schedule_bridge=ScheduleBridge(session))
    review(rebuilt,session,'integration',True,token)
    assert len(app.records('shift'))==1 and audit_count()==1


def test_shift_and_audit_are_one_sql_transaction():
    import sqlite3
    e=worker(); bridge=ScheduleBridge(Session())
    plan=bridge.prepare(payload(e),digest('audit-failure'))
    with app.connect() as c:
        c.execute("CREATE TRIGGER fail_agent_audit BEFORE INSERT ON audit WHEN NEW.action LIKE '%הצעת סוכן%' BEGIN SELECT RAISE(ABORT,'test failure'); END")
    with pytest.raises(sqlite3.IntegrityError): bridge.approve(plan)
    assert app.records('shift')==[] and audit_count()==0


def test_saved_old_draft_schedules_without_copying_fields(monkeypatch):
    e=worker(); store=InMemoryStore(); id=digest('legacy')
    ns=('chef','synthetic-kitchen','demo-chef','drafts')
    store.put(ns,id,{'id':id,'kind':'draft_shift','status':'reviewed_draft','payload':payload(e)})
    monkeypatch.setattr(course_service,'runtime',lambda:(None,store,'test-store'))
    preview=course_service.saved_shift_review({'id':id})['preview']
    args={'id':id,'review_token':preview['fingerprint'],'approved':True}
    result=course_service.saved_shift_review(args,confirm=True)
    assert result['scheduled_shift']['status']=='מאושרת'
    assert store.get(ns,id).value['status']=='scheduled'
    course_service.saved_shift_review(args,confirm=True)
    assert len(app.records('shift'))==1 and audit_count()==1


def test_saved_draft_rejection_invalidates_approval_token(monkeypatch):
    e=worker(); store=InMemoryStore(); id=digest('legacy-reject')
    ns=('chef','synthetic-kitchen','demo-chef','drafts')
    store.put(ns,id,{'id':id,'kind':'draft_shift','status':'reviewed_draft','payload':payload(e)})
    monkeypatch.setattr(course_service,'runtime',lambda:(None,store,'test-store'))
    preview=course_service.saved_shift_review({'id':id})['preview']
    args={'id':id,'review_token':preview['fingerprint'],'approved':False}
    course_service.saved_shift_review(args,confirm=True)
    args['approved']=True
    with pytest.raises(ValueError): course_service.saved_shift_review(args,confirm=True)
    assert app.records('shift')==[]


def test_saved_draft_reconciles_after_store_mirror_failure(monkeypatch):
    e=worker(); store=InMemoryStore(); id=digest('legacy-reconcile')
    ns=('chef','synthetic-kitchen','demo-chef','drafts')
    store.put(ns,id,{'id':id,'kind':'draft_shift','status':'reviewed_draft','payload':payload(e)})
    monkeypatch.setattr(course_service,'runtime',lambda:(None,store,'test-store'))
    plan=course_service.saved_shift_review({'id':id})['preview']
    # Simulate SQL commit followed by a crash before Store mirroring.
    ScheduleBridge(Session()).approve(plan)
    assert store.get(ns,id).value['status']=='reviewed_draft'
    response=course_service.saved_shift_review({'id':id})
    assert response['pending']==[] and store.get(ns,id).value['status']=='scheduled'
    assert len(app.records('shift'))==1 and audit_count()==1


def test_manual_approval_revalidates_conflicts_added_by_another_writer():
    e=worker(); row=app.operation('shift',payload(e))
    # Another integration writes a competing row before the manual approval.
    app.save('shift',dict(id='competing',**payload(e),employee_name=e['name'],status='ממתין לאישור'),'בדיקת תחרות')
    with pytest.raises(ValueError): app.operation('approve_shift',{'id':row['id'],'chef':'שף דמו'})
    assert app.get('shift',row['id'])['status']=='ממתין לאישור'


def test_http_review_and_both_schedule_views_share_one_record(monkeypatch):
    e=worker(); graph,store,session,_=graph_for(e)
    runtime=(graph,store,'scripted provider / actual SQLite')
    monkeypatch.setattr(course_service,'runtime',lambda:runtime)
    monkeypatch.setattr(course_service,'RUNTIME',runtime)
    server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base='http://127.0.0.1:'+str(server.server_port)
    def http(path,data=None):
        req=Request(base+path,data=json.dumps(data).encode() if data is not None else None,
                    headers={'Content-Type':'application/json'})
        with urlopen(req,timeout=10) as response:return json.load(response)
    try:
        result=http('/api/course/chat',{'thread':'http','message':'הכן הצעת משמרת'})
        assert http('/api/state')['shifts']==[]
        token=result['pending'][0]['review_token']
        result=http('/api/course/review',{'thread':'http','approved':True,'review_token':token})
        assert not result['pending'] and result['shifts'][0]['status']=='מאושרת'
        assert http('/api/state')['shifts']==http('/api/course/state')['shifts']
        with pytest.raises(HTTPError): http('/api/course/review',{'thread':'http','approved':True,'review_token':token})
        assert audit_count()==1
    finally:
        server.shutdown();server.server_close();thread.join(timeout=5)
