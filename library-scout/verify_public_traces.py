"""Verify public trace links without credentials; print metadata only."""
import json
from pathlib import Path
from urllib.request import urlopen

shares = {
    'full_review':'a8a3b7e1-c638-47d6-a0cc-d0e578e74061',
    'follow_up':'0e3f5393-8783-4602-9bd9-b3b6b305678c',
    'missing_repo':'14082ca6-307d-4a23-8798-5fbf49eaf49a',
    'full_review_v2':'73678dee-fb8e-4db9-a3b0-7c32a84802c1',
}
root=Path(__file__).resolve().parent
private=root/'private_evidence'
private.mkdir(exist_ok=True)
for case,token in shares.items():
    with urlopen(f'https://api.smith.langchain.com/public/{token}/run',timeout=30) as response:
        value=json.load(response)
    (private/f'{case}.json').write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')
    print(case, value['id'], value.get('total_tokens'), value.get('total_cost'), value.get('error'),value.get('start_time'),value.get('end_time'))
