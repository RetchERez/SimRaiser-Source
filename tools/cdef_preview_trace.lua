-- Read-only preview/NMI scheduling trace; fixture terrain is supplied separately.
local out=assert(os.getenv('SIM_OUT'))
local f=assert(io.open(out..'/preview-state.tsv','w'))
f:write('frame\tevent\tpc\tline\thclock\tstage\towned\tprogress\tready\tblock\tpal\tallocation\toamcount\tusedpalettes\n')
local frame=0
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function row(event)
 local s=emu.getState()
 local used=0;for offset=0,w(0x7e0098)-1,4 do used=used|(1<<((r(0x7e0383+offset)>>1)&7))end
 f:write(string.format('%d\t%s\t%06X\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%02X\n',frame,event,s['cpu.k']*65536+s['cpu.pc'],s['ppu.scanline'],s['ppu.cycle'] or 0,w(0x704c02),w(0x704c0c),w(0x704c7c),w(0x704c7e),w(0x704c0e),w(0x704c10),w(0x704c7a),w(0x7e0098),used))
 f:flush()
end
for pc,event in pairs({[0x1f8c10]='finalize',[0x1ff804]='preview_nmi',[0x1ff94b]='uploaded',[0x1ff956]='hide',[0x1ff95f]='nmi_done',[0x02ac23]='native_nmi_done'})do
 emu.addMemoryCallback(function()row(event)end,emu.callbackType.exec,pc)
end
emu.addMemoryCallback(function()row('ready_write')end,emu.callbackType.write,0x704c7e)
emu.addMemoryCallback(function()row('ownership_write')end,emu.callbackType.write,0x704c0c)
emu.addEventCallback(function()frame=frame+1;if frame%30==0 then row('sample')end end,emu.eventType.endFrame)
