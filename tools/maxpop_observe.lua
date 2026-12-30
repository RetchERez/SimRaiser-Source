-- Read-only growth/census/walker/audio observation after explicit initial fixture.
local out=assert(os.getenv('SIM_OUT'));local frame=0
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local f=assert(io.open(out..'/maxpop.tsv','w'))
f:write('frame\ttown\tpopulation\tsouls\tfood\thold\thourglasses\tarrivals\tempty\tphase\treason\tfree\tclock\n')
local hours,sounds=0,0
emu.addMemoryCallback(function()hours=hours+1 end,emu.callbackType.exec,0x1fc400)
for _,addr in ipairs({0x00035a,0x7e035a})do emu.addMemoryCallback(function(a,v)if v==0x9c then sounds=sounds+1 end end,emu.callbackType.write,addr)end
emu.addEventCallback(function()
 frame=frame+1
 if frame%120==0 then
  local town=w(0x7f7bf9);local empty=0
  for n=0,127 do if(r(0x7f6be9+town*512+n*4)&0x8f)==0x80 and r(0x7fa600+town*128+n)~=0 then empty=empty+1 end end
  f:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n',frame,town,w(0x7e021c+town*2),w(0x7f9efa+town*2),w(0x7f6b26+town*2),w(0x7f7cef+town*2),hours,sounds,empty,w(0x705802),w(0x705834),w(0x7f9f8c),w(0x7f91fe)));f:flush()
 end
end,emu.eventType.endFrame)
