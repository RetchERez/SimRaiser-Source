-- Actual controller edits to a native starter-loop cell; no gameplay writes.
local frame,remaining,cool,held=0,0,0,nil
local applied=false
local tool=tonumber(os.getenv('RING_EDIT_TOOL')or'2')
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+r(a+1)*256 end
local function pulse(key)held=key;remaining=7;cool=22;return{[key]=true}end
function ringEditInput()
 if remaining>0 then remaining=remaining-1;return{[held]=true}end
 if cool>0 then cool=cool-1;return{}end
 if frame<30 or applied then return{}end
 if r(0x18)~=0 or r(0x19)~=1 then return{}end
 if w(0x7f9f8c)~=1 then
  if w(0x7f9215)==0 and w(0x7f9750)==0 then return pulse(w(0x0201)<0x8000 and'y'or'b')end
  return{}
 end
 if w(0x7f9f80)==0 then return pulse('select')end
 local x,y=w(0x7f9f82),w(0x7f9f84)
 if x<12 then return pulse('right')elseif x>12 then return pulse('left')
 elseif y<15 then return pulse('down')elseif y>15 then return pulse('up')end
 if w(0x7f9f86)~=tool then return pulse('r')end
 applied=true;return pulse('a')
end
emu.addEventCallback(function()emu.setInput(ringEditInput(),0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()frame=frame+1 end,emu.eventType.endFrame)
