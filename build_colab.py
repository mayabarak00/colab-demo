"""Export a clean runnable copy without overwriting authentic executed evidence."""
import copy
import json
from pathlib import Path

root=Path(__file__).resolve().parent
original=json.loads((root/'SousChef_Ops.ipynb').read_text(encoding='utf-8'))
nb=copy.deepcopy(original)
# The main integrated workflow ends before the historical evidence appendix.
boundary=next((i for i,c in enumerate(nb['cells']) if '## נספח ראיות קודמות' in ''.join(c['source'])),len(nb['cells']))
nb['cells']=nb['cells'][:boundary]
nb['cells'][0]['source']=["# SousChef Ops — clean integration template\n",
    "Unexecuted copy. Run setup, tests, secrets, connection, integration checks and UI in order.\n",
    "Synthetic fixtures only. Model calls are paid. Chef approval creates an operational demo shift.\n"]
for cell in nb['cells']:
    cell['metadata']={}
    if cell['cell_type']=='code':
        cell['execution_count']=None
        cell['outputs']=[]
nb['metadata'].pop('widgets',None)
destination=root/'SousChef_Ops_clean.ipynb'
destination.write_text(json.dumps(nb,ensure_ascii=False,indent=1),encoding='utf-8')
print('Built unexecuted copy:',destination.name)
