-- Acknowledge pending native town offerings; stop pressing when free SIM owns input.
local frame=0
local function w(a)return emu.read(a,emu.memType.snesDebug)+256*emu.read(a+1,emu.memType.snesDebug)end
function maxpopAckInput(state)
 if w(0x7f9f8c)==1 then return{}end
 if frame%90<16 and w(0x7f9215)==0 then return{b=true}end
 return{}
end
emu.addEventCallback(function()frame=frame+1 end,emu.eventType.endFrame)
