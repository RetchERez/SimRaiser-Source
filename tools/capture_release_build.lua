-- Real controller actions and unscaled emulator screenshots only.
local out=assert(os.getenv('SIM_OUT'));local f=0;local phase='observe';local start=nil
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function file(n,s)local h=assert(io.open(out..'/'..n,'wb'));h:write(s);h:close()end
local function idx(x,y)return(x&15)+(y&15)*16+(x&16)*16+(y&16)*32 end
local function counts()
 local homes,empty,food=0,0,0
 for n=0,127 do local flags=r(0x7f6be9+n*4)
  if(flags&0x8f)==0x80 then homes=homes+1;if r(0x7fa600+n)~=0 then empty=empty+1 end
  elseif(flags&0x80)~=0 and(flags&15)>=2 and(flags&15)<=5 then food=food+1 end
 end
 return homes,empty,food
end
local schedule={{1,'select'},{20,'down'},{50,'right'},{80,'right'},{110,'a'},
 {145,'right'},{175,'a'},{210,'right'},{240,'a'},{275,'right'},{305,'a'},
 {340,'up'},{370,'a'},{405,'up'},{435,'a'},{470,'left'},{500,'down'},
 {530,'r'},{560,'a'},{620,'b'}}
local positions={};local peopleSeen=false;local occupiedFrame=-1;local initialClock,initialSouls
local log=assert(io.open(out..'/capture.tsv','w'));log:write('frame\tphase\tclipframe\tmap\tfree\tclock\tsouls\tpop\thouses\tempty\tx\ty\ttool\n')
local stable=0;local shots=0
emu.clearCheats()
local h=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=h:read('*a');h:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()
 local input={};local map=r(0x7e0019)
 if phase=='observe'then
  for first,key in pairs({[30]='up',[90]='right',[150]='right',[210]='b'})do if f>=first and f<first+8 then input[key]=true end end
  if map==8 or map==1 and w(0x7f9f8c)==0 and w(0x7f9215)==0 and w(0x7f9750)==0 then
   if f%120<8 then input.b=true end
  end
 elseif phase=='capture'then
  local t=f-start
  for _,op in ipairs(schedule)do if t>=op[1]and t<op[1]+8 then input[op[2]]=true end end
 end
 emu.setInput(input,0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 f=f+1;local homes,empty,food=counts();local t=start and f-start or -1
 if phase=='observe'and f>=1500 then
  if r(0x7e0018)==0 and r(0x7e0019)==1 and w(0x7f9f8c)==1 and w(0x7f9750)==0 and w(0x7f9215)==0 and w(0x7e021c)==2 and homes==0 then stable=stable+1 else stable=0 end
  if stable>=60 then phase='wait';file('after-observe.png',emu.takeScreenshot())end
 end
 if phase=='wait'and w(0x7f9f8c)==1 and w(0x7f9efa)>=4 and w(0x7f91fe)>=360 and w(0x7f91fe)<=390 then
  phase='capture';start=f;initialClock=w(0x7f91fe);initialSouls=w(0x7f9efa)
 end
 if phase=='capture'then
  t=f-start
  for slot=0x7e0a00,0x7e0abe,0x26 do
   if w(slot+14)==0 and(w(slot+16)&0xc000)==0 and w(slot+20)==0x5354 then
    peopleSeen=true;positions[w(slot+10)..','..w(slot+12)]=true
   end
  end
  if w(0x7e021c)>2 and occupiedFrame<0 then occupiedFrame=t;file('arrival.png',emu.takeScreenshot())end
  if t==315 or t==550 or t==590 or t==899 then file('still-'..t..'.png',emu.takeScreenshot())end
  if t>=1 and t<=900 and(t-1)%3==0 then
   file(string.format('frames/%03d.png',shots),emu.takeScreenshot());shots=shots+1
  end
 end
 if f%30==0 then
  log:write(string.format('%d\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n',f,phase,t,r(0x7e0019),w(0x7f9f8c),w(0x7f91fe),w(0x7f9efa),w(0x7e021c),homes,empty,w(0x7f9f82),w(0x7f9f84),w(0x7f9f86)));log:flush()
 end
 if phase=='capture'and t>=900 then
  phase='finished'
  local n=0;for _ in pairs(positions)do n=n+1 end
  local roads=true;for _,p in ipairs({{16,15},{17,15},{18,15},{19,15},{19,14},{19,13}})do local tile=r(0x7f2000+idx(p[1],p[2]));roads=roads and tile>=0xd0 and tile<=0xda end
  file('capture.json',string.format('{"completed":true,"emulated_frames":900,"png_frames":%d,"capture_start":%d,"initial_clock":%d,"initial_souls":%d,"final_population":%d,"houses":%d,"empty_houses":%d,"food_buildings":%d,"native_person_seen":%s,"native_person_positions":%d,"population_growth_clipframe":%d,"roads_connected":%s,"map":%d,"sample_base":%d,"gameplay_data_writes":false}',shots,start,initialClock,initialSouls,w(0x7e021c),homes,empty,food,tostring(peopleSeen),n,occupiedFrame,tostring(roads),r(0x7e0019),w(0x7e0358)))
  file('complete.txt',assert(os.getenv('SIM_NONCE')));log:close();emu.stop(0)
 elseif f>=18000 then file('failed.png',emu.takeScreenshot());file('capture.json','{"completed":false}');log:close();emu.stop(1)end
end,emu.eventType.endFrame)
