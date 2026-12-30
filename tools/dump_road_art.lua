local out=assert(os.getenv('SIM_OUT'));local frame=0
local function binary(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
emu.addEventCallback(function()
 frame=frame+1;if frame~=60 then return end
 for _,name in ipairs({'snesVideoRam','snesCgRam'}) do
  local mt=assert(emu.memType[name],name);local size=name=='snesVideoRam' and 65536 or 512;local bytes={}
  for i=0,size-1 do bytes[#bytes+1]=string.char(emu.read(i,mt)) end;binary(name..'.bin',table.concat(bytes))
 end
 local f=assert(io.open(out..'/ppu-state.txt','w'));for k,v in pairs(emu.getState()) do if k:lower():find('bg') or k:lower():find('vram') then f:write(k..'='..tostring(v)..'\n') end end;f:close()
end,emu.eventType.endFrame)
