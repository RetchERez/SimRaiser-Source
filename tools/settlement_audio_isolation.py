"""Causal diagnostic: native COP queue 9C requests before native Fight entry.

Fixture writes to 7E035A deliberately isolate the request consumed by native NMI.
This does not assert that an APU forward means valid playback.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import hashlib,json,os,shutil,subprocess,uuid
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--rom',type=Path,required=True);p.add_argument('--prefix',required=True);p.add_argument('--counts',type=int,nargs='+',default=[0,1,8]);p.add_argument('--actual-poll',action='store_true');a=p.parse_args()
 rom=a.rom.resolve();state=ROOT/'playtest/rebuild_seed_fight_menu/state.mst';sram=ROOT/'playtest/rebuild_seed_native_free/sram.bin'
 out=ROOT/'playtest'/a.prefix;out.mkdir(exist_ok=False)
 template=(ROOT/'tools/ctest_action_entry.lua').read_text()
 instrument=r'''
local audio=assert(io.open(out..'/audio.tsv','w'));audio:write('frame\taddress\tvalue\tpc\n')
local queuePosts,queueForwards,uploadHits=0,0,0
local pendingCall=false;local caller=nil;local stack=nil
local writes=assert(io.open(out..'/sample-base-writes.tsv','w'));writes:write('frame\taddress\told\tnew\tpc\ta\tx\ty\tps\td\tdbr\n')
for _,address in ipairs({0x000358,0x000359,0x7e0358,0x7e0359})do
 emu.addMemoryCallback(function(ad,v)
  local s=emu.getState();writes:write(string.format('%d\t%06X\t%02X\t%02X\t%02X%04X\t%04X\t%04X\t%04X\t%02X\t%04X\t%02X\n',frame,ad,r(ad),v,s['cpu.k'],s['cpu.pc'],s['cpu.a'],s['cpu.x'],s['cpu.y'],s['cpu.ps'],s['cpu.d'],s['cpu.dbr']));writes:flush()
 end,emu.callbackType.write,address)
end
emu.addMemoryCallback(function()
 if not pendingCall or caller then return end
 pendingCall=false;local s=emu.getState();caller={}
 for _,key in ipairs({'k','pc','a','x','y','ps','sp','d','dbr'})do caller['cpu.'..key]=s['cpu.'..key]end
 stack={};for n=0x100,0x1ff do stack[n]=r(0x7e0000+n)end
 word(0x7fae00,0x5354)
 local bytes={0x22,0x00,0x92,0x21,0x22,0x80,0x92,0x21,0xea}
 for n,v in ipairs(bytes)do b(0x70f800+n-1,v)end
 emu.setState({['cpu.k']=0x70,['cpu.pc']=0xf800,['cpu.ps']=4,['cpu.sp']=0x1ff,['cpu.d']=0,['cpu.dbr']=0x7f})
end,emu.callbackType.exec,0x008000,0xffffff)
emu.addMemoryCallback(function()
 if not caller then return end
 for n=0x100,0x1ff do b(0x7e0000+n,stack[n])end
 emu.setState(caller);caller=nil;stack=nil
end,emu.callbackType.exec,0x70f808)
local function snapshot(tag)
 local state=emu.getState();local keys={};for k in pairs(state)do keys[#keys+1]=k end;table.sort(keys)
 local lines={};for _,k in ipairs(keys)do lines[#lines+1]=k..'='..tostring(state[k])end
 binary(tag..'-state.txt',table.concat(lines,'\n'))
 local types={};for k,v in pairs(emu.memType)do types[#types+1]=k..'='..tostring(v)end;table.sort(types);binary('mem-types.txt',table.concat(types,'\n'))
 local kind=emu.memType.spcRam
 if kind then local bytes={};for n=0,65535 do bytes[#bytes+1]=string.char(emu.read(n,kind))end;binary(tag..'-aram.bin',table.concat(bytes))end
end
for _,addr in ipairs({0x002140,0x002141,0x002142,0x002143})do
 emu.addMemoryCallback(function(ad,v)
  if ad==0x002142 and v==0x9c then queueForwards=queueForwards+1 end
  audio:write(string.format('%d\t%06X\t%02X\t%02X%04X\n',frame,ad,v,emu.getState()['cpu.k'],emu.getState()['cpu.pc']));audio:flush()
 end,emu.callbackType.write,addr)
end
emu.addMemoryCallback(function()uploadHits=uploadHits+1 end,emu.callbackType.exec,0x029a03)
'''
 def run(count):
  folder=out/('cues'+str(count));folder.mkdir();runtime=folder/'runtime';runtime.mkdir();exe=runtime/'Mesen.exe';os.link(ROOT/'tools/mesen/Mesen.exe',exe)
  (runtime/'settings.json').write_text(json.dumps({'Snes':{'Port1':{'Type':'SnesController'}},'Debug':{'ScriptWindow':{'AllowIoOsAccess':True,'ScriptTimeout':30}}}))
  (runtime/'Saves').mkdir();shutil.copyfile(sram,runtime/'Saves'/(rom.stem+'.srm'))
  code=template.replace("local log=",instrument+"\nlocal log=",1)
  code=code.replace('frame>=30 and frame<38','frame>=1030 and frame<1038').replace('{120,390,690,990,1290,1590,1890}','{1120,1390,1690,1990,2290,2590,2890}').replace('frame>=3200','frame>=4200')
  code=code.replace('frame=frame+1',f'''frame=frame+1
 if frame>=30 and frame<30+{count}*90 and (frame-30)%90==0 then {'pendingCall=true'if a.actual_poll else'word(0x7e035a,0x9c)'};queuePosts=queuePosts+1 end
 if frame==15 or frame==1000 or frame==1800 or frame==4000 then snapshot('frame-'..frame)end''',1)
  code=code.replace("binary('summary.txt',summary);", "snapshot('final');binary('audio-summary.txt',string.format('queue_posts=%d\\nactual_9c_forwards=%d\\nupload_wait_hits=%d\\n',queuePosts,queueForwards,uploadHits));audio:close();binary('summary.txt',summary);")
  script=folder/'probe.lua';script.write_text(code)
  nonce=str(uuid.uuid4());env={**os.environ,'SIM_OUT':folder.as_posix(),'SIM_RESUME':state.as_posix(),'SIM_NONCE':nonce,'CTEST_ACTION_TOWN':'0','CTEST_ACTION_ACT':'2'}
  result=subprocess.run([str(exe),'--testRunner','--enableStdout','--timeout=120',str(rom),str(script)],cwd=runtime,env=env,capture_output=True,timeout=135,creationflags=subprocess.CREATE_NO_WINDOW)
  (folder/'process.txt').write_bytes(result.stdout+result.stderr)
  def summary(name):return dict(line.split('=',1)for line in(folder/name).read_text().splitlines())if(folder/name).exists()else{}
  row={'queue_fixture_count':count,'exit_code':result.returncode,'completed':(folder/'complete.txt').exists()and(folder/'complete.txt').read_text()==nonce,'action':summary('summary.txt'),'audio':summary('audio-summary.txt'),'script_sha256':sha(script),'path':str(folder)}
  (folder/'report.json').write_text(json.dumps(row,indent=2)+'\n');return row
 report={'actual_poll_cpu_fixture':a.actual_poll,'rom':{'path':str(rom),'sha256':sha(rom)},'seed':{'path':str(state),'sha256':sha(state)},'sram':{'path':str(sram),'sha256':sha(sram)},'method':'Identical native Fillmore ActII Fight/controller route. Before entry, test-only 7E035A=009C queue writes or actual219200/request→219280/poll CPUcalls at90frame intervals are consumed by unmodified native NMI/APU code. CPUcalls use isolated SRAM trampoline and restored architectural CPU/stack, with sessionmagic fixture; no APU/state rollback. Zero-cue control shares the same1000frame menu delay. No product edits.','limits':['Isolated request fixtures, not natural resident-arrival lineage. APU forward count does not establish valid playback.'],'runs':[]}
 with ThreadPoolExecutor(max_workers=3)as pool:
  for f in as_completed([pool.submit(run,n)for n in a.counts]):
   row=f.result();report['runs'].append(row);print(json.dumps(row),flush=True);(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
 report['runs'].sort(key=lambda r:r['queue_fixture_count']);(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
