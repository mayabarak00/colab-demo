"""Organize actual Colab outputs without inventing or rerunning evidence."""
import base64
import copy
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
raw = json.loads((ROOT/'private/colab-final-raw.ipynb').read_text(encoding='utf-8'))
original = {c['id']: c for c in raw['cells']}
cells = []
evidence = ROOT/'evidence'
evidence.mkdir(exist_ok=True)


def streams(cell):
    return ''.join(''.join(o.get('text', [])) for o in cell.get('outputs', []) if o['output_type'] == 'stream')


def md(id, text):
    cells.append({'cell_type':'markdown','metadata':{},'id':id,'source':text.splitlines(True)})


def keep(id):
    cells.append(copy.deepcopy(original[id]))


assert '21 passed' in streams(original['chef-03'])
run_stream = streams(original['chef-14'])
report = json.loads(run_stream[run_stream.index('{\n  "session":'):])
assert len(report['checks']) == 7 and all(c['passed'] for c in report['checks'])
proof_stream = streams(original['chef-10'])
proof = json.loads(proof_stream[proof_stream.index('{'):])
assert proof['actual_python_restart'] and proof['store_preference_restored']
trace_stream = streams(original['chef-12'])
trace = json.loads(trace_stream[trace_stream.index('{'):])
assert trace['status'] == 'success' and trace['child_runs'] > 0
for name, obj in [('live-results.json', report), ('restart-proof.json', proof), ('langsmith-trace.json', trace)]:
    (evidence/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
(evidence/'unit-tests-colab.txt').write_text(streams(original['chef-03']),encoding='utf-8')
(evidence/'restart-output.txt').write_text(proof_stream,encoding='utf-8')
(evidence/'langsmith-output.txt').write_text(trace_stream,encoding='utf-8')

widget = next(c for c in raw['cells'] if c['cell_type']=='code' and 'from colab_ui import show_chat' in ''.join(c['source']))
shot_cell = next(c for c in raw['cells'] if c['cell_type']=='markdown' and 'data:image/jpeg;base64,' in ''.join(c['source']))
image_match = re.search(r'data:image/jpeg;base64,([A-Za-z0-9+/=]+)', ''.join(shot_cell['source']))
assert image_match
(evidence/'interactive-demo.jpg').write_bytes(base64.b64decode(image_match.group(1)))
for output in widget.get('outputs', []):
    png = output.get('data',{}).get('image/png')
    if png:
        (evidence/'graph.png').write_bytes(base64.b64decode(png if isinstance(png,str) else ''.join(png)))

md('chef-final-intro', '''# SousChef Ops — סוכן קליטת טבחים והדרכת מטבח
פרויקט גמר של מאיה, בעקבות ראיון עם השף איציק. מוקד הגרסה: קליטת טבחים,
הדרכה עם מקורות, תצפית מעשית בידי אדם והכנת טיוטת שיבוץ בשליטת השף.

**אומת בפועל:** 21 בדיקות קוד ב־Colab; 7/7 תרחישים עם OpenAI ו־Supabase;
עקבת LangSmith שהסתיימה בהצלחה; Restart אמיתי ושחזור Store וגם Checkpointer;
ממשק שיחה עם אישור העדפה ושליפתה בשיחה חדשה.

כל חומרי ההדרכה ונתוני ההדגמה מומצאים, חלקיים ואינם נהלי המלון.
זו גרסת הדגמה שנבדקה בתרחישים מוגדרים; טרם נאסף משוב שף ואין מחוון רשמי מאומת.
אין מערכת התחברות בשרת המקומי, ואין להציגו כמוצר מלונאי מוכן לשימוש.

הפלטים נשמרו מהרצות אמיתיות. מוני הריצה מתחילים מחדש לאחר אתחול Python;
פלטי הניסוי נשמרו גם כשמונה הריצה אופס. **אין להריץ הכול ברצף:** שלב האתחול
דורש Restart ידני. ההפעלה עושה שימוש ב־API בתשלום.
''')
keep('chef-01')
keep('chef-02')
keep('chef-03')
keep('chef-04')
keep('chef-05')
keep('chef-06')
md('chef-final-interactive', '''## שיחה אינטראקטיבית
הריצו את התא הבא לפתיחת העוזר. אפשר לשאול על דוקסל, לבקש טיוטת הדרכה או
משמרת עם פרטים מפורשים, לשמור העדפת תשובה, לאשר או לדחות הצעה ולפתוח שיחה חדשה.
אישור הסוכן שומר **טיוטה שנבדקה בלבד**; אישור כשירות ומשמרת בפועל נעשים במסכי
התפעול על בסיס תצפיות אנושיות. ההעברה למסכים עדיין ידנית.
''')
cells.append(copy.deepcopy(widget))
cells.append(copy.deepcopy(shot_cell))
md('chef-final-live', '''## שבע בדיקות חיות ותיקון שליפה
הרצה זו כוללת OpenAI אמיתי, embeddings אמיתיים ו־Postgres בסכימה `chef_ops`.
הבדיקות משתמשות במשתמש מדומה חדש; אינן מוחקות נתונים קיימים.
בגרסה הראשונה נשלפו כותרות במקום הוראות הדוקסל. אחרי פיצול לשלבי עבודה
ודירוג סמנטי עם בונוס מילולי, השלב הרלוונטי נשלף והתשובה התייחסה ללחות ולנוזלים.
זו בדיקת תרחיש קטן; אין להסיק ממנה מדד דיוק כללי לכל השאלות.
''')
keep('chef-14')
md('chef-final-trace', '''## LangSmith וזיכרון לקראת אתחול
ההרצה הבאה משתמשת ב־LANGSMITH_API_KEY מתוך Colab Secrets בלבד, לאחר אישור גישה.
עקבות הדמו נשלחות לפרויקט `souschef-ops-demo`. ברירת המחדל בתא הסודות נשארת כבויה;
אין להפעיל tracing עם נתוני לקוח אמיתיים ללא הסכמה. אין צורך במפתח בערך גלוי.
התא גם שומר העדפה מאושרת וסמן של תהליך Python לקראת בדיקת האתחול.
ה־SDK הציג אזהרת התיישנות למתודות קריאת העקבה; האזהרה נשמרה לצד הפלט האמיתי.
''')
keep('chef-09')
keep('chef-12')
md('chef-final-restart', '''## כאן עוצרים ומפעילים מחדש את Python
נבדק בהצלחה באמצעות Runtime → Restart session. אחרי ההפעלה מחדש מריצים
שוב רק התקנה, סודות וחיבור למסד, **בלי להריץ שוב את תא יצירת הסמן/שמירת ההעדפה**.
לאחר מכן מריצים את ההוכחה הבאה: היא בודקת שהתחלף התהליך, שההעדפה נשמרה,
שהודעות ה־checkpoint שוחזרו ושהסוכן זוכר את ההעדפה בשיחה חדשה.
''')
keep('chef-10')
md('chef-final-failure', '''## נספח: הניסיון הראשון והכשל שנמצא
התא הבא נשמר מהניסוי הראשון, לפני תיקון השליפה. הוא אינו התשובה הנוכחית המומלצת.
הפלט מראה חיפוש שהחזיר בעיקר כותרות ושאלה על טמפרטורה, ולכן התשובה פספסה
את הדגש על לחות הפטריות. התיקון והבדיקה החוזרת מופיעים למעלה ובהיסטוריית Git.
אין צורך להריץ את הנספח כדי להשתמש בסוכן.
''')
keep('chef-08')
md('chef-final-summary', f'''## תוצאות וגבולות
- 21 בדיקות קוד עברו ב־Colab.
- 7/7 תרחישים חיים עברו; המודל דיווח על {report['total_tokens']:,} טוקנים ב־14 קריאות.
  הספירה אינה כוללת embeddings, התקנה וניסויי פיתוח ואינה חשבונית עלות.
- עקבה אמיתית הסתיימה ב־success, עם {trace['child_runs']} ריצות־בת.
- אתחול אמיתי שיחזר העדפה ו־{proof['checkpoint_messages_restored']} הודעות checkpoint.
- נבדקו כפתורי שליחה, אישור, שיחה חדשה ושליפת העדפה בממשק.

עדיין נדרשים משוב השף, חומרי הדרכה מאושרים, אימות ההנחיות הרשמיות ומדידת ערך
ללקוח. אין התחברות או הרשאות ייצור בשרת המקומי. ההעברה מטיוטת סוכן למשמרת תפעולית
ידנית; אין הזמנה לספק או אישור כשירות באמצעות צ'אט. מחיקת העדפה אינה מוחקת checkpoints.

[קוד GitHub](https://github.com/mayabarak00/colab-demo/tree/codex/chef-ops) ·
[תכנון זיכרון](https://github.com/mayabarak00/colab-demo/blob/codex/chef-ops/MEMORY-DESIGN.md) ·
[עקבת LangSmith לבעלי גישה]({trace['url']})
''')

final = copy.deepcopy(raw)
final['cells'] = cells
assert not any(o.get('output_type')=='error' for c in cells for o in c.get('outputs',[]))
(ROOT/'SousChef_Ops.ipynb').write_text(json.dumps(final,ensure_ascii=False,indent=1),encoding='utf-8')
print('Organized authentic notebook:', len(cells), 'cells; screenshot, graph, results, trace and restart proof extracted')
