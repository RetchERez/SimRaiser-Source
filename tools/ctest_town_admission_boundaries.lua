-- Expanded 324 synthetic food/soul threshold checks, all-six towns.
-- Diagnostic hold/food/soul fixtures around the actual native-hourglass hook.
local out=assert(os.getenv('SIM_OUT'))
local function r(a) return emu.read(a,emu.memType.snesDebug) end
local function w(a) return r(a)+256*r(a+1) end
local function b(a,v) emu.write(a,v&255,emu.memType.snesDebug) end
local function word(a,v) b(a,v); b(a+1,v>>8) end
local function binary(n,s) local f=assert(io.open(out..'/'..n,'wb')); f:write(s); f:close() end
local log=assert(io.open(out..'/admission.tsv','w'))
log:write('case\ttown\thold\tfood\tsouls_before\thouse_size\tempty_after\tpopulation_after\tsouls_after\tpass\n')
local cases={}
for town=0,5 do for hold=0,1 do for _,tier in ipairs({0,0x10,0x20}) do
 local size=tier==0x20 and 8 or tier==0x10 and 6 or 4
 for _,food in ipairs({size-1,size,size+1}) do for _,souls in ipairs({size-1,size,size+1}) do
  cases[#cases+1]={town=town,hold=hold,food=food,souls=souls,tier=tier}
 end end
end end end
local frame,index,failed=0,1,0
local snapshot={}; local active=false
local function remember(first,last) for a=first,last or first do snapshot[a]=r(a) end end
local function restore() for a,v in pairs(snapshot) do b(a,v) end; snapshot={} end
emu.addMemoryCallback(function()
 local c=cases[index]; if not c then return end
 snapshot={}; remember(0x7f6be7,0x7f77e6); remember(0x7fa600,0x7fa8ff); remember(0x7f7bf9,0x7f7bfc); remember(0x7e021c,0x7e0227); remember(0x7f6b18,0x7f6b23); remember(0x7f6b26,0x7f6b31); remember(0x7f9efa,0x7f9f05); remember(0x7f7cef,0x7f7cfa); remember(0x7f95c8,0x7f95f7); remember(0x7f9f57,0x7f9f62)
 word(0x7f7bf9,c.town); word(0x7f7bfb,c.town*2); word(0x7f6b18+c.town*2,1)
 for a=0x7f6be7,0x7f77e6 do b(a,0) end
 for a=0x7fa600,0x7fa8ff do b(a,0) end
 local rec=0x7f6be7+c.town*512
 b(rec,12); b(rec+1,12); b(rec+2,0x80|c.tier); b(rec+3,0x80); b(0x7fa600+c.town*128,1)
 if c.food>0 then b(rec+4,20); b(rec+5,20); b(rec+6,0x82); b(rec+7,0x80) end
 word(0x7e021c+c.town*2,2); word(0x7f6b26+c.town*2,c.food); word(0x7f9efa+c.town*2,c.souls); word(0x7f7cef+c.town*2,c.hold); word(0x7f9f57+c.town*2,0)
 for a=0x7f95c8,0x7f95f6,2 do word(a,0x8000) end
 active=true
end,emu.callbackType.exec,0x1fc400)
emu.addMemoryCallback(function()
 if not active then return end
 local c=cases[index]; local size=c.tier==0x20 and 8 or c.tier==0x10 and 6 or 4
 local admitted=c.hold==0 and c.food>=size and c.souls>=size
 local empty=r(0x7fa600+c.town*128); local population=w(0x7e021c+c.town*2); local souls=w(0x7f9efa+c.town*2)
 local passed=empty==(admitted and 0 or 1) and population==(admitted and 2+size or 2) and souls==(admitted and c.souls-size or c.souls)
 if not passed then failed=failed+1 end
 log:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%s\n',index,c.town,c.hold,c.food,c.souls,size,empty,population,souls,tostring(passed))); log:flush()
 restore(); index=index+1; active=false
end,emu.callbackType.exec,0x0382df)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb')); local data=f:read('*a'); f:close(); local id
id=emu.addMemoryCallback(function() assert(emu.loadSavestate(data)); emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff) end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1; word(0x7f91fe,719); for a=0x7f911f,0x7f9136 do b(a,255) end
 if index>#cases or frame>=4000 then log:close(); binary('final.png',emu.takeScreenshot()); local s=string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame); binary('summary.txt',s); emu.log(s); binary('complete.txt',assert(os.getenv('SIM_NONCE'))); emu.stop(index>#cases and failed==0 and 0 or 1) end
end,emu.eventType.endFrame)
