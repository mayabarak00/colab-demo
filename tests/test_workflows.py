import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(app,'DB',tmp_path/'test.db'); app.init()

def worker(): return app.operation('employee',dict(name='טבח דוגמה',department='מטבח חם',experience='שלוש שנים'))
def qualify(e):
    for t in app.TOPICS: app.operation('observe',dict(id=e['id'],topic=t,result='הודגם בהצלחה',observer='מדריך דוגמה',notes='ביצוע נצפה בתרגיל'))
    return app.operation('approve_employee',dict(id=e['id'],chef='שף דוגמה'))
def shift(e): return app.operation('shift',dict(employee_id=e['id'],department='מטבח חם',date='2026-12-30',start='08:00',end='16:00'))

def test_full_onboarding_and_shift():
    e=qualify(worker()); s=shift(e)
    assert app.operation('approve_shift',dict(id=s['id'],chef='שף דוגמה'))['status']=='מאושרת'
    assert len(app.snapshot()['audit'])==12

def test_unobserved_worker_cannot_be_approved():
    e=worker()
    with pytest.raises(ValueError): app.operation('approve_employee',dict(id=e['id'],chef='שף'))
    s=shift(e)
    with pytest.raises(ValueError): app.operation('approve_shift',dict(id=s['id'],chef='שף'))

def test_observation_change_invalidates_approval_and_shift():
    e=qualify(worker()); s=shift(e); app.operation('approve_shift',dict(id=s['id'],chef='שף'))
    app.operation('observe',dict(id=e['id'],topic=app.TOPICS[0],result='נדרש תרגול',observer='מדריך',notes='שינוי בתצפית'))
    assert not app.get('employee',e['id'])['shift_approved']
    assert app.snapshot()['shifts'][0]['status']=='נדרש אישור מחדש'

def test_overlap_and_invalid_time():
    e=worker(); shift(e)
    with pytest.raises(ValueError): shift(e)
    with pytest.raises(ValueError): app.operation('shift',dict(employee_id=e['id'],department='חם',date='2026-12-30',start='20:00',end='08:00'))

def test_quantity_uses_explicit_inputs():
    ev=app.operation('event',dict(name='דוגמה',date='2026-12-30',guests=100,menu='תפריט הדגמה'))
    q=app.operation('quantity',dict(event_id=ev['id'],item='לחמניות',per_guest=1,unit='יחידות',stock=20,buffer=10))
    assert q['total']==110 and q['order']==90 and q['status']=='טיוטה לאישור'

def test_search_discloses_synthetic_source():
    hits=app.search('דוקסל וולינגטון')
    assert hits and all(h['provenance']=='synthetic_demo' for h in hits)

def test_demo_does_not_claim_llm():
    from agent import respond
    r=respond('קליטת עובד',[],[],'demo')
    assert r['mode']=='demo' and 'ללא מודל' in r['text']

def test_missing_key_does_not_silently_fallback(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    from agent import respond
    with pytest.raises(ValueError): respond('שלום',[],[],'ai')
