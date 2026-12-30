"""Execute the real food policy bytecode in an isolated expanded-ROM fixture."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rom',type=Path,required=True)
    p.add_argument('--state',type=Path,required=True)
    p.add_argument('--sram',type=Path,required=True)
    p.add_argument('--prefix',required=True)
    p.add_argument('--installed',action='store_true',help='Test an already integrated ROM without injecting or modifying it')
    a=p.parse_args();inputs={k:getattr(a,k).resolve()for k in('rom','state','sram')}
    assert all(p.is_file()for p in inputs.values())
    assert a.prefix.startswith('optional_food_')and all(c.isalnum()or c in '_-'for c in a.prefix)
    out=ROOT/'playtest'/a.prefix;out.mkdir(exist_ok=False)
    sys.path.insert(0,str(ROOT/'src'))
    import build_simraiser_v1_1 as m
    from food_capacity import make_food_capacity
    blocks,hooks=make_food_capacity(m)
    data=bytearray(inputs['rom'].read_bytes())
    if a.installed:
        for addr,code in blocks.items():
            offset=m.lorom(addr>>16,addr&65535);assert data[offset:offset+len(code)]==code,'Integrated policy differs from current source'
        rom=inputs['rom']
    else:
        if len(data)<0x200000:data.extend(b'\xff'*(0x200000-len(data)))
        for addr,code in blocks.items():
            assert 0x218000<=addr and addr+len(code)<=0x218800
            offset=m.lorom(addr>>16,addr&65535)
            assert data[offset:offset+len(code)]==b'\xff'*len(code)
            data[offset:offset+len(code)]=code
        data[0x7fd7]=11;m.fix_checksum(data)
        rom=out/'optional_food_policy_fixture.sfc';rom.write_bytes(data)
    runtime=out/'runtime';runtime.mkdir();exe=runtime/'Mesen.exe'
    try:
        os.link(ROOT/'tools/mesen/Mesen.exe',exe)
    except OSError:
        # Large retained test histories can exhaust NTFS's per-file link limit.
        shutil.copyfile(ROOT/'tools/mesen/Mesen.exe',exe)
    (runtime/'settings.json').write_text(json.dumps({'Snes':{'Port1':{'Type':'SnesController'}},'Debug':{'ScriptWindow':{'AllowIoOsAccess':True,'AllowNetworkAccess':False,'ScriptTimeout':30}}}))
    (runtime/'Saves').mkdir();shutil.copyfile(inputs['sram'],runtime/'Saves'/(rom.stem+'.srm'))
    script=out/'probe.lua';shutil.copyfile(ROOT/'tools/optional_food_policy.lua',script)
    nonce=str(uuid.uuid4());env={**os.environ,'SIM_OUT':out.as_posix(),'SIM_RESUME':inputs['state'].as_posix(),'SIM_NONCE':nonce,'OPTIONAL_CAPACITY':f"{hooks['capacity']:06X}",'OPTIONAL_ELIGIBLE':f"{hooks['eligible']:06X}"}
    result=subprocess.run([str(exe),'--testRunner','--enableStdout','--timeout=120',str(rom),str(script)],cwd=runtime,env=env,capture_output=True,timeout=135,creationflags=subprocess.CREATE_NO_WINDOW)
    (out/'process.txt').write_bytes(result.stdout+result.stderr)
    summary=dict(line.split('=',1)for line in(out/'summary.txt').read_text().splitlines())if(out/'summary.txt').exists()else{}
    completed=(out/'complete.txt').exists()and(out/'complete.txt').read_text()==nonce
    passed=completed and result.returncode==0 and summary.get('cases')==summary.get('completed')=='574'and summary.get('failures')=='0'
    report={'passed':passed,'completed':completed,'exit_code':result.returncode,'summary':summary,'inputs':{k:{'path':str(v),'sha256':sha(v)}for k,v in inputs.items()},'tested_rom_sha256':sha(rom),'policy_only_fixture':not a.installed,'source_sha256':sha(ROOT/'src/food_capacity.py'),'script_sha256':sha(script),'hooks':hooks,'blocks':{f'{addr:06X}':len(code)for addr,code in blocks.items()},'method':('Already integrated ROM tested without mutation. 'if a.installed else'Real emitted policy code only injected into an isolated2MiB baseline fixture. ')+'Direct CPU contracts test cap, eligibility, flags/register ABI and pure record/population/support behavior.','limits':['No walker timing, story progression, UI integration or cold save/load claim. Parent integration must separately test callers and existing save behavior.','Existing residents above cap remain unchanged; only eligible returns false for further positive-size admission.']}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
    return 0 if passed else 1
if __name__=='__main__':raise SystemExit(main())
