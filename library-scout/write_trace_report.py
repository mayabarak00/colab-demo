"""Create the report from recorded, credential-free notebook summaries."""
import json
from datetime import datetime
from pathlib import Path
root=Path(__file__).resolve().parent
rows=json.loads((root/'trace-summary.json').read_text(encoding='utf-8'))
by={r['case']:r for r in rows}
links={
 'full_review':'https://smith.langchain.com/public/a8a3b7e1-c638-47d6-a0cc-d0e578e74061/r',
 'follow_up':'https://smith.langchain.com/public/0e3f5393-8783-4602-9bd9-b3b6b305678c/r',
 'missing_repo':'https://smith.langchain.com/public/14082ca6-307d-4a23-8798-5fbf49eaf49a/r',
 'full_review_v2':'https://smith.langchain.com/public/73678dee-fb8e-4db9-a3b0-7c32a84802c1/r',
}
parts=['''# ניתוח LangSmith — Library Scout

הרצות אמיתיות מ־13 בדצמבר 2026. מודל: `openai:gpt-6-luna`; פרויקט: `library-scout`.
קישורי Share להלן נבדקו גם באמצעות בקשות ציבוריות ללא מפתח וללא התחברות.
המספרים נלקחו מה־root של כל הרצה; לא סוכמו הורים וילדים יחד.
העלות היא עלות המודל המדווחת ב־LangSmith בדולרים, ואינה כוללת חיובי Tavily או שירות חיצוני אחר.

## A. סקירה מלאה
''',f"[הסקירה הציבורית]({links['full_review']}) · Run `{by['full_review']['root_id']}`\n",
'''המסלול היה מודל → כלים → מודל, עד תשובה סופית. הטבלה מציגה את סדר ההתחלה בפועל,
ולא סדר סיום או הבטחה שהתבצעו ברצף. הזמנים הם UTC.

| # | שרת | כלי | התחלה | סיום | שניות |
|---|---|---|---|---|---|
''']
for i,t in enumerate(by['full_review']['tools'],1):
    server='DeepWiki' if t['name'] in ('ask_wiki_question','read_wiki_structure') else 'Tavily'
    parts.append(f"| {i} | {server} | {t['name']} | {t['start'][11:26]} | {t['end'][11:26]} | {t['seconds']:.6f} |\n")
parts.append('''
הקריאות חפפו בפועל: `ask_wiki_question` רצה בין 13:31:24.443161 ל־13:31:37.391648,
ובאותו חלון `tavily_search` התחילה ב־13:31:24.444007 והסתיימה ב־13:31:27.089958.
לכן יש כאן מקביליות של קריאות כלים, לא רק רשימת בקשות באותה הודעת מודל.
העלה האיטי ביותר היה `ask_wiki_question`: **12.948487 שניות**. משך ה־root היה 47.351793 שניות.
סך הטוקנים: **171,023**; עלות המודל: **$0.00966622**. טוקנים כוללים קלט חוזר לאורך הלולאה,
ולכן אין להשוות אותם למספר המילים בתשובה הסופית.

## B. שאלת המשך והיסטוריה
''')
parts.append(f"[עקבת שאלת ההמשך]({links['follow_up']}) · Run `{by['follow_up']['root_id']}`\n")
parts.append(f"""
ה־thread המשותף לסקירה ולשאלת ההמשך הוא `{by['follow_up']['metadata']['thread_id']}`.
הוא מופיע ב־metadata של שתי הרצות. לכל פנייה Run/Trace נפרד; Thread מקבץ את השיחה.
בממשק אפשר לפתוח את ה־Trace, את קריאת ChatOpenAI הראשונה ואת Inputs, ולראות גם את
הבקשה המקורית `Review langchain-ai/langgraph...` וגם את שאלת ההמשך
`Which main code components support persistence...`.
בדיקת הקלט הראשון למודל החזירה True עבור שניהם, כפי שנרשם בפלט המחברת.
המודל זיהה שהמשך השיחה מתייחס ל־LangGraph והחזיר הסבר על checkpointers ו־stores.
הזיכרון כאן הוא `InMemorySaver`: הוא נשמר בין פניות באותו runtime, ואובד באתחול Colab.
סך הטוקנים: **126,065**; עלות: **$0.0030868**; משך ההרצה: 14.624793 שניות.

## C. מאגר שאינו זמין לציבור

[העקבה הציבורית]({links['missing_repo']}) · Run `{by['missing_repo']['root_id']}`

נבדק המאגר המדויק `maya-library-scout-course/private-repository-not-public-7f4b9c2d`.
DeepWiki החזיר בגוף תוצאת `read_wiki_structure` את ההודעה `Repository not found`.
שדה השגיאה החיצוני של ה־span היה **null**: הקריאה עצמה חזרה, אך התוכן דיווח שאין ויקי זמין.
זו דוגמה לכך ש־Trace ירוק אינו מבטיח שהתוכן הצליח או שנמצאו עובדות.
באותו סבב נשלחה גם שאילתת Tavily על שם המאגר המלא. היא החזירה תוצאות חיפוש שאינן
מאמתות את המאגר, ולא הוכיחה שהוא קיים או שהוא בהכרח פרטי.
אחר כך המודל סיים בהודעת אי־יכולת לבדוק את המאגר, בלי להמציא רישיון, גרסה או רכיבי קוד.
לא התבקשה גישה פרטית ולא הוחלף המאגר במאגר אחר.
סך הטוקנים: **8,155**; עלות: **$0.000691615**; משך: 6.465715 שניות.

הערת בדיקה: הבודק המקורי סימן `format_passed=False` משום שדרש כותרת verdict גם להודעת
אי־זמינות. זו מגבלה של הבודק, ולא הוכחה שהסוכן המציא סקירה. הפלט המקורי נשמר.
בקוד המקור תוקנה הגדרת המקרה להודעת אי־זמינות שאינה סקירה מלאה.

## D. שיפור המבוסס על מה שנמצא בתוך Trace

ב־Trace A נמצאו שתי קריאות `tavily_search` ב־13:31:40.465874 וב־13:31:40.466435,
שבהן השאילתה הייתה רק `site:` עם כתובת advisory. הכלי החזיר
`Query cannot consist only of site: operators. Please provide search terms.`
גם כאן שדה שגיאת ה־span היה null. התשובה הסופית לא חשפה את שתי הקריאות הפסולות;
התצפית מבוססת על Inputs/Outputs של הכלי בתוך העקבה.

לפני: מדיניות v1 דרשה אימות מקורות, אך לא הסבירה את מגבלת שאילתת `site:`.
אחרי: נוספה הוראה מדויקת:

> Never send tavily_search a query consisting only of site: operators or an exact URL.
> Include meaningful search terms. When you already have an exact source URL, use tavily_extract instead.

אותה בקשת סקירה הורצה מחדש ב־thread חדש, עם `prompt_revision=v2-search-correctness`.
[עקבת ההרצה לאחר השיפור]({links['full_review_v2']}) · Run `{by['full_review_v2']['root_id']}`.

| מדד נצפה | לפני | אחרי |
|---|---:|---:|
| שאילתות site בלבד שנדחו | {by['full_review']['invalid_site_queries']} | {by['full_review_v2']['invalid_site_queries']} |
| קריאות כלים | {by['full_review']['tool_count']} | {by['full_review_v2']['tool_count']} |
| טוקנים מדווחים | {by['full_review']['total_tokens']:,} | {by['full_review_v2']['total_tokens']:,} |
| עלות מודל בדולרים | {by['full_review']['total_cost']} | {by['full_review_v2']['total_cost']} |
| משך root בשניות | 47.351793 | 29.275094 |

בהרצה החוזרת לא נמצאה שגיאת שאילתת site בלבד, והתשובה הייתה 145 מילים.
זהו ניסוי לפני/אחרי אחד: התוצאה תומכת בתיקון השאילתה שנצפה, אך אינה מוכיחה שיפור קבוע
בעלות, בזמן או בדיוק. ההמלצה השתנתה מ־Try first ל־Adopt בעקבות ראיות אבטחה שנאספו אחרת;
שינוי verdict כשלעצמו אינו מדד הצלחה של תיקון השאילתה.

## תוצאות שאר המקרים

לכל מקרה thread חדש; רק שאלת ההמשך חולקת thread עם הסקירה.
שם בלבד: נבחר במפורש `encode/httpx`; הרישיון הוביל ל־Avoid, 108 מילים.
רישיון אסור: `django/django` הוביל ל־Avoid בגלל BSD-3-Clause, 98 מילים.
שאלה לא קשורה: בקשת פיצה נדחתה ב־17 מילים וללא קריאות כלים.
הסקירה המקורית: 153 מילים; שאלת ההמשך: 122; הודעת אי־זמינות: 51.
הפלטים המלאים, ציור הגרף ורשימות הכלים נמצאים במחברת המורצת.
""")
(root/'traces.md').write_text('\n'.join(parts),encoding='utf-8')
print('Report written from seven recorded run summaries.')
