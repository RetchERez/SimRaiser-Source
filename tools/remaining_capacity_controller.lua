-- Kasandora online-save natural story test. All game memory is read only.
-- Only genuine controller presses demolish/build. No resource/flag/CPU writes.
local out=assert(os.getenv('SIM_OUT'))
local maximum=assert(tonumber(os.getenv('SIM_FRAMES')))
local frame,held,left,cool=0,nil,0,0
local initial=nil;local phase='initial';local jobs={};local job=1;local applied=nil
local buildCount,roads,demolitions=0,0,0
local producerCalls,tabletCalls,arrivalSounds,apuSounds=0,0,0,0
local firstOver700,firstTablet=-1,-1
local personPositions={};local distinctPersonPositions=0;local observedArrivals=0
local success=false;local stopAt=nil;local error=nil;local upgrade=nil
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+r(a+1)*256 end
local function file(n,s)local h=assert(io.open(out..'/'..n,'wb'));h:write(s);h:close()end
local function idx(x,y)return(x//16)*256+(y//16)*512+(y%16)*16+x%16 end
local function tile(x,y)return r(0x7f2800+idx(x,y))end
local function road(t)return t>=0xd0 and t<=0xda end
local function temple(t)return t==0xc2 or t==0xc3 or t==0xca or t==0xcb end
local function counts()
 local c={population=w(0x0220),houses=0,food=0,structures=0,vacant=0,credits=w(0x7f9efe),hold=w(0x7f7cf3),support=w(0x7f6b2a),civ=w(0x0232),tablet=false,fired=(r(0x7f9128)&0x40)~=0}
 for slot=0,127 do local a=0x7f6fe7+slot*4;local flags=r(a+2)
  if(flags&0x80)~=0 then c.structures=c.structures+1
   if(flags&15)==0 then c.houses=c.houses+1;if r(0x7fa700+slot)~=0 then c.vacant=c.vacant+1 end
   elseif(flags&15)>=2 and(flags&15)<=5 then c.food=c.food+1 end
  end
 end
 for a=0x025e,0x0265 do if r(a)==13 or r(a)==12 then c.tablet=true end end
 return c
end
local function json(c)
 return string.format('{"population":%d,"houses":%d,"food":%d,"structures":%d,"vacant":%d,"growth_credit":%d,"hold":%d,"support":%d,"civilization":%d,"tablet_in_town_inventory":%s,"tablet_event_fired":%s}',c.population,c.houses,c.food,c.structures,c.vacant,c.credits,c.hold,c.support,c.civ,tostring(c.tablet),tostring(c.fired))
end
local events=assert(io.open(out..'/kasandora-native-events.tsv','w'));events:write('frame\tpc\tpopulation\tfood\tcredits\tenabled\tfired\ttown_offerings\n')
local inputs=assert(io.open(out..'/kasandora-controller.tsv','w'));inputs:write('frame\tphase\tjob\tx\ty\ttool\tbutton\tduration\n')
local log=assert(io.open(out..'/kasandora-progress.tsv','w'));log:write('frame\tphase\tjob\tpopulation\thouses\tfood\tvacant\tcredits\thold\tsupport\tfree\tcaravan\tarrivals\ttablet\tfired\n')
for _,pc in ipairs({0x03e122,0x03ed5b})do emu.addMemoryCallback(function(address)
 if address==0x03e122 then producerCalls=producerCalls+1 else tabletCalls=tabletCalls+1 end
 local c=counts();local inv={};for a=0x025e,0x0265 do inv[#inv+1]=string.format('%02x',r(a))end
 if address==0x03ed5b or c.population>700 then events:write(string.format('%d\t%06X\t%d\t%d\t%d\t%02X\t%02X\t%s\n',frame,address,c.population,c.food,c.credits,r(0x7f9110),r(0x7f9128),table.concat(inv)));events:flush()end
end,emu.callbackType.exec,pc)end
for _,addr in ipairs({0x00035a,0x7e035a,0x002142})do emu.addMemoryCallback(function(a,v)if v==0x9c then if a==0x002142 then apuSounds=apuSounds+1 else arrivalSounds=arrivalSounds+1 end end end,emu.callbackType.write,addr)end
emu.clearCheats()
local h=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local saved=h:read('*a');h:close();local resumeId
resumeId=emu.addMemoryCallback(function()assert(emu.loadSavestate(saved));emu.removeMemoryCallback(resumeId,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
local function pulse(k,duration)
 duration=duration or 8;held=k;left=duration-1;cool=22
 inputs:write(string.format('%d\t%s\t%d\t%d\t%d\t%d\t%s\t%d\n',frame,phase,job,w(0x7f9f82),w(0x7f9f84),w(0x7f9f86),k,duration));inputs:flush()
 return{[k]=true}
end
local function records()
 local t={}
 for slot=0,127 do local a=0x7f6fe7+slot*4;local flags=r(a+2)
  if(flags&0x80)~=0 then t[#t+1]={slot=slot,a=a,x=r(a),y=r(a+1),flags=flags,kind=flags&15}end
 end
 return t
end
local function start()
 initial=counts()
 if os.getenv('REMAINING_CAPACITY_ACK')=='1'then
  if initial.population~=708 or initial.food~=0 or initial.hold~=0 or not initial.tablet or not initial.fired then
   error='Acknowledgement state does not match the verified earned Tablet';phase='blocked';return
  end
  phase='acknowledging';return
 end
 if os.getenv('REMAINING_CAPACITY_CONTINUE')=='1'then
  if initial.food~=0 or initial.houses~=110 or initial.hold~=0 or initial.population<508 or initial.population>708 or initial.tablet or initial.fired then
   error='Continuation state does not match the verified parent campaign';phase='blocked';return
  end
  phase='waiting';return
 end
 if initial.population~=508 or initial.food~=11 or initial.hold~=0 or initial.tablet or initial.fired then
  error='Unexpected initial milestone; refusing to treat it as original Peter508';phase='blocked';return
 end
 local rx=w(0x03d2e6)*4+2;local ry=w(0x03d2f2)*4+2
 local best=nil;local distance=9999
 for _,rec in ipairs(records())do
  if rec.kind>=2 and rec.kind<=5 then jobs[#jobs+1]={x=rec.x,y=rec.y,t=2,a=rec.a,kind='food',duration=8}
  elseif rec.kind==0 and(rec.flags&0x30)==0x10 then
   local d=math.abs(rec.x-rx)+math.abs(rec.y-ry)
   if d<distance then best=rec;distance=d end
  end
 end
 local lines={'remove all11nativefoodbuildings; retain every original house; add25 new homes'}
 for _,j in ipairs(jobs)do lines[#lines+1]=j.kind..' '..j.x..','..j.y end
 file('initial-controller-plan.txt',table.concat(lines,'\n'))
 phase='demolition';job=1
end
local function pathTo(goalx,goaly,findNew)
 local rx=w(0x03d2e6)*4+2;local ry=w(0x03d2f2)*4+2
 local root=ry*32+rx;local queue={root};local head=1;local parents={[root]=-1};local distance={[root]=0};local destination=nil
 while queue[head]do
  local n=queue[head];head=head+1;local x,y=n%32,n//32
  if findNew and distance[n]>=2 and tile(x,y)==8 or not findNew and x==goalx and y==goaly then destination=n;break end
  for _,d in ipairs({{1,0},{0,1},{-1,0},{0,-1}})do
   local xx,yy=x+d[1],y+d[2]
   if xx>=0 and xx<32 and yy>=0 and yy<32 then local q=yy*32+xx;local t=tile(xx,yy)
    if parents[q]==nil and(t==8 or road(t)or temple(t))then parents[q]=n;distance[q]=distance[n]+1;queue[#queue+1]=q end
   end
  end
 end
 if not destination then return nil end
 local path={};local at=destination
 while at~=root do path[#path+1]=at;at=parents[at]end
 local result={}
 for i=#path,2,-1 do local q=path[i];if tile(q%32,q//32)==8 then result[#result+1]={x=q%32,y=q//32,t=0,kind='road'}end end
 result[#result+1]={x=destination%32,y=destination//32,t=1,kind='house'}
 return result
end
local function planHouse(isUpgrade)
 local result=pathTo(isUpgrade and upgrade.x or nil,isUpgrade and upgrade.y or nil,not isUpgrade)
 if not result then error='No all-grass connected path for '..(isUpgrade and'upgrade'or'new house');phase='blocked';return end
 jobs=result;job=1;phase=isUpgrade and'upgrade_build'or'new_build';applied=nil
 local lines={};for _,j in ipairs(jobs)do lines[#lines+1]=j.kind..' '..j.x..','..j.y end
 file('house-plan-'..buildCount..'.txt',table.concat(lines,'\n'))
end
local function planNetwork()
 -- Reserve a complete corridor before placing its neighboring homes. This
 -- keeps future road access open even when the nearest grass surrounds it.
 local rx=w(0x03d2e6)*4+2;local ry=w(0x03d2f2)*4+2
 local root=ry*32+rx;local queue={root};local head=1;local parents={[root]=-1};local distance={[root]=0};local endpoints={}
 while queue[head]do
  local n=queue[head];head=head+1;local x,y=n%32,n//32
  if tile(x,y)==8 then endpoints[#endpoints+1]=n end
  for _,d in ipairs({{1,0},{0,1},{-1,0},{0,-1}})do local xx,yy=x+d[1],y+d[2]
   if xx>=0 and xx<32 and yy>=0 and yy<32 then local q=yy*32+xx;local t=tile(xx,yy)
    if parents[q]==nil and(t==8 or road(t)or temple(t))then parents[q]=n;distance[q]=distance[n]+1;queue[#queue+1]=q end
   end
  end
 end
 table.sort(endpoints,function(a,b)if distance[a]==distance[b]then return a<b end;return distance[a]>distance[b]end)
 for _,endpoint in ipairs(endpoints)do
  local virtual={};local path={};local at=endpoint
  while at~=root do path[#path+1]=at;virtual[at]=true;at=parents[at]end
  local homes={}
  for n=0,1023 do local x,y=n%32,n//32
   if tile(x,y)==8 and not virtual[n]then
    for _,d in ipairs({{1,0},{0,1},{-1,0},{0,-1}})do local xx,yy=x+d[1],y+d[2]
     if xx>=0 and xx<32 and yy>=0 and yy<32 then local q=yy*32+xx
      if virtual[q]or road(tile(xx,yy))then homes[#homes+1]=n;break end
     end
    end
   end
  end
  if #homes>=25 then
   table.sort(homes,function(a,b)local da=distance[a]or 9999;local db=distance[b]or 9999;if da==db then return a<b end;return da<db end)
   jobs={};job=1;phase='network_build';applied=nil
   for i=#path,1,-1 do local n=path[i];if tile(n%32,n//32)==8 then jobs[#jobs+1]={x=n%32,y=n//32,t=0,kind='road'}end end
   for i=1,25 do local n=homes[i];jobs[#jobs+1]={x=n%32,y=n//32,t=1,kind='house'}end
   local lines={'reserved full corridor with25 adjacent homes'}
   for _,j in ipairs(jobs)do lines[#lines+1]=j.kind..' '..j.x..','..j.y end
   file('reserved-network-plan.txt',table.concat(lines,'\n'));return
  end
 end
 error='No traversable grass corridor with25 adjacent homes';phase='blocked'
end
local function controller()
 if left>0 then left=left-1;return{[held]=true}end
 if cool>0 then cool=cool-1;return{}end
 if phase=='blocked'or stopAt then return{}end
 if r(0x18)==0 and r(0x19)==8 then return pulse('b')end
 if r(0x18)~=0 or r(0x19)~=3 then return{}end
 if w(0x7f9f8c)~=1 then
  if w(0x7f9215)==0 and w(0x7f9750)==0 then return pulse(w(0x0201)<0x8000 and'y'or'b')end
  return{}
 end
 if not initial then start()end
 if phase=='blocked'then return{}end
 if phase=='acknowledging'then
  success=true;stopAt=frame+600;file('acknowledged.png',emu.takeScreenshot());return{}
 end
 if w(0x7f9f80)~=1 then return pulse('select')end
 if phase=='waiting'then return{}end
 local j=jobs[job]
 if not j then
  if phase=='demolition'then
   local c=counts();if c.food~=0 then error='Food demolition did not remove every record';phase='blocked';return{}end
   file('food-free.png',emu.takeScreenshot());planNetwork()
  elseif phase=='upgrade_build'then
   planNetwork()
  elseif phase=='network_build'then
   phase='waiting';return{}
  end
  return{}
 end
 if applied then
  local valid=false
  if j.t==2 then valid=(r(j.a+2)&0x80)==0
  elseif j.t==0 then valid=road(tile(j.x,j.y))
  else for _,rec in ipairs(records())do if rec.kind==0 and rec.x==j.x and rec.y==j.y then valid=true;break end end end
  if valid then
   if j.t==2 then demolitions=demolitions+1 elseif j.t==0 then roads=roads+1 else buildCount=buildCount+1 end
   job=job+1;applied=nil;return{}
  elseif frame-applied>120 then
   j.tries=(j.tries or 1)+1
   if j.tries<=3 then applied=nil;return{}end
   error='Controller action refused: '..j.kind..' '..j.x..','..j.y..' feedback'..w(0x7f9f90);phase='blocked';return{}
  end
  return{}
 end
 local x,y=w(0x7f9f82),w(0x7f9f84)
 if x<j.x then return pulse('right')elseif x>j.x then return pulse('left')elseif y<j.y then return pulse('down')elseif y>j.y then return pulse('up')end
 if w(0x7f9f86)~=j.t then return pulse('r')end
 applied=frame;return pulse('a',j.duration or 30)
end
emu.addEventCallback(function()emu.setInput(controller(),0)end,emu.eventType.inputPolled)
local function checkpoint(name)
 file(name..'.mst',emu.createSavestate())
 local ram={};for a=0,0x1ffff do ram[#ram+1]=string.char(emu.read(a,emu.memType.snesWorkRam))end;file(name..'-wram.bin',table.concat(ram))
 file(name..'.png',emu.takeScreenshot())
end
local function finish()
 checkpoint('state');local ram={};for a=0,0x1ffff do ram[#ram+1]=string.char(emu.read(a,emu.memType.snesWorkRam))end;file('wram.bin',table.concat(ram))
 local s={};for a=0,32767 do s[#s+1]=string.char(emu.read(a,emu.memType.snesSaveRam))end;file('sram.bin',table.concat(s));file('final.png',emu.takeScreenshot())
 local err=error and('"'..error..'"')or'null'
 file('summary.json',string.format('{"passed":%s,"frames":%d,"phase":"%s","error":%s,"initial":%s,"final":%s,"controller_demolitions":%d,"controller_roads":%d,"controller_houses":%d,"native_population_producer_calls":%d,"native_tablet_callback_calls":%d,"first_over700_frame":%d,"first_tablet_frame":%d,"native_person_positions":%d,"arrival_counter":%d,"arrival_sound_requests":%d,"arrival_apu_forwards":%d,"method":"Controller-only demolition/building; read-only diagnostic hooks; no memory, CPU, resource, eligibility or story writes."}',tostring(success),frame,phase,err,initial and json(initial)or'null',json(counts()),demolitions,roads,buildCount,producerCalls,tabletCalls,firstOver700,firstTablet,distinctPersonPositions,w(0x705832),arrivalSounds,apuSounds))
 inputs:close();events:close();log:close();file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(0)
end
emu.addEventCallback(function()
 frame=frame+1
 local phaseValue=w(0x705802);local actor=w(0x70580c)
 if phaseValue==2 and actor>=0x0a00 and actor<=0x0abe and w(0x7e0014+actor)==0x5354 then local key=w(0x7e000a+actor)..','..w(0x7e000c+actor);if not personPositions[key]then personPositions[key]=true;distinctPersonPositions=distinctPersonPositions+1 end end
 if frame%30==0 then
  local c=counts()
  if c.population>700 and firstOver700<0 then firstOver700=frame;file('over700.png',emu.takeScreenshot())end
  if c.tablet and c.fired and firstTablet<0 then firstTablet=frame;file('tablet.png',emu.takeScreenshot())end
  if os.getenv('REMAINING_CAPACITY_ACK')=='1'then
   success=initial~=nil and c.population==708 and c.food==0 and c.tablet and c.fired and w(0x7f9f8c)==1 and r(0x18)==0 and r(0x19)==3
  else
   success=initial~=nil and not initial.fired and not initial.tablet and c.population>700 and c.food==0 and c.tablet and c.fired and tabletCalls>0
  end
  if success and not stopAt then stopAt=frame+300 end
  log:write(string.format('%d\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%s\t%s\n',frame,phase,job,c.population,c.houses,c.food,c.vacant,c.credits,c.hold,c.support,w(0x7f9f8c),phaseValue,w(0x705832),tostring(c.tablet),tostring(c.fired)));log:flush()
  file('progress.json',string.format('{"frame":%d,"phase":"%s","job":%d,"houses_built":%d,"demolitions":%d,"current":%s}',frame,phase,job,buildCount,demolitions,json(c)))
 end
 if frame%6000==0 then local at=frame;local id;id=emu.addMemoryCallback(function()emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff);checkpoint('checkpoint-'..at)end,emu.callbackType.exec,0x008000,0xffffff)end
 if frame>=maximum or stopAt and frame>=stopAt or phase=='blocked'and frame>60 then
  local id;id=emu.addMemoryCallback(function()emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff);finish()end,emu.callbackType.exec,0x008000,0xffffff)
 end
end,emu.eventType.endFrame)
