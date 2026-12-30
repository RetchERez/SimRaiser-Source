"""One Mesen process from fresh Fillmore through native ActII selection."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import uuid

ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('rom','state','sram'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--prefix',required=True)
    p.add_argument('--cue',choices=('enabled','disabled'),required=True)
    p.add_argument('--frames',type=int,default=24000)
    p.add_argument('--timeout',type=int,default=300)
    p.add_argument('--preview-timing',action='store_true',help='Read-only first-6000-frame PPU/DMA timing observation')
    a=p.parse_args()
    out=ROOT/'playtest'/a.prefix;out.mkdir(exist_ok=False)
    source=(ROOT/'tools/ctest_natural_controller.lua').read_text()
    start=source.index('-- Food production and vacant homes');end=source.index('-- Connected roads reach',start)
    source=source[:start]+"-- No food jobs: houses flank connected road x14.\nfor y=18,26,2 do build(13,y,1);build(15,y,1)end\n"+source[end:]
    source=source.replace('local held,pressFrames=nil,0','local held,pressFrames=nil,0\nlocal tier2Job,tier3Job=false,false')
    needle="local j=jobs[job];if not j then stage='waiting';return {}end"
    source=source.replace(needle,"if w(0x7e022e)==2 and not tier2Job then table.insert(jobs,job,{x=13,y=17,t=1});tier2Job=true;stage='move' elseif w(0x7e022e)>=3 and not tier3Job then table.insert(jobs,job,{x=15,y=17,t=1});tier3Job=true;stage='move' end\n"+needle)
    source+='\n'+(ROOT/'tools/settlement_audio_continuous.lua').read_text()
    if a.preview_timing:
        timing=(ROOT/'tools/settlement_preview_timing.lua').read_text()
        timing=timing.replace('local function row(event)\n','local function row(event)\n if frame>=6000 then return end\n')
        timing=timing.replace('emu.addMemoryCallback(function(_,value)\n','emu.addMemoryCallback(function(_,value)\n if frame>=6000 then return end\n')
        source+='\n'+timing
    (out/'controller.lua').write_text(source)
    rom=a.rom.resolve();patch=None
    if a.cue=='disabled':
        data=bytearray(rom.read_bytes());offset=0x109200
        assert data[offset]==0x08,hex(data[offset])
        data[offset]=0x6b;rom=out/'cue-request-disabled-test-only.sfc';rom.write_bytes(data)
        patch={'offset':offset,'before':'08','after':'6B','changed_bytes':1,'header_checksum_unchanged':True,'test_only':True}
    runtime=out/'runtime';runtime.mkdir();exe=runtime/'Mesen.exe'
    try:os.link(ROOT/'tools/mesen/Mesen.exe',exe)
    except OSError as exc:
        if getattr(exc,'winerror',None)!=1142:raise
        shutil.copyfile(ROOT/'tools/mesen/Mesen.exe',exe)
    (runtime/'settings.json').write_text(json.dumps({'Snes':{'Port1':{'Type':'SnesController'}},'Debug':{'ScriptWindow':{'AllowIoOsAccess':True,'AllowNetworkAccess':False,'ScriptTimeout':30}}}))
    (runtime/'Saves').mkdir();shutil.copyfile(a.sram,runtime/'Saves'/(rom.stem+'.srm'))
    probe=(ROOT/'tools/probe.lua').read_text().replace('emu.setInput(state,0)','if campaignInput then state=campaignInput(state) end; emu.setInput(state,0)')
    probe=probe.replace('if frame>=maximum-1 and not saved then','if (frame>=maximum-1 or (continuousGround and frame>=continuousGround+119)) and not saved then')
    probe=probe.replace('if frame==maximum-1 and not saved then','if (frame==maximum-1 or (continuousGround and frame==continuousGround+119)) and not saved then')
    probe=probe.replace('if frame>=maximum then','if frame>=maximum or (continuousGround and frame>=continuousGround+120) then')
    (out/'probe.lua').write_text(probe)
    nonce=str(uuid.uuid4());env={**os.environ,'SIM_OUT':out.as_posix(),'SIM_NONCE':nonce,'SIM_FRAMES':str(a.frames),
       'SIM_INPUTS':'','SIM_RESUME':a.state.resolve().as_posix(),'SIM_FIXTURE':'','SIM_AI_SCENARIOS':'1',
       'SIM_AI_SCRIPT':(out/'controller.lua').as_posix(),'SIM_ACTION_BOT':'0','SIM_ACTION_HP_CHEAT':'0','SIM_INTRO_BOT':'0'}
    manifest={'source_rom_sha256':sha(a.rom),'tested_rom_sha256':sha(rom),'state_sha256':sha(a.state),'sram_sha256':sha(a.sram),'cue':a.cue,'patch':patch,'max_frames':a.frames,'completed':False,'method':'One Mesen process; initial disclosed seed loaded once, then read-only observation and controller-only roads/houses/lairs/Palace/Fight ActII. No intermediate savestate reloads or data/CPU writes.'}
    (out/'run.json').write_text(json.dumps(manifest,indent=2)+'\n')
    manifest.update(controller_sha256=sha(out/'controller.lua'),probe_sha256=sha(out/'probe.lua'),timeout=a.timeout,preview_timing=a.preview_timing)
    tick=time.monotonic();res=subprocess.run([str(exe),'--testRunner','--enableStdout',f'--timeout={a.timeout}',str(rom),str(out/'probe.lua')],cwd=runtime,env=env,capture_output=True,timeout=a.timeout+15,creationflags=subprocess.CREATE_NO_WINDOW)
    (out/'process.txt').write_bytes(res.stdout+res.stderr)
    manifest.update(exit_code=res.returncode,seconds=round(time.monotonic()-tick,2),completed=res.returncode==0 and(out/'complete.txt').exists()and(out/'complete.txt').read_text()==nonce)
    if(out/'continuous.json').exists():manifest['observations']=json.loads((out/'continuous.json').read_text())
    manifest['native_act2_ground_reached']=manifest.get('observations',{}).get('ground_frame',-1)>=0
    (out/'run.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2))
    assert manifest['completed']


if __name__=='__main__':main()
