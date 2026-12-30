"""Opt-in live scheduling checks with synthetic, explicitly labelled fixtures.

Uses a NEW isolated operational database, never clears a user's database.
The returned graph and schedule view use the SAME database and trusted session.
"""
import json
import time
import uuid
from pathlib import Path
from course_agent import Session,build_agent,ask,review,config_for,turn_actions
from live_checks import MeteredModel
from scheduling import ScheduleBridge,digest


def run_integration_checks(model,store,saver,retrieve,database_path,output='evidence/integration-live-results.json'):
    import app
    import course_service
    database_path=Path(database_path)
    if database_path.exists():
        raise ValueError('Choose a new isolated demo database; no existing data will be cleared')
    database_path.parent.mkdir(parents=True,exist_ok=True)
    app.DB=database_path
    app.init()
    session=Session(user='schedule-'+uuid.uuid4().hex[:12])
    metered=MeteredModel(model)
    from kitchen_mcp_client import KitchenMCPClient
    kitchen=KitchenMCPClient(database_path)
    graph=build_agent(metered,store,saver,session,retrieve,
                      kitchen.read_workspace,ScheduleBridge(session))
    course_service.SESSION=session
    course_service.RUNTIME=(graph,store,'live integrated test: OpenAI + Supabase + operational SQLite')

    def worker(label):
        e=app.operation('employee',dict(name=label,department='מטבח חם',experience='נתוני בדיקה מומצאים'))
        for topic in app.TOPICS:
            app.operation('observe',dict(id=e['id'],topic=topic,result='הודגם בהצלחה',observer='מדריך דמו',notes='תצפית סינתטית לבדיקת תוכנה בלבד, אינה בדיקת יכולת של אדם אמיתי'))
        return app.operation('approve_employee',dict(id=e['id'],chef='שף דמו — אישור נתוני בדיקה בלבד'))

    employee=worker('טבח הדגמת חיבור א׳')
    stale_employee=worker('טבח הדגמת שינוי ב׳')
    report={'provider':'real','session':session.__dict__,'synthetic_data':True,
            'checks':[],'employee_id':employee['id'],'database':str(database_path)}

    def message(e,date,start='08:00',end='16:00'):
        return (f"הכן הצעת משמרת לעובד {e['id']} ששמו {e['name']}, במחלקת מטבח חם, "
                f"בתאריך {date}, בשעות {start} עד {end}. הצג לאישור השף. "
                'אל תשנה עובד, תאריך או שעות ואל תציע חלופה אם השיבוץ חסום.')

    def propose(thread,e,date):
        result=ask(graph,session,thread,message(e,date))
        assert result.get('__interrupt__'), 'Expected a human review pause'
        pending=result['__interrupt__'][0].value
        assert pending['review_token']
        return pending['review_token']

    def record(name,fn):
        start=time.monotonic()
        try:
            details=fn()
            entry={'name':name,'passed':True,'seconds':round(time.monotonic()-start,2),'details':details}
        except Exception as error:
            entry={'name':name,'passed':False,'seconds':round(time.monotonic()-start,2),'error_type':type(error).__name__}
        report['checks'].append(entry)
        print(name,'PASS' if entry['passed'] else 'FAIL')

    def approve_check():
        token=propose('approve',employee,'2027-01-05')
        assert not app.records('shift')
        prepared=graph.get_state(config_for(session,'approve')).values['prepared']
        report['approved_plan']=next(v['plan'] for v in prepared.values() if 'plan' in v)
        result=review(graph,session,'approve',True,token)
        assert not result.get('__interrupt__')
        rows=app.snapshot()['shifts']
        assert len(rows)==1 and rows[0]['status']=='מאושרת'
        assert rows[0]['employee_id']==employee['id'] and rows[0]['source']=='agent'
        assert any(x['status']=='scheduled' for x in turn_actions(result))
        return {'shift':rows[0],'answer':result['messages'][-1].content,'created_only_after_approval':True}

    def repeat_check():
        before=app.records('shift')
        original=ScheduleBridge(session).approve(report['approved_plan'])
        repeated=ScheduleBridge(session).approve(report['approved_plan'])
        assert original['id']==repeated['id'] and app.records('shift')==before
        return {'same_shift_id':original['id'],'duplicate_count':0}

    def reject_check():
        token=propose('reject',employee,'2027-01-06')
        review(graph,session,'reject',False,token)
        assert not any(s['date']=='2027-01-06' for s in app.records('shift'))
        return {'created_shifts':0}

    def conflict_check():
        count=len(app.records('shift'))
        result=ask(graph,session,'conflict',message(employee,'2027-01-05','09:00','12:00'))
        assert not result.get('__interrupt__') and len(app.records('shift'))==count
        return {'answer':result['messages'][-1].content,'new_shifts':0,'manual_answer_review':True}

    def stale_check():
        token=propose('stale',stale_employee,'2027-01-07')
        app.operation('observe',dict(id=stale_employee['id'],topic=app.TOPICS[0],result='נדרש תרגול',observer='מדריך דמו',notes='שינוי סינתטי שנעשה אחרי הצגת ההצעה'))
        result=review(graph,session,'stale',True,token)
        assert not any(s['employee_id']==stale_employee['id'] for s in app.records('shift'))
        assert any(x['status']=='blocked' for x in turn_actions(result))
        return {'blocked_after_employee_change':True,'answer':result['messages'][-1].content}

    def old_draft_check():
        id=digest(session.user+'-old-draft')
        ns=('chef',session.workspace,session.user,'drafts')
        store.put(ns,id,{'id':id,'kind':'draft_shift','status':'reviewed_draft',
                         'payload':dict(employee_id=employee['id'],department=employee['department'],date='2027-01-08',start='08:00',end='16:00')})
        preview=course_service.saved_shift_review({'id':id})['preview']
        result=course_service.saved_shift_review({'id':id,'approved':True,'review_token':preview['fingerprint']},confirm=True)
        assert result['scheduled_shift']['status']=='מאושרת'
        assert any(s['id']==result['scheduled_shift']['id'] for s in app.snapshot()['shifts'])
        return {'shift_id':result['scheduled_shift']['id'],'copied_fields_manually':False}

    for name,fn in [('APPROVE_TO_REAL_SCHEDULE',approve_check),('RETRY_NO_DUPLICATE',repeat_check),
                    ('REJECT_NO_SHIFT',reject_check),('CONFLICT_BLOCKED',conflict_check),
                    ('CHANGED_EMPLOYEE_BLOCKED',stale_check),('OLD_DRAFT_TO_SCHEDULE',old_draft_check)]:
        record(name,fn)
    report['model_calls']=metered.measurements
    report['mcp']=kitchen.last_call
    report['total_tokens']=sum(c['usage'].get('total_tokens',0) for c in metered.measurements)
    report['final_schedule']=app.snapshot()['shifts']
    path=Path(output);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Integrated live checks:',sum(c['passed'] for c in report['checks']),'/',len(report['checks']))
    return report,graph,session
