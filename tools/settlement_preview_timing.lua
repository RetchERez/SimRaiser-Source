-- Read-only final-build preview timing, using exported labels rather than PCs.
local out=assert(os.getenv('SIM_OUT'));local frame=0
local h=assert(io.open(assert(os.getenv('SIM_PREVIEW_SYMBOLS')),'r'))
local symbols=h:read('*a');h:close();local labels={}
for name,value in symbols:gmatch('"([%w_]+)"%s*:%s*(%d+)')do labels[name]=tonumber(value)end
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local f=assert(io.open(out..'/preview-timing.tsv','w'))
f:write('frame\tevent\tpc\tscanline\tforced_blank\tstage\towned\tready\tstack\n')
local function row(event)
 local s=emu.getState()
 f:write(string.format('%d\t%s\t%06X\t%d\t%s\t%d\t%d\t%d\t%04X\n',frame,event,s['cpu.k']*65536+s['cpu.pc'],s['ppu.scanline'],tostring(s['ppu.forcedBlank']),w(0x704c02),w(0x704c0c),w(0x704c7e),s['cpu.sp']));f:flush()
end
for _,name in ipairs({'after_native','uploaded','hide','done','restore'})do
 local pc=assert(labels[name],name)
 emu.addMemoryCallback(function()row(name)end,emu.callbackType.exec,pc)
end
emu.addMemoryCallback(function()row('native_graphics_finished')end,emu.callbackType.exec,0x02ac23)
local dma=assert(io.open(out..'/dma-timing.tsv','w'))
dma:write('frame\tpc\tscanline\tforced_blank\tchannels\tmode\tbbus\tbytes\n')
emu.addMemoryCallback(function(_,value)
 local s=emu.getState()
 dma:write(string.format('%d\t%06X\t%d\t%s\t%02X\t%02X\t%02X\t%d\n',frame,s['cpu.k']*65536+s['cpu.pc'],s['ppu.scanline'],tostring(s['ppu.forcedBlank']),value,r(0x004300),r(0x004301),w(0x004305)));dma:flush()
end,emu.callbackType.write,0x00420b)
emu.addEventCallback(function()frame=frame+1 end,emu.eventType.endFrame)
