-- Read-only instrumentation of native HP changes/recovery and AI decisions.
local out=assert(os.getenv('SIM_OUT'))
local file=assert(io.open(out..'/health-native.tsv','w'))
file:write('frame\tevent\tpc\thp\tmaxhp\tqueue\tinput\tsafety\trest\tx\ty\n')
local frame=0
local function r(a) return emu.read(a,emu.memType.snesDebug) end
local function w(a) return r(a)+256*r(a+1) end
local function row(event,pc)
 file:write(string.format('%d\t%s\t%06X\t%d\t%d\t%d\t%04X\t%d\t%d\t%d\t%d\n',frame,event,pc or 0,r(0x7e0286),r(0x7e0287),r(0x7e0b04),w(0x7e00a0),w(0x7fa928),w(0x7fa922),w(0x7e0aee),w(0x7e0af0)))
 file:flush()
end
for _,pc in ipairs({0x01b0d9,0x038292,0x01b264,0x03b4a0}) do
 emu.addMemoryCallback(function(address) row('native',address) end,emu.callbackType.exec,pc)
end
emu.addEventCallback(function() frame=frame+1; if frame%30==0 then row('sample',0) end end,emu.eventType.endFrame)

