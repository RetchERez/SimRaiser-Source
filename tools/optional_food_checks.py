"""Fresh RED contracts for optional food; native census and UI controls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import uuid

ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rom',type=Path,required=True)
    p.add_argument('--state',type=Path,required=True)
    p.add_argument('--sram',type=Path,required=True)
    p.add_argument('--prefix',required=True)
    p.add_argument('--expect-red',action='store_true')
    a=p.parse_args();inputs={k:getattr(a,k).resolve()for k in('rom','state','sram')}
    assert all(p.is_file()for p in inputs.values())
    assert a.prefix.startswith('optional_food_')and all(c.isalnum()or c in '_-'for c in a.prefix)
    out=ROOT/'playtest'/a.prefix;out.mkdir(exist_ok=False)
    runtime=out/'runtime';runtime.mkdir();exe=runtime/'Mesen.exe';os.link(ROOT/'tools/mesen/Mesen.exe',exe)
    (runtime/'settings.json').write_text(json.dumps({'Snes':{'Port1':{'Type':'SnesController'}},'Debug':{'ScriptWindow':{'AllowIoOsAccess':True,'AllowNetworkAccess':False,'ScriptTimeout':30}}}))
    (runtime/'Saves').mkdir();shutil.copyfile(inputs['sram'],runtime/'Saves'/(inputs['rom'].stem+'.srm'))
    script=out/'probe.lua';shutil.copyfile(ROOT/'tools/optional_food_baseline.lua',script)
    nonce=str(uuid.uuid4());env={**os.environ,'SIM_OUT':out.as_posix(),'SIM_RESUME':inputs['state'].as_posix(),'SIM_NONCE':nonce}
    result=subprocess.run([str(exe),'--testRunner','--enableStdout','--timeout=120',str(inputs['rom']),str(script)],cwd=runtime,env=env,capture_output=True,timeout=135,creationflags=subprocess.CREATE_NO_WINDOW)
    (out/'process.txt').write_bytes(result.stdout+result.stderr)
    summary=dict(line.split('=',1)for line in(out/'summary.txt').read_text().splitlines())if(out/'summary.txt').exists()else{}
    complete=(out/'complete.txt').exists()and(out/'complete.txt').read_text()==nonce
    reached=complete and summary.get('cases')==summary.get('completed')and summary.get('cases')=='180'
    observed_red=reached and summary.get('failures')=='36'and result.returncode==1
    green=reached and summary.get('failures')=='0'and result.returncode==0
    report={'status':'expected_red_observed'if observed_red else'passed'if green else'failed','passed':green,'expected_red_observed':observed_red,'fully_executed':reached,'exit_code':result.returncode,'summary':summary,'inputs':{k:{'path':str(v),'sha256':sha(v)}for k,v in inputs.items()},'script_sha256':sha(script),'method':'Isolated synthetic direct admission/UI/census contracts; no ROM changes. Admission expectation intentionally fails on mandatory-food baseline. Walker animation timing is not tested.','limits':['Not natural progression or proof of maximum attainable town layouts.','Capacity API, food-boost ceiling, story paths and save compatibility need separate contracts once product interface is chosen.']}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
    return 0 if(observed_red if a.expect_red else green)else 1
if __name__=='__main__':raise SystemExit(main())
