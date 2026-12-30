"""Replay an archived controller-only town trace with extra read-only logging."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'playtest/final_towns_caller_northwall_northwall'
OUT = ROOT / 'recovery/native_northwall/origin_trace'

LOGGER = r'''
-- Supplemental origin log: reads native state only; preserves archived input.
local origin=assert(io.open(out..'/miracle-origin.tsv','w'))
origin:write('frame\taddress\told\tnew\tcpu_pc\tsp\tx\ty\tA\tstack_next48\t90EB\t90E9\t90F5\t96E8\t9215\t921C\t96EA\t96EC\n')
local old={}
for _,ad in ipairs({0x7f90eb,0x7f90ec,0x7f96e8,0x7f96e9,0x7f90e9,0x7f90f5})do old[ad]=r(ad)end
for ad in pairs(old)do
 emu.addMemoryCallback(function(address,value)
  local s=emu.getState();local stack={}
  for n=1,48 do stack[#stack+1]=string.format('%02X',r(0x7e0000+((s['cpu.sp']+n)&65535)))end
  origin:write(string.format('%d\t%06X\t%02X\t%02X\t%02X%04X\t%04X\t%04X\t%04X\t%04X\t%s\t%04X\t%04X\t%04X\t%04X\t%04X\t%04X\t%04X\t%04X\n',frame,address,old[address]or r(address),value,s['cpu.k'],s['cpu.pc'],s['cpu.sp'],s['cpu.x'],s['cpu.y'],s['cpu.a'],table.concat(stack,' '),w(0x7f90eb),w(0x7f90e9),w(0x7f90f5),w(0x7f96e8),w(0x7f9215),w(0x7f921c),w(0x7f96ea),w(0x7f96ec)));origin:flush()
  old[address]=value
 end,emu.callbackType.write,ad)
end
'''


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest = json.loads((SOURCE / 'run.json').read_text())
    inputs = {k: Path(manifest['inputs'][k]['path']) for k in ('rom', 'state', 'sram')}
    for key, path in inputs.items():
        assert sha(path) == manifest['inputs'][key]['sha256'], (key, path)
    OUT.mkdir(exist_ok=False)
    runtime = OUT / 'runtime'
    runtime.mkdir()
    exe = runtime / 'Mesen.exe'
    os.link(ROOT / 'tools/mesen/Mesen.exe', exe)
    (runtime / 'settings.json').write_text(json.dumps({'Snes': {'Port1': {'Type': 'SnesController'}}, 'Debug': {'ScriptWindow': {'AllowIoOsAccess': True, 'AllowNetworkAccess': False, 'ScriptTimeout': 30}}}))
    (runtime / 'Saves').mkdir()
    shutil.copyfile(inputs['sram'], runtime / 'Saves' / (inputs['rom'].stem + '.srm'))
    shutil.copyfile(SOURCE / 'probe.lua', OUT / 'probe.lua')
    (OUT / 'towns.lua').write_text((SOURCE / 'towns.lua').read_text() + LOGGER)
    nonce = str(uuid.uuid4())
    env = {**os.environ, 'SIM_OUT': OUT.as_posix(), 'SIM_NONCE': nonce, 'SIM_FRAMES': '6400',
           'SIM_INPUTS': '', 'SIM_RESUME': inputs['state'].as_posix(), 'SIM_FIXTURE': '',
           'SIM_AI_SCENARIOS': '1', 'SIM_AI_SCRIPT': (OUT / 'towns.lua').as_posix(),
           'SIM_ACTION_HP_CHEAT': '0', 'SIM_ACTION_BOT': '0', 'SIM_INTRO_BOT': '0',
           'REBUILD_TOWN': '5', 'REBUILD_CONTINUE': '1', 'REBUILD_LEVEL_STATS': '0'}
    result = subprocess.run([str(exe), '--testRunner', '--enableStdout', '--timeout=120', str(inputs['rom']), str(OUT / 'probe.lua')], cwd=runtime, env=env, capture_output=True, timeout=135, creationflags=subprocess.CREATE_NO_WINDOW)
    (OUT / 'process.txt').write_bytes(result.stdout + result.stderr)
    completed = result.returncode == 0 and (OUT / 'complete.txt').read_text() == nonce
    report = {'inputs': manifest['inputs'], 'source_run': str(SOURCE),
              'source_probe_sha256': sha(SOURCE / 'probe.lua'), 'source_towns_sha256': sha(SOURCE / 'towns.lua'),
              'driver_sha256': sha(Path(__file__)), 'instrumented_towns_sha256': sha(OUT / 'towns.lua'),
              'exit_code': result.returncode, 'completed': completed,
              'method': 'Exact archived 8HP controller continuation, with added read-only native-memory callbacks. No health, resources, miracles, structures or CPU state seeded/changed.'}
    (OUT / 'run.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    assert completed


if __name__ == '__main__':
    main()
