"""Run restored planner assertions with explicit fresh starter/VRAM inputs."""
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
p.add_argument('--rom',required=True,type=Path)
p.add_argument('--state',required=True,type=Path)
p.add_argument('--sram',required=True,type=Path)
p.add_argument('--prefix',default='final_planner')
a=p.parse_args()
env={**os.environ,'SIM_TEST_STATE':str(a.state.resolve()),'SIM_TEST_SRAM':str(a.sram.resolve())}
art=a.prefix+'_art'
subprocess.run([sys.executable,'-B','tools/test_health_runner.py',art,'--rom',str(a.rom.resolve()),
               '--resume',str(a.state.resolve()),'--sram',str(a.sram.resolve()),'--frames','90','--ai-scenarios'],
              cwd=ROOT,env={**env,'SIM_HEALTH_SCRIPT':str(ROOT/'tools/dump_road_art.lua')},check=True,stdout=subprocess.DEVNULL)
subprocess.run([sys.executable,'-B','tools/inspect_road_art.py','playtest/'+art],cwd=ROOT,check=True)
env['SIM_ROAD_PORTS']=str(ROOT/'playtest'/art/'native-road-ports.json')
housing_env=env.copy()
art_ram=(ROOT/'playtest'/art/'wram.bin').read_bytes()
housing_preparation=None
if int.from_bytes(art_ram[0x19efa:0x19efc],'little')<4:
    name=a.prefix+'_native_credits'
    subprocess.run([sys.executable,'-B','tools/test_health_runner.py',name,'--rom',str(a.rom.resolve()),
                    '--resume',str(a.state.resolve()),'--sram',str(a.sram.resolve()),
                    '--frames','3600','--timeout','300','--ai-scenarios'],cwd=ROOT,
                   env={**env,'SIM_HEALTH_SCRIPT':str(ROOT/'tools/health_observe.lua')},check=True,stdout=subprocess.DEVNULL)
    folder=ROOT/'playtest'/name
    ram=(folder/'wram.bin').read_bytes()
    credits=int.from_bytes(ram[0x19efa:0x19efc],'little')
    assert credits>=4,'Native Angel has not yet earned enough souls for the admission precondition'
    housing_env['SIM_TEST_STATE']=str(folder/'state.mst')
    housing_env['SIM_TEST_SRAM']=str(folder/'sram.bin')
    housing_preparation={'run':name,'returned_souls':credits,
                         'method':'3600 read-only idle frames; no population, clock, food, souls or HP writes/cheats.'}
scripts={
 'compact':'test_compact_hud.py','controls':'test_planner_polish.py',
 'preview':'test_preview_tools.py','feedback':'test_preview_feedback.py',
 'housing':'test_housing_growth.py','roads':'test_roads_controls.py',
}
def run(item):
    key,script=item
    cmd=[sys.executable,'-B','tools/'+script,a.prefix+'_'+key,str(a.rom.resolve())]
    if key=='roads':cmd.append(str(a.state.resolve()))
    r=subprocess.run(cmd,cwd=ROOT,env=housing_env if key=='housing' else env,capture_output=True,text=True)
    (ROOT/'playtest'/(a.prefix+'_'+key+'_process.txt')).write_text(r.stdout+r.stderr,encoding='utf-8')
    print(key,'PASS' if r.returncode==0 else 'FAIL',flush=True)
    return key,{'passed':r.returncode==0,'exit_code':r.returncode,'command':cmd}
with ThreadPoolExecutor(max_workers=3) as pool:
    results=dict(f.result() for f in as_completed([pool.submit(run,item) for item in scripts.items()]))
report={'rom_sha256':hashlib.sha256(a.rom.read_bytes()).hexdigest(),
        'state_sha256':hashlib.sha256(a.state.read_bytes()).hexdigest(),
        'sram_sha256':hashlib.sha256(a.sram.read_bytes()).hexdigest(),
        'method':'Fresh Mesen controller/explicit native-art and terrain fixtures; housing suppresses monsters only. No historical pass artifacts.',
        'housing_preparation':housing_preparation,'results':results,
        'passed':all(row['passed'] for row in results.values())}
(ROOT/'playtest'/(a.prefix+'_assertions.json')).write_text(json.dumps(report,indent=2))
assert all(row['passed'] for row in results.values()),results
