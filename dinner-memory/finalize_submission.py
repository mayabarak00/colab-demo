"""Assemble the final notebook from authentic Colab outputs; no generated answers."""
import base64, copy, json, re
from pathlib import Path
ROOT=Path(__file__).parent
raw=json.loads((ROOT/'private'/'colab-final-raw.ipynb').read_text(encoding='utf-8'))
by_id={c['id']:c for c in raw['cells']}
def stream(cell):
    return ''.join(''.join(o.get('text',[])) for o in cell.get('outputs',[]))
phase1=stream(by_id['dinner-11']); phase2=stream(by_id['dinner-27'])
assert re.findall(r'=== (T\d) LIVE MODEL',phase1)==['T1','T2','T3','T4','T5']
assert re.findall(r'=== (T\d) LIVE MODEL',phase2)==['T6','T7','T8']
assert (phase1+phase2).count('CHECK: PASS')==8
assert 'PASS: new Python process; identical memories reloaded from PostgresStore.' in stream(by_id['dinner-25'])
assert 'Reported tests: 8' in stream(by_id['dinner-33'])
evidence=ROOT/'evidence'; evidence.mkdir(exist_ok=True)
last=''.join(by_id['dinner-34']['source'])
shot=re.search(r'data:image/jpeg;base64,([A-Za-z0-9+/=]+)',last)
assert shot, 'Actual browser screenshot missing'
(evidence/'supabase-store-after-t8.jpg').write_bytes(base64.b64decode(shot.group(1)))

keep=[0,1,2,3,4,5,6,7,8,9,10,11,24,25,26,27,32,33,34]
final=copy.deepcopy(raw)
final['cells']=[copy.deepcopy(by_id[f'dinner-{i:02d}']) for i in keep]
intro='''# What's for Dinner? — long-term memory and tools
**Maya Barak | AI Agents homework**

## Verified submission
All eight required scenarios passed with the real OpenAI model, PostgresStore and PostgresSaver on Supabase. A real Colab Python-session restart was performed between T5 and T6; the restart check confirmed a new process and identical memories reloaded from Postgres. Nine offline tests also pass. The screenshot after T8 and a six-sentence reflection are included below.

The final notebook combines T1–T5 in one cell and T6–T8 in another, while each test still starts a new conversation with its own thread ID. This prevents accidental skipping when running cells individually. The outputs below are copied unchanged from the actual Colab execution; superseded individual trial cells have been removed. Execution counts reset across the real restart.

## Run from a fresh Colab session
1. Enable this notebook's access to `OPENAI_API_KEY` and `SUPABASE_DB_URI` in Colab Secrets. The Supabase project must be active; use its Session pooler URI. Never paste credentials into code.
2. Run A1–A4, then **Phase 1 (T1–T5)**. It clears only the two synthetic families' homework Store namespaces and uses fresh thread IDs.
3. Choose **Runtime → Restart session**. Rerun A1–A4 only; **do not rerun Phase 1**.
4. Run **Restart verification**, **Phase 2 (T6–T8)**, then **Test report**. Do not use Run all across the restart boundary.

No RAG, documents, embeddings or semantic search are used. Recipe data is filtered in Python, not pasted into the model prompt. Only confirmed dinners are stored as eaten.
'''
final['cells'][0]['source']=intro.splitlines(True)
for c in final['cells']:
    if c['id']=='dinner-01': c['source']=('## Memory design\n\n'+(ROOT/'memory-design.md').read_text(encoding='utf-8')).splitlines(True)
    if c['id']=='dinner-10': c['source']=['## Phase 1 · T1–T5 in order\n','Each scenario has a new conversation, followed by the actual Store snapshot and a check. Run this only before the restart.\n']
    if c['id']=='dinner-24': c['source']=['## Restart verification\n','After restarting Python, rerun A1–A4, then this cell. It verifies a new Python process and the same Store contents as before the restart.\n']
    if c['id']=='dinner-26': c['source']=['## Phase 2 · T6–T8 after the restart\n','This continues the same ordered test run without clearing the Store; T8 uses family Dan.\n']
    if c['id']=='dinner-32': c['source']=['## Test report\n','All eight statuses below are from the actual Postgres-backed run.\n']
    if c['cell_type']=='code': assert not any(o.get('output_type')=='error' for o in c.get('outputs',[])), f"Error retained in {c['id']}"
final['metadata']['colab']['name']='dinner-memory.ipynb'
(ROOT/'dinner-memory.ipynb').write_text(json.dumps(final,ensure_ascii=False,indent=1),encoding='utf-8')

reports=[]; current=None
for line in (phase1+'\n'+phase2).splitlines():
    found=re.match(r'=== (T\d) LIVE MODEL',line)
    if found:
        current={'test':found.group(1),'answer':'','store':[],'status':'pending'}; reports.append(current)
    elif current and line.strip().startswith('->'): current['answer']=line.strip()[2:].strip()
    elif current and line.startswith('{"namespace":'): current['store'].append(json.loads(line))
    elif current and line.startswith('CHECK: '): current['status']=line.split(': ',1)[1]
assert len(reports)==8 and all(r['status']=='PASS' and r['answer'] for r in reports)
# The final phase-1 evidence snapshot is printed a second time after T5. Keep the
# test snapshot exact by deduplicating only identical rows, preserving order.
for report in reports:
    unique=[]
    for row in report['store']:
        if row not in unique: unique.append(row)
    report['store']=unique
(evidence/'test-results.json').write_text(json.dumps({'provider':'OpenAI','storage':'PostgresStore + PostgresSaver (Supabase)','restart_verified':True,'reports':reports},ensure_ascii=False,indent=2),encoding='utf-8')
(evidence/'postgres-run-output.txt').write_text(phase1+'\n'+stream(by_id['dinner-25'])+'\n'+phase2+'\n'+stream(by_id['dinner-33']),encoding='utf-8')
for o in by_id['dinner-09'].get('outputs',[]):
    data=o.get('data',{})
    if 'image/png' in data:
        (evidence/'graph.png').write_bytes(base64.b64decode(''.join(data['image/png'])))
print('Final notebook:',len(final['cells']),'cells; authentic 8/8 PASS, restart evidence and screenshot preserved.')
