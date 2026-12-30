-- Fresh screenshot only after native town entry and the idle hint are visible.
local count=0;local taken=false
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
emu.addEventCallback(function()
 local wanted=tonumber(os.getenv('ONLINE_TOWN'));local text=''
 for a=0x7fb6a2,0x7fb6bc,2 do text=text..(r(a)==0xc6 and'='or string.char(r(a)))end
 if r(0x18)==0 and r(0x19)==wanted and w(0x7f9f8c)==1 and w(0x7f9f80)==0 and text=='SELECT = BUILD'then count=count+1 else count=0 end
 if count==30 and not taken then
  taken=true;local f=assert(io.open(os.getenv('SIM_OUT')..'/fresh-town.png','wb'));f:write(emu.takeScreenshot());f:close()
 end
end,emu.eventType.endFrame)
