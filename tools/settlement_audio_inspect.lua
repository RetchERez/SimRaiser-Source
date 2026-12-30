-- Read-only SNES/APU state inspection from an isolated resumed state.
local out=assert(os.getenv('SIM_OUT'));local frame=0
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local function inspect()
 local state=emu.getState();local keys={}
 for k,v in pairs(state)do keys[#keys+1]=tostring(k)..'='..tostring(v)end
 table.sort(keys);file('audio-state-'..frame..'.txt',table.concat(keys,'\n')..'\n')
 local types={}
 for k,v in pairs(emu.memType)do
  types[#types+1]=tostring(k)..'='..tostring(v)
 end
 table.sort(types);file('memory-types.txt',table.concat(types,'\n')..'\n')
 local ports={};for a=0x2140,0x2143 do ports[#ports+1]=string.format('%04X=%02X',a,emu.read(a,emu.memType.snesDebug))end
 file('cpu-ports-'..frame..'.txt',table.concat(ports,'\n')..'\n')
 for k,v in pairs(emu.memType)do
  local low=tostring(k):lower()
  if low:find('spc')and not low:find('dsp')then
   local size=emu.getMemorySize(v)
   if size>0 and size<=65536 then
    local bytes={};for i=0,size-1 do bytes[#bytes+1]=string.char(emu.read(i,v))end
    file('memory-'..tostring(k)..'-'..frame..'.bin',table.concat(bytes))
   end
  end
 end
end
emu.addEventCallback(function()frame=frame+1;if frame==1 or frame==60 or frame==300 then inspect()end end,emu.eventType.endFrame)
