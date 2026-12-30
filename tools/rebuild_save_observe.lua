local out=assert(os.getenv('SIM_OUT'));local frame=0
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local f=assert(io.open(out..'/population.tsv','w'));f:write('frame\tevent\tclock\tpopulation\tfood\tsouls\thold\thouses\tempty\n')
local function row(event)
 local houses,empty=0,0
 for n=0,127 do local a=0x7f6be7+n*4;if (r(a+2)&0x8f)==0x80 then houses=houses+1;if r(0x7fa600+n)~=0 then empty=empty+1 end end end
 f:write(string.format('%d\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n',frame,event,w(0x7f91fe),w(0x7e021c),w(0x7f6b26),w(0x7f9efa),w(0x7f7cef),houses,empty));f:flush()
end
emu.addMemoryCallback(function()row('before_hourglass')end,emu.callbackType.exec,0x1fc400)
emu.addMemoryCallback(function()row('after_hourglass')end,emu.callbackType.exec,0x0382df)
emu.addEventCallback(function()frame=frame+1;if frame%120==0 then row('sample')end end,emu.eventType.endFrame)

-- Isolate housing/clock from destruction; never changes houses, food, souls or clock.
emu.addEventCallback(function()
 for a=0x7e0b30,0x7e103c,0x26 do
  local cls=r(a+14);if cls>=0x12 and cls<=0x15 then emu.write(a+16,0,emu.memType.snesDebug);emu.write(a+17,0x40,emu.memType.snesDebug)end
 end
end,emu.eventType.endFrame)
if os.getenv('SIM_SAVE_FREEZE_CLOCK')=='1' then
 emu.addEventCallback(function()emu.write(0x7f91fe,0,emu.memType.snesDebug);emu.write(0x7f91ff,0,emu.memType.snesDebug)end,emu.eventType.endFrame)
end
