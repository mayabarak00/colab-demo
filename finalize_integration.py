"""Preserve authentic executed Colab outputs while updating explanatory text.

Usage: python finalize_integration.py path/to/downloaded.ipynb
Never manufactures execution outputs. Input remains private and unchanged.
"""
import base64
import json
import re
import sys
from pathlib import Path

root=Path(__file__).resolve().parent
nb=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
cells=nb['cells']
def source(i,text): cells[i]['source']=text.splitlines(True)
def output_text(i):
    return ''.join(''.join(o.get('text',[])) for o in cells[i].get('outputs',[]))

raw=output_text(7)
report=json.loads(raw[raw.index('{'):])
assert len(report['checks'])==6 and all(c['passed'] for c in report['checks'])
assert '38 passed' in output_text(3)
(root/'evidence'/'integration-live-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
(root/'evidence'/'integration-live-output.txt').write_text(raw,encoding='utf-8')
(root/'evidence'/'integration-unit-output.txt').write_text(output_text(3),encoding='utf-8')
picture=re.search(r'data:image/jpeg;base64,([^\s)]+)',''.join(cells[10]['source']))
assert picture
(root/'evidence'/'integrated-scheduling.jpg').write_bytes(base64.b64decode(picture[1]))
for o in cells[9].get('outputs',[]):
    image=o.get('data',{}).get('image/png')
    if image:
        (root/'evidence'/'integrated-graph.png').write_bytes(base64.b64decode(''.join(image)))
        break

source(0,'''# SousChef Ops — סוכן קליטה, הדרכה ושיבוץ באישור השף
פרויקט גמר של מאיה בעקבות ראיון עם השף איציק. כל העובדים, התצפיות וחומרי ההדרכה בדמו מומצאים.

**החיבור הושלם ונבדק:** הצעת הסוכן → בדיקת פרטים → אישור השף → משמרת בסידור העבודה.
אין העתקת פרטים בין הצ'אט לסידור. כשירות מקצועית מאושרת בידי אדם לאחר תצפיות.
עברו 38 בדיקות קוד ו-6/6 בדיקות שיבוץ עם OpenAI ו-Supabase אמיתיים. ראיות קודמות ל-RAG,
זיכרון, LangSmith ואתחול נשמרו בהמשך בנפרד.

להפעלה רגילה: התקנה → בדיקות → סודות → חיבור → בדיקות החיבור הסינתטיות → ממשק.
אין להריץ את כל המחברת ברצף: נספח האתחול דורש הפעלה מחדש מכוונת.
המערכת היא אבטיפוס מקומי לשף יחיד, ללא התחברות לייצור או חיבור למערכת משאבי האנוש של המלון.
''')
source(8,'''## שיחה ושיבוץ באותה מערכת
התא הקודם יוצר מסד תפעולי חדש ומבודד ומוסיף שני עובדי בדיקה עם תצפיות ואישורי דמו.
הוא אינו מוחק או משנה מסד קיים. אישור משמרת בממשק מעדכן את אותו מסד ואת התצוגה שמתחת לצ'אט.

נסו: **הכן הצעת משמרת לטבח הדגמת חיבור א׳ במטבח חם בתאריך 2027-01-10 בשעות 08:00 עד 16:00.
מצא את העובד במערכת והצג לאישור השף.** קראו את ההצעה ולחצו אישור השף ושיבוץ או דחייה.
אפשר גם לשאול על דוקסל, לבקש תדריך או לשמור העדפת תשובות קצרות. פתיחת שיחה חדשה שומרת העדפות.
''')
source(11,'''## נספח ראיות קודמות — שבע בדיקות RAG וזיכרון
הפלט המקורי נשמר מהרצה קודמת: 7/7 תרחישים עם ספקים אמיתיים.
באותו מסלול מבודד עדיין לא חובר ScheduleBridge ולכן אישור משמרת נשמר כטיוטה בלבד.
זהו תיעוד היסטורי; המסלול הראשי שלמעלה מחובר כעת לשיבוץ תפעולי. אין צורך להריץ נספח זה בשימוש רגיל.
''')
source(20,'''## תוצאות וגבולות
- 38 בדיקות קוד עברו גם מקומית וגם ב-Colab.
- 6/6 בדיקות שיבוץ חיות עברו: אישור, מניעת כפילות, דחייה, חפיפה, שינוי בהדרכה וטיוטה ישנה.
- בדיקות השיבוץ השתמשו ב-6,885 טוקנים ב-8 קריאות מודל; לא כולל embeddings וניסויי פיתוח.
- בממשק נבדקו איתור עובד לפי שם, אישור ועדכון אוטומטי של הסידור. צילום ההרצה שמור למעלה.
- 7/7 תרחישי RAG וזיכרון קודמים, עקבת LangSmith ואתחול אמיתי נשמרו כראיות היסטוריות.

המשמרת והביקורת נכתבות באותה עסקת SQLite. Store מתעד את הקישור; תקלה בו ניתנת לשחזור
בניסיון חוזר בלי שיבוץ נוסף. אין עסקה משותפת בין שני המסדים. שינוי בתצפיות מבטל אישור קודם.
אישור הסוכן אינו מחליף תצפית אנושית ביכולות הטבח. לפני שימוש אמיתי נדרשים התחברות,
הרשאות, גיבוי, מדיניות שמירה ומחיקה, משוב השף וחומרי הדרכה שאישר.
''')
for i,c in enumerate(cells):
    c.setdefault('id',f'chef-integrated-{i:02}')
    if c['cell_type']=='code': compile(''.join(c['source']),f'cell-{i}','exec')
(root/'SousChef_Ops.ipynb').write_text(json.dumps(nb,ensure_ascii=False,indent=1),encoding='utf-8')
print('Preserved executed notebook:',len(cells),'cells; 6 live checks; 38 unit checks; screenshot extracted')
