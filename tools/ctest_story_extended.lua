-- Synthetic CPU/WRAM transactions, never a natural campaign claim.
-- World menu cases stop at the native eligibility/rejection branch, before UI.
-- Bridge grants stop after native inventory commit and before modal dialogue.
local out=assert(os.getenv('SIM_OUT'))
local function r(a) return emu.read(a,emu.memType.snesDebug) end
local function w(a) return r(a)+256*r(a+1) end
local function b(a,v) emu.write(a,v&255,emu.memType.snesDebug) end
local function word(a,v) b(a,v); b(a+1,v>>8) end
local function binary(n,s) local f=assert(io.open(out..'/'..n,'wb')); f:write(s); f:close() end
local log=assert(io.open(out..'/extended-gates.tsv','w'))
log:write('case\tkind\ttown\tvariant\tactual\texpected\tpass\n')
local cases={}
for town=0,5 do
 for mask=0,15 do
  for _,pyramid in ipairs({false,true}) do cases[#cases+1]={kind='act2',town=town,mask=mask,pyramid=pyramid} end
 end
 for delta=-1,1 do for acts=0,2 do for pending=0,1 do
  cases[#cases+1]={kind='world_menu',town=town,delta=delta,acts=acts,pending=pending}
 end end end
end
for mask=0,63 do cases[#cases+1]={kind='final',town=5,mask=mask} end
for mask=0,15 do for prior=0,1 do cases[#cases+1]={kind='bridge',town=0,mask=mask,prior=prior} end end
for _,population in ipairs({300,301,450,451}) do for acts=1,2 do for music=0,1 do for prior=0,1 do
 cases[#cases+1]={kind='bloodpool_pipeline',town=1,population=population,acts=acts,music=music,prior=prior}
end end end end
cases[#cases+1]={kind='music_source',town=2}
local index,frame,failed,active,skip,stage,saved=1,0,0,false,false,0,nil
local function launch(target,ps,dbr)
 word(0x7e01e0,0x8711)
 emu.setState({['cpu.k']=target>>16,['cpu.pc']=target&0xffff,['cpu.ps']=ps or 4,['cpu.dbr']=dbr or 0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0,['cpu.x']=0,['cpu.y']=0})
end
local function finish(actual,expected)
 local c=cases[index]; local pass=actual==expected; if not pass then failed=failed+1 end
 local variant=string.format('mask=%s,pyramid=%s,delta=%s,acts=%s,pending=%s,prior=%s,population=%s,music=%s',tostring(c.mask),tostring(c.pyramid),tostring(c.delta),tostring(c.acts),tostring(c.pending),tostring(c.prior),tostring(c.population),tostring(c.music))
 log:write(string.format('%d\t%s\t%d\t%s\t%s\t%s\t%s\n',index,c.kind,c.town,variant,tostring(actual),tostring(expected),tostring(pass))); log:flush()
 assert(emu.loadSavestate(saved)); active=false; skip=true; index=index+1
end
emu.addMemoryCallback(function()
 if skip then skip=false; return end
 local c=cases[index]; if active or not c then return end
 saved=emu.createSavestate(); active=true; stage=0
 word(0x7f7bf9,c.town); word(0x7f7bfb,c.town*2); word(0x7e0341,c.town+1)
 for a=0x7f9107,0x7f914e do b(a,0) end
 for a=0x7f911f,0x7f914e do b(a,255) end
 for a=0x7f90ff,0x7f9106 do b(a,0) end
 b(0x7f9102,255)
 for a=0x7f6be7,0x7f77e6 do b(a,0) end
 word(0x7e0205+c.town*2,0); word(0x7e021c+c.town*2,2)
 if c.kind=='act2' then
  word(0x7f6b18+c.town*2,1); b(0x7f911f+c.town*4,0x7f)
  if c.pyramid then b(0x7f9107+c.town*4+1,0x80) end
  for n=0,3 do local a=0x7f95c8+c.town*8+n*2; word(a,(w(a)&0x7fff)|(((c.mask>>n)&1)*0x8000)) end
  launch(0x03b692)
 elseif c.kind=='world_menu' then
  c.level=w(0x018773+c.town*2)+c.delta
  word(0x7e0291,c.level); word(0x7f6b18+c.town*2,c.acts); word(0x7e0205+c.town*2,c.pending)
  launch(0x0186a0,0x24,0)
 elseif c.kind=='final' then
  for t=0,5 do word(0x7f6b18+t*2,((c.mask>>t)&1)==1 and 2 or 1) end
  word(0x7f9101,0x80); word(0x7e031a,0); word(0x7e0334,0); word(0x7e001a,0)
  launch(0x00a343,4,0)
 elseif c.kind=='bridge' then
  b(0x7f9107,c.prior==1 and 0x20 or 0); b(0x7f9137,0); b(0x7f919e,0)
  for a=0x7e024c,0x7e0253 do b(a,0) end
  for n=0,3 do word(0x7f95c8+n*2,((c.mask>>n)&1)*0x8000) end
  launch(0x03f621,0x24)
 elseif c.kind=='bloodpool_pipeline' then
  word(0x7f6b1a,c.acts); word(0x7e021e,c.population); word(0x7f7cf1,0)
  b(0x7f91a5,c.music); b(0x7f9124,0x3f|(c.prior==1 and 0x80 or 0))
  for a=0x7e0255,0x7e025c do b(a,0) end
  for a=0x7f77e7,0x7f7be6 do b(a,0) end
  launch(0x03e092)
 elseif c.kind=='music_source' then
  for a=0x7e025e,0x7e0265 do b(a,0) end
  b(0x7f9127,0); b(0x7f91a6,0); b(0x7f920e,0)
  launch(0x03ecf3,0x24)
 end
end,emu.callbackType.exec,0x1fb000)
local function bridgeFinish()
 local c=cases[index]; local granted=c.prior==0 and (c.mask&14)==14
 local held=0; for a=0x7e024c,0x7e0253 do if r(a)==10 then held=held+1 end end
 finish(string.format('%d/%d/%d/%d',r(0x7f919e),r(0x7f9107)&0x20,r(0x7f9137)&0x20,held),string.format('%d/%d/%d/%d',granted and 1 or 0,(granted or c.prior==1) and 32 or 0,granted and 32 or 0,granted and 1 or 0))
end
local function returned()
 if not active then return end
 local c=cases[index]
 if c.kind=='act2' and stage==0 then
  local ready=(r(0x7f9107+c.town*4)&0x80)~=0
  if ready~=(c.mask==15) then finish('prerequisite_'..tostring(ready),'prerequisite_'..tostring(c.mask==15)); return end
  stage=1; launch(0x03e092)
 elseif c.kind=='act2' then finish(w(0x7e0205+c.town*2),c.mask==15 and (c.town~=2 or c.pyramid) and 1 or 0)
 elseif c.kind=='final' then
  finish(string.format('%04X/%d/%04X/%d',w(0x7f9101),w(0x7e001a),w(0x7e031a),w(0x7e0334)),c.mask==63 and '0081/9/FFFF/4' or '0080/6/0000/0')
 elseif c.kind=='bridge' then bridgeFinish()
 elseif c.kind=='bloodpool_pipeline' then
  if stage==0 then stage=1; launch(0x03e092); return end
  local held=0; for a=0x7e0255,0x7e025c do if r(a)==19 then held=held+1 end end
  local resolved=c.prior==1 or (c.population>300 and c.acts==2 and c.music==1)
  local compass=resolved and c.population>450
  local hold=c.prior==0 and c.population>300 and c.acts==2 and c.music==0
  finish(string.format('%d/%d/%d/%d',r(0x7f9124)&0x80,r(0x7f9124)&0x40,w(0x7f7cf1),held),string.format('%d/%d/%d/%d',resolved and 128 or 0,compass and 64 or 0,hold and 1 or 0,compass and 1 or 0))
 end
end
for _,pc in ipairs({0x008712,0x018712,0x038712}) do emu.addMemoryCallback(returned,emu.callbackType.exec,pc) end
emu.addMemoryCallback(function() if active and cases[index].kind=='bridge' then bridgeFinish() end end,emu.callbackType.exec,0x03f65a)
emu.addMemoryCallback(function()
 if not active or cases[index].kind~='music_source' then return end
 local held=0; for a=0x7e025e,0x7e0265 do if r(a)==11 then held=held+1 end end
 finish(string.format('%d/%d/%d/%d',held,r(0x7f9127)&8,r(0x7f920e),r(0x7f91a6)),'1/8/132/1')
end,emu.callbackType.exec,0x03ed0e)
for _,route in ipairs({{0x0186bd,'level_blocked'},{0x018759,'completed'},{0x018768,'act2_pending'},{0x0186ef,'eligible'}}) do
 emu.addMemoryCallback(function()
  if not active or cases[index].kind~='world_menu' then return end
  local c=cases[index]; local expected=c.delta==-1 and 'level_blocked' or c.acts==2 and 'completed' or c.acts==1 and c.pending==0 and 'act2_pending' or 'eligible'
  finish(route[2],expected)
 end,emu.callbackType.exec,route[1])
end
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb')); local data=f:read('*a'); f:close(); local id
id=emu.addMemoryCallback(function() assert(emu.loadSavestate(data)); emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff) end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=3000 then log:close(); binary('final.png',emu.takeScreenshot()); local s=string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame); binary('summary.txt',s); emu.log(s); binary('complete.txt',assert(os.getenv('SIM_NONCE'))); emu.stop(index>#cases and failed==0 and 0 or 1) end
end,emu.eventType.endFrame)
