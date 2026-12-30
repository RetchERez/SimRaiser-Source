"""Run isolated, windowless Mesen tests; Lua is diagnostic tooling only."""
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
    p.add_argument('--frames', type=int, default=600)
    p.add_argument('--inputs', default='', help='frame:button[+button], separated by commas; 8-frame pulses')
    p.add_argument('--resume', type=Path)
    p.add_argument('--sram', type=Path, default=Path(os.environ.get('SIM_TEST_SRAM',str(ROOT/'simraiser_v1_0_release/simraiser_v1_0.srm'))))
    p.add_argument('--rom', type=Path, default=ROOT/'simraiser_v1_0_release/simraiser_v1_0.sfc')
    p.add_argument('--timeout', type=int, default=120)
    p.add_argument('--action-bot', action='store_true', help='Diagnostic controller-only jump/attack runner')
    p.add_argument('--action-hp-cheat', action='store_true', help='Explicit assisted action-stage setup; never a ROM patch')
    p.add_argument('--intro-bot', action='store_true', help='Confirm native town dialogue only while modal input owns the frame')
    p.add_argument('--ai-scenarios', action='store_true', help='Isolated Angel routine fixtures in Mesen')
    p.add_argument('--fixture', type=Path, help='Explicit isolated diagnostic WRAM fixture; never a gameplay requirement')
    args = p.parse_args()
    if args.fixture: assert args.fixture.is_file(), f'Missing fixture: {args.fixture}'
    out = ROOT/'playtest'/args.name
    out.mkdir(parents=True, exist_ok=False)
    runtime = out/'runtime'
    runtime.mkdir()
    exe = runtime/'Mesen.exe'
    source=ROOT/'tools/mesen/Mesen.exe'
    try: os.link(source, exe)
    except OSError as exc:
        if getattr(exc,'winerror',None)!=1142: raise
        # NTFS caps hardlinks per file. Rotate a private byte-identical seed.
        n=1
        while True:
            seed=source.with_name(f'Mesen-probe-seed-{n}.exe')
            if not seed.exists(): shutil.copyfile(source,seed)
            if seed.stat().st_nlink<1000: os.link(seed,exe);break
            n+=1
    config = {'Snes': {'Port1': {'Type':'SnesController'}},
              'Debug': {'ScriptWindow': {'AllowIoOsAccess': True, 'AllowNetworkAccess': False, 'ScriptTimeout': 30}}}
    (runtime/'settings.json').write_text(json.dumps(config))
    saves=runtime/'Saves'
    saves.mkdir()
    shutil.copyfile(args.sram, saves/(args.rom.stem+'.srm'))
    nonce = str(uuid.uuid4())
    env={**os.environ,'SIM_OUT':out.as_posix(),'SIM_NONCE':nonce,'SIM_FRAMES':str(args.frames),
         'SIM_INPUTS':args.inputs,'SIM_RESUME':args.resume.resolve().as_posix() if args.resume else '',
         'SIM_ACTION_BOT':'1' if args.action_bot else '0',
         'SIM_ACTION_HP_CHEAT':'1' if args.action_hp_cheat else '0',
         'SIM_INTRO_BOT':'1' if args.intro_bot else '0'}
    env['SIM_AI_SCENARIOS']='1' if args.ai_scenarios else '0'
    env['SIM_AI_SCRIPT']=(ROOT/'tools/ai_scenarios.lua').as_posix()
    env['SIM_FIXTURE']=args.fixture.resolve().as_posix() if args.fixture else ''
    script=ROOT/'tools/probe.lua'
    shutil.copy2(script,out/'probe.lua')
    manifest={'nonce':nonce,'rom_sha256':hashlib.sha256(args.rom.read_bytes()).hexdigest(),
              'frames':args.frames,'inputs':args.inputs,'resume':env['SIM_RESUME'],'completed':False,'action_bot':args.action_bot,
              'action_hp_cheat':args.action_hp_cheat,
              'intro_bot':args.intro_bot,
              'ai_scenarios':args.ai_scenarios,
              'fixture':str(args.fixture) if args.fixture else None,
              'initial_sram_sha256':hashlib.sha256(args.sram.read_bytes()).hexdigest(),
              'method':'Mesen headless controller-driven diagnostic; not a human manual playthrough'}
    (out/'run.json').write_text(json.dumps(manifest,indent=2))
    cmd=[str(exe),'--testRunner','--enableStdout',f'--timeout={args.timeout}',str(args.rom.resolve()),str(out/'probe.lua')]
    r=subprocess.run(cmd,cwd=runtime,env=env,capture_output=True,timeout=args.timeout+15,
                     creationflags=subprocess.CREATE_NO_WINDOW)
    (out/'process.txt').write_bytes(r.stdout+r.stderr)
    output=(r.stdout+r.stderr).decode(errors='replace')
    print('\n'.join(line for line in output.splitlines() if line and 'Uninitialized memory read' not in line)[:5000])
    print('Diagnostic uninitialized-read messages:',output.count('Uninitialized memory read'))
    marker=out/'complete.txt'
    if r.returncode or not marker.exists() or marker.read_text().strip()!=nonce:
        raise SystemExit(f'Probe failed: exit={r.returncode}, output={out}')
    assert (out/'final.png').read_bytes().startswith(b'\x89PNG')
    assert (out/'wram.bin').stat().st_size==0x20000
    assert (out/'state.mst').exists()
    manifest.update(completed=True,exit_code=r.returncode,state_sha256=hashlib.sha256((out/'state.mst').read_bytes()).hexdigest())
    (out/'run.json').write_text(json.dumps(manifest,indent=2))
    print(f'Completed {args.frames} frames: {out}')

if __name__=='__main__': main()
