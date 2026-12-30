-- Read-only placement diagnostics; all synthetic prerequisites are in fixture.
local f=assert(io.open(os.getenv('SIM_OUT')..'/placement.tsv','w'));local frame=0
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+r(a+1)*256 end
local function model(name)
 local bytes={}
 for _,range in ipairs({{0x7f2000,0x7f37ff},{0x7f3800,0x7f4fff},{0x7f6800,0x7f6aff},{0x7f6be7,0x7f77e6},{0x7fa000,0x7fa8ff},{0x704000,0x704bff}})do
  for addr=range[1],range[2]do bytes[#bytes+1]=string.char(r(addr))end
 end
 local f=assert(io.open(os.getenv('SIM_OUT')..'/'..name,'wb'));f:write(table.concat(bytes));f:close()
end
local beforeAction,afterAction=false,false
emu.addMemoryCallback(function()
 if frame>=80 and not beforeAction and w(0x7f9f8e)>0 then model('before-action-model.bin');beforeAction=true end
end,emu.callbackType.exec,0x1fb200)
local actions=assert(io.open(os.getenv('SIM_OUT')..'/action-feedback.tsv','w'))
actions:write('frame\tvalue\tbank\tpc\n')
emu.addMemoryCallback(function(addr,value)
 if frame<80 then return end
 if beforeAction and not afterAction and value~=0 then model('after-action-model.bin');afterAction=true end
 local s=emu.getState();actions:write(string.format('%d\t%d\t%d\t%d\n',frame,value,s['cpu.k'],s['cpu.pc']));actions:flush()
end,emu.callbackType.write,0x7f9f90)
f:write('frame\tvalid\treason\tfeedback\trecords\n')
emu.addEventCallback(function()
 frame=frame+1
 if frame%15==0 then
  local n=0;for slot=0,127 do if(r(0x7f6be9+slot*4)&0x80)~=0 then n=n+1 end end
  f:write(string.format('%d\t%d\t%d\t%d\t%d\n',frame,w(0x704c08),w(0x704c86),w(0x7f9f90),n));f:flush()
 end
 if frame==60 then
  local p=assert(io.open(os.getenv('SIM_OUT')..'/before-placement.png','wb'));p:write(emu.takeScreenshot());p:close()
  local bytes={}
  for _,range in ipairs({{0x7f2000,0x7f37ff},{0x7f3800,0x7f4fff},{0x7f6800,0x7f6aff},{0x7f6be7,0x7f77e6},{0x7fa000,0x7fa8ff},{0x704000,0x704bff}})do
   for addr=range[1],range[2]do bytes[#bytes+1]=string.char(r(addr))end
  end
  local f=assert(io.open(os.getenv('SIM_OUT')..'/before-model.bin','wb'));f:write(table.concat(bytes));f:close()
 end
end,emu.eventType.endFrame)
