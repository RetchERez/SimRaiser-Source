-- Read-only snapshot before the controller places the next building.
local frame=0
emu.addEventCallback(function()
 frame=frame+1
 if frame==60 then
  local s={};for a=0x7fb100,0x7fb13e,2 do s[#s+1]=string.char(emu.read(a,emu.memType.snesDebug))end
  local f=assert(io.open(os.getenv('SIM_OUT')..'/counter-before.txt','wb'));f:write(table.concat(s));f:close()
 end
end,emu.eventType.endFrame)
