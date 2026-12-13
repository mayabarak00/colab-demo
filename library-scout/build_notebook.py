"""Generate a Colab notebook containing the complete application inline."""
from pathlib import Path
import ast
import nbformat as nbf

ROOT=Path(__file__).resolve().parent
nb=nbf.v4.new_notebook()
md,code=nbf.v4.new_markdown_cell,nbf.v4.new_code_cell
nb.cells=[md('''# Library Scout — שיעור 8: MCP ו־LangSmith

סוכן לבדיקת ספריות: שני שרתי MCP חיצוניים, גרף מפורש ושיחות שמורות באותו runtime.
התשובה מתחילה ב־Adopt / Avoid / Try first ומוגבלת ל־200 מילים.
כלי המחקר מגיעים רק מ־DeepWiki ו־Tavily; אין כלי מחקר מקומיים.

ההרצות משתמשות במודל ובשירותים אמיתיים. תוצאות חיות נשמרות בפלט; אין תשובות מוכנות מראש.
מפתחות נשארים ב־Colab Secrets. אין להדפיס כתובת Tavily מאומתת, אובייקט חיבור או חריגה גולמית.
בקשות המחקר בדוגמאות נוגעות למאגרים ציבוריים בלבד. התיעוד נשלח ל־LangSmith.

## 1. התקנה'''),
code('%pip install -q "langchain[mcp]==1.6.0" langchain-openai==1.8.9 langgraph==1.3.3 langsmith==0.16.12'),
md('''## 2. Secrets
בסמל המפתח הוסיפי OPENAI_API_KEY, TAVILY_API_KEY, LANGSMITH_API_KEY ואפשרי גישת מחברת.
חשבון LangSmith שנבדק משתמש באזור ארצות הברית. לחשבון באזור אחר הוסיפי LANGSMITH_ENDPOINT מתאים.
אם המפתח מחייב בחירת workspace, הוסיפי גם LANGSMITH_WORKSPACE_ID.
אין להדביק כאן מפתחות או כתובת חיבור עם מפתח.'''),
code('''import os
from google.colab import userdata
for name in ("OPENAI_API_KEY", "TAVILY_API_KEY", "LANGSMITH_API_KEY"):
    try:
        value = userdata.get(name)
    except Exception:
        raise RuntimeError(f"Add/enable Colab Secret: {name}") from None
    if not value:
        raise RuntimeError(f"Empty Colab Secret: {name}")
    os.environ[name] = value
for name in ("LANGSMITH_ENDPOINT", "LANGSMITH_WORKSPACE_ID"):
    try:
        value = userdata.get(name)
        if value:
            os.environ[name] = value
    except Exception:
        pass
print("Required secrets loaded; values hidden.")'''),
md('''## 3. תכנון לפני קוד
State מכיל messages. InMemorySaver משייך הודעות לאותו thread_id; הוא אינו שורד הפעלה מחדש של runtime.
המסלול: START → chatbot → החלטה: tools או END. תוצאות כלים חוזרות ל־chatbot.
כל שינוי רישיון שאינו MIT/Apache-2.0 או מהדורה לא עדכנית מכריע ל־Avoid לפני בדיקת Try first.
פרטי הכלב, הדוור ומספר העובדים הם רקע. בקשת PR בוטלה ולכן אין פעולות כתיבה.

הקוד המלא בהמשך; אין צורך בקבצים מקומיים או בהורדת קוד מה־Repository.''')]
source=(ROOT/'scout.py').read_text(encoding='utf-8');lines=source.splitlines();imports=[];nodes=[]
for node in ast.parse(source).body:
    if isinstance(node,ast.Expr) and isinstance(node.value,ast.Constant) and isinstance(node.value.value,str):continue
    start=(node.decorator_list[0].lineno if getattr(node,'decorator_list',None) else node.lineno)-1
    s='\n'.join(lines[start:node.end_lineno])
    if isinstance(node,(ast.Import,ast.ImportFrom)):imports.append(s)
    else:nodes.append(s)
nb.cells.append(code('\n'.join(imports)))
for s in nodes:
    c=code(s);c.metadata['source_module']='scout.py';nb.cells.append(c)
nb.cells += [md('''## 4. התחברות לשני השרתים ובחירת כלים
מוצגות כל היכולות ששני השרתים מציעים, ואז ארבעת הכלים שנבחרו והסיבה.
read_wiki_contents אינו נבחר מפני שהוא עלול להחזיר ויקי שלם ולנפח את ההקשר.
השאירי את MCP_SESSION פתוח בזמן השימוש.'''),
code('''configure()
MCP_SESSION, CATALOG, TOOLS, ORIGINS = await connect_servers()
graph = build_graph(TOOLS)'''),
md('''## 5. ציור הגרף
הציור מתאר את מבנה הגרף בלבד. השירות mermaid.ink מקבל את מבנה הגרף, ללא מפתחות או תוכן שיחה.'''),
code('''from IPython.display import Image, display
display(Image(graph.get_graph().draw_mermaid_png()))'''),
md('''## 6. חמש שיחות בדיקה ופניית המשך
לכל מקרה thread חדש; פניית ההמשך משתמשת ב־thread של הסקירה הראשונה.
הפלט מציג text בלבד, לא בלוקים מוצפנים של reasoning.
פתחי במקביל את פרויקט library-scout ב־LangSmith ובדקי את שלבי הכלים, הנתונים והזמנים.
כישלונות הם ראיות לבדיקה, לא סיבה להמציא פלט שעבר.'''),
code('''RESULTS = await run_conversations(graph, ORIGINS)
from langchain_core.tracers.langchain import wait_for_all_tracers
wait_for_all_tracers()
Path("library_scout_results.json").write_text(redact(json.dumps(RESULTS, ensure_ascii=False, indent=2)), encoding="utf-8")
print("Actual results saved; inspect every review and LangSmith trace.")'''),
md('''## 7. ניתוח עקבות A, B, C ושיפור D
פתחי Trace של full_review, follow_up ו־missing_repo לפי ה־run_id שבפלט.
A: סדר כלים/שרתים, חפיפה לפי timestamps, השלב האיטי, סך טוקנים ועלות מה־root בלי לספור צאצאים פעמיים.
B: בדקי את הקלט הראשון למודל ואת thread_id המשותף עם הסקירה.
C: השווי בין תוצאת כלי שמכילה אי־זמינות לבין חריגה מסומנת, ומה המודל עשה לאחריה.
D: שמרי תצפית מתוך Trace, שפרי את POLICY והריצי מחדש; תעדי IDs לפני/אחרי ותוצאה אמיתית.
Share יוצר קישור ציבורי. שתפי רק שלוש הרצות הדגמה שנבדקו שאין בהן מידע פרטי או סודות.
התשובות והקישורים נרשמים ב־traces.md; קישור פנימי ל־run אינו תחליף לקישור ציבורי.'''),
code('''print([{k: r[k] for k in ("case", "thread_id", "run_id", "status")} for r in RESULTS])'''),
md('''## 8. המשך שיחה (אופציונלי)
החליפי את הבקשה בלבד כדי לשאול על הספרייה מהסקירה הראשונה. אין לאפס את הגרף בין פניות.'''),
code('''RUN_EXTRA = False
if RUN_EXTRA:
    review_thread = next(r["thread_id"] for r in RESULTS if r["case"] == "full_review")
    extra = await ask(graph, "What evidence supports the licence verdict?", review_thread, ORIGINS, case="extra", review=False)'''),
md('''## 9. שמירה והגשה
שמרי עותק עם הפלט באמצעות File → Save a copy in GitHub או הורדת ipynb.
המאגר כולל prompt.md, המחברת עם ההרצות ו־traces.md עם שלושה קישורים ציבוריים וניתוח A–D.
לפני פרסום בדקי שאין מפתחות, כתובת Tavily מאומתת או reasoning מוצפן בפלט.
סיום החיבורים, רק אחרי שסיימת לעבוד: await MCP_SESSION.aclose().''')]
for i,c in enumerate(nb.cells):c.id=f'library-scout-{i:02d}'
nb.metadata={'kernelspec':{'name':'python3','display_name':'Python 3'},'language_info':{'name':'python'}}
nbf.write(nb,ROOT/'library_scout.ipynb')
print('Built',len(nb.cells),'inline cells')
