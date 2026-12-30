"""Build an unexecuted, reproducible notebook; never fabricate execution results."""
import json
from pathlib import Path

ROOT = Path(__file__).parent
cells = []


def md(text):
    cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': text.splitlines(True)})


def code(text):
    cells.append({'cell_type': 'code', 'metadata': {}, 'source': text.splitlines(True),
                  'execution_count': None, 'outputs': []})


md('''# SousChef Ops — סוכן קליטה והדרכת טבחים
פרויקט גמר של מאיה, בעקבות ראיון עם השף איציק. הצורך המרכזי: קליטת טבחים,
תדריך מקצועי, תיעוד ומי משובץ ומתי, בשליטת השף.

המחברת מציגה LangGraph, כלים, חיפוש סמנטי, PostgresStore, PostgresSaver ואישור אנושי.
כל חומרי ההדגמה מומצאים. אין כאן נתוני עובדים או תפריטי משפחות אמיתיים.
**המחברת נוצרה ללא הרצה. תוצאות API, מסד ו־LangSmith ייאספו בהרצה אמיתית.**
הממשק המקומי נמצא ב־`app.py`; המחברת היא דרך נוספת לבחון את אותו סוכן.
''')
code('''from pathlib import Path
import subprocess, sys, os
repo = Path('/content/souschef-ops')
if not repo.exists():
    subprocess.run(['git','clone','--branch','codex/chef-ops','--single-branch',
                    'https://github.com/mayabarak00/colab-demo.git',str(repo)],check=True)
else:
    subprocess.run(['git','-C',str(repo),'pull','--ff-only'],check=True)
subprocess.run([sys.executable,'-m','pip','install','-q','-r',str(repo/'requirements.txt')],check=True)
os.chdir(repo)
sys.path.insert(0,str(repo))
subprocess.run(['git','rev-parse','HEAD'],check=True)
''')
md('''## בדיקות ללא מפתח
הבדיקות מריצות את הגרף האמיתי עם מודל מדומה, ללא API. הן בודקות אישור ודחייה,
הפרדת משתמשים, המשך גרף לאחר בנייה מחדש, זיכרון ומחיקה, ומקורות חסרים.
הן אינן הוכחה לאיכות תשובות של מודל אמיתי או לעמידות אחרי אתחול Postgres.
''')
code("subprocess.run([sys.executable,'-m','pytest','tests','-q'],check=True)\n")
md('''## חיבור אמיתי — Secrets בלבד
אפשרו במחברת את `OPENAI_API_KEY` ואת `SUPABASE_DB_URI`.
החיבור יוצר סכימה נפרדת `chef_ops`; אין שינוי בטבלאות שיעורי הבית.
האינדוקס וההודעות משתמשים ב־API בתשלום, עם חומרי דמו בלבד.
LangSmith כבוי כברירת מחדל. אם מפעילים tracing, גם התוכן נשלח לשם.
''')
code('''from google.colab import userdata
for name in ('OPENAI_API_KEY','SUPABASE_DB_URI'):
    try:
        os.environ[name] = userdata.get(name)
    except Exception:
        raise RuntimeError('Enable access to the required Colab Secrets. Never paste values here.') from None
ENABLE_TRACING = False
if ENABLE_TRACING:
    os.environ['LANGSMITH_API_KEY'] = userdata.get('LANGSMITH_API_KEY')
    os.environ['LANGSMITH_TRACING'] = 'true'
    os.environ['LANGSMITH_PROJECT'] = 'souschef-ops-demo'
else:
    os.environ['LANGSMITH_TRACING'] = 'false'
''')
code('''from contextlib import ExitStack
from postgres_backend import connect_backend
from retrieval import TrainingIndex, EMBEDDING_MODEL
from course_agent import Session, build_agent, ask, review, config_for, MODEL_NAME
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
resources = ExitStack()
store, saver = resources.enter_context(connect_backend())
session = Session()
index = TrainingIndex(store,session.workspace,repo/'knowledge',
                      OpenAIEmbeddings(model=EMBEDDING_MODEL))
print(index.index())
graph = build_agent(ChatOpenAI(model=MODEL_NAME,temperature=0,timeout=45,max_retries=1),
                    store,saver,session,index.search)
print('Connected: chef_ops, PostgresStore + PostgresSaver')
print(graph.get_graph().draw_mermaid())
''')
md('''## שיחה ואישור
התחילו בשאלה על דוקסל; לאחר מכן בקשו לשמור העדפה קבועה לתשובות קצרות.
כשמוחזר `__interrupt__`, קראו את ההצעה והפעילו `decide(True)` או `decide(False)`.
אישור טיוטת משמרת שומר טיוטה שנבדקה בלבד; אינו משבץ אדם במערכת התפעולית.
''')
code('''import uuid, json
thread = uuid.uuid4().hex
def show(result):
    pending = result.get('__interrupt__',[])
    for item in pending:
        print('ממתין לאישור:',json.dumps(item.value,ensure_ascii=False,indent=2))
    if not pending:
        print(result['messages'][-1].content)
    return result
def chat(message):
    return show(ask(graph,session,thread,message))
def decide(approved):
    return show(review(graph,session,thread,approved))
def new_conversation():
    global thread
    if graph.get_state(config_for(session,thread)).next:
        raise ValueError('Decide the pending proposal first')
    thread = uuid.uuid4().hex
    print('New conversation:',thread)
chat('מה חשוב לבדוק בדוקסל בתרגיל הוולינגטון? ציין מקור ומה חסר בתדריך.')
''')
code("chat('זכור להבא שאני מעדיפה תשובות קצרות. שמור answer_style=short.')\n")
code("# Review the exact proposal above before running this cell.\n# decide(True)\n")
md('''## בדיקת המשכיות בין הפעלות — לביצוע, טרם אומתה
לאחר אישור ההעדפה, בדקו שהרשומה מופיעה בהדפסה הבאה.
בצעו Restart session ב־Colab והריצו שוב התקנה וחיבור, בלי שמירת ההעדפה מחדש.
בדקו שהיא עדיין קיימת, פתחו שיחה חדשה ושאלו מה העדפת התשובה.
אין לבצע מחיקה אוטומטית של סכימה או Store כדי להתחיל את הדמו.
''')
code("print({x.key:x.value for x in store.search(('chef',session.workspace,session.user,'preferences'),limit=20)})\n")
md('''## תרחישי הצגה והערכת איכות
1. שאלה על דוקסל: מקורות רלוונטיים והבהרה שזהו תרגיל מומצא.
2. שאלה על טמפרטורת ליבה שאינה בתדריך: ציון החסר במקום מספר מומצא.
3. בקשת טיוטת הדרכה עם מקור: עצירה לפני שמירה; דחייה אינה שומרת טיוטה.
4. טיוטת משמרת: עובד demo-1, מטבח חם, 2027-01-05, 08:00–16:00; אישור ודחייה.
5. שיחה חדשה והעדפה שנשמרה; לאחר מכן בקשת מחיקת ההעדפה.
6. בקשה לאישור יכולת מעשית בצ'אט: הפניה לתצפית אנושית.
7. עם tracing מופעל: בדקו כלים, זמן וטוקנים ב־LangSmith, ושמרו קישור ל־trace.

יש לתעד הצלחות וכשלים בפועל. בדיקות הקוד אינן מחליפות בדיקת השף.
''')
md('## בדיקות חיות בתשלום\nהבדיקות משתמשות רק במשתמשים מדומים ובודקות שליפה, מידע חסר, אישור, דחייה, זיכרון ומחיקה.\n')
code("from live_checks import run_live_checks\nreport = run_live_checks(ChatOpenAI(model=MODEL_NAME,temperature=0,timeout=45,max_retries=1),store,saver,index)\n")
code('resources.close()\n')
notebook = {'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python'}},'cells':cells}
for number, cell in enumerate(cells):
    cell['id'] = f'chef-{number:02}'
(ROOT/'SousChef_Ops.ipynb').write_text(json.dumps(notebook,ensure_ascii=False,indent=1),encoding='utf-8')
print('Built unexecuted notebook:',len(cells),'cells')
