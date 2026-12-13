"""Check the executed artifact without rebuilding it."""
import ast
import re
from pathlib import Path
import nbformat
root=Path(__file__).resolve().parent
nb=nbformat.read(root/'library_scout.ipynb',as_version=4)
nbformat.validate(nb)
outputs=[]
images=0
executed=0
for i,c in enumerate(nb.cells):
    if c.cell_type!='code':continue
    source=c.source
    if not source.startswith('%'):
        compile(source,f'cell-{i}','exec',flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    executed+=c.execution_count is not None
    for o in c.outputs:
        assert o.output_type!='error',f'Error in cell {i}'
        outputs.append(o.get('text',''))
        images+='image/png' in o.get('data',{})
text='\n'.join(outputs)
assert images>=1,'Missing graph image'
assert 'encrypted_content' not in text
assert not re.search(r'(?:sk-(?:proj-|svcacct-)?|tvly-|lsv2_(?:pt|sk)_)[A-Za-z0-9_-]{20,}',text)
assert not re.search(r'https://mcp\.tavily\.com/[^\s]*tavilyApiKey=[^\s"\']+',text)
assert 'Query cannot consist only of site:' in text,'Original trace evidence missing'
assert 'v2-search-correctness' in text
assert 'PUBLIC SHARES' in text
print(f'Validated {len(nb.cells)} cells, {executed} executed code cells, {images} graph image(s).')
print('No output errors, encrypted reasoning blocks, credential-shaped values or authenticated Tavily URLs.')
