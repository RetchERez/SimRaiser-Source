-- Native Observe entry, controller roads/homes, and read-only settler evidence.
-- The only writes are one-time world eligibility at frame10 (plus coherent
-- level16 HP/SP when requested); never terrain, houses, population, souls or clocks.
local out=assert(os.getenv('SIM_OUT'));local town=assert(tonumber(os.getenv('SETTLEMENT_TOWN')))
local frame,held,left,cool=0,nil,0,0
local entered=false;local entryPop,entryX,entryY;local jobs={};local job=1;local applied=false
local houseSeen,emptySeen,occupiedSeen,personSeen,movedBeforeGrowth=false,false,false,false,false
local poses={};local poseCount=0;local maxPop=0;local maxFood=0;local maxSupport=0
local arrivals=0;local hourglasses=0;local requests,forwards=0,0;local lastRequest=-1
local counterAtPerson=nil
local firstPerson,firstGrowth=-1,-1;local roadActions=0;local replans=0;local planEnded=0
local sunStart,sunCast,sunSP=nil,nil,nil;local sunAttempts=0
local completeFrame=nil;local success=false;local maxFrames=assert(tonumber(os.getenv('SIM_FRAMES')))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function file(n,s)local h=assert(io.open(out..'/'..n,'wb'));h:write(s);h:close()end
local function idx(x,y)return(x&15)+(y&15)*16+(x&16)*16+(y&16)*32 end
local function tile(x,y)return r(0x7f2000+town*1024+idx(x,y))end
local function temple(t)return t==0xc2 or t==0xc3 or t==0xca or t==0xcb end
local function road(t)return t>=0xd0 and t<=0xda end
local log=assert(io.open(out..'/town-settlement.tsv','w'))
log:write('frame\tpopulation\tsouls\tfood\tfood_records\thouses\tempty\toccupied\tphase\tperson\tx\ty\tposes\tarrivals\trequests\tforwards\tfree\tjob\treason\thold\tcivilization\tminimum_empty_family\n')
local acts=assert(io.open(out..'/controller.tsv','w'));acts:write('frame\tjob\tx\ty\ttool\tbutton\n')
local audio=assert(io.open(out..'/audio.tsv','w'));audio:write('frame\taddress\tvalue\tpopulation\tpc\n')
for _,addr in ipairs({0x00035a,0x7e035a,0x002142})do
 emu.addMemoryCallback(function(a,v)
  if v~=0x9c then return end
  local s=emu.getState();local pop=w(0x7e021c+town*2)
  audio:write(string.format('%d\t%06X\t%02X\t%d\t%02X%04X\n',frame,a,v,pop,s['cpu.k'],s['cpu.pc']));audio:flush()
  if entered and pop>(entryPop or 2)then
   if a==0x002142 then forwards=forwards+1 elseif lastRequest~=frame then requests=requests+1;lastRequest=frame end
  end
 end,emu.callbackType.write,addr)
end
emu.addMemoryCallback(function()if entered then hourglasses=hourglasses+1 end end,emu.callbackType.exec,0x1fc400)
local entryOnly=os.getenv('TEMPLE_RING_ENTRY_ONLY')=='1'
local ringPassed=false
local function snapshotRing()
 local ox=w(0x03d2e2+town*2)*4;local oy=w(0x03d2ee+town*2)*4
 local cells={};local total=0;local good=0;local center=0;local natural=0
 local arts={0xd0,0xd1,0xd0,0xd5,0xd1,0xd1,0xd2,0xd9,0xd0,0xd4,0xd0,0xd8,0xd3,0xd7,0xd6,0xda}
 for dy=0,3 do for dx=0,3 do
  local t=tile(ox+dx,oy+dy)
  if dx==0 or dx==3 or dy==0 or dy==3 then
   total=total+1;if road(t)then good=good+1 end
   local mask=0
   for _,d in ipairs({{0,-1,1},{1,0,2},{0,1,4},{-1,0,8}})do
    local n=tile(ox+dx+d[1],oy+dy+d[2])
    if road(n)or n==0xe1 and(d[3]&5)~=0 or n==0xe2 and(d[3]&10)~=0 then mask=mask|d[3]end
   end
   local expected=arts[mask+1];if t==expected then natural=natural+1 end
   cells[#cells+1]=string.format('{"x":%d,"y":%d,"tile":%d,"expected":%d}',ox+dx,oy+dy,t,expected)
  elseif temple(t)then center=center+1 end
 end end
 ringPassed=good==12 and center==4 and natural==12
 file('temple-ring.json',string.format('{"passed":%s,"town":%d,"road_cells":%d,"expected_road_cells":12,"temple_cells":%d,"natural_road_cells":%d,"origin":[%d,%d],"cells":[%s],"method":"Read-only snapshot at first native free town entry, before any controller construction."}',tostring(ringPassed),town,good,center,natural,ox,oy,table.concat(cells,',')))
end
local function counts()
 local homes,empty,occupied,food,minFamily=0,0,0,0,0
 for n=0,127 do local f=r(0x7f6be9+town*512+n*4)
  if(f&0x8f)==0x80 then homes=homes+1;if r(0x7fa600+town*128+n)==0 then occupied=occupied+1 else empty=empty+1;local size=(f&0x30)==0x20 and 8 or(f&0x30)==0x10 and 6 or 4;if minFamily==0 or size<minFamily then minFamily=size end end
  elseif(f&0x80)~=0 and(f&15)>=2 and(f&15)<=5 then food=food+1 end
 end
 return homes,empty,occupied,food,minFamily
end
local function pulse(k)
 held=k;left=7;cool=5
 acts:write(string.format('%d\t%d\t%d\t%d\t%d\t%s\n',frame,job,w(0x7f9f82),w(0x7f9f84),w(0x7f9f86),k));acts:flush()
 return {[k]=true}
end
local function plan()
 jobs={};job=1;applied=false
 local rx=w(0x03d2e2+town*2)*4+2;local ry=w(0x03d2ee+town*2)*4+2
 local root=ry*32+rx;local blocked,virtualRoad={},{};local lines={}
 for home=1,4 do
  local queue={root};local head=1;local parents={[root]=-1};local distance={[root]=0};local candidates={}
  while queue[head]do
   local n=queue[head];head=head+1;local x,y=n%32,n//32
   if distance[n]>=2 and distance[n]<=10 and tile(x,y)==8 and not virtualRoad[n]then
    local path={};local p=n;local newRoads=0
    while p~=root do path[#path+1]=p;p=parents[p]end
    for i=2,#path do local q=path[i];local t=tile(q%32,q//32);if t==8 and not virtualRoad[q]then newRoads=newRoads+1 end end
    if home>1 or newRoads>0 then candidates[#candidates+1]={n=n,path=path,d=distance[n],roads=newRoads}end
   end
   for _,d in ipairs({{1,0},{0,1},{-1,0},{0,-1}})do
    local xx,yy=x+d[1],y+d[2]
    if xx>=0 and xx<32 and yy>=0 and yy<32 then local q=yy*32+xx
     if parents[q]==nil and not blocked[q]then local t=tile(xx,yy)
      if t==8 or temple(t)or road(t)or virtualRoad[q]then parents[q]=n;distance[q]=distance[n]+1;queue[#queue+1]=q end
     end
    end
   end
  end
  table.sort(candidates,function(a,b)if a.d==b.d then return a.n<b.n end;return a.d<b.d end)
  local c=candidates[1];if not c then break end
  for i=#c.path,2,-1 do local q=c.path[i];local x,y=q%32,q//32
   if tile(x,y)==8 and not virtualRoad[q]then jobs[#jobs+1]={x=x,y=y,t=0};virtualRoad[q]=true;lines[#lines+1]='road '..x..','..y end
  end
  jobs[#jobs+1]={x=c.n%32,y=c.n//32,t=1};blocked[c.n]=true;lines[#lines+1]=string.format('house %d,%d distance %d',c.n%32,c.n//32,c.d)
 end
 file('plan-'..replans..'.txt','temple root '..rx..','..ry..'\n'..table.concat(lines,'\n')..'\n')
 if #jobs==0 and town==5 and sunAttempts<2 then sunAttempts=sunAttempts+1;sunStart=frame;sunSP=w(0x7e0282)end
end
function campaignInput(unused)
 if completeFrame or entryOnly and entered then return {}end
 if left>0 then left=left-1;return {[held]=true}end
 if cool>0 then cool=cool-1;return {}end
 if sunStart then
  local t=frame-sunStart
  if not sunCast and w(0x7e0282)<=sunSP-30 and w(0x7f9215)==0 then sunCast=frame;return {}end
  if sunCast then
   if frame-sunCast>300 and w(0x7f9f8c)==1 then sunStart=nil;sunCast=nil;plan();return {}end
   if frame-sunCast>90 and w(0x7f9f8c)==0 and w(0x7f9750)==0 and w(0x7f9215)==0 and(frame-sunCast)%120==0 then return pulse('b')end
   return {}
  end
  local schedule={[30]='b',[120]='down',[210]='down',[300]='right',[390]='right',[480]='right',[570]='b',[750]='b',[930]='b',[1110]='b',[1140]='right',[1200]='right',[1290]='b',[1470]='b',[1650]='b'}
  if schedule[t]then return pulse(schedule[t])end
  if t>1650 and w(0x7f9215)~=0 and t%120==90 then return pulse('b')end
  return {}
 end
 if not entered then
  if frame==30 then return pulse('up')end
  if frame==90 or frame==150 then return pulse('right')end
  if frame>=210 and frame%180==30 then return pulse('b')end
 end
 if r(0x7e0018)==0 and r(0x7e0019)==8 then local k=pulse('b');cool=60;return k end
 if r(0x7e0018)~=0 or r(0x7e0019)~=town+1 then return {}end
 if w(0x7f9f8c)~=1 then
  if w(0x7f9215)==0 then local k=pulse(w(0x7e0201)<0x8000 and'y'or'b');cool=45;return k end
  return {}
 end
 if not entered then
  local tx=w(0x03d2e2+town*2)*4+2;local ty=w(0x03d2ee+town*2)*4+2
  if frame<1200 or w(0x7f9750)~=0 or w(0x7e021c+town*2)<2 or w(0x7f7bf9)~=town or w(0x7f9f82)~=tx or w(0x7f9f84)~=ty then return {}end
  entered=true;entryPop=w(0x7e021c+town*2);entryX=tx;entryY=ty;file('entry.png',emu.takeScreenshot());snapshotRing();if entryOnly then return{}else plan()end
 end
 if sunStart then return {}end
 if w(0x7f9f80)~=1 then return pulse('select')end
 if applied then job=job+1;applied=false;if job>#jobs then planEnded=frame end;return {}end
 local j=jobs[job]
 if not j then
  local homes=counts()
  -- Northwall can destroy several batches before the Angel earns the first
  -- four-person family. Do not spend both bounded rebuilds before admission
  -- is affordable; credits are observed here and remain entirely native.
  local readyToRebuild=town~=5 or w(0x7f9efa+town*2)>=4
  if homes==0 and houseSeen and replans<2 and frame-planEnded>900 and readyToRebuild then replans=replans+1;plan()end
  return {}
 end
 local x,y=w(0x7f9f82),w(0x7f9f84)
 if x<j.x then return pulse('right')elseif x>j.x then return pulse('left')elseif y<j.y then return pulse('down')elseif y>j.y then return pulse('up')end
 if w(0x7f9f86)~=j.t then return pulse('r')end
 applied=true;if j.t==0 then roadActions=roadActions+1 end;return pulse('a')
end
emu.addEventCallback(function()
 frame=frame+1
 if frame==10 then
  word(0x7e0341,town+1);word(0x7e0291,16);word(0x7f6b18+town*2,1)
  word(0x7e0300,w(0x01b73c+town*4)+128);word(0x7e0302,w(0x01b73e+town*4)+128)
  if town==5 or os.getenv('SETTLEMENT_COHERENT_STATS')=='1'then b(0x7e001e,23);b(0x7e0286,23);b(0x7e0287,23);word(0x7e0282,320);word(0x7e0284,320)end
 end
 local homes,empty,occupied,food,minFamily=counts();local pop=w(0x7e021c+town*2)
 local person,x,y=-1,0,0
 if entered then
  houseSeen=houseSeen or homes>0;emptySeen=emptySeen or empty>0;occupiedSeen=occupiedSeen or occupied>0
  maxFood=math.max(maxFood,food);maxSupport=math.max(maxSupport,w(0x7f6b26+town*2));maxPop=math.max(maxPop,pop)
  local phase=w(0x705802);local actor=w(0x70580c)
  if phase==2 and actor>=0x0a00 and actor<=0x0abe and w(0x7e000e+actor)==0 and(w(0x7e0010+actor)&0xc000)==0 and w(0x7e0014+actor)==0x5354 and w(0x7e0008+actor)>=0xe85c and w(0x7e0008+actor)<0xe940 then
   person=actor;x=w(0x7e000a+actor);y=w(0x7e000c+actor);personSeen=true
   if counterAtPerson==nil then counterAtPerson=w(0x705832)end
   if firstPerson<0 then firstPerson=frame;file('first-person.png',emu.takeScreenshot())end
   local k=x..','..y;if not poses[k]then poses[k]=true;poseCount=poseCount+1 end
   if poseCount==4 then file('walking-person.png',emu.takeScreenshot())end
  end
  if counterAtPerson~=nil and pop>entryPop then local delta=(w(0x705832)-counterAtPerson)&65535;if delta>0 and delta<=4 then arrivals=math.max(arrivals,delta)end end
  if pop>entryPop and firstGrowth<0 then firstGrowth=frame;movedBeforeGrowth=poseCount>=4;file('arrival.png',emu.takeScreenshot())end
 end
 if frame%15==0 then
  log:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n',frame,pop,w(0x7f9efa+town*2),w(0x7f6b26+town*2),food,homes,empty,occupied,w(0x705802),person,x,y,poseCount,arrivals,requests,forwards,w(0x7f9f8c),job,w(0x705834),w(0x7f7cef+town*2),w(0x7e022e+town*2),minFamily));log:flush()
 end
 if frame==6000 or frame==12000 or frame==18000 then
  local at=frame;local id;id=emu.addMemoryCallback(function()
   file('checkpoint-'..at..'.mst',emu.createSavestate());local ram={};for a=0,0x1ffff do ram[#ram+1]=string.char(emu.read(a,emu.memType.snesWorkRam))end;file('checkpoint-'..at..'-wram.bin',table.concat(ram));file('checkpoint-'..at..'.png',emu.takeScreenshot());emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)
  end,emu.callbackType.exec,0x008000,0xffffff)
 end
 success=entryOnly and entered and ringPassed or not entryOnly and ringPassed and (entered and entryPop==2 and houseSeen and emptySeen and occupiedSeen and personSeen and movedBeforeGrowth and maxPop>2 and arrivals>0 and requests>0 and forwards>0 and maxFood==0 and maxSupport==0 and roadActions>0 and hourglasses>0)
 if not completeFrame and(success or entryOnly and entered or frame>=maxFrames)then completeFrame=frame;file('final.png',emu.takeScreenshot())end
 if completeFrame and frame==completeFrame+1 then
  local id;id=emu.addMemoryCallback(function()
   file('state.mst',emu.createSavestate());local s={};for a=0,32767 do s[#s+1]=string.char(emu.read(a,emu.memType.snesSaveRam))end;file('sram.bin',table.concat(s));local ram={};for a=0,0x1ffff do ram[#ram+1]=string.char(emu.read(a,emu.memType.snesWorkRam))end;file('wram.bin',table.concat(ram))
   file('summary.json',string.format('{"passed":%s,"town":%d,"frames":%d,"entered":%s,"initial_population":%d,"entry_x":%d,"entry_y":%d,"house_seen":%s,"empty_seen":%s,"occupied_seen":%s,"native_person_seen":%s,"distinct_person_positions":%d,"movement_before_growth":%s,"max_population":%d,"hourglasses":%d,"arrivals":%d,"sound_requests":%d,"apu_forwards":%d,"max_food_records":%d,"max_support":%d,"road_actions":%d,"controller_replans":%d,"sun_attempts":%d,"first_person_frame":%d,"first_growth_frame":%d}\n',tostring(success),town,completeFrame,tostring(entered),entryPop or -1,entryX or -1,entryY or -1,tostring(houseSeen),tostring(emptySeen),tostring(occupiedSeen),tostring(personSeen),poseCount,tostring(movedBeforeGrowth),maxPop,hourglasses,arrivals,requests,forwards,maxFood,maxSupport,roadActions,replans,sunAttempts,firstPerson,firstGrowth))
   file('complete.txt',assert(os.getenv('SIM_NONCE')));log:close();acts:close();audio:close();emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff);emu.stop(success and 0 or 1)
  end,emu.callbackType.exec,0x008000,0xffffff)
 end
end,emu.eventType.endFrame)
