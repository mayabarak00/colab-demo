"""One transactional scheduling path for forms and human-approved agent proposals.

The checkpoint/Store holds a plan, never the authority to certify an employee.
SQLite is the source of truth for the shift and its audit event. A stable request
key makes retries safe even if Store mirroring fails after the SQLite commit.
"""
import hashlib
import json
import re
from datetime import date, datetime

FIELDS = ('employee_id','department','date','start','end')


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def normalize_shift(value):
    if any(not isinstance(value.get(k),str) or not value[k].strip() for k in FIELDS):
        raise ValueError('יש למלא עובד, מחלקה, תאריך ושעות')
    payload={k:value[k].strip() for k in FIELDS}
    try:
        payload['date']=date.fromisoformat(payload['date']).isoformat()
        for k in ('start','end'):
            payload[k]=datetime.strptime(payload[k],'%H:%M').strftime('%H:%M')
    except ValueError:
        raise ValueError('תאריך או שעות אינם תקינים') from None
    if payload['end']<=payload['start']:
        raise ValueError('שעת הסיום צריכה להיות אחרי ההתחלה באותו יום')
    return payload


def validate_shift(employee,payload,shifts,*,qualified=True,exclude=None):
    if employee['department']!=payload['department']:
        raise ValueError('מחלקת המשמרת אינה תואמת למחלקת העובד')
    if qualified:
        from app import TOPICS
        observations=employee.get('observations',{})
        if (not employee.get('training_approved') or not employee.get('shift_approved')
                or employee.get('approved_version')!=employee.get('version')
                or any(observations.get(t,{}).get('result')!='הודגם בהצלחה' for t in TOPICS)):
            raise ValueError('העובד טרם אושר לשיבוץ בגרסת ההדרכה הנוכחית')
    for shift in shifts:
        if (shift['id']!=exclude and shift['employee_id']==employee['id']
                and shift['date']==payload['date'] and payload['start']<shift['end']
                and payload['end']>shift['start']):
            raise ValueError('לעובד כבר יש משמרת חופפת')


class ScheduleBridge:
    def __init__(self,session):
        self.session=session

    def _chef(self):
        if self.session.role!='chef':
            raise ValueError('רק השף רשאי לאשר שיבוץ בפועל')

    def find_existing(self,request_key):
        """Reconcile an already committed request without performing a write."""
        import app
        self._chef()
        if not re.fullmatch('[a-f0-9]{64}',request_key):
            raise ValueError('מזהה בקשה אינו תקין')
        with app.LOCK,app.connect() as c:
            row=c.execute('SELECT data FROM records WHERE kind=? AND id=?',('shift','agent-'+request_key)).fetchone()
            if not row: return None
            shift=json.loads(row['data'])
            if shift.get('workspace')!=self.session.workspace or shift.get('approved_by')!=self.session.user:
                raise ValueError('הבקשה אינה שייכת לשף או לסביבת העבודה')
            employee=app.db_get(c,'employee',shift['employee_id'])
            if not employee.get('shift_approved') or employee.get('version')!=shift.get('employee_version'):
                shift['status']='נדרש אישור מחדש'
            return shift

    def prepare(self,payload,request_key):
        """Read-only preview, pinned to employee version before human review."""
        import app
        self._chef()
        if not re.fullmatch('[a-f0-9]{64}',request_key):
            raise ValueError('מזהה בקשה אינו תקין')
        payload=normalize_shift(payload)
        with app.LOCK,app.connect() as c:
            employee=app.db_get(c,'employee',payload['employee_id'])
            validate_shift(employee,payload,app.db_records(c,'shift'))
        body={'payload':payload,'request_key':request_key,'workspace':self.session.workspace,
              'reviewer':self.session.user,'employee_version':employee['version'],
              'employee_name':employee['name']}
        return {**body,'fingerprint':digest(body)}

    def approve(self,plan):
        """Revalidate and atomically create one approved shift and one audit row."""
        import app
        self._chef()
        body={k:v for k,v in plan.items() if k!='fingerprint'}
        if (digest(body)!=plan.get('fingerprint') or plan.get('workspace')!=self.session.workspace
                or plan.get('reviewer')!=self.session.user):
            raise ValueError('פרטי הבקשה השתנו; נדרש אישור מחדש')
        if not re.fullmatch('[a-f0-9]{64}',plan.get('request_key','')):
            raise ValueError('מזהה בקשה אינו תקין')
        payload=normalize_shift(plan['payload'])
        shift_id='agent-'+plan['request_key']
        with app.LOCK,app.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            employee=app.db_get(c,'employee',payload['employee_id'])
            previous=c.execute('SELECT data FROM records WHERE kind=? AND id=?',('shift',shift_id)).fetchone()
            if previous:
                shift=json.loads(previous['data'])
                if shift.get('approval_fingerprint')!=plan['fingerprint']:
                    raise ValueError('קיימת בקשה שונה עם אותו מזהה')
                # Return current effective status; never silently reapprove an old shift.
                if (not employee.get('shift_approved') or employee.get('version')!=shift.get('employee_version')):
                    shift['status']='נדרש אישור מחדש'
                return shift
            if employee['version']!=plan['employee_version'] or employee['name']!=plan['employee_name']:
                raise ValueError('פרטי העובד או ההדרכה השתנו מאז ההצעה; נדרשת טיוטה ואישור חדשים')
            validate_shift(employee,payload,app.db_records(c,'shift'))
            shift={'id':shift_id,**payload,'employee_name':employee['name'],'status':'מאושרת',
                   'approved_by':self.session.user,'employee_version':employee['version'],
                   'source':'agent','workspace':self.session.workspace,'request_key':plan['request_key'],
                   'approval_fingerprint':plan['fingerprint'],'approved_at':datetime.now().isoformat(timespec='seconds')}
            return app.db_save(c,'shift',shift,'השף אישר הצעת סוכן ונוצרה משמרת בסידור העבודה')
