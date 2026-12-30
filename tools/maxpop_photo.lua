-- Controller-only cursor positioning for a clear native maximum-town screenshot.
local targetX=assert(tonumber(os.getenv('MAX_PHOTO_X')));local targetY=assert(tonumber(os.getenv('MAX_PHOTO_Y')))
local frame,held,untilFrame,nextFrame=0,nil,0,0
local function w(a)return emu.read(a,emu.memType.snesDebug)+256*emu.read(a+1,emu.memType.snesDebug)end
function maxpopPhotoInput(state)
 if frame<untilFrame then return{[held]=true}end
 if frame<nextFrame then return{}end
 local x,y=w(0x7f9f82),w(0x7f9f84);local key=nil
 if x<targetX then key='right'elseif x>targetX then key='left'elseif y<targetY then key='down'elseif y>targetY then key='up'end
 if key then held=key;untilFrame=frame+4;nextFrame=frame+24;return{[key]=true}end
 return{}
end
emu.addEventCallback(function()frame=frame+1 end,emu.eventType.endFrame)
