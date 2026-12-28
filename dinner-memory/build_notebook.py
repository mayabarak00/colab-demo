"""Rebuild the self-contained submission notebook; does not invent execution output."""
import json
from pathlib import Path
ROOT=Path(__file__).parent
cells=[]
def md(s): cells.append({'cell_type':'markdown','metadata':{},'source':s.splitlines(True)})
def code(s): cells.append({'cell_type':'code','execution_count':None,'metadata':{},'outputs':[],'source':s.splitlines(True)})
md('''# What's for Dinner? — long-term memory and tools
**Maya Barak | AI Agents homework**

A LangGraph dinner helper with family-isolated PostgresStore memory and PostgresSaver conversations. No RAG, no embeddings, no semantic search. The provided recipe list is filtered in Python; only confirmed dinners count toward the seven-day exclusion.

**Evidence status:** nine offline tests pass. All eight scenarios also passed with the real OpenAI model in a separate InMemoryStore preflight after two fixes (see evidence/live-model-preflight.ipynb). The required Supabase test cells below remain unexecuted: the stored connection returns a tenant-identification error. These empty cells are not completed persistence evidence.

## How to run
1. In Colab Secrets, configure `OPENAI_API_KEY` and `SUPABASE_DB_URI` (Session pooler URI). Grant this notebook access yourself; never put values into code.
2. Run **A1–A4**, then **B0–B6** in order. B0 clears only the synthetic homework families `rina` and `dan` in `dinner_homework`.
3. Use **Runtime → Restart session** after B6. Run **A1–A4 again**, skip B0–B6, then run **C0–C3**. C0 checks that the Python process really changed and the Store matches the pre-restart snapshot.
4. Open the `dinner_homework.store` table in Supabase after T8, take a screenshot showing only the synthetic memory rows, and attach it to the final cell. Save the executed notebook including outputs and update reflection.md based on actual observations.
''')
md('## Memory design\n\n'+(ROOT/'memory-design.md').read_text(encoding='utf-8'))
md('## A1 · Install dependencies')
code('%pip install -q "langgraph>=1.0,<2" "langchain>=1.0,<2" "langchain-openai>=1.0,<2" "langgraph-checkpoint-postgres>=3.0,<4" "psycopg[binary,pool]>=3.2,<4" psutil\n')
md('## A2 · Materialize the reviewed code and original recipe data\nThe notebook embeds the same public files as the repository and needs no private download link. No secrets are embedded.')
files={n:(ROOT/n).read_text(encoding='utf-8') for n in ['dinner_agent.py','colab_setup.py','test_cases.py','recipes.json']}
code('from pathlib import Path\nimport json, importlib\nBUNDLE = '+repr(files)+'\nfor name, text in BUNDLE.items():\n    Path(name).write_text(text, encoding="utf-8")\nprint("Prepared code and 12 original recipes. No credentials written.")\n')
md('## A3 · Connect to Supabase using Colab Secrets\nDo not print the pool, connection string or environment. The schema is separate from other homework.')
code('import colab_setup\nimportlib.reload(colab_setup)\npool, store, checkpointer = colab_setup.connect_colab()\n')
md('## A4 · Build graph, trusted-context helpers and graph drawing')
code('''import dinner_agent
importlib.reload(dinner_agent)
from dinner_agent import build_graph
from test_cases import CASES, check_case
from datetime import date
from uuid import uuid4
import os, psutil
graph = build_graph(store, checkpointer)

def ask(text, thread_id, family_id, today):
    return dinner_agent.ask(graph, text, thread_id, family_id, today)

def show_store(family_id):
    return dinner_agent.show_store(store, family_id)

def clear_store(family_id):
    return dinner_agent.clear_store(store, family_id)

def run_case(number, run_id):
    case = CASES[number-1]
    print('===', case['id'], 'LIVE MODEL + POSTGRES ===')
    result = ask(case['text'], f"{run_id}-{case['id']}", case['family'], date.fromisoformat(case['today']))
    snapshot = show_store(case['family'])
    try:
        status = check_case(case, result, snapshot)
    except AssertionError as error:
        status = 'FAIL: ' + str(error)
    report = {'test': case['id'], 'status': status, 'answer': result['messages'][-1].content, 'store': snapshot}
    path = Path('live-test-report.json')
    reports = json.loads(path.read_text()) if path.exists() else []
    reports.append(report)
    path.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding='utf-8')
    print('CHECK:', status)
    return report

print(graph.get_graph().draw_mermaid())
try:
    from IPython.display import Image, display
    display(Image(graph.get_graph().draw_mermaid_png()))
except Exception:
    print('Image rendering unavailable; Mermaid graph text is shown above. No secret was sent to the renderer.')
''')
md('## B0 · Begin an isolated test run\n**Run this only before T1, not after restarting.** This deliberately deletes only the synthetic Rina/Dan Store memories for this homework. Old conversations remain; every test uses a unique run/thread ID.')
code('''clear_store('rina')
clear_store('dan')
RUN_ID = uuid4().hex
Path('live-test-report.json').write_text('[]')
Path('dinner-run.json').write_text(json.dumps({'run_id': RUN_ID, 'process_started': psutil.Process().create_time()}))
print('Empty homework stores verified:', not show_store('rina'), not show_store('dan'))
''')
for i in range(1,6):
    md(f'## B{i} · T{i} — new conversation\nThe answer and the actual family Store are printed together; CHECK does not replace manual review.')
    code(f'report_T{i} = run_case({i}, RUN_ID)\n')
md('## B6 · Save the pre-restart memory evidence\nAfter this cell, choose **Runtime → Restart session**. Run A1–A4 again, then C0. Do not run B0 again.')
code('''marker = json.loads(Path('dinner-run.json').read_text())
marker['rina_before_restart'] = show_store('rina')
Path('dinner-run.json').write_text(json.dumps(marker, ensure_ascii=False))
print('T1–T5 finished. Restart the runtime now. Do not clear the Store.')
''')
md('## C0 · Verify the real restart and durable Store\nThis fails if you merely rebuild the graph inside the same Python process, or if any memory was lost.')
code('''marker = json.loads(Path('dinner-run.json').read_text())
assert psutil.Process().create_time() != marker['process_started'], 'Restart the runtime first; rebuilding a graph is not a restart.'
before = sorted(marker['rina_before_restart'], key=lambda row: (row['namespace'], row['key']))
after = sorted(show_store('rina'), key=lambda row: (row['namespace'], row['key']))
assert before == after, 'The Store changed or did not survive the restart. Diagnose before continuing.'
RUN_ID = marker['run_id']
print('PASS: new Python process; identical memories reloaded from PostgresStore.')
''')
for i in range(6,9):
    md(f'## C{i-5} · T{i} — new conversation'+(' · family Dan' if i==8 else ''))
    code(f'report_T{i} = run_case({i}, RUN_ID)\n')
md('## D · Actual test report and Supabase evidence\nThe following output is generated from the real run. Do not replace failed cases with expected answers. If a test fails, inspect the interpretation, memory tool messages and Store to classify the failure as saving, reading or using memory.')
code('''reports = json.loads(Path('live-test-report.json').read_text())
for report in reports:
    print(report['test'], report['status'])
print('Reported tests:', len(reports))
assert [r['test'] for r in reports] == [f'T{i}' for i in range(1,9)], 'Run the eight tests exactly once, in order.'
''')
md('''### Required screenshot after T8
**Not captured yet.** In Supabase Table Editor select schema `dinner_homework`, table `store`. Show the synthetic Rina constraints/dinners and the absence of Dan memories. Exclude connection strings, API keys and unrelated tables. Insert the actual screenshot here before submission.

### Reflection (4–6 sentences)
The first live-model preflight failure was T2: memory was saved, but the request was routed as update-only. The model also saved a broad quote in Tom's fact containing Adam's obsolete allergy. Both issues were corrected; all eight real-model preflight cases and nine local tests now pass. This was in-memory validation only. See reflection.md and the authentic preflight notebook; the actual Supabase run and restart remain pending, and no persistence claim is made here.
''')
nb={'cells':cells,'metadata':{'colab':{'name':'dinner-memory.ipynb','provenance':[]},'kernelspec':{'display_name':'Python 3','name':'python3'},'language_info':{'name':'python','version':'3.12'}},'nbformat':4,'nbformat_minor':5}
for i,c in enumerate(cells): c['id']=f'dinner-{i:02d}'
(ROOT/'dinner-memory.ipynb').write_text(json.dumps(nb,ensure_ascii=False,indent=1),encoding='utf-8')
print('Notebook built:',len(cells),'cells; no fabricated outputs.')
