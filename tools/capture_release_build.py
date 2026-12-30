"""Capture fifteen seconds of Fillmore building; export the last ten at10fps."""
import argparse,hashlib,json,os
from pathlib import Path
import shutil,subprocess,uuid
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--rom',type=Path,required=True);p.add_argument('--name',required=True);p.add_argument('--gif',type=Path,required=True);args=p.parse_args()
assert args.name.startswith('fillmore_')and Path(args.name).name==args.name
out=ROOT/'playtest'/args.name;out.mkdir(exist_ok=False)
(out/'frames').mkdir();runtime=out/'runtime';runtime.mkdir()
shutil.copyfile(ROOT/'tools/mesen/Mesen.exe',runtime/'Mesen.exe')
(runtime/'settings.json').write_text(json.dumps({'Snes':{'Port1':{'Type':'SnesController'}},'Debug':{'ScriptWindow':{'AllowIoOsAccess':True,'AllowNetworkAccess':False,'ScriptTimeout':30}}}))
rom=args.rom.resolve()
state=ROOT/'playtest/rebuild_seed_fight_menu/state.mst';sram=ROOT/'playtest/rebuild_seed_native_free/sram.bin'
assert rom.stat().st_size==0x200000
(runtime/'Saves').mkdir();shutil.copyfile(sram,runtime/'Saves'/(rom.stem+'.srm'))
script=out/'capture.lua';shutil.copyfile(ROOT/'tools/capture_release_build.lua',script)
nonce=str(uuid.uuid4());env={**os.environ,'SIM_OUT':out.as_posix(),'SIM_RESUME':state.as_posix(),'SIM_NONCE':nonce}
result=subprocess.run([str(runtime/'Mesen.exe'),'--testRunner','--enableStdout','--timeout=180',str(rom),str(script)],cwd=runtime,env=env,capture_output=True,timeout=195,creationflags=subprocess.CREATE_NO_WINDOW)
(out/'process.txt').write_bytes(result.stdout+result.stderr)
assert result.returncode==0 and(out/'complete.txt').read_text()==nonce,out
report=json.loads((out/'capture.json').read_text())
paths=sorted((out/'frames').glob('*.png'));assert len(paths)==300 and report['completed']
assert report['houses']==1 and report['food_buildings']==0 and report['roads_connected']
assert report['final_population']==6 and report['native_person_seen'] and report['native_person_positions']>=4
frames=[]
for path in paths[100:300:2]:
    im=Image.open(path).convert('RGB');assert im.size==(256,224)
    frames.append(im)
artifacts=ROOT/'artifacts';artifacts.mkdir(exist_ok=True)
gif=args.gif.resolve();gif.parent.mkdir(parents=True,exist_ok=True)
assert not gif.exists()
strip=Image.new('RGB',(256,224*len(frames)))
for n,frame in enumerate(frames):strip.paste(frame,(0,n*224))
assert strip.getcolors(257)is not None,'Lossless global palette exceeds256colors'
palette=strip.quantize(colors=256,dither=Image.Dither.NONE)
indexed=[frame.quantize(palette=palette,dither=Image.Dither.NONE)for frame in frames]
indexed[0].save(gif,save_all=True,append_images=indexed[1:],duration=100,loop=0,optimize=True,disposal=1)
with Image.open(gif)as im:
    duration=0
    for n in range(im.n_frames):im.seek(n);duration+=im.info['duration'];assert im.size==(256,224)
    assert duration==10000
    report.update(gif=str(gif),gif_frames=im.n_frames,duration_ms=duration,native_resolution=[256,224],pixel_scaling=False,frame_rate=10,source_interval_ms=[5000,15000])
report.update(rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(),gif_sha256=hashlib.sha256(gif.read_bytes()).hexdigest(),source_state_sha256=hashlib.sha256(state.read_bytes()).hexdigest(),source_sram_sha256=hashlib.sha256(sram.read_bytes()).hexdigest(),method='Native Observe People entry, ordinary waiting for earned Angel credits and clock phase, then only controller input; raw unscaled game screenshots captured20fps, selected10fps optimized GIF. No new gameplay-data/clock/CPU edits or cheats.',limits=['The initial post-ActI seed derives from a previously disclosed assisted boss clear.','GIF has no audio; sound is separately tested in Mesen.'])
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
