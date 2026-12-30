"""Native six-town Observe People entry and controller planning integration."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
NAMES = ('fillmore', 'bloodpool', 'kasandora', 'aitos', 'marahna', 'northwall')
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rom', type=Path, required=True)
    p.add_argument('--state', type=Path, required=True)
    p.add_argument('--sram', type=Path, required=True)
    p.add_argument('--prefix', default='final_towns_native')
    p.add_argument('--town', type=int, choices=range(6))
    p.add_argument('--towns', nargs='+', type=int, choices=range(6))
    p.add_argument('--frames', type=int, default=18000)
    p.add_argument('--continue-town', action='store_true', help='Continue an already initialized native town state')
    p.add_argument('--native-level-stats', action='store_true', help='One-time level16 world eligibility stats: HP23/SP320; never ongoing healing')
    a = p.parse_args()
    inputs = {key: getattr(a,key).resolve() for key in ('rom','state','sram')}
    for path in inputs.values(): assert path.is_file(),path
    assert a.prefix.startswith('final_towns') and all(c.isalnum() or c in '_-' for c in a.prefix)
    report = {'method':'Synthetic world town/ActI eligibility/level/sky focus only; then native menu, SIM load, controller planning, unmodified Angel and native clock.',
              'inputs':{key:{'path':str(path),'sha256':sha(path)} for key,path in inputs.items()},
              'limits':['Seed derives from assisted ActI setup. This is not a naturally completed six-town campaign.',
                        'No population, structure, terrain, weather, food, growth credit, clock or CPU state is seeded after eligibility.',
                        'Lair seals, ActII unlocks and action-stage entry are outside this bounded integration run unless naturally reached.'],
              'runs':[]}
    report['level_stats_fixture']=a.native_level_stats
    def run(town):
        out=ROOT/'playtest'/(a.prefix+'_'+NAMES[town]);out.mkdir(exist_ok=False)
        runtime=out/'runtime';runtime.mkdir();exe=runtime/'Mesen.exe';os.link(ROOT/'tools/mesen/Mesen.exe',exe)
        (runtime/'settings.json').write_text(json.dumps({'Snes':{'Port1':{'Type':'SnesController'}},'Debug':{'ScriptWindow':{'AllowIoOsAccess':True,'AllowNetworkAccess':False,'ScriptTimeout':30}}}))
        (runtime/'Saves').mkdir();shutil.copyfile(inputs['sram'],runtime/'Saves'/(inputs['rom'].stem+'.srm'))
        script=(ROOT/'tools/probe.lua').read_text().replace('emu.setInput(state,0)','if campaignInput then state=campaignInput(state) end; emu.setInput(state,0)')
        (out/'probe.lua').write_text(script);shutil.copyfile(ROOT/'tools/rebuild_towns.lua',out/'towns.lua')
        nonce=str(uuid.uuid4());env={**os.environ,'SIM_OUT':out.as_posix(),'SIM_NONCE':nonce,'SIM_FRAMES':str(a.frames),'SIM_INPUTS':'','SIM_RESUME':inputs['state'].as_posix(),'SIM_FIXTURE':'','SIM_AI_SCENARIOS':'1','SIM_AI_SCRIPT':(out/'towns.lua').as_posix(),'SIM_ACTION_HP_CHEAT':'0','SIM_ACTION_BOT':'0','SIM_INTRO_BOT':'0','REBUILD_TOWN':str(town),'REBUILD_CONTINUE':'1'if a.continue_town else'0','REBUILD_LEVEL_STATS':'1'if a.native_level_stats else'0'}
        tick=time.monotonic();result=subprocess.run([str(exe),'--testRunner','--enableStdout','--timeout=95',str(inputs['rom']),str(out/'probe.lua')],cwd=runtime,env=env,capture_output=True,timeout=110,creationflags=subprocess.CREATE_NO_WINDOW)
        (out/'process.txt').write_bytes(result.stdout+result.stderr)
        completed=result.returncode==0 and (out/'complete.txt').exists() and (out/'complete.txt').read_text()==nonce
        row={'town':town,'name':NAMES[town],'output':str(out),'exit_code':result.returncode,'completed':completed,'seconds':round(time.monotonic()-tick,2),'script_sha256':sha(out/'towns.lua')}
        if(out/'integration.json').exists():
            row['observations']=json.loads((out/'integration.json').read_text())
            o=row['observations'];row['gameplay_pass']=completed and o['entered'] and o['initial_population']>=2 and o['house_seen'] and o['empty_seen'] and o['field_seen'] and o['growth_seen'] and o['hourglasses']>0
        (out/'run.json').write_text(json.dumps({**row,'inputs':report['inputs'],'method':report['method'],'limits':report['limits'],'level_stats_fixture':a.native_level_stats},indent=2))
        return row
    towns=a.towns if a.towns is not None else list(range(6))if a.town is None else[a.town]
    with ThreadPoolExecutor(max_workers=2)as pool:
        for f in as_completed([pool.submit(run,t)for t in towns]):
            row=f.result();report['runs'].append(row);print(json.dumps(row),flush=True)
            (ROOT/'playtest'/(a.prefix+'_report.json')).write_text(json.dumps(report,indent=2))
    report['runs'].sort(key=lambda r:r['town']);report['all_completed']=all(r['completed']for r in report['runs'])
    report['gameplay_pass']=all(r.get('gameplay_pass',False)for r in report['runs'])
    (ROOT/'playtest'/(a.prefix+'_report.json')).write_text(json.dumps(report,indent=2))
    return 0 if report['gameplay_pass']else 1

if __name__=='__main__':raise SystemExit(main())
