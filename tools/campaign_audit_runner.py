"""Run isolated native-population/road predicate fixtures; no campaign claim."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser()
    p.add_argument('name')
    p.add_argument('--rom', type=Path, required=True)
    p.add_argument('--resume', type=Path, required=True)
    p.add_argument('--sram', type=Path, required=True)
    p.add_argument('--script', type=Path, default=ROOT/'tools/campaign_audit_probe.lua')
    p.add_argument('--quick', action='store_true')
    args = p.parse_args()
    out = ROOT/'playtest'/args.name
    out.mkdir(exist_ok=False)
    runtime = out/'runtime'
    runtime.mkdir()
    exe = runtime/'Mesen.exe'
    shutil.copyfile(ROOT/'tools/mesen/Mesen.exe', exe)
    (runtime/'settings.json').write_text(json.dumps({'Snes': {'Port1': {'Type':'SnesController'}}, 'Debug': {'ScriptWindow': {'AllowIoOsAccess': True, 'AllowNetworkAccess': False, 'ScriptTimeout': 30}}}))
    (runtime/'Saves').mkdir()
    shutil.copyfile(args.sram, runtime/'Saves'/(args.rom.stem+'.srm'))
    script = out/'probe.lua'
    shutil.copyfile(args.script, script)
    nonce=str(uuid.uuid4())
    env={**os.environ,'SIM_OUT':out.as_posix(),'SIM_RESUME':args.resume.resolve().as_posix(),'SIM_NONCE':nonce,'SIM_QUICK':'1' if args.quick else '0'}
    manifest={'method':'Synthetic native routine fixtures; not natural progression, not full campaign', 'script_sha256':hashlib.sha256(args.script.read_bytes()).hexdigest(), 'rom_sha256':hashlib.sha256(args.rom.read_bytes()).hexdigest(), 'resume_sha256':hashlib.sha256(args.resume.read_bytes()).hexdigest(), 'sram_sha256':hashlib.sha256(args.sram.read_bytes()).hexdigest(), 'completed':False}
    (out/'run.json').write_text(json.dumps(manifest,indent=2))
    result=subprocess.run([str(exe),'--testRunner','--enableStdout','--timeout=120',str(args.rom.resolve()),str(script)],cwd=runtime,env=env,capture_output=True,timeout=135,creationflags=subprocess.CREATE_NO_WINDOW)
    (out/'process.txt').write_bytes(result.stdout+result.stderr)
    manifest.update(exit_code=result.returncode, completed=(out/'complete.txt').exists() and (out/'complete.txt').read_text()==nonce and result.returncode==0)
    (out/'run.json').write_text(json.dumps(manifest,indent=2))
    if (out/'summary.txt').exists(): print((out/'summary.txt').read_text())
    print(json.dumps(manifest,indent=2))
    assert manifest['completed'], out

if __name__=='__main__': main()
