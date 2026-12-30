"""Isolated Mesen cold-SRAM/controller tests; no resource or eligibility fixtures."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import uuid

from online_campaign_sram import classify

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('name')
    p.add_argument('--rom', type=Path, required=True)
    p.add_argument('--sram', type=Path, required=True)
    p.add_argument('--resume', type=Path, help='Only an own prior Mesen checkpoint, never a foreign emulator state')
    p.add_argument('--frames', type=int, default=1800)
    p.add_argument('--timeout', type=int, default=180)
    p.add_argument('--profile', choices=('cold', 'observe', 'world', 'town-build', 'action-controls', 'action-bot', 'native-save', 'northwall', 'water', 'walk-left', 'walk-right', 'items', 'cast-once', 'escape-cast', 'slide-cross', 'duel', 'edge-jump', 'top-right', 'merman-right', 'merman-phase'), default='cold')
    p.add_argument('--town', type=int, choices=range(1, 8), default=1)
    p.add_argument('--jobs', default='', help='Explicit controller build jobs x,y,tool;x,y,tool; no memory changes')
    p.add_argument('--build-delay-souls', type=int, default=0)
    p.add_argument('--inputs', default='', help='frame[/duration]:button[+button],...; controller only')
    p.add_argument('--enter', choices=('none', 'observe', 'fight'), default='none')
    p.add_argument('--water-trigger', type=int, default=1434)
    p.add_argument('--water-walk', type=int, default=8)
    p.add_argument('--water-jump', type=int, default=55)
    p.add_argument('--stop', choices=('none','cube-start','cube-final-land','top-guard','boss-entry','combat'), default='none')
    p.add_argument('--duel-x',type=int,default=576)
    p.add_argument('--duel-actor',type=lambda v:int(v,0),default=0)
    p.add_argument('--cast-wait',type=int,default=0)
    p.add_argument('--edge-x',type=int,default=648)
    p.add_argument('--top-target',type=int,default=900)
    a = p.parse_args()
    if not re.fullmatch(r'online_[A-Za-z0-9_-]+', a.name):
        p.error('Use a fresh online_ name with letters, numbers, underscores or hyphens')
    a.rom, a.sram = a.rom.resolve(), a.sram.resolve()
    if a.resume:
        a.resume = a.resume.resolve()
    classification = classify(a.sram)
    if not classification['checksum_valid']:
        p.error('Native SRAM checksum invalid; this runner never repairs it')
    if a.frames < 2 or a.frames > 360000:
        p.error('--frames must be 2..360000')
    out = ROOT / 'playtest' / a.name
    out.mkdir(exist_ok=False)
    runtime = out / 'runtime'
    runtime.mkdir()
    shutil.copyfile(ROOT / 'tools/mesen/Mesen.exe', runtime / 'Mesen.exe')
    (runtime / 'settings.json').write_text(json.dumps({'Snes': {'Port1': {'Type': 'SnesController'}},
        'Debug': {'ScriptWindow': {'AllowIoOsAccess': True, 'AllowNetworkAccess': False, 'ScriptTimeout': 30}}}))
    (runtime / 'Saves').mkdir()
    shutil.copyfile(a.sram, runtime / 'Saves' / (a.rom.stem + '.srm'))
    script = out / 'controller.lua'
    shutil.copyfile(ROOT / 'tools/online_northwall_controller.lua', script)
    # Native Progress Log navigator is controller-only, with no external observer.
    save_script = out / 'native_save_controller.lua'
    shutil.copyfile(ROOT / 'tools/native_save_controller.lua', save_script)
    nonce = str(uuid.uuid4())
    env = {**os.environ, 'SIM_OUT': out.as_posix(), 'SIM_NONCE': nonce,
           'SIM_FRAMES': str(a.frames), 'SIM_INPUTS': a.inputs,
           'SIM_RESUME': a.resume.as_posix() if a.resume else '',
           'SIM_HEALTH_SCRIPT': '', 'ONLINE_PROFILE': a.profile,
           'ONLINE_TOWN': str(a.town), 'ONLINE_ENTER': a.enter, 'ONLINE_JOBS':a.jobs, 'ONLINE_BUILD_SOULS':str(a.build_delay_souls),
           'ONLINE_SAVE_SCRIPT': save_script.as_posix(), 'TOP_TARGET':str(a.top_target),'EDGE_X':str(a.edge_x),'CAST_WAIT':str(a.cast_wait),'DUEL_ACTOR':str(a.duel_actor),'DUEL_X':str(a.duel_x),'ONLINE_STOP':a.stop,'WATER_TRIGGER':str(a.water_trigger), 'WATER_WALK':str(a.water_walk), 'WATER_JUMP':str(a.water_jump)}
    manifest = {'completed': False, 'nonce': nonce, 'profile': a.profile, 'frames': a.frames,
                'rom': str(a.rom), 'rom_sha256': sha(a.rom), 'sram': classification,
                'resume': str(a.resume) if a.resume else None,
                'resume_sha256': sha(a.resume) if a.resume else None,
                'script_sha256': sha(script), 'inputs': a.inputs, 'town': a.town, 'enter': a.enter,
                'jobs':a.jobs,'build_delay_souls':a.build_delay_souls,'top_target':a.top_target,'edge_x':a.edge_x,'cast_wait':a.cast_wait,'duel_actor':a.duel_actor,'duel_x':a.duel_x,'stop':a.stop,'water_parameters':{'trigger':a.water_trigger,'walk':a.water_walk,'jump':a.water_jump}, 'fixtures': [], 'cheats': [],
                'method': 'Headless Mesen; original battery SRAM copied unchanged; read-only observers and real controller input. No CPU, resource, terrain, actor, eligibility or campaign flag edits.',
                'limits': ['Automation is not a human full playthrough.', 'Source milestones and ACT unlock are not newly earned test coverage.']}
    (out / 'run.json').write_text(json.dumps(manifest, indent=2) + '\n')
    tick = time.monotonic()
    result = subprocess.run([str(runtime / 'Mesen.exe'), '--testRunner', '--enableStdout',
                             f'--timeout={a.timeout}', str(a.rom), str(script)],
                            cwd=runtime, env=env, capture_output=True, timeout=a.timeout + 15,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    (out / 'process.txt').write_bytes(result.stdout + result.stderr)
    marker = out / 'complete.txt'
    completed = result.returncode == 0 and marker.exists() and marker.read_text() == nonce
    manifest.update(completed=completed, exit_code=result.returncode, seconds=round(time.monotonic()-tick, 2),
                    input_sram_unchanged=sha(a.sram) == classification['sha256'])
    if (out / 'summary.json').exists():
        manifest['observations'] = json.loads((out / 'summary.json').read_text())
    (out / 'run.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'output': str(out), 'completed': completed, 'modes': manifest.get('observations',{}).get('modes_seen'), 'acts': manifest.get('observations',{}).get('final',{}).get('acts')}, indent=2))
    return 0 if completed else 1


if __name__ == '__main__':
    raise SystemExit(main())
