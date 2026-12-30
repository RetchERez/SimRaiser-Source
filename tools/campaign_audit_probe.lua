-- Isolated diagnostic inputs around unmodified native story producers.
-- These are synthetic boundary fixtures, never a naturally played campaign.
local out=assert(os.getenv('SIM_OUT'))
local function r(a) return emu.read(a,emu.memType.snesDebug) end
local function w(a) return r(a)+256*r(a+1) end
local function b(a,v) emu.write(a,v&255,emu.memType.snesDebug) end
local function word(a,v) b(a,v); b(a+1,v>>8) end
local function binary(name,data) local f=assert(io.open(out..'/'..name,'wb')); f:write(data); f:close() end
local cases={}
local towns={'Fillmore','Bloodpool','Kasandora','Aitos','Marahna','Northwall'}
local lists={}
for town=0,5 do
 local p=w(0x03f531+town*2); lists[town]={}
 while r(0x030000+p)~=255 do
  local threshold=w(0x030000+p); local event=r(0x030000+p+2)
  lists[town][#lists[town]+1]={threshold,event}
  for _,delta in ipairs({-1,0,1}) do cases[#cases+1]={kind='population',town=town,value=threshold+delta,event=event,threshold=threshold} end
  p=p+3
 end
end
for town=0,5 do
 local p=w(0x03f59d+town*2)
 while r(0x030000+p)~=255 do
  local x,y,event=r(0x030000+p),r(0x030000+p+1),r(0x030000+p+2)
  for _,value in ipairs({0,0x800,0x840,0xa00,0xa40,0x100,0x900,0xffff}) do
   cases[#cases+1]={kind='road',town=town,value=value,event=event,x=x,y=y}
  end
  p=p+3
 end
end
local report=assert(io.open(out..'/native-producers.tsv','w'))
report:write('case\tkind\ttown\tvalue\tevent\tthreshold\tx\ty\tactual\texpected\tpass\n')
local frame,index,failures=0,1,0
local snapshot={}; local phase=false
local function remember(a,last) for address=a,last or a do snapshot[address]=r(address) end end
local function restore() for a,v in pairs(snapshot) do b(a,v) end; snapshot={} end
local function setup(c)
 snapshot={}; remember(0x7f7bf9,0x7f7bfc); remember(0x7f9107,0x7f914f)
 remember(0x7f9202,0x7f9203); remember(0x7f7c29,0x7f7c2c)
 remember(0x7e021c+c.town*2,0x7e021d+c.town*2)
 word(0x7f7bf9,c.town); word(0x7f7bfb,c.town*2)
 for a=0x7f9107,0x7f911e do b(a,0) end
 if c.kind=='population' then word(0x7e021c+c.town*2,c.value)
 else c.address=0x7f6800+c.town*128+c.y*16+c.x*2; remember(c.address,c.address+1); word(c.address,c.value) end
end
local function finish(c)
 local actual={}; local expected={}
 for n=0,23 do actual[n]=r(0x7f9107+n); expected[n]=0 end
 local function set(event) local byte=c.town*4+(event>>3); expected[byte]=expected[byte]|(0x80>>(event&7)) end
 if c.kind=='population' then for _,rec in ipairs(lists[c.town]) do if c.value>rec[1] then set(rec[2]) end end
 elseif (c.value&0x800)~=0 and (c.value&0x240)==0 then set(c.event) end
 local passed=true; for n=0,23 do if actual[n]~=expected[n] then passed=false end end
 if not passed then failures=failures+1 end
 report:write(string.format('%d\t%s\t%s\t%d\t%d\t%d\t%d\t%d\t%02X\t%02X\t%s\n',index,c.kind,towns[c.town+1],c.value,c.event,c.threshold or -1,c.x or -1,c.y or -1,actual[c.town*4+(c.event>>3)],expected[c.town*4+(c.event>>3)],tostring(passed))); report:flush()
 restore(); phase=false; index=index+1
end
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb')); local data=f:read('*a'); f:close()
local resumeId
resumeId=emu.addMemoryCallback(function() assert(emu.loadSavestate(data)); emu.removeMemoryCallback(resumeId,emu.callbackType.exec,0x008000,0xffffff) end,emu.callbackType.exec,0x008000,0xffffff)
emu.addMemoryCallback(function()
 -- Block unrelated modal stories only during this diagnostic harness.
 for a=0x7f911f,0x7f9136 do b(a,255) end
 local c=cases[index]
 if c and c.kind=='population' then setup(c); phase=true end
end,emu.callbackType.exec,0x03e122)
emu.addMemoryCallback(function()
 local c=cases[index]
 if phase and c and c.kind=='population' then finish(c) end
 c=cases[index]
 if c and c.kind=='road' then setup(c); phase=true end
end,emu.callbackType.exec,0x03e15d)
emu.addMemoryCallback(function()
 local c=cases[index]
 if phase and c and c.kind=='road' then finish(c) end
end,emu.callbackType.exec,0x03e19c)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=3000 then
  report:close()
  binary('final.png',emu.takeScreenshot())
  local summary=string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failures,frame)
  binary('summary.txt',summary); emu.log(summary)
  binary('complete.txt',assert(os.getenv('SIM_NONCE')))
  emu.stop(index>#cases and failures==0 and 0 or 1)
 end
end,emu.eventType.endFrame)
