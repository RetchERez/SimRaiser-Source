-- Explicit graph/lifecycle transaction fixtures; no CPU state injection.
local out=assert(os.getenv('SIM_OUT'));local case=assert(os.getenv('SETTLEMENT_CASE'))
local f=0
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function ww(a,v)b(a,v);b(a+1,v>>8)end
local function idx(x,y)return(x&15)+(y&15)*16+(x&16)*16+(y&16)*32 end
local function tile(x,y,v)b(0x7f2000+idx(x,y),v)end
local function write(n,s)local h=assert(io.open(out..'/'..n,'wb'));h:write(s);h:close()end
local last=assert(io.open(out..'/settlement-cases.tsv','w'));last:write('frame\tphase\tremain\tperson\tx\ty\tstate\tocc\tpop\tsouls\treason\n')
local scene=assert(io.open(out..'/scene-exit.tsv','w'));scene:write('frame\tevent\tvalue\tpc\tphase\tmap\tstack32\n')
local function sceneTrace(event,value)
 if f<20 then return end
 local s=emu.getState();local stack={};for n=1,32 do stack[#stack+1]=string.format('%02X',r(0x7e0000+((s['cpu.sp']+n)&65535)))end
 scene:write(string.format('%d\t%s\t%02X\t%02X%04X\t%d\t%d\t%s\n',f,event,value,s['cpu.k'],s['cpu.pc'],w(0x705802),r(0x7e0019),table.concat(stack,' ')));scene:flush()
end
for _,ad in ipairs({0x000018,0x000019,0x00001a,0x00001b,0x7e0018,0x7e0019,0x7e001a,0x7e001b})do
 emu.addMemoryCallback(function(address,value)sceneTrace(string.format('%06X',address),value)end,emu.callbackType.write,ad)
end
emu.addMemoryCallback(function()sceneTrace('clear_humans_B82E',0)end,emu.callbackType.exec,0x01b82e)
local observed=false;local positions={};local changed=false;local slot=-1;local houseX,houseY=16,15
local controls=assert(io.open(out..'/settlement-controller.tsv','w'));controls:write('frame\tbutton\tfree\tactive\tphase\n')
local navStage,navDue,navHeld,navUntil=0,0,nil,0
local navSave={'down','down','down','down','down','right','b','b','b','b'}
local navPalace={'up','right','b'}
function settlementInput(state)
 if case~='save_walk'and case~='palace'then return state end
 if navHeld and f<navUntil then return{[navHeld]=true}end
 navHeld=nil
 local key=nil
 if navStage==0 then
  if w(0x705802)==2 and observed then key='select';navStage=1;navDue=f+60 end
 elseif navStage==1 then
  if f>=navDue and w(0x7f9f80)==0 and(w(0x7e00f4)&0x8000)~=0 then key='b';navStage=2;navDue=f+150 end
 elseif navStage==2 and w(0x7f9f8c)==1 then
  if f>=navDue and(w(0x7e00f4)&0x8000)~=0 then key='b';navDue=f+90 end
 elseif f>=navDue then
  local plan=case=='save_walk'and navSave or navPalace
  key=plan[navStage-1]
  if key then navStage=navStage+1;navDue=f+(navStage>=9 and 330 or 60)end
 end
 if key then
  navHeld=key;navUntil=f+8
  controls:write(string.format('%d\t%s\t%d\t%d\t%d\n',f,key,w(0x7f9f8c),w(0x7f9f80),w(0x705802)));controls:flush()
  return{[key]=true}
 end
 return{}
end
local protectedWrites,inputWrites,foreignScriptWrites,captureWrites=0,0,0,0
local audioRequests,audioForwards=0,0
for _,address in ipairs({0x00035a,0x7e035a,0x002142})do
 emu.addMemoryCallback(function(ad,value)if value==0x9c then if ad==0x002142 then audioForwards=audioForwards+1 else audioRequests=audioRequests+1 end end end,emu.callbackType.write,address)
end
local mid=false
emu.addMemoryCallback(function()if f>=224 and case=='save_walk'and not mid then write('midwalk.mst',emu.createSavestate());mid=true end end,emu.callbackType.exec,0x02ac51)
local function pcBank()return emu.getState()['cpu.k']end
for _,range in ipairs({{0x7e0ae4,0x7e0b2f},{0x7e1062,0x7e1087}})do
 emu.addMemoryCallback(function()if f>20 and pcBank()==0x20 then protectedWrites=protectedWrites+1 end end,emu.callbackType.write,range[1],range[2])
end
for _,address in ipairs({0x7e00a0,0x7e00a1,0x7e00f4,0x7e00f5})do
 emu.addMemoryCallback(function()if f>20 and pcBank()==0x20 then inputWrites=inputWrites+1 end end,emu.callbackType.write,address)
end
emu.addMemoryCallback(function()if f>20 and pcBank()~=0x20 then foreignScriptWrites=foreignScriptWrites+1 end end,emu.callbackType.write,0x7fae10,0x7fae15)
emu.addMemoryCallback(function()if f>20 then captureWrites=captureWrites+1 end end,emu.callbackType.write,0x7fc000,0x7fc7ff)
emu.addMemoryCallback(function()if f>=180 then ww(0x7f6b26,64);ww(0x7f9efa,8)end end,emu.callbackType.exec,0x1fc400)
local function setup()
 ww(0x7f9f80,(case=='save_walk'or case=='palace')and 1 or 0)
 -- Isolated semantic graph. The native template/terrain is not represented as
 -- user-built terrain; this suite tests route and transaction boundaries only.
 for y=0,31 do for x=0,31 do
  local value=r(0x7f2000+idx(x,y))
  if value~=0xc2 and value~=0xc3 and value~=0xca and value~=0xcb then tile(x,y,8)end
 end end
 if case=='bridge_h_good'or case=='bridge_h_bad'then
  houseX,houseY=18,14;tile(15,14,0xd0);tile(16,14,case=='bridge_h_good'and 0xe2 or 0xe1);tile(17,14,0xd0)
 elseif case=='bridge_v_good'or case=='bridge_v_bad'then
  houseX,houseY=14,18;tile(14,15,0xd0);tile(14,16,case=='bridge_v_good'and 0xe1 or 0xe2);tile(14,17,0xd0)
 elseif case=='save_walk'or case=='palace'then
  for x=15,22 do tile(x,14,0xd0)end
  houseX,houseY=23,14
 elseif case=='long_path'then
  for x=15,30 do tile(x,14,0xd0)end;tile(30,15,0xd0)
  for x=1,30 do tile(x,16,0xd0)end;tile(1,17,0xd0)
  for x=1,30 do tile(x,18,0xd0)end;tile(30,19,0xd0)
  for x=1,30 do tile(x,20,0xd0)end
  houseX,houseY=0,20
 else
  tile(15,14,0xd0)
  if case~='disconnected'then tile(15,15,0xd0)end
 end
 ww(0x7f6be7,houseX+houseY*256);ww(0x7f6be9,0x0080);b(0x7fa600,1);tile(houseX,houseY,0xe0)
 if case=='pool_full'then for a=0x7e0a00,0x7e0abe,0x26 do ww(a+16,0x4000)end end
 ww(0x7f6b26,64);ww(0x7f9efa,8)
 for n=0,9 do b(0x7fae16+n,0xa0+n)end
end
emu.addEventCallback(function()
 f=f+1
 if f==10 then setup()end
 if f==180 then ww(0x7f91fe,710)end
 -- Isolate graph/cancellation logic from unrelated raids. Lifecycle damage
 -- cases below modify only the owned actor/target, explicitly disclosed.
 if r(0x7e0018)==0 and r(0x7e0019)==1 then
  for a=0x7e0b30,0x7e103c,0x26 do
   local c=r(a+14);if c>=0x12 and c<=0x15 then ww(a+16,0x4000)end
  end
 end
 local phase=w(0x705802);local actor=w(0x70580c)
 if phase==2 and actor>=0x0a00 and actor<=0x0abe then
  slot=actor;observed=true;positions[w(0x7e000a+actor)..','..w(0x7e000c+actor)]=true
  if f>=210 and not changed then
   if case=='break'then tile(15,14,8);changed=true
   elseif case=='house_removed'then b(0x7f6be9,0);changed=true
   elseif case=='retired'then ww(0x7e0010+actor,0x8000);changed=true
   elseif case=='slot_reused'then ww(0x7e000e+actor,0x0c);ww(0x7e0014+actor,0x9999);changed=true
   elseif case=='capture'then
    -- Regression for the rejected C000 native-script buffer: simulate the
    -- native screen-capture owner's entire C000-C7FF overwrite mid-step.
    for n=0,2047 do b(0x7fc000+n,(n*13+7)&255)end;changed=true
   elseif case=='picker'then ww(0x7f9215,1);changed=true end
  end
  if case=='break_behind'and not changed and w(0x705816)==1 then tile(15,14,8);changed=true end
  if case=='break_door'and f==210 then ww(0x7f9215,1)end
 end
 if case=='break_door'and f==300 then tile(15,14,8);changed=true end
 if(case=='picker'or case=='break_door')and f==330 then ww(0x7f9215,0)end
 if f%8==0 then
  last:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n',f,w(0x705802),w(0x705816),slot,slot>0 and w(0x7e000a+slot)or 0,slot>0 and w(0x7e000c+slot)or 0,slot>0 and w(0x7e0012+slot)or 0,r(0x7fa600),w(0x7e021c),w(0x7f9efa),w(0x705834)));last:flush()
 end
 if f==220 and case=='save_walk'then
  local bytes={};for n=0,37 do bytes[#bytes+1]=string.format('%02X',r(0x7e0a00+n))end
  local script={};for n=0,5 do script[#script+1]=string.format('%02X',r(0x7fae10+n))end
  write('actor-debug.txt','actor='..table.concat(bytes,' ')..'\nscript='..table.concat(script,' ')..'\n')
 end
 if f==880 or f==2280 and case=='save_walk'then
  local canary=true;for n=0,9 do if r(0x7fae16+n)~=0xa0+n then canary=false end end
  local n=0;for _ in pairs(positions)do n=n+1 end
  write('settlement-cases.json',string.format('{"case":"%s","native_person_seen":%s,"positions":%d,"phase":%d,"occupancy":%d,"population":%d,"souls":%d,"reason":%d,"arrivals":%d,"fixture_applied":%s,"slot":%d,"slot_class":%d,"slot_status":%d,"protected_actor_writes":%d,"input_writes":%d,"foreign_script_writes":%d,"script_canary":%s,"audio_requests":%d,"audio_forwards":%d,"capture_writes":%d,"map":%d}',case,tostring(observed),n,w(0x705802),r(0x7fa600),w(0x7e021c),w(0x7f9efa),w(0x705834),w(0x705832),tostring(changed),slot,slot>0 and w(0x7e000e+slot)or -1,slot>0 and w(0x7e0010+slot)or -1,protectedWrites,inputWrites,foreignScriptWrites,tostring(canary),audioRequests,audioForwards,captureWrites,r(0x7e0019)))
 end
end,emu.eventType.endFrame)
