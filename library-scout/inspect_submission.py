"""Extract recorded notebook evidence, never generate model answers."""
import json
from pathlib import Path
import nbformat

root = Path(__file__).resolve().parent
nb = nbformat.read(root / 'library_scout.ipynb', as_version=4)
nbformat.validate(nb)
print('cells', len(nb.cells))
text = ''.join(o.get('text', '') for c in nb.cells if c.cell_type == 'code' for o in c.outputs)
rows = []
for line in text.splitlines():
    try:
        value = json.loads(line)
    except (ValueError, TypeError):
        continue
    if isinstance(value, dict) and 'invalid_site_queries' in value:
        rows.append(value)
print([(r['case'], r['total_tokens'], r['total_cost'], r['invalid_site_queries']) for r in rows])
(root / 'trace-summary.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
for r in rows:
    print(r['case'], r['root_id'], r['slowest_leaf'], 'history', r['first_model_input_contains_original_review'], r['first_model_input_contains_current_followup'])
print('Errors:', [(i, o.get('ename')) for i,c in enumerate(nb.cells) if c.cell_type=='code' for o in c.outputs if o.output_type=='error'])
print('Encrypted content printed:', 'encrypted_content' in text)
