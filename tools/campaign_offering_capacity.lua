-- Diagnostic CPU/WRAM fixtures. Actual native offering router and commits;
-- modal UI/audio/aim waits are bypassed, so this is NOT interactive menu proof.
local out=assert(os.getenv('SIM_OUT'))
local function r(a) return emu.read(a,emu.memType.snesDebug) end
local function w(a) return r(a)+256*r(a+1) end
local function b(a,v) emu.write(a,v&255,emu.memType.snesDebug) end
local function word(a,v) b(a,v); b(a+1,v>>8) end
local function binary(n,s) local f=assert(io.open(out..'/'..n,'wb')); f:write(s); f:close() end
local log=assert(io.open(out..'/offering-capacity.tsv','w')); log:write('case\tkind\ttown\tvariant\tactual\texpected\tpass\n')
local cases={}
for _,c in ipairs({{item=9,town=2,valid=true},{item=9,town=0},{item=10,town=1,valid=true},{item=10,town=1,known=true},{item=10,town=0},{item=11,town=1,valid=true},{item=11,town=0},{item=13,town=4,valid=true},{item=13,town=0},{item=7,town=1,valid=true},{item=7,town=1},{item=8,town=2},{item=14,town=1,valid=true},{item=14,town=0}}) do c.kind='offering'; cases[#cases+1]=c end
for town=0,5 do
 for _,v in ipairs({{},{unaligned=true},{burned=true},{unaligned=true,burned=true},{upgraded=true}}) do
  cases[#cases+1]={kind='offering',item=8,town=town,valid=true,unaligned=v.unaligned,burned=v.burned,upgraded=v.upgraded}
 end
 for px=0,1 do for py=0,1 do for dx=0,1 do for dy=0,1 do for _,burned in ipairs({false,true}) do
  cases[#cases+1]={kind='offering',item=8,town=town,valid=true,anchorx=14+px,anchory=12+py,dx=dx,dy=dy,burned=burned}
 end end end end end
 for _,aim in ipairs({{-1,0},{2,0},{0,-1},{0,2}}) do cases[#cases+1]={kind='offering',item=8,town=town,fieldpresent=true,anchorx=15,anchory=13,dx=aim[1],dy=aim[2]} end
 cases[#cases+1]={kind='offering',item=8,town=town,fieldpresent=true,house=true,anchorx=15,anchory=13,dx=0,dy=0}
end
cases[#cases+1]={kind='capacity',town=2}
for _,town in ipairs({1,2}) do for _,delivered in ipairs({false,true}) do cases[#cases+1]={kind='hold',town=town,delivered=delivered} end end
local frame,index,failed,active,skip,stubs=0,1,0,false,false,0
local saved,inventoryBefore,recordsBefore
local function launch(target,ps,dbr,a,x)
 word(0x7e01e0,0x8711)
 emu.setState({['cpu.k']=target>>16,['cpu.pc']=target&0xffff,['cpu.ps']=ps or 4,['cpu.dbr']=dbr or 0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=a or 0,['cpu.x']=x or 0,['cpu.y']=0})
end
local function finish(actual,expected,variant)
 local c=cases[index]; local pass=actual==expected; if not pass then failed=failed+1 end
 log:write(string.format('%d\t%s\t%d\t%s\t%s\t%s\t%s\n',index,c.kind,c.town,variant or '',tostring(actual),tostring(expected),tostring(pass))); log:flush()
 assert(emu.loadSavestate(saved)); active=false; skip=true; index=index+1
end
local function result()
 local c=cases[index]
 if c.kind=='capacity' then finish(string.format('%d/%d/%d',w(0x7e0220),w(0x7f6b2a),110),'706/704/110','88 civ3 occupied houses + 22 ordinary fields'); return end
 if c.kind=='hold' then finish(w(0x7f7cef+c.town*2),c.delivered and 0 or 1,'delivered='..tostring(c.delivered)); return end
 local flag=0
 if c.item==9 then flag=r(0x7f919a)
 elseif c.item==10 then flag=r(0x7f919f)*256+r(0x7f910b)
 elseif c.item==11 then flag=r(0x7f91a5)
 elseif c.item==13 then flag=r(0x7f9117)
 elseif c.item==7 then flag=r(0x7f918d)
 elseif c.item==8 then flag=r(0x7f9192+c.town)*256+r(0x7f6be9+c.town*512+c.recordSlot*4)
 elseif c.item==14 then flag=w(0x7f95c8+c.town*8)&0x8000 end
 local held=false; for a=0x7e02a2,0x7e02aa do if r(a)==c.item then held=true end end
 local integrity=true
 for a,v in pairs(inventoryBefore) do local expectedValue=(c.valid and a==c.inventorySlot) and 0 or v; if r(a)~=expectedValue then integrity=false end end
 local diffs={}
 for a,v in pairs(recordsBefore) do
  local selected=c.item==8 and c.valid and a==0x7f6be9+c.town*512+c.recordSlot*4
  local expectedValue=v
  -- Original BEF7/9F27 also refreshes selected record's native image cache.
  if c.item==8 and c.valid and not c.upgraded and a==0x7f6bea+c.town*512+c.recordSlot*4 then expectedValue=c.burned and 0xb0 or 0xa0 end
  if not selected and r(a)~=expectedValue then integrity=false; if #diffs<8 then diffs[#diffs+1]=string.format('%06X:%02X>%02X',a,expectedValue,r(a)) end
 if c.item==8 then
  if c.valid and w(0x7f7be7)~=c.recordSlot then integrity=false; diffs[#diffs+1]='nativeRecordIndex='..w(0x7f7be7)..' expected='..c.recordSlot end
  for n=0,127 do local expectedActive=(c.valid and not c.upgraded and n==c.recordSlot) and 1 or 0; if r(0x7f77e7+n*8)~=expectedActive then integrity=false; if #diffs<8 then diffs[#diffs+1]='animationSlot='..n end end end
 end end
 end
 local expected=0
 if c.valid then expected=c.item==10 and 0x120 or c.item==13 and 8 or c.item==8 and (c.upgraded and 0x92 or c.burned and 0x1d2 or 0x192) or c.item==14 and 0x8000 or 1
 elseif c.known then expected=0x100
 elseif c.item==8 then expected=c.fieldpresent and (c.house and 0xa0 or 0x82) or 0 end
 finish(tostring(flag)..'/'..tostring(held)..'/'..tostring(integrity),tostring(expected)..'/'..tostring(not c.valid)..'/true','item='..c.item..',valid='..tostring(c.valid)..',unaligned='..tostring(c.unaligned)..',anchor='..tostring(c.anchorx)..','..tostring(c.anchory)..',aim='..tostring(c.dx)..','..tostring(c.dy)..',burned='..tostring(c.burned)..',upgraded='..tostring(c.upgraded)..',recordSlot='..c.recordSlot..',inventorySlot='..(c.inventorySlot-0x7e02a2)..',UI bypasses='..stubs..',diffs='..table.concat(diffs,','))
end
emu.addMemoryCallback(function()
 if skip then skip=false; return end
 local c=cases[index]; if active or not c then return end
 saved=emu.createSavestate(); active=true; stubs=0
 word(0x7f7bf9,c.town); word(0x7f7bfb,c.town*2); word(0x7f6b18+c.town*2,2)
 for a=0x7f6be7,0x7f77e6 do b(a,0) end
 for a=0x7fa600,0x7fa8ff do b(a,0) end
 for a=0x7f9107,0x7f911e do b(a,0) end
 for a=0x7f918d,0x7f91a5 do b(a,0) end
 for a=0x7e02a2,0x7e02aa do b(a,0) end
 if c.kind=='capacity' then
  local rec=0x7f6fe7
  for n=0,109 do b(rec+n*4,n%16*2); b(rec+n*4+1,math.floor(n/16)*2); word(rec+n*4+2,n<88 and 0x80a0 or 0x8082) end
  word(0x7f9f5b,0); launch(0x03c07e)
 elseif c.kind=='hold' then
  for a=0x7f90ff,0x7f9106 do b(a,255) end
  word(0x7f7cef+c.town*2,1); b(c.town==1 and 0x7f91a5 or 0x7f919a,c.delivered and 1 or 0)
  launch(c.town==1 and 0x03eb08 or 0x03edcf)
 else
  c.inventorySlot=0x7e02a2+(index-1)%8
  c.recordSlot=(index-1)%128
  b(c.inventorySlot,c.item); b(0x7e02a2+(index+1)%8,19); b(0x7e02a2+(index+2)%8,18); b(0x7e02aa,0x55); b(0x7f919f,c.known and 1 or 0)
  word(0x7f9208,c.item==7 and (c.valid and 160 or 128) or (c.unaligned and 224 or 192)); word(0x7f920a,c.item==7 and 304 or 192)
  if c.anchorx then word(0x7f9208,(c.anchorx+c.dx)*16); word(0x7f920a,(c.anchory+c.dy)*16) end
  if c.item==8 then for a=0x7f77e7,0x7f7be6 do b(a,0) end; word(0x7f7be7,0x55); word(0x7f7be9,0) end
  if c.item==8 and (c.valid or c.fieldpresent) then local rec=0x7f6be7+c.town*512+c.recordSlot*4; b(rec,c.anchorx or (c.unaligned and 14 or 12)); b(rec+1,c.anchory or 12); word(rec+2,c.house and 0x80a0 or c.upgraded and 0x8092 or c.burned and 0x80c2 or 0x8082) end
  if c.item==14 then
   local slot=c.town*8; word(0x7f95c8+slot,w(0x7f95c8+slot)&0x7fff)
   word(0x7f90e1,w(0x7f9568+slot)); word(0x7f90e5,w(0x7f9598+slot)); word(0x7f96b8+slot,20)
  end
  inventoryBefore={}; for a=0x7e02a2,0x7e02aa do inventoryBefore[a]=r(a) end
  recordsBefore={}; for a=0x7f6be7,0x7f77e6 do recordsBefore[a]=r(a) end
  launch(0x019c6e,0x24,0,c.item)
 end
end,emu.callbackType.exec,0x1fb000)
for _,pc in ipairs({0x018712,0x038712}) do emu.addMemoryCallback(function() if active then result() end end,emu.callbackType.exec,pc) end
-- Emulate only return from UI helpers; never skip the router, checks, native
-- structure lookup/conversion, lair sealing, native soul credit, or consumption.
local function uiReturn(rtl,carry)
 if not active or cases[index].kind~='offering' then return end
 local cpu=emu.getState(); local sp=cpu['cpu.sp']; local target=w(0x7e0000+sp+1)+1
 local bank=rtl and r(0x7e0000+sp+3) or cpu['cpu.k']
 local ps=cpu['cpu.ps']; if carry~=nil then ps=carry and (ps|1) or (ps&254) end
 emu.setState({['cpu.pc']=target&0xffff,['cpu.k']=bank,['cpu.sp']=sp+(rtl and 3 or 2),['cpu.ps']=ps}); stubs=stubs+1
end
for _,pc in ipairs({0x0193a8,0x018cb6,0x01b6ae,0x019bd7}) do emu.addMemoryCallback(function() uiReturn(false) end,emu.callbackType.exec,pc) end
for _,pc in ipairs({0x0193dc,0x019754}) do emu.addMemoryCallback(function() uiReturn(false,false) end,emu.callbackType.exec,pc) end
for _,pc in ipairs({0x019396,0x03e48e,0x01b898,0x03b20c}) do emu.addMemoryCallback(function() uiReturn(true) end,emu.callbackType.exec,pc) end
for _,pc in ipairs({0x019d4f,0x019d69,0x019df9,0x019dfd,0x019e23,0x019e72,0x019eaa,0x019eda,0x019f8e}) do emu.addMemoryCallback(function() if active and cases[index].kind=='offering' then result() end end,emu.callbackType.exec,pc) end
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb')); local data=f:read('*a'); f:close(); local id
id=emu.addMemoryCallback(function() assert(emu.loadSavestate(data)); emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff) end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=1000 then log:close(); binary('final.png',emu.takeScreenshot()); local s=string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame); binary('summary.txt',s); emu.log(s); binary('complete.txt',assert(os.getenv('SIM_NONCE'))); emu.stop(index>#cases and failed==0 and 0 or 1) end
end,emu.eventType.endFrame)
