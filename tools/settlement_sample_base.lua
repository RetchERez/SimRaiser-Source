-- Read-only watch of the native SPC sample destination base, including mirrors.
local traceFrame=0
local log=assert(io.open(out..'/sample-base-writes.tsv','w'))
log:write('frame\taddress\tvalue\tPC\tA\tX\tY\tDB\tD\tSP\tP\tbase_before\tstack32\n')
for _,bank in ipairs({0,1,2,3,0x7e,0x80,0x81,0x82,0x83})do
 emu.addMemoryCallback(function(addr,value)
  local s=emu.getState();local stack={}
  for n=1,32 do stack[#stack+1]=string.format('%02X',r(0x7e0000+((s['cpu.sp']+n)&65535)))end
  log:write(string.format('%d\t%06X\t%02X\t%02X%04X\t%04X\t%04X\t%04X\t%02X\t%04X\t%04X\t%02X\t%04X\t%s\n',traceFrame,addr,value,s['cpu.k'],s['cpu.pc'],s['cpu.a'],s['cpu.x'],s['cpu.y'],s['cpu.dbr'],s['cpu.d'],s['cpu.sp'],s['cpu.ps'],w(0x7e0358),table.concat(stack,' ')));log:flush()
 end,emu.callbackType.write,bank*65536+0x358,bank*65536+0x359)
end
emu.addEventCallback(function()
 traceFrame=traceFrame+1
 if traceFrame%600==0 then
  local h=assert(io.open(out..'/sample-base-progress.txt','w'));h:write('frame='..traceFrame..' base='..string.format('%04X',w(0x7e0358)));h:close()
 end
end,emu.eventType.endFrame)
