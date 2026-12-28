"""Copy authentic Colab output into clearly scoped evidence; never synthesize test answers."""
import json, re
from pathlib import Path
ROOT=Path(__file__).parent
original=json.loads((ROOT/'private'/'colab-preflight-original.ipynb').read_text(encoding='utf-8'))
cell=next(c for c in original['cells'] if c['id']=='dinner-07')
text=''.join(''.join(o.get('text',[])) for o in cell['outputs'])
assert 'LIVE MODEL PREFLIGHT AFTER FIX:' in text
assert all(f'T{i} PASS' in text for i in range(1,9))
assert not re.search(r'sk-[A-Za-z0-9_-]{20,}|postgres(?:ql)?://',text)
out=ROOT/'evidence';out.mkdir(exist_ok=True)
(out/'live-model-preflight-after-fix.txt').write_text(text,encoding='utf-8')
heading='''# Authentic live-model preflight — InMemoryStore only

This is a recorded Colab execution with the real OpenAI model after the mixed-request and narrow-evidence fixes. The code and outputs below were copied from the working Drive notebook, not generated from expected answers. The recorded patch cell depends on the setup and first-run artifacts of that session; it is preserved for evidence, not intended as a standalone runner. Use the main dinner-memory.ipynb for the Supabase homework workflow.

**All eight cases passed here. This is not a PostgresStore/PostgresSaver execution, a runtime-restart proof or a substitute for the required Supabase screenshot.** The initial preflight had a T2 using/routing failure, and broad constraint evidence needed narrowing; see reflection.md. No credentials are contained in this record.
'''
nb={'cells':[{'cell_type':'markdown','id':'evidence-scope','metadata':{},'source':heading.splitlines(True)},cell],'metadata':original['metadata'],'nbformat':4,'nbformat_minor':5}
nb['metadata']['colab']={'name':'live-model-preflight.ipynb','provenance':[]}
(out/'live-model-preflight.ipynb').write_text(json.dumps(nb,ensure_ascii=False,indent=1),encoding='utf-8')
print('Preserved actual stream output; eight PASS markers; storage explicitly in-memory.')
