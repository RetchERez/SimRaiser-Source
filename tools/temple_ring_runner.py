"""All-six native entries and controller-only food-free visible arrivals."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]
NAMES=('fillmore','bloodpool','kasandora','aitos','marahna','northwall')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rom',type=Path,required=True)
    p.add_argument('--state',type=Path,required=True)
    p.add_argument('--sram',type=Path,required=True)
    p.add_argument('--prefix',required=True)
    p.add_argument('--towns',type=int,nargs='+',choices=range(6),default=list(range(6)))
    p.add_argument('--frames',type=int,default=20000)
    p.add_argument('--timeout',type=int,default=180)
    p.add_argument('--jobs',type=int,choices=(1,2,3),default=2)
    p.add_argument('--coherent-stats',action='store_true',help='Apply native level16HP23/SP320 once during world eligibility for every selected town')
    a=p.parse_args();inputs={k:getattr(a,k).resolve()for k in('rom','state','sram')}
    assert all(path.is_file()for path in inputs.values())
    assert a.prefix.startswith('settlement_towns')and all(c.isalnum()or c in '_-'for c in a.prefix)
    assert len(set(a.towns))==len(a.towns)
    reportpath=ROOT/'playtest'/(a.prefix+'_report.json');assert not reportpath.exists()
    identities={key:{'path':str(path),'sha256':sha(path)}for key,path in inputs.items()}
    report={'passed':False,'status':'running','expected_towns':a.towns,'inputs':identities,'runs':[],
            'method':'World selected town, ActI eligibility, level16 and skyfocus are seeded once atframe10. Then native Observe People entry, read-only BFS planning and actual controller road/house placement, natural Angel credits and clocks, native person VM, arrival commit and COP/APU cue execute normally. No food jobs.',
            'fixtures':{'all_towns_frame10':['7E0341 selectedtown','7E0291 level16','7F6B18+town*2 ActIcleared','7E0300/0302 worldfocus'],
                        'northwall_frame10_only':{'master_maxHP_7E001E':23,'angel_HP_7E0286':23,'angel_maxHP_7E0287':23,'SP_7E0282':320,'maxSP_7E0284':320},
                        'no_writes_after_setup':['population','souls','clock','food','structure records','occupancy','terrain','actors','CPU state']},
            'limits':['Synthetic world eligibility is not a naturally completed six-town campaign. The supplied worldseed derives from disclosed assisted ActIsetup.',
                      'The normalized HP23/SP320 fixture matches15native level awards fromlevel1 to16; no ongoing healing or growth-resource injections.',
                      'At most two controller-only rebuilds are allowed after genuine native destruction of every constructed home; Northwall waits for at least four naturally earned souls before spending a rebuild. No suppression of enemies or native Skullquake.',
                      'Success proves at least one visible, audible, committed arrival and food-free growth; not indefinite defense, all lair seals or every story chain.']}
    report['coherent_level16_stats_all_selected_towns']=a.coherent_stats
    if a.coherent_stats:
        report['fixtures']['all_selected_towns_frame10_stats']=report['fixtures'].pop('northwall_frame10_only')
    def persist():reportpath.write_text(json.dumps(report,indent=2)+'\n')
    def run(town):
        out=ROOT/'playtest'/(a.prefix+'_'+NAMES[town]);out.mkdir(exist_ok=False)
        runtime=out/'runtime';runtime.mkdir();exe=runtime/'Mesen.exe'
        try:os.link(ROOT/'tools/mesen/Mesen.exe',exe)
        except OSError:shutil.copyfile(ROOT/'tools/mesen/Mesen.exe',exe)
        (runtime/'settings.json').write_text(json.dumps({'Snes':{'Port1':{'Type':'SnesController'}},'Debug':{'ScriptWindow':{'AllowIoOsAccess':True,'AllowNetworkAccess':False,'ScriptTimeout':30}}}))
        (runtime/'Saves').mkdir();shutil.copyfile(inputs['sram'],runtime/'Saves'/(inputs['rom'].stem+'.srm'))
        script=out/'controller.lua';shutil.copyfile(ROOT/'tools/temple_ring_controller.lua',script)
        wrapper="""emu.clearCheats()
dofile(assert(os.getenv('SETTLEMENT_SCRIPT')))
local h=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=h:read('*a');h:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput(campaignInput({}),0)end,emu.eventType.inputPolled)
"""
        (out/'probe.lua').write_text(wrapper)
        nonce=str(uuid.uuid4());env={**os.environ,'SIM_OUT':out.as_posix(),'SIM_NONCE':nonce,'SIM_FRAMES':str(a.frames),'SIM_RESUME':inputs['state'].as_posix(),'SETTLEMENT_SCRIPT':script.as_posix(),'SETTLEMENT_TOWN':str(town),'SETTLEMENT_COHERENT_STATS':'1'if a.coherent_stats else'0'}
        tick=time.monotonic();row={'town':town,'name':NAMES[town],'path':str(out),'passed':False}
        try:
            result=subprocess.run([str(exe),'--testRunner','--enableStdout',f'--timeout={a.timeout}',str(inputs['rom']),str(out/'probe.lua')],cwd=runtime,env=env,capture_output=True,timeout=a.timeout+15,creationflags=subprocess.CREATE_NO_WINDOW)
            (out/'process.txt').write_bytes(result.stdout+result.stderr)
            completed=(out/'complete.txt').exists()and(out/'complete.txt').read_text()==nonce
            obs=json.loads((out/'summary.json').read_text())if(out/'summary.json').exists()else{}
            row.update(exit_code=result.returncode,completed=completed,observations=obs,passed=completed and result.returncode==0 and obs.get('passed')is True)
        except Exception as error:row['error']=type(error).__name__+': '+str(error)
        row.update(seconds=round(time.monotonic()-tick,2),inputs=identities,script_sha256=sha(script))
        (out/'run.json').write_text(json.dumps(row,indent=2)+'\n')
        return row
    persist()
    with ThreadPoolExecutor(max_workers=a.jobs)as pool:
        for f in as_completed([pool.submit(run,t)for t in a.towns]):
            row=f.result();report['runs'].append(row);persist();print(json.dumps(row),flush=True)
    report['runs'].sort(key=lambda r:r['town']);report['passed']=len(report['runs'])==len(a.towns)and all(r['passed']for r in report['runs']);report['status']='passed'if report['passed']else'failed';persist()
    print(report['status'],reportpath,flush=True)
    return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
