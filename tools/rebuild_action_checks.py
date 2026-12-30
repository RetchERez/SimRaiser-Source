"""Twelve native action-entry/control checks with explicit eligibility fixtures."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
for name in ('rom','state','sram'):p.add_argument('--'+name,required=True,type=Path)
p.add_argument('--prefix',default='final_action')
a=p.parse_args()
assert not (ROOT/'playtest'/(a.prefix+'_report.json')).exists()
def run(case):
    town,act=case;name=f'{a.prefix}_town{town}_act{act}'
    env={**os.environ,'CTEST_ACTION_TOWN':str(town),'CTEST_ACTION_ACT':str(act)}
    cmd=[sys.executable,'-B','tools/campaign_audit_runner.py',name,'--rom',str(a.rom.resolve()),
         '--resume',str(a.state.resolve()),'--sram',str(a.sram.resolve()),'--script','tools/ctest_action_entry.lua']
    r=subprocess.run(cmd,cwd=ROOT,env=env,capture_output=True,text=True)
    folder=ROOT/'playtest'/name
    (ROOT/'playtest'/(name+'_runner.txt')).write_text(r.stdout+r.stderr,encoding='utf-8')
    summary=dict(line.split('=',1) for line in (folder/'summary.txt').read_text().splitlines()) if (folder/'summary.txt').exists() else {}
    manifest=json.loads((folder/'run.json').read_text()) if (folder/'run.json').exists() else {}
    passed=r.returncode==0 and manifest.get('completed') and summary.get('pass')=='true'
    print(name,'PASS' if passed else 'FAIL',flush=True)
    return {'town':town,'act':act,'passed':bool(passed),'summary':summary,'manifest':manifest}
with ThreadPoolExecutor(max_workers=2) as pool:
    results=[f.result() for f in as_completed([pool.submit(run,(town,act)) for town in range(6) for act in (1,2)])]
report={'rom_sha256':hashlib.sha256(a.rom.read_bytes()).hexdigest(),
        'method':'Synthetic world-town selection, level and Act eligibility, then native Fight menu/confirmation/load and controller movement, jump, sword, pause/resume. No CPU or in-stage RAM/health changes. These are control smoke tests, not stage/boss clears.',
        'results':results,'passed':all(row['passed'] for row in results),'cases':12}
(ROOT/'playtest'/(a.prefix+'_report.json')).write_text(json.dumps(report,indent=2))
assert report['passed'],[(r['town'],r['act']) for r in results if not r['passed']]
