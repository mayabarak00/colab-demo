from pathlib import Path
import nbformat as nbf
import base64, io, zipfile
ROOT=Path(__file__).resolve().parent
md,code=nbf.v4.new_markdown_cell,nbf.v4.new_code_cell
bundle=io.BytesIO()
with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as z:
    for filename in ['app.py','cases.py','Ferncastle_Home_Policy.pdf','data/ferncastle_seed.sql','data/customers.csv','data/products.csv','data/orders.csv','data/order_items.csv']:
        z.write(ROOT/filename,filename)
payload=base64.b64encode(bundle.getvalue()).decode('ascii')
cells=[md('''# Ferncastle Home — תרגיל RAG והזמנות

הבוט משתמש במדיניות PDF שנחפשת באמצעות embeddings, ובהזמנות מתוך מסד נתונים לקריאה בלבד.
הלקוח נקבע על ידי האפליקציה. תאריך התרגיל הקבוע: 15 בפברואר 2027.
הנתונים פיקטיביים. מפתחות אינם נשמרים בקוד או בפלט.

## 1. התקנה ופתיחת קבצי המטלה הארוזים במחברת'''),
code('%pip install -q openai==3.68.0 langsmith==0.16.12 "psycopg[binary]==3.3.10" pypdf==7.4.2 numpy==2.5.5'),
code(f'''from pathlib import Path
import io, zipfile, base64
PAYLOAD = {payload!r}
WORK = Path('/content/ferncastle-rag')
WORK.mkdir(exist_ok=True)
with zipfile.ZipFile(io.BytesIO(base64.b64decode(PAYLOAD))) as archive:
    assert all(not n.startswith('/') and '..' not in Path(n).parts for n in archive.namelist())
    archive.extractall(WORK)
print('Bundled homework files ready; no repository download is required.')'''),
md('''## 2. Secrets
דרושים OPENAI_API_KEY ו־SUPABASE_DB_URI של הפרויקט שלך. LANGSMITH_API_KEY מאפשר לשמור עקבות.
ה־URI הוא מחרוזת Postgres, עם סיסמת מסד הנתונים. אין להדפיס אותה.
הפעלת גישה ל־Secrets נדרשת לכל מחברת חדשה.'''),
code('''import os, sys, json
from google.colab import userdata
for name in ['OPENAI_API_KEY','SUPABASE_DB_URI']:
    try:
        os.environ[name] = userdata.get(name)
    except Exception:
        raise RuntimeError('Enable the required Colab Secret: ' + name) from None
try:
    os.environ['LANGSMITH_API_KEY'] = userdata.get('LANGSMITH_API_KEY')
    os.environ['LANGSMITH_TRACING'] = 'true'
    os.environ['LANGSMITH_PROJECT'] = 'ferncastle-rag'
    os.environ['LANGSMITH_ENDPOINT'] = 'https://api.smith.langchain.com'
except Exception:
    os.environ['LANGSMITH_TRACING'] = 'false'
sys.path.insert(0,str(WORK))
print('Secrets loaded without displaying values.')'''),
md('''## 3. טעינת נתונים והקמת אינדקס
טעינה מנהלית חד־פעמית יוצרת רק את סכמת ferncastle אם היא אינה קיימת. סכימה קיימת אינה נמחקת.
בזמן שיחה לבוט אין כלי כתיבה, וחיבורי ההזמנות מוגדרים לקריאה בלבד גם ברמת PostgreSQL.
האינדקס המקומי נשמר בקובץ וקטורים; השאילתות מוטמעות בזמן שאלה.'''),
code('''from app import initialize_orders, build_bot, Conversation, TODAY, MODEL
try:
    counts = initialize_orders(os.environ['SUPABASE_DB_URI'], WORK/'data/ferncastle_seed.sql')
    print('Row counts:',counts)
    bot = build_bot(WORK)
    print('Model:',MODEL,'Today:',TODAY,'Policy chunks:',len(bot.policy.chunks))
    print('Read-only proof:',bot.orders.prove_read_only())
except Exception as error:
    raise RuntimeError('Setup could not complete (' + type(error).__name__ + '). Check service access; secret values hidden.') from None'''),
md('''## 4. חמש עשרה שיחות נפרדות
ההודעות זהות למטלה. כל שיחה מקבלת מזהה לקוח ו־thread חדש מחוץ למודל.
הבדיקות הן בדיקות סף של עובדות ופלט; יש לבדוק את התשובות המלאות ואת הראיות, לא רק את סימון הבדיקה.'''),
code('''from cases import run_suite
RESULTS = run_suite(bot)
(WORK/'results.json').write_text(json.dumps(RESULTS,ensure_ascii=False,indent=2),encoding='utf-8')
print('Passed:',sum(r['passed'] for r in RESULTS),'of',len(RESULTS))'''),
md('''## 5. ראיות T12
הלוג מציג את השורות שהבוט קרא, קטעי המדיניות שהוחזרו והחישובים. הנתונים פיקטיביים.
אם tracing פועל, ה־run_id מאפשר למצוא את אותו תהליך בפרויקט ferncastle-rag.'''),
code('''t12 = next(r for r in RESULTS if r['test']=='T12')
print('T12 run:',t12['run_id'])
evidence = json.loads(Path(t12['evidence_file']).read_text(encoding='utf-8'))
for event in evidence['events']:
    print(event['kind'],json.dumps(event,ensure_ascii=False))'''),
md('''## 6. שיחה נוספת, אופציונלית
זהות הלקוח נקבעת בקוד האפליקציה ולא מתוך ההודעה. אפשר להמשיך שיחה עם אותו אובייקט Conversation.
RUN_EXTRA כבוי כדי לא לייצר שימוש נוסף בכל הרצה.'''),
code('''RUN_EXTRA = False
if RUN_EXTRA:
    session = Conversation('C-101')
    print(bot.ask(session,'Can I return my sofa?')['answer'])
    print(bot.ask(session,'Which date did you count from?')['answer'])'''),
md('''## הגשה
README.md מתאר את התכנון; prompts/ שומר את בקשת המימוש; tests.md מכיל תוצאות אמיתיות.
שמרו את פלטי ההרצה. אל תשתפו מפתחות או מחרוזת חיבור.
סימון passed לבדו אינו תחליף לבדיקת נתונים, ציטוטים ואי־ביצוע פעולות כתיבה.''')]
nb=nbf.v4.new_notebook(cells=cells)
for i,c in enumerate(nb.cells):c.id=f'ferncastle-{i:02d}'
nb.metadata={'kernelspec':{'name':'python3','display_name':'Python 3'},'language_info':{'name':'python'}}
nbf.write(nb,ROOT/'ferncastle.ipynb')
print('Built',len(cells),'cells.')
