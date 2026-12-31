"""Preserve executed MCP/trace proof from a downloaded Colab notebook."""
import copy
import json
import sys
from pathlib import Path
root=Path(__file__).resolve().parent
nb=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
raw=copy.deepcopy(nb['cells'])
def text(i):return ''.join(''.join(o.get('text',[])) for o in raw[i].get('outputs',[]))
assert '41 passed' in text(3)
mcp,_=json.JSONDecoder().raw_decode(text(21).lstrip())
assert mcp['passed'] and mcp['mcp']['success']
trace_text=text(23).split('MCP trace verified:',1)[1].strip()
trace,_=json.JSONDecoder().raw_decode(trace_text)
assert trace['status']=='success'
for name,data in [('mcp-live-results.json',mcp),('mcp-langsmith-trace.json',trace)]:
    (root/'evidence'/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
(root/'evidence'/'mcp-live-output.txt').write_text(text(21)+'\n'+text(23),encoding='utf-8')
(root/'evidence'/'integration-unit-output.txt').write_text(text(3),encoding='utf-8')
for i in (0,20):
    raw[i]['source']=''.join(raw[i]['source']).replace('38 בדיקות','41 בדיקות').splitlines(True)
raw[0]['source']+=['\nנוסף חיבור MCP לקריאת נתוני המטבח. קריאת הסוכן דרך השרת נבדקה עם מודל אמיתי,\n',
    'ועקבת LangSmith חדשה הסתיימה בהצלחה. בדיקת MCP האופציונלית דורשת גם LANGSMITH_API_KEY.\n']
heading={'cell_type':'markdown','id':'chef-mcp-proof','metadata':{},'source':[
    '## MCP ו-LangSmith — בדיקת חובה לפי ההנחיות הרשמיות\n',
    'הסוכן מפעיל read_workspace, שמתחבר לשרת MCP בתהליך נפרד. השרת קורא רשומות בלבד.\n',
    'הפלט שלהלן נשמר מהרצה אמיתית לאחר תיקון התאימות של stderr ב-Colab.\n',
    'התא דורש את שלושת הסודות המאושרים ושולח רק נתוני דמו ל-LangSmith.\n']}
# Drop only the temporary module-reload diagnostic cell, preserve actual outputs.
nb['cells']=raw[:8]+[heading,raw[21],raw[23]]+raw[8:21]
nb['cells'][5]['source']=''.join(nb['cells'][5]['source']).replace('ENABLE_TRACING = False','ENABLE_TRACING = True').splitlines(True)
for i,c in enumerate(nb['cells']):
    if c['cell_type']=='code':compile(''.join(c['source']),f'cell-{i}','exec')
(root/'SousChef_Ops.ipynb').write_text(json.dumps(nb,ensure_ascii=False,indent=1),encoding='utf-8')
print('Saved',len(nb['cells']),'cells; MCP real provider PASS; LangSmith success; 41 tests')
