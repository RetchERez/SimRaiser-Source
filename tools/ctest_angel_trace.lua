-- Read-only native combat and AI instrumentation, layered over controller bot.
dofile('tools/ctest_natural_controller.lua')
local out=assert(os.getenv('SIM_OUT'))
local file=assert(io.open(out..'/angel-trace.tsv','w'))
file:write('frame\tevent\tpc\thp\tmaxhp\tqueue\tinput\tsafety\trest\ttarget\tdelay\tchase\tshot\tx\ty\thomex\thomey\tangelstate\tarrowstate\tfree\tactors\n')
local frame=0
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function row(event,pc)
 local actors={}
 for a=0x7e0b30,0x7e103c,0x26 do
  local cls=r(a+14)
  if cls>=0x12 and cls<=0x15 and (w(a+16)&0xc000)==0 then
   actors[#actors+1]=string.format('%04X:%02X:%04X:%d:%d:%04X:%d',a&0xffff,cls,w(a+16),w(a+10),w(a+12),w(a+18),r(a+36))
  end
 end
 file:write(string.format('%d\t%s\t%06X\t%d\t%d\t%d\t%04X\t%d\t%d\t%04X\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%04X\t%04X\t%d\t%s\n',frame,event,pc or 0,r(0x7e0286),r(0x7e0287),r(0x7e0b04),w(0x7e00a0),w(0x7fa928),w(0x7fa922),w(0x7fa91a),w(0x7fa91e),w(0x7fa920),w(0x7fa91c),w(0x7e0aee),w(0x7e0af0),w(0x7fa914),w(0x7fa916),w(0x7e0af4),w(0x7e0b1c),w(0x7f9f8c),table.concat(actors,',')))
 file:flush()
end
for _,pc in ipairs({0x01b0d9,0x038292,0x01b264,0x03b4a0,0x03bb04}) do
 emu.addMemoryCallback(function(address)row('native',address)end,emu.callbackType.exec,pc)
end
emu.addMemoryCallback(function(address,value)
 local s=emu.getState();row('hpwrite:'..tostring(value),s['cpu.k']*65536+s['cpu.pc'])
end,emu.callbackType.write,0x7e0286)
emu.addMemoryCallback(function()if w(0x7f9f8c)==1 then row('ai',0x1fb104)end end,emu.callbackType.exec,0x1fb104)
emu.addEventCallback(function()frame=frame+1;if frame%30==0 then row('sample',0)end end,emu.eventType.endFrame)
