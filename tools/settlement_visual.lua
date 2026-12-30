-- Controller builds one temple-connected road and vacant house.
-- Resource/clock fixtures isolate the admission boundary; no actor or house
-- record/population/occupancy writes are made by this diagnostic.
local out=assert(os.getenv('SIM_OUT'))
local f=0
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function ww(a,v)b(a,v);b(a+1,v>>8)end
local function write(n,s)local h=assert(io.open(out..'/'..n,'wb'));h:write(s);h:close()end
local trace=assert(io.open(out..'/settlement.tsv','w'))
trace:write('frame\tpopulation\toccupied\tperson_slot\tx\ty\tcomposition\n')
local seen,moved,admitted=false,false,false
local poses={};local beforeAdmission=false;local occupiedFrame=-1
local firstPerson=-1;local samples=0
local sound=assert(io.open(out..'/settlement-audio.tsv','w'));sound:write('frame\taddress\tvalue\tpc\tpopulation\n')
for _,address in ipairs({0x00035a,0x7e035a,0x002142})do
 emu.addMemoryCallback(function(ad,value)local s=emu.getState();sound:write(string.format('%d\t%06X\t%02X\t%02X%04X\t%d\n',f,ad,value,s['cpu.k'],s['cpu.pc'],w(0x7e021c)));sound:flush()end,emu.callbackType.write,address)
end
local mid=false
emu.addMemoryCallback(function()if f>=224 and not mid then write('midwalk.mst',emu.createSavestate());mid=true end end,emu.callbackType.exec,0x02ac51)
emu.addMemoryCallback(function()
 if f>=180 then ww(0x7f6b26,64);ww(0x7f9efa,8)end
end,emu.callbackType.exec,0x1fc400)
emu.addEventCallback(function()
 f=f+1
 if f==10 then ww(0x7f9f80,1);ww(0x7f9f82,15);ww(0x7f9f84,14);ww(0x7f9f86,0)end
 if f==70 then ww(0x7f9f82,15);ww(0x7f9f84,15);ww(0x7f9f86,0)end
 if f==130 then ww(0x7f9f82,16);ww(0x7f9f84,15);ww(0x7f9f86,1)end
 if f==180 then ww(0x7f6b26,64);ww(0x7f9efa,8);ww(0x7f91fe,710)end
 local occupied=r(0x7f6be9)==0x80 and r(0x7fa600)==0
 if occupied and not admitted then admitted=true;occupiedFrame=f;beforeAdmission=moved end
 local slot,x,y,picture=-1,0,0,0
 for a=0x7e0a00,0x7e0abe,0x26 do
  if w(a+14)==0 and(w(a+16)&0xc000)==0 and w(a+8)>=0xe85c and w(a+8)<0xe940 then
   slot=a&65535;x=w(a+10);y=w(a+12);picture=w(a+8);seen=true
   if firstPerson<0 then firstPerson=f end
   poses[x..','..y]=true
  end
 end
 local n=0;for _ in pairs(poses)do n=n+1 end;moved=n>=4
 if f%4==0 then trace:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%04X\n',f,w(0x7e021c),occupied and 1 or 0,slot,x,y,picture));trace:flush()end
 if f>=180 and f<=500 and f%16==0 then write('settler-'..f..'.png',emu.takeScreenshot())end
 if f==880 then
  write('settlement.json',string.format('{"native_person_seen":%s,"native_person_moved":%s,"movement_before_occupancy":%s,"occupied":%s,"occupied_frame":%d,"first_person_frame":%d,"distinct_native_positions":%d,"population":%d,"fixture":"Controller A places roads15,14+15,15 and house16,15; food64/souls8 at admission callback, clock710 once; no actor/house/population/occupancy writes."}',tostring(seen),tostring(moved),tostring(beforeAdmission),tostring(admitted),occupiedFrame,firstPerson,n,w(0x7e021c)))
 end
end,emu.eventType.endFrame)
