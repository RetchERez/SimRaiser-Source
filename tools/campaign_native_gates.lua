-- Isolated original-CPU calls with explicit CPU/WRAM fixtures. No ROM edits.
-- A saved emulator snapshot restores all state after each bounded transaction.
local out=assert(os.getenv('SIM_OUT'))
local function r(a) return emu.read(a,emu.memType.snesDebug) end
local function w(a) return r(a)+256*r(a+1) end
local function b(a,v) emu.write(a,v&255,emu.memType.snesDebug) end
local function word(a,v) b(a,v); b(a+1,v>>8) end
local function binary(n,s) local f=assert(io.open(out..'/'..n,'wb')); f:write(s); f:close() end
local log=assert(io.open(out..'/native-gates.tsv','w')); log:write('case\tkind\ttown\tvariant\tactual\texpected\tpass\n')
local cases={}
for town=0,5 do for _,sealed in ipairs({false,true}) do cases[#cases+1]={kind='act2_request',town=town,sealed=sealed,pyramid=true} end end
cases[#cases+1]={kind='act2_request',town=2,sealed=true,pyramid=false}
cases[#cases+1]={kind='pyramid_rain',town=2}
for missing=-1,5 do cases[#cases+1]={kind='final_departure',town=5,missing=missing} end
for _,flags in ipairs({0,1,3,0x81}) do cases[#cases+1]={kind='palace_guard',town=5,flags=flags} end
for _,acts in ipairs({1,2}) do cases[#cases+1]={kind='score_settlement',town=2,acts=acts} end
local frame,index,failed,active,skip,stage=0,1,0,false,false,0
local saved
local function launch(target,ps,dbr,rtl,a,x)
 word(0x7e01e0,0x8711); if rtl then b(0x7e01e2,target>>16) end
 emu.setState({['cpu.k']=target>>16,['cpu.pc']=target&0xffff,['cpu.ps']=ps or 4,['cpu.dbr']=dbr or 0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=a or 0,['cpu.x']=x or 0,['cpu.y']=0})
end
local function finish(actual,expected,variant)
 local c=cases[index]; local passed=actual==expected
 if not passed then failed=failed+1 end
 log:write(string.format('%d\t%s\t%d\t%s\t%s\t%s\t%s\n',index,c.kind,c.town,variant or '',tostring(actual),tostring(expected),tostring(passed))); log:flush()
 assert(emu.loadSavestate(saved)); active=false; skip=true; index=index+1
end
emu.addMemoryCallback(function()
 if skip then skip=false; return end
 local c=cases[index]; if active or not c then return end
 saved=emu.createSavestate(); active=true; stage=0
 word(0x7f7bf9,c.town); word(0x7f7bfb,c.town*2); word(0x7e0341,c.town+1)
 for a=0x7f9107,0x7f911e do b(a,0) end
 for a=0x7f911f,0x7f9136 do b(a,255) end
 for a=0x7f9137,0x7f914e do b(a,255) end
 for a=0x7f90ff,0x7f9106 do b(a,0) end
 b(0x7f9102,255) -- guard unrelated actor spawns without enabling all terrain flags
 for a=0x7f6be7,0x7f77e6 do b(a,0) end
 word(0x7e0205+c.town*2,0); word(0x7e021c+c.town*2,2)
 if c.kind=='act2_request' then
  word(0x7f6b18+c.town*2,1); b(0x7f911f+c.town*4,0x7f)
  if c.pyramid then b(0x7f9107+c.town*4+1,0x80) end
  for n=0,3 do local a=0x7f95c8+c.town*8+n*2; word(a,(w(a)&0x7fff)|((c.sealed or n~=3) and 0x8000 or 0)) end
  launch(0x03b692)
 elseif c.kind=='pyramid_rain' then launch(0x03fab8,0x24)
 elseif c.kind=='final_departure' then
  for t=0,5 do word(0x7f6b18+t*2,t==c.missing and 1 or 2) end
  word(0x7f9101,0x80); word(0x7e031a,0); word(0x7e0334,0); word(0x7e001a,0)
  launch(0x00a343,4,0)
 elseif c.kind=='palace_guard' then b(0x7f9101,c.flags); launch(0x01861e,0x24,0)
 elseif c.kind=='score_settlement' then
  word(0x7f6b18+c.town*2,c.acts); word(0x7e001f,0x1000); word(0x7f9efa+c.town*2,0)
  for n=0,3 do word(0x7f96b8+c.town*8+n*2,0) end
  launch(0x03d095,4,0x7f,true)
 end
end,emu.callbackType.exec,0x1fb000)
local function returned()
 if not active then return end
 local c=cases[index]
 if c.kind=='act2_request' and stage==0 then
  local ready=(r(0x7f9107+c.town*4)&0x80)~=0
  if ready~=c.sealed then finish('seal_prerequisite_'..tostring(ready),'seal_prerequisite_'..tostring(c.sealed)); return end
  stage=1; launch(0x03e092)
 elseif c.kind=='act2_request' then finish(w(0x7e0205+c.town*2),c.sealed and (c.town~=2 or c.pyramid) and 1 or 0,'sealed='..tostring(c.sealed)..',pyramid='..tostring(c.pyramid))
 elseif c.kind=='pyramid_rain' then finish(string.format('%02X/%02X/%d',r(0x7f910f+1),r(0x7f9127+1),r(0x7f90f7)),'80/FF/1','nativeRainhandler')
 elseif c.kind=='final_departure' then
  local actual=string.format('%04X/%d/%04X/%d',w(0x7f9101),w(0x7e001a),w(0x7e031a),w(0x7e0334))
  finish(actual,c.missing==-1 and '0081/9/FFFF/4' or '0080/6/0000/0','missing='..c.missing)
 elseif c.kind=='palace_guard' then finish(r(0x7f9101),c.flags,'noAnnouncement')
 elseif c.kind=='score_settlement' then
  local actual=w(0x7f9efa+c.town*2)
  for n=0,3 do actual=actual+w(0x7f96b8+c.town*8+n*2) end
  finish(actual,200,'acts='..c.acts..',storedBCD=1000')
 end
end
for _,pc in ipairs({0x008712,0x018712,0x038712}) do emu.addMemoryCallback(returned,emu.callbackType.exec,pc) end
emu.addMemoryCallback(function()
 if active and cases[index].kind=='palace_guard' then finish(r(0x7f9101),cases[index].flags|2,'beforeAnnouncementDialogue') end
end,emu.callbackType.exec,0x018639)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb')); local data=f:read('*a'); f:close(); local id
id=emu.addMemoryCallback(function() assert(emu.loadSavestate(data)); emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff) end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame%300==0 then local cpu=emu.getState(); binary('progress.txt',string.format('frame=%d case=%d stage=%d active=%s PC=%02X:%04X SP=%04X\n',frame,index,stage,tostring(active),cpu['cpu.k'],cpu['cpu.pc'],cpu['cpu.sp'])) end
 if index>#cases or frame>=3000 then log:close(); binary('final.png',emu.takeScreenshot()); local s=string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame); binary('summary.txt',s); emu.log(s); binary('complete.txt',assert(os.getenv('SIM_NONCE'))); emu.stop(index>#cases and failed==0 and 0 or 1) end
end,emu.eventType.endFrame)
