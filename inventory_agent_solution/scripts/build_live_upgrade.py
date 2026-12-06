"""Package the authorized Colab upgrade without secrets or virtual environments."""
from pathlib import Path
import json
import zipfile

ROOT=Path(__file__).resolve().parents[1]
files={}
for p in ROOT.rglob('*'):
    if p.name in {'lesson7_upgrade.py','lesson7_runtime.zip'}: continue
    if not p.is_file() or any(part in {'.venv','__pycache__','.pytest_cache','.git'} for part in p.relative_to(ROOT).parts): continue
    if p.suffix in {'.py','.sql','.txt','.json','.ini'} and not p.name.startswith('.env'):
        files[p.relative_to(ROOT).as_posix()]=p.read_text(encoding='utf-8')
payload=json.dumps(files,ensure_ascii=False)
script='''# Authorized lesson 7 upgrade. Credentials remain in the existing Colab environment.
import json, os, sys
from pathlib import Path
import psycopg
FILES = json.loads(PAYLOAD)
ROOT = Path('/content/inventory_lesson7')
for name, content in FILES.items():
    path=ROOT/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(content,encoding='utf-8')
if 'DEMO' in globals(): DEMO.close()
if 'SESSION' in globals(): SESSION.close()
with psycopg.connect(os.environ['SUPABASE_DB_URI'],autocommit=True) as connection:
    probes={
      '005': "select exists(select from information_schema.columns where table_schema='inventory' and table_name='sales_history' and column_name='unmet_qty')",
      '006': "select exists(select from information_schema.columns where table_schema='inventory' and table_name='demo_state' and column_name='message_seed')",
      '007': "select to_regprocedure('public.inventory_cancel_order(uuid,text)') is not null"}
    for name in sorted(n for n in FILES if n.startswith('supabase/migrations/00') and n.endswith('.sql') and Path(n).name[:3] in probes):
        if connection.execute(probes[Path(name).name[:3]]).fetchone()[0]:
            print(Path(name).name, 'already applied')
        else:
            with connection.transaction(): connection.execute(FILES[name])
            print(Path(name).name, 'applied')
sys.path.insert(0,str(ROOT))
for name in ('inventory_tools','inventory_agent','inventory_ui','scenario_checks','scripts.live_acceptance'): sys.modules.pop(name,None)
from inventory_tools import InventoryService
from inventory_agent import open_agent, new_thread_id, run_turn, validate_model
from inventory_ui import build_inventory_ui
from contextlib import ExitStack
from scripts.live_acceptance import run_live_checks
LIVE_CHECKS=run_live_checks()
print(json.dumps(LIVE_CHECKS,ensure_ascii=False))
service=InventoryService.from_env()
SESSION=ExitStack()
graph=SESSION.enter_context(open_agent(service,model=model))
print('Updated graph ready: 14 tools. Reset and clock remain manager-only.')
'''.replace('PAYLOAD',repr(payload),1)
(ROOT/'lesson7_upgrade.py').write_text(script,encoding='utf-8')
with zipfile.ZipFile(ROOT/'lesson7_runtime.zip','w',zipfile.ZIP_DEFLATED) as archive:
    for name,content in files.items(): archive.writestr(name,content)
    archive.writestr('lesson7_upgrade.py',script)
print('Built lesson7_upgrade.py and lesson7_runtime.zip without credentials.')
