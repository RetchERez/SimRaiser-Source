-- Synthetic no-food native producer/quest contracts. No natural campaign claim.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local bases={698,674,708,570,410,490};local lists={};local cases={}
for town=0,5 do
 local p=w(0x03f531+town*2);lists[town]={}
 while r(0x030000+p)~=255 do
  local threshold=w(0x030000+p);local event=r(0x030000+p+2)
  lists[town][#lists[town]+1]={threshold=threshold,event=event}
  for _,delta in ipairs({-1,0,1})do cases[#cases+1]={kind='population',town=town,pop=threshold+delta,threshold=threshold,event=event}end
  p=p+3
 end
 cases[#cases+1]={kind='population',town=town,pop=bases[town+1],threshold=-1,event=-1}
end
for town=0,5 do
 local maximum,event=0,0;for _,v in ipairs(lists[town])do if v.threshold>maximum then maximum=v.threshold;event=v.event end end
 local low=math.floor((maximum-2)/8)
 for _,houses in ipairs({low,low+1})do cases[#cases+1]={kind='physical_houses',town=town,houses=houses,pop=2+houses*8,threshold=maximum,event=event}end
end
for returned=0,1 do for breadGuard=0,1 do for actorGuard=0,1 do cases[#cases+1]={kind='teddy',town=1,returned=returned,breadGuard=breadGuard,actorGuard=actorGuard}end end end
for full=0,1 do cases[#cases+1]={kind='crop',town=1,full=full}end
for prerequisite=0,1 do for fired=0,1 do for _,hold in ipairs({0,1,65535})do cases[#cases+1]={kind='wind',town=3,prerequisite=prerequisite,fired=fired,hold=hold}end end end
for delivered=0,1 do cases[#cases+1]={kind='music_hold',town=1,delivered=delivered}end
for delivered=0,1 do cases[#cases+1]={kind='tablet_hold',town=2,delivered=delivered}end
for town=0,5 do for _,prior in ipairs({0,0x50})do for stopped=0,1 do for hold=0,1 do cases[#cases+1]={kind='native_status',town=town,prior=prior,stopped=stopped,hold=hold}end end end end
local index,frame,failed,active,skip,stage,saved=1,0,0,false,false,0,nil
local log=assert(io.open(out..'/food-free-progression.tsv','w'));log:write('case\tkind\ttown\tvariant\tactual\texpected\tpass\n')
local function launch(addr,ps,aval)
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=addr>>16,['cpu.pc']=addr&65535,['cpu.ps']=ps or 4,['cpu.dbr']=0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=aval or 0,['cpu.x']=0,['cpu.y']=0})
end
local function finish(actual,expected)
 local c=cases[index];local pass=actual==expected
 if w(0x7f6b26+c.town*2)~=0 then pass=false;actual=actual..'/FOOD_CHANGED'end
 if not pass then failed=failed+1 end
 local variant=string.format('pop=%s,threshold=%s,event=%s,returned=%s,bread=%s,actor=%s,full=%s,prereq=%s,fired=%s,hold=%s,delivered=%s',tostring(c.pop),tostring(c.threshold),tostring(c.event),tostring(c.returned),tostring(c.breadGuard),tostring(c.actorGuard),tostring(c.full),tostring(c.prerequisite),tostring(c.fired),tostring(c.hold),tostring(c.delivered))
 log:write(string.format('%d\t%s\t%d\t%s\t%s\t%s\t%s\n',index,c.kind,c.town,variant,actual,expected,tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true;stage=0
 word(0x7f7bf9,c.town);word(0x7f7bfb,c.town*2);word(0x7e0341,c.town+1);word(0x7f6b18+c.town*2,2)
 for a=0x7f6be7,0x7f77e6 do b(a,0)end
 for t=0,5 do word(0x7f6b26+t*2,0);word(0x7e021c+t*2,2);word(0x7f7cef+t*2,0)end
 for a=0x7f9107,0x7f914e do b(a,0)end
 for a=0x7f90ff,0x7f9106 do b(a,0)end
 for a=0x7e024c,0x7e02aa do b(a,0)end
 word(0x7f918d,0);word(0x7f91a5,0);b(0x7f920e,0);word(0x7f90f7,0)
 if c.kind=='physical_houses'then
  for a=0x7fa600,0x7fa8ff do b(a,0)end;word(0x7fa900,0x484f);word(0x7f9f57+c.town*2,0)
  local base=0x7f6be7+c.town*512
  for n=0,c.houses-1 do local rec=base+n*4;b(rec,(n%16)*2);b(rec+1,math.floor(n/16)*2);b(rec+2,0xa0);b(rec+3,0x80)end
  -- A canary population is deliberately different. The native census must
  -- derive the asserted population from standing occupied house records.
  word(0x7e021c+c.town*2,0x7777);launch(0x03c07e)
 elseif c.kind=='population'then word(0x7e021c+c.town*2,c.pop);launch(0x218000)
 elseif c.kind=='teddy'then
  b(0x7f918d,c.returned);b(0x7f9100,c.breadGuard==1 and 0x20 or 0);b(0x7f9102,c.actorGuard==1 and 0x40 or 0)
  launch(0x03ea97)
 elseif c.kind=='crop'then
  if c.full==1 then for a=0x7e0255,0x7e025c do b(a,19)end end
  launch(0x03ea72)
 elseif c.kind=='wind'then
  b(0x7f9113,c.prerequisite==1 and 2 or 0);b(0x7f912b,c.fired==1 and 2 or 0);word(0x7f7cf5,c.hold)
  launch(0x03fb3c,0x24)
 elseif c.kind=='music_hold'then word(0x7f7cf1,1);b(0x7f91a5,c.delivered);launch(0x03eb08)
 elseif c.kind=='tablet_hold'then word(0x7f7cf3,1);b(0x7f919a,c.delivered);launch(0x03edcf)
 elseif c.kind=='native_status'then
  word(0x7e022e+c.town*2,3);word(0x7e021c+c.town*2,100);word(0x7f9efa+c.town*2,1000)
  word(0x7f9f57+c.town*2,123);word(0x7f7cef+c.town*2,c.hold);word(0x7f91da+c.town*2,c.prior);word(0x7f7c3d,1)
  if c.stopped==1 then local rec=0x7f6be7+c.town*512;b(rec,8);b(rec+1,8);b(rec+2,0xc2);b(rec+3,0x80)end
  launch(0x03855c)
 end
end,emu.callbackType.exec,0x1fb000)
local function returned()
 if not active then return end
 local c=cases[index]
 if c.kind=='physical_houses'then
  if stage==0 then
   c.census=w(0x7e021c+c.town*2)
   if c.census~=c.pop then finish('census_'..c.census,'census_'..c.pop);return end
   stage=1;launch(0x218000);return
  elseif stage==1 then
   c.cap=emu.getState()['cpu.a'];if c.cap~=bases[c.town+1]then finish('cap_'..c.cap,'cap_'..bases[c.town+1]);return end
   stage=2;launch(0x218200,4,8);return
  elseif stage==2 then
   c.eligible=emu.getState()['cpu.ps']&1
   if c.eligible~=(c.pop+8<=c.cap and 1 or 0)then finish('eligible_'..c.eligible,'eligible_'..(c.pop+8<=c.cap and 1 or 0));return end
   stage=3;launch(0x03e122);return
  elseif stage==3 then
   local mask=0x80>>(c.event&7);c.prerequisite=(r(0x7f9107+c.town*4+(c.event>>3))&mask)~=0
   if c.prerequisite~=(c.pop>c.threshold)then finish('prereq_'..tostring(c.prerequisite),'prereq_'..tostring(c.pop>c.threshold));return end
   if c.town==2 then
    -- Suppress unrelated prior scenes while retaining the real event9
    -- producer, selector and Ancient Tablet grant callback.
    for n=0,3 do b(0x7f911f+c.town*4+n,255);b(0x7f9137+c.town*4+n,255)end
    b(0x7f9128,0xbf);stage=4;launch(0x03e092);return
   end
   finish(string.format('%d/%d/%s',c.census,c.cap,tostring(c.prerequisite)),string.format('%d/%d/%s',c.pop,bases[c.town+1],tostring(c.pop>c.threshold)));return
  else
   local found=0;for a=0x7e025e,0x7e0265 do if r(a)==13 then found=found+1 end end
   local positive=c.pop>700
   finish(string.format('%d/%d/%d/%d/%d',c.census,c.cap,found,r(0x7f9128)&0x40,r(0x7f920e)),string.format('%d/708/%d/%d/%d',c.pop,positive and 1 or 0,positive and 64 or 0,positive and 0x89 or 0));return
  end
 elseif c.kind=='population'and stage==0 then
  local cap=emu.getState()['cpu.a'];local maximum=0;for _,v in ipairs(lists[c.town])do maximum=math.max(maximum,v.threshold)end
  if cap~=bases[c.town+1]or cap<=maximum then finish(tostring(cap)..'/POLICY_UNREACHABLE',tostring(bases[c.town+1])..'/ABOVE_'..maximum);return end
  stage=1;launch(0x03e122);return
 elseif c.kind=='population'then
  local expected={};for n=0,23 do expected[n]=0 end
  for _,v in ipairs(lists[c.town])do if c.pop>v.threshold then local n=c.town*4+(v.event>>3);expected[n]=expected[n]|(0x80>>(v.event&7))end end
  local actual,expect={},{ };for n=0,23 do actual[#actual+1]=string.format('%02X',r(0x7f9107+n));expect[#expect+1]=string.format('%02X',expected[n])end
  finish(table.concat(actual),table.concat(expect))
 elseif c.kind=='teddy'then
  local item=c.returned==1 and 14 or 7;local found=0;for a=0x7e0255,0x7e025c do if r(a)==item then found=found+1 end end
  local actual=string.format('%d/%d/%d',w(0x7f7cf1),found,r(0x7f9123)&2)
  local expect=string.format('%d/%d/%d',c.returned==1 and 0 or 1,(c.returned==1 or c.breadGuard==0)and 1 or 0,c.returned==1 and 2 or 0)
  finish(actual,expect)
 elseif c.kind=='crop'then
  local found=0;for a=0x7e0255,0x7e025c do if r(a)==8 then found=found+1 end end
  finish(string.format('%d/%d/%d',r(0x7f9193),r(0x7f9123)&4,found),string.format('1/4/%d',c.full==0 and 1 or 0))
 elseif c.kind=='wind'then
  finish(string.format('%d/%d/%d',w(0x7f7cf5),r(0x7f912b)&2,r(0x7f90f7)),string.format('%d/%d/%d',c.prerequisite==1 and 0 or c.hold,(c.prerequisite==1 or c.fired==1)and 2 or 0,c.prerequisite))
 elseif c.kind=='native_status'then
  if stage==0 then c.status=w(0x7f91da+c.town*2);stage=1;launch(0x218200,4,8);return end
  finish(string.format('%d/%d/%d/%d/%d/%d',c.status,emu.getState()['cpu.ps']&1,w(0x7f7cef+c.town*2),w(0x7e021c+c.town*2),w(0x7f9efa+c.town*2),w(0x7f9f57+c.town*2)),string.format('%d/1/%d/100/1000/123',c.prior+c.hold*8+c.stopped*4,c.hold))
 else finish(tostring(w(0x7f7cef+c.town*2)),tostring(c.delivered==1 and 0 or 1))end
end
for _,pc in ipairs({0x1f8712,0x038712})do emu.addMemoryCallback(returned,emu.callbackType.exec,pc)end
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.clearCheats();emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=2400 then log:close();file('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame));file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
