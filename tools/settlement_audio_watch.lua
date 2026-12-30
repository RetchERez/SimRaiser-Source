-- Read-only watch of the native sample-base corruption during controller play.
dofile(assert(os.getenv('SETTLEMENT_WATCH_CONTROLLER')))
local out=assert(os.getenv('SIM_OUT'));local frame=0;local captured=false
local borrowedInput,borrowedPreview=0,0
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
for _,addr in ipairs({0x000359,0x7e0359})do
 emu.addMemoryCallback(function(a,v)
  if captured or v==0x79 then return end
  captured=true;local s=emu.getState();local keys={}
  for k,value in pairs(s)do if tostring(k):match('^cpu%.')then keys[#keys+1]=tostring(k)..'='..tostring(value)end end
  table.sort(keys)
  file('sample-base-writer.txt',string.format('frame=%d\naddress=%06X\nvalue=%02X\n',frame,a,v)..table.concat(keys,'\n')..'\n')
  file('sample-base-writer.mst',emu.createSavestate())
 end,emu.callbackType.write,addr)
end
for _,entry in ipairs({{0x228000,'input'},{0x1ff804,'preview'}})do
 emu.addMemoryCallback(function()
  local s=emu.getState()['cpu.sp']
  if s>=0x300 and s<0x600 then
   if entry[2]=='input'then borrowedInput=borrowedInput+1 else borrowedPreview=borrowedPreview+1 end
  end
 end,emu.callbackType.exec,entry[1])
end
emu.addEventCallback(function()
 frame=frame+1
 if frame==tonumber(os.getenv('SIM_FRAMES'))then
  local lo=emu.read(0x7e0358,emu.memType.snesDebug);local hi=emu.read(0x7e0359,emu.memType.snesDebug)
  file('sample-base-review.json',string.format('{"frames":%d,"sample_base":%d,"corrupt_write_seen":%s,"borrowed_input_entries":%d,"borrowed_preview_entries":%d}\n',frame,lo+hi*256,tostring(captured),borrowedInput,borrowedPreview))
 end
end,emu.eventType.endFrame)
