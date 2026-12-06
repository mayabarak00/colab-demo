"""Build the lesson 7 notebook with all application code inline."""
from pathlib import Path
import copy
import runpy
import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
helpers = runpy.run_path(str(ROOT / 'scripts' / 'build_notebook.py'))
base = nbf.read(ROOT / 'inventory_agent.ipynb', as_version=4)
stop = next(i for i, c in enumerate(base.cells) if c.source.startswith('## 5. Select'))
nb = copy.deepcopy(base)
nb.cells = nb.cells[:stop]
nb.cells[0].source = ('# שיעור 7 — מערכת ניהול המלאי המורחבת\n\nמשימות 1–5: מסך, מכירות יומיות, '
                      'הודעות ספקים עם זרע, תכנון לפי הגעות וביטול הזמנות. '
                      'יש להחיל גם מיגרציות 005–007 לפני הרצה.\n\n' + nb.cells[0].source)
next(c for c in nb.cells if c.source.startswith('%pip install')).source += ' gradio==6.0.2'
nb.cells += helpers['inline_source']('inventory_ui.py', '## 5. הגדרת המסך — משימה 1')
nb.cells += [nbf.v4.new_markdown_cell('''## 6. פתיחת המסך
בחרי סיסמה חדשה למסך ההדגמה; זו אינה סיסמת Supabase. משתמש הכניסה הוא maya.
הקישור הזמני מוגן בסיסמה. שתפי אותו רק עם מי שצריך; הוא מפעיל את חשבונות ה-API שלך.
רענון אותו עמוד משחזר את השיחה באותו דפדפן. איפוס מוחק נתוני הדגמה ופותח שיחה חדשה.
משאירים את SESSION פתוח בזמן שהמסך פועל. במחברת חדשה תיפתח שיחה חדשה.'''),
nbf.v4.new_code_cell('''from getpass import getpass

if "DEMO" in globals():
    DEMO.close()
ui_password = getpass("בחרי סיסמה למסך ההדגמה (לפחות 12 תווים): ")
if len(ui_password) < 12:
    raise ValueError("בחרי סיסמה של לפחות 12 תווים והריצי שוב את התא.")
DEMO = build_inventory_ui(graph, service, initial_thread=globals().get("THREAD_ID"))
DEMO.launch(share=True, auth=("maya", ui_password), show_error=False)
''')]
nb.cells += helpers['inline_source']('lesson7_demo.py', '## 7. הדגמה משולבת להצגה בכיתה')
nb.cells += [nbf.v4.new_markdown_cell('''הפונקציה לעיל מאפסת נתוני הדגמה: מכינה הזמנת North, מקדמת יום עם מכירות והודעה אקראית (זרע 11), ומבקשת מהסוכן לבטל ולהחליף הזמנה מאוחרת. שמרי תוצאות קודמות לפני הפעלתה. להרצה מכוונת בלבד החליפי False ב-True בתא הבא. לאחר ההדגמה לחצי רענון במסך.'''),
             nbf.v4.new_code_cell('''RUN_COMBINED_DEMO = False
if RUN_COMBINED_DEMO:
    THREAD_ID, combined_inventory = run_combined_demo(service, graph)
    print(THREAD_ID)
    print(combined_inventory)
''')]
for i, cell in enumerate(nb.cells):
    cell.id = f'lesson7-{i:02d}'
nbf.write(nb, ROOT / 'inventory_agent_lesson7.ipynb')
