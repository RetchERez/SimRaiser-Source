-- Read-only native Save/menu/dialogue ownership checks for the shortcut hint.
local frame,saves,modal,hinted,violations=0,0,0,0,0
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
emu.addMemoryCallback(function()saves=saves+1 end,emu.callbackType.exec,0x03a837)
emu.addEventCallback(function()
 frame=frame+1;local text=''
 for a=0x7fb6a2,0x7fb6bc,2 do text=text..(r(a)==0xc6 and'='or string.char(r(a)))end
 local has=text=='SELECT = BUILD'
 if w(0x7f9f8c)==0 or w(0x7f9215)~=0 or w(0x7f9750)~=0 then
  modal=modal+1;if has then violations=violations+1 end
 elseif has then hinted=hinted+1 end
 local f=assert(io.open(out..'/hint-monitor.json','w'))
 f:write(string.format('{"frames":%d,"native_completed_saves":%d,"modal_frames":%d,"hinted_free_frames":%d,"modal_hint_violations":%d}',frame,saves,modal,hinted,violations));f:close()
end,emu.eventType.endFrame)
