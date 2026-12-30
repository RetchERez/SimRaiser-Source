"""Native Mesen graph, bridge, lifecycle, ownership and Save transaction checks."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
CASES=('connected','disconnected','bridge_h_good','bridge_h_bad','bridge_v_good','bridge_v_bad',
       'break','break_behind','break_door','house_removed','retired','slot_reused','picker','pool_full','capture','palace','save_walk')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('rom','state','sram'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--prefix',required=True)
    p.add_argument('--cases',nargs='+',choices=CASES,default=list(CASES))
    a=p.parse_args()
    report={'rom_sha256':hashlib.sha256(a.rom.read_bytes()).hexdigest(),'runs':{},
      'method':'Explicit semantic graph/native house/vacancy/credits/clock fixtures; native enqueue/person VM/commit/Save execute normally. Unrelated monsters suppressed. No CPU injection. Visual proof is in separate controller-built-road test.',
      'state_sha256':hashlib.sha256(a.state.read_bytes()).hexdigest()}
    target=ROOT/'playtest'/(a.prefix+'_cases.json')

    def run(case):
        name=a.prefix+'_'+case
        env={**os.environ,'SETTLEMENT_CASE':case,'SIM_HEALTH_SCRIPT':str(ROOT/'tools/settlement_cases.lua')}
        inputs=''
        frames='900'
        if case=='palace':inputs='210:b,330:up,420:right,480:b'
        if case=='save_walk':
            frames='2300'
            inputs='210:b,360:down,420:down,480:down,540:down,600:down,660:right,720:b,1050:b,1350:b,1830:b'
        result=subprocess.run([sys.executable,str(ROOT/'tools/settlement_probe_runner.py'),name,
          '--rom',str(a.rom.resolve()),'--sram',str(a.sram.resolve()),'--resume',str(a.state.resolve()),
          '--frames',frames,'--inputs',inputs,'--ai-scenarios','--timeout','300'],cwd=ROOT,env=env,capture_output=True,text=True,timeout=320)
        out=ROOT/'playtest'/name
        if result.returncode:raise RuntimeError(name+'\n'+result.stdout[-2000:]+result.stderr[-2000:])
        row=json.loads((out/'settlement-cases.json').read_text())
        checks={k:row[k]==0 for k in ('protected_actor_writes','input_writes','foreign_script_writes')}
        checks['script_canary']=row['script_canary']
        if case in ('connected','bridge_h_good','bridge_v_good','picker','capture'):
            checks['walk_then_admit']=row['native_person_seen']and row['positions']>=4 and row['occupancy']==0 and row['population']==6 and row['souls']==4 and row['phase']==0
            checks['native_growth_sound']=row['audio_requests']==1 and row['audio_forwards']==1
            if case=='capture':checks['capture_collision_fixture_exercised']=row['fixture_applied']
        elif case in ('disconnected','bridge_h_bad','bridge_v_bad','pool_full'):
            checks['wait_without_actor_or_debit']=not row['native_person_seen']and row['occupancy']==1 and row['population']==2 and row['souls']==8 and row['phase']==0
        else:
            checks['cancel_without_admission_or_debit']=row['native_person_seen']and row['phase']==0 and row['occupancy']==1 and row['population']==2 and row['souls']==8
            if case=='slot_reused':checks['foreign_owner_retained']=row['slot_class']==12 and row['slot_status']&0xc000==0
            if case=='palace':checks['native_palace_transition']=row['map']==7 and bool(row['slot_status']&0x8000)
        if case not in ('connected','bridge_h_good','bridge_v_good','picker','capture'):
            checks['no_growth_sound_on_wait_or_cancel']=row['audio_requests']==0 and row['audio_forwards']==0
        if case=='save_walk':
            save=(out/'sram.bin').read_bytes()
            checks['native_save_vacancy_committed']=save[0x2800]==1 and save[0x2bf0:0x2bf2]==b'OH'
            checks['owned_walker_retired']=bool(row['slot_status']&0x8000)
        row['checks']=checks;row['passed']=all(checks.values());row['output']=str(out)
        return case,row

    with ThreadPoolExecutor(max_workers=2)as pool:
        for future in as_completed([pool.submit(run,c)for c in a.cases]):
            case,row=future.result();report['runs'][case]=row
            print(case,'PASS'if row['passed']else'FAIL', '' if row['passed']else row,flush=True)
            target.write_text(json.dumps(report,indent=2)+'\n')
    report['passed']=all(row['passed']for row in report['runs'].values())
    target.write_text(json.dumps(report,indent=2)+'\n')
    assert report['passed'],target


if __name__=='__main__':main()
