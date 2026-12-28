"""SousChef Ops: local, single-chef demonstration. Run python app.py."""
import json, os, sqlite3, uuid, re, threading
from pathlib import Path
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

ROOT = Path(__file__).parent
DB = Path(os.environ.get('CHEF_DB', str(ROOT / 'data' / 'chef.sqlite3')))
LOCK = threading.RLock()
TOPICS = ['תכנון ועבודת צוות','הכנת הבשר וצריבה','חיתוך ודוקסל','עטיפה ובצק','בישול לפי הוראות מאושרות','תוספות ורוטב','ניקיון וסדר','חיתוך והגשה']

def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    return c

def init():
    with connect() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,kind TEXT,data TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,at TEXT,action TEXT,record_id TEXT);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,thread TEXT,role TEXT,content TEXT);
        CREATE TABLE IF NOT EXISTS memory(namespace TEXT,key TEXT,value TEXT,PRIMARY KEY(namespace,key));''')

def records(kind):
    with connect() as c:
        return [json.loads(r['data']) for r in c.execute('SELECT data FROM records WHERE kind=? ORDER BY rowid DESC',(kind,))]

def save(kind, data, action):
    with connect() as c:
        c.execute('INSERT OR REPLACE INTO records VALUES(?,?,?)',(data['id'],kind,json.dumps(data,ensure_ascii=False)))
        c.execute('INSERT INTO audit(at,action,record_id) VALUES(?,?,?)',(datetime.now().isoformat(timespec='seconds'),action,data['id']))
    return data

def get(kind, id):
    row=next((r for r in records(kind) if r['id']==id),None)
    if not row: raise ValueError('הרשומה לא נמצאה')
    return row

def required(d, *keys):
    if any(not str(d.get(k,'')).strip() for k in keys): raise ValueError('יש למלא את כל השדות הנדרשים')

def search(query):
    words=set(re.findall(r'\w+',query.lower()))
    chunks=[]
    for p in (ROOT/'knowledge').glob('*.md'):
        for i,part in enumerate(p.read_text(encoding='utf-8').split('\n\n')):
            score=len(words & set(re.findall(r'\w+',part.lower())))
            if score: chunks.append(dict(source=p.name,section=i+1,text=part,score=score,provenance='synthetic_demo'))
    return sorted(chunks,key=lambda x:x['score'],reverse=True)[:4]

def operation(action,d):
    with LOCK:
        if action=='employee':
            required(d,'name','department','experience')
            return save('employee',dict(id=uuid.uuid4().hex[:10],name=d['name'],department=d['department'],experience=d['experience'],status='בהדרכה',version=1,observations={},training_approved=False,shift_approved=False),'נפתח תיק קליטה')
        if action=='observe':
            e=get('employee',d['id']); required(d,'observer')
            if d.get('topic') not in TOPICS or d.get('result') not in ['הודגם בהצלחה','נדרש תרגול']: raise ValueError('נושא או תוצאה לא תקינים')
            required(d,'notes')
            e['observations'][d['topic']]=dict(result=d['result'],notes=d['notes'],observer=d['observer'],at=datetime.now().isoformat())
            e.update(training_approved=False,shift_approved=False,status='בהדרכה',version=e['version']+1)
            return save('employee',e,'תועדה תצפית; אישורים קודמים בוטלו')
        if action=='approve_employee':
            required(d,'chef'); e=get('employee',d['id'])
            if len(e['observations'])!=len(TOPICS) or any(v['result']!='הודגם בהצלחה' for v in e['observations'].values()): raise ValueError('נדרשת תצפית מוצלחת בכל שמונת הנושאים לפני אישור השף')
            e.update(training_approved=True,shift_approved=True,status='אושר לשיבוץ',approved_by=d['chef'],approved_version=e['version'])
            return save('employee',e,'השף אישר הדרכה ושיבוץ')
        if action=='shift':
            required(d,'employee_id','date','start','end','department'); e=get('employee',d['employee_id'])
            try:
                datetime.strptime(d['date'],'%Y-%m-%d'); start=datetime.strptime(d['start'],'%H:%M'); end=datetime.strptime(d['end'],'%H:%M')
            except ValueError: raise ValueError('תאריך או שעות אינם תקינים')
            if end<=start: raise ValueError('שעת הסיום צריכה להיות אחרי ההתחלה באותו יום')
            for s in records('shift'):
                if s['employee_id']==e['id'] and s['date']==d['date'] and d['start']<s['end'] and d['end']>s['start']: raise ValueError('לעובד כבר יש משמרת חופפת')
            return save('shift',dict(id=uuid.uuid4().hex[:10],employee_id=e['id'],employee_name=e['name'],date=d['date'],start=d['start'],end=d['end'],department=d['department'],status='ממתין לאישור'),'נוצרה טיוטת משמרת')
        if action=='approve_shift':
            required(d,'chef'); s=get('shift',d['id']); e=get('employee',s['employee_id'])
            if not e['shift_approved']: raise ValueError('העובד טרם אושר לשיבוץ על ידי השף')
            s.update(status='מאושרת',approved_by=d['chef'],employee_version=e['version'])
            return save('shift',s,'השף אישר משמרת')
        if action=='event':
            required(d,'name','date','guests','menu'); datetime.strptime(d['date'],'%Y-%m-%d')
            n=int(d['guests'])
            if n<1 or n>5000: raise ValueError('כמות אורחים צריכה להיות בין 1 ל־5000')
            return save('event',dict(id=uuid.uuid4().hex[:10],name=d['name'],date=d['date'],guests=n,menu=d['menu'],status='טיוטה',notes=d.get('notes','')),'נפתחה היערכות לאירוע')
        if action=='quantity':
            required(d,'event_id','item','per_guest','unit','stock','buffer'); ev=get('event',d['event_id'])
            per,stock,buffer=map(float,[d['per_guest'],d['stock'],d['buffer']])
            if per<=0 or stock<0 or not 0<=buffer<=100: raise ValueError('יש להזין ערכים חיוביים ומרווח בין 0 ל־100')
            total=round(ev['guests']*per*(1+buffer/100),3)
            return save('quantity',dict(id=uuid.uuid4().hex[:10],event_id=ev['id'],item=d['item'],unit=d['unit'],per_guest=per,stock=stock,buffer=buffer,total=total,order=round(max(0,total-stock),3),status='טיוטה לאישור',basis='נתוני משתמש; ללא הסקת מתכון'),'חושבה טיוטת רכש')
        raise ValueError('פעולה לא מוכרת')

def snapshot():
    with connect() as c: audit=[dict(r) for r in c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 30')]
    employees=records('employee'); shifts=records('shift')
    for s in shifts:
        e=next((e for e in employees if e['id']==s['employee_id']),{})
        if s['status']=='מאושרת' and (not e.get('shift_approved') or s.get('employee_version')!=e.get('version')): s['status']='נדרש אישור מחדש'
    return dict(employees=employees,shifts=shifts,events=records('event'),quantities=records('quantity'),audit=audit,topics=TOPICS,ai_available=bool(os.getenv('OPENAI_API_KEY')),training=(ROOT/'knowledge'/'wellington.md').read_text(encoding='utf-8'))

def chat(d):
    from agent import respond
    required(d,'message','thread')
    # Single local chef workspace; clients cannot choose another user's namespace.
    thread=str(d['thread'])[:80]
    with connect() as c:
        history=[dict(r) for r in c.execute('SELECT role,content FROM messages WHERE thread=? ORDER BY id DESC LIMIT 12',(thread,))][::-1]
        memories=[dict(r) for r in c.execute('SELECT key,value FROM memory WHERE namespace=?',('local-chef',))]
    answer=respond(d['message'],history,memories,d.get('mode','demo'))
    with connect() as c:
        c.executemany('INSERT INTO messages(thread,role,content) VALUES(?,?,?)',[(thread,'user',d['message']),(thread,'assistant',answer['text'])])
    return answer

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def output(self,data,status=200):
        body=json.dumps(data,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path=='/api/state': return self.output(snapshot())
        if self.path=='/api/export': return self.output(snapshot())
        paths={'/':'index.html','/style.css':'style.css','/main.js':'main.js','/course':'course.html','/course.js':'course.js'}
        if self.path not in paths: return self.output({'error':'לא נמצא'},404)
        p=ROOT/'static'/paths[self.path]; self.send_response(200); self.send_header('Content-Type',{'html':'text/html; charset=utf-8','css':'text/css','js':'text/javascript'}[p.suffix[1:]]); self.end_headers(); self.wfile.write(p.read_bytes())
    def do_POST(self):
        try:
            # Loopback-only demo; reject browser requests from foreign origins.
            origin=self.headers.get('Origin','')
            if origin and origin not in ['http://127.0.0.1:8765','http://localhost:8765']: return self.output({'error':'מקור בקשה לא מורשה'},403)
            length=int(self.headers.get('Content-Length','0'))
            if length>50000: raise ValueError('הבקשה גדולה מדי')
            d=json.loads(self.rfile.read(length))
            if self.path in ('/api/course/chat','/api/course/review'):
                from course_service import handle
                result=handle(d,approval=self.path.endswith('/review'))
            elif self.path=='/api/chat': result=chat(d)
            elif self.path=='/api/memory':
                required(d,'key','value')
                with connect() as c: c.execute('INSERT OR REPLACE INTO memory VALUES(?,?,?)',('local-chef',str(d['key'])[:100],str(d['value'])[:2000]))
                result={'saved':True}
            elif self.path.startswith('/api/action/'): result=operation(self.path.rsplit('/',1)[1],d)
            else: return self.output({'error':'לא נמצא'},404)
            self.output(result)
        except (ValueError,KeyError,TypeError) as ex: self.output({'error':str(ex)},400)
        except Exception as ex:
            print(type(ex).__name__); self.output({'error':'הפעולה נכשלה. בדקו את הגדרת השירות ונסו שוב.'},500)

if __name__=='__main__':
    init(); print('SousChef Ops: http://127.0.0.1:8765',flush=True)
    ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
