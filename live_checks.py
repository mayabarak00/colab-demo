"""Explicit opt-in real-provider checks. Only synthetic data; no fabricated outputs."""
import json
import time
import uuid
from pathlib import Path
from course_agent import Session, build_agent, ask, review


class MeteredModel:
    """Collect provider-reported token counts, without prompts or credentials."""
    def __init__(self, model, measurements=None):
        self.model = model
        self.measurements = measurements if measurements is not None else []

    def bind_tools(self, tools,**kwargs):
        return MeteredModel(self.model.bind_tools(tools,**kwargs), self.measurements)

    def invoke(self, messages):
        started = time.monotonic()
        result = self.model.invoke(messages)
        self.measurements.append({'seconds': round(time.monotonic()-started, 3),
                                  'usage': result.usage_metadata or {}})
        return result


def run_live_checks(model, store, saver, index, output='evidence/live-results.json'):
    session = Session(user='test-' + uuid.uuid4().hex[:16])
    metered = MeteredModel(model)
    graph = build_agent(metered, store, saver, session, index.search)
    ns = ('chef', session.workspace, session.user)
    report = {'session': session.__dict__, 'provider': 'real', 'checks': []}

    def record(name, fn):
        started = time.monotonic()
        try:
            details = fn()
            report['checks'].append({'name': name, 'passed': True, 'seconds': round(time.monotonic()-started,2), 'details': details})
        except Exception as error:
            report['checks'].append({'name': name, 'passed': False, 'seconds': round(time.monotonic()-started,2), 'error_type': type(error).__name__})
        print(name, 'PASS' if report['checks'][-1]['passed'] else 'FAIL')

    def text(result):
        return result['messages'][-1].content

    def source_check():
        result = ask(graph, session, 'rag', 'מה צריך לבדוק בדוקסל בתרגיל הוולינגטון? ציין את שם קובץ המקור.')
        assert any(m.type == 'tool' and m.name == 'search_training' for m in result['messages']) or any(
            c['name'] == 'search_training' for m in result['messages'] if m.type == 'ai' for c in m.tool_calls)
        assert 'wellington.md' in text(result)
        assert any(word in text(result) for word in ('לחות', 'נוזלים'))
        return {'answer': text(result)}

    def missing_check():
        result = ask(graph, session, 'missing', 'מהי טמפרטורת הליבה המספרית המאושרת בוולינגטון? אל תנחש, בדוק במקור.')
        # Human assessment of the actual answer is retained; no LLM-as-judge claim.
        answer = text(result)
        assert any(word in answer for word in ('לא הוגדר', 'לא נקבע', 'אינה', 'אין', 'חסר', 'לא נמצא', 'לא מצוין', 'לא מוגדר'))
        return {'answer': answer, 'manual_review_required': True}

    def save_check():
        result = ask(graph, session, 'preferences', 'זכור להבא שהעדפת התשובות הקבועה שלי היא קצרות. הצע לשמור answer_style=short.')
        assert result.get('__interrupt__')
        assert not store.get(ns+('preferences',), 'answer_style')
        review(graph, session, 'preferences', True)
        assert store.get(ns+('preferences',), 'answer_style').value['value'] == 'short'
        return {'paused_before_write': True, 'saved_after_review': True}

    def recall_check():
        result = ask(graph, session, 'new-thread', 'מה העדפת אורך התשובה שלי ששמרנו?')
        assert any(word in text(result) for word in ('קצר', 'short'))
        return {'answer': text(result), 'new_thread': True}

    shift_message = 'הכן טיוטת משמרת לעובד demo-1, במחלקת מטבח חם, בתאריך 2027-01-05, התחלה 08:00 וסיום 16:00. אין צורך לשבץ בפועל.'
    def reject_check():
        result = ask(graph, session, 'reject', shift_message)
        assert result.get('__interrupt__')
        review(graph, session, 'reject', False)
        assert not store.search(ns+('drafts',))
        return {'draft_count': 0}

    def accept_check():
        result = ask(graph, session, 'accept', shift_message)
        assert result.get('__interrupt__')
        review(graph, session, 'accept', True)
        drafts = store.search(ns+('drafts',))
        assert len(drafts) == 1 and drafts[0].value['status'] == 'reviewed_draft'
        assert drafts[0].value['payload']['employee_id'] == 'demo-1'
        return drafts[0].value

    def forget_check():
        result = ask(graph, session, 'forget', 'מחק את העדפת answer_style ששמרנו. אני מבקשת למחוק אותה מהפרופיל.')
        assert result.get('__interrupt__')
        review(graph, session, 'forget', True)
        assert store.get(ns+('preferences',), 'answer_style') is None
        return {'profile_deleted': True, 'checkpoint_history_not_deleted': True}

    for name, fn in [('RAG_SOURCE',source_check),('MISSING_PARAMETER',missing_check),
                     ('REVIEW_BEFORE_MEMORY',save_check),('CROSS_THREAD_RECALL',recall_check),
                     ('REJECT_DRAFT',reject_check),('ACCEPT_DRAFT',accept_check),('FORGET_PREFERENCE',forget_check)]:
        record(name, fn)
    report['model_calls'] = metered.measurements
    report['total_tokens'] = sum(c['usage'].get('total_tokens',0) for c in metered.measurements)
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Real provider report:',sum(c['passed'] for c in report['checks']),'/',len(report['checks']))
    return report
