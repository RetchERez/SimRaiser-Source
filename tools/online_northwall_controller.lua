-- Read-only diagnostics plus physical controller presses. No game-memory writes.
local out=assert(os.getenv('SIM_OUT'))
local maximum=assert(tonumber(os.getenv('SIM_FRAMES')))
local profile=assert(os.getenv('ONLINE_PROFILE'))
local target=assert(tonumber(os.getenv('ONLINE_TOWN')))
local enter=assert(os.getenv('ONLINE_ENTER'))
local frame,ready,held,remaining,cool=0,nil,nil,0,0
local nativeLoads,nativeSaves,jumps,swords,arrivals,credits,endingPark=0,0,0,0,0,0,0
local seen={};local visited={};local baseline=nil;local entry=nil;local last=nil
local control={};local controlsReady=nil;local controlsDone=false
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local function array(a,n,step)local t={};for i=0,n-1 do t[#t+1]=w(a+i*(step or 2))end;return t end
local function csv(t)return '['..table.concat(t,',')..']'end
local function hex(a,n)local t={};for i=0,n-1 do t[#t+1]=string.format('%02x',r(a+i))end;return table.concat(t)end
local function snapshot()
 return {acts=array(0x7f6b18,6),pops=array(0x7e021c,6),holds=array(0x7f7cef,6),level=w(0x7e0291),
         name=hex(0x7e0288,9),enabled=hex(0x7f9107,24),fired=hex(0x7f911f,24),offerings=hex(0x7e024c,54),held=hex(0x7e02a2,8)}
end
local function townjson()
 local result={}
 for town=0,5 do
  local houses,food,structures,vacant=0,0,0,0
  for slot=0,127 do
   local flags=r(0x7f6be9+town*512+slot*4)
   if(flags&0x80)~=0 then structures=structures+1 end
   if(flags&0x8f)==0x80 then houses=houses+1;if r(0x7fa600+town*128+slot)~=0 then vacant=vacant+1 end end
   if(flags&0x80)~=0 and(flags&15)>=2 and(flags&15)<=5 then food=food+1 end
  end
  local lairs=0;for slot=0,3 do if(w(0x7f95c8+town*8+slot*2)&0x8000)~=0 then lairs=lairs+1 end end
  result[#result+1]=string.format('{"town":%d,"population":%d,"civilization":%d,"hold":%d,"support":%d,"growth_credit":%d,"structures":%d,"houses":%d,"vacant_houses":%d,"food_structures":%d,"sealed_lairs":%d,"bridge_unlocked":%d,"wheat_unlocked":%d}',town+1,w(0x021c+town*2),w(0x022e+town*2),w(0x7f7cef+town*2),w(0x7f6b26+town*2),w(0x7f9efa+town*2),structures,houses,vacant,food,lairs,r(0x7f919e+town),r(0x7f9192+town))
 end
 return'['..table.concat(result,',')..']'
end
local function snapjson(s)
 if not s then return 'null'end
 return string.format('{"acts":%s,"populations":%s,"holds":%s,"level":%d,"name_hex":"%s","story_enabled_hex":"%s","story_fired_hex":"%s","offerings_hex":"%s","held_hex":"%s"}',csv(s.acts),csv(s.pops),csv(s.holds),s.level,s.name,s.enabled,s.fired,s.offerings,s.held)
end
local bosslog=assert(io.open(out..'/boss.tsv','w'));bosslog:write('frame\tboss_x\tboss_y\tboss_hp\tboss_handler\tboss_status\tplayer_x\tplayer_y\tplayer_hp\tai\tanimation\ttimer\tbase_x\tbase_y\ttarget1\ttarget2\tparam\n')
local waterlog=assert(io.open(out..'/water.tsv','w'));waterlog:write('frame\tx\ty\tfirst_x\tsecond_x\tphase\tmp\thandler\tstatus\n')
local log=assert(io.open(out..'/frames.tsv','w'))
log:write('frame\tmode\tmap\tlocation\tworld_x\tworld_y\tfree\tplanner\ttext\tmask\tplayer_x\tplayer_y\thp\tpause\tlevel\tpopulation\tdeath_heim_progress\n')
local events=assert(io.open(out..'/native-events.tsv','w'));events:write('frame\tpc\tmode\tmap\tlocation\tplayer_x\tplayer_y\n')
local inputlog=assert(io.open(out..'/controller.tsv','w'));inputlog:write('frame\tbuttons\n')
local eventsPC={0x009e0a,0x03a83a,0x03aa20,0x03a656,0x03a837,0x0092cb,0x009843,0x0098d9,0x009a6e,0x00a343,0x00feec,0x018859,0x02aa9c,0x02aadf,0x02aae7,0x1fe874}
for _,pc in ipairs(eventsPC)do
 emu.addMemoryCallback(function(address)
  if address==0x03a83a then nativeLoads=nativeLoads+1 end
  if address==0x03a837 then nativeSaves=nativeSaves+1 end
  if address==0x02aa9c then credits=credits+1 end
  if address==0x02aadf or address==0x02aae7 then endingPark=endingPark+1 end
  if address==0x009843 then
   if emu.getState()['cpu.x']==0x08a0 and r(0x18)>=1 and r(0x18)<=7 and r(0x0332)==0 and not controlsReady then
    controlsReady=frame;control.start_x=w(0x08a2);control.start_y=w(0x08a4);file('action-ready.png',emu.takeScreenshot())
   end
   return
  end
  if address==0x0098d9 then if emu.getState()['cpu.x']==0x08a0 then jumps=jumps+1 end;return end
  if address==0x009a6e then if emu.getState()['cpu.x']==0x08a0 then swords=swords+1 end;return end
  if address==0x1fe874 then arrivals=arrivals+1 end
  events:write(string.format('%d\t%06X\t%d\t%d\t%d\t%d\t%d\n',frame,address,r(0x18),r(0x19),r(0x0341),w(0x08a2),w(0x08a4)));events:flush()
 end,emu.callbackType.exec,pc)
end
emu.clearCheats()
local resume=os.getenv('SIM_RESUME')
if resume and resume~=''then
 local f=assert(io.open(resume,'rb'));local data=f:read('*a');f:close();local id
 id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
end
if profile=='native-save'then dofile(assert(os.getenv('ONLINE_SAVE_SCRIPT')))end
local explicit={}
for first,duration,buttons in(os.getenv('SIM_INPUTS')or''):gmatch('(%d+)([^:]*):([^,]+)')do
 local keys={};for key in buttons:gmatch('[^+]+')do keys[key]=true end
 explicit[#explicit+1]={first=tonumber(first),duration=tonumber(duration:match('/(%d+)'))or 8,keys=keys}
end
local function pulse(k)held=k;remaining=7;cool=22;return {[k]=true}end
local worldStage='focus';local nextConfirm=0;local waterphase=0;local waterAt=0;local merJumpAt=nil;local itemPhase=0;local itemMP=nil;local itemAt=0
local buildJobs=nil;local buildJob=1;local buildApplied=false
local function idx(x,y)return(x//16)*256+(y//16)*512+(y%16)*16+x%16 end
local function tile(x,y)return r(0x7f2000+(target-1)*1024+idx(x,y))end
local function makePlan()
 local jobs=os.getenv('ONLINE_JOBS')or''
 if jobs~=''then
  buildJobs={};for x,y,t in jobs:gmatch('(%d+),(%d+),(%d+)')do buildJobs[#buildJobs+1]={x=tonumber(x),y=tonumber(y),t=tonumber(t)}end
  file('build-plan.txt',jobs);return
 end
 local rx=w(0x03d2e2+(target-1)*2)*4+2;local ry=w(0x03d2ee+(target-1)*2)*4+2
 local root=ry*32+rx;local queue={root};local parents={[root]=-1};local head=1;local candidate=nil
 while queue[head]and not candidate do
  local at=queue[head];head=head+1;local x,y=at%32,at//32
  if at~=root and tile(x,y)==8 and parents[at]~=root then candidate=at;break end
  for _,d in ipairs({{1,0},{0,1},{-1,0},{0,-1}})do
   local xx,yy=x+d[1],y+d[2]
   if xx>=0 and xx<32 and yy>=0 and yy<32 then local q=yy*32+xx;local t=tile(xx,yy)
    if parents[q]==nil and(t==8 or t>=0xd0 and t<=0xda or t==0xc2 or t==0xc3 or t==0xca or t==0xcb)then parents[q]=at;queue[#queue+1]=q end
   end
  end
 end
 buildJobs={};local lines={'temple '..rx..','..ry}
 if candidate then
  local path={};local q=candidate;while q~=root do path[#path+1]=q;q=parents[q]end
  for i=#path,2,-1 do local at=path[i];if tile(at%32,at//32)==8 then buildJobs[#buildJobs+1]={x=at%32,y=at//32,t=0}end end
  buildJobs[#buildJobs+1]={x=candidate%32,y=candidate//32,t=1}
 end
 for _,j in ipairs(buildJobs)do lines[#lines+1]=j.x..','..j.y..' tool'..j.t end
 file('build-plan.txt',table.concat(lines,'\n'))
end
local function input()
 if remaining>0 then remaining=remaining-1;return {[held]=true}end
 if cool>0 then cool=cool-1;return{}end
 if profile=='native-save'then return nativeSaveInput({})end
 if profile=='escape-cast' and frame<40 then return{left=true,b=true}end
 if profile=='escape-cast' and frame<70 then return{left=true}end
 if profile=='cast-once' and frame<tonumber(os.getenv('CAST_WAIT')or'0') then return{down=true}end
 if profile=='cast-once' or profile=='escape-cast' then if not itemMP then itemMP=r(0x21)end;if r(0x21)<itemMP then return{}end;return{up=true,a=frame%2==1}end
 if profile=='items' then
  local x=w(0x08a2)
  if not itemMP then itemMP=r(0x21)end
  if itemPhase==0 then if r(0x21)<itemMP then itemPhase=1;itemAt=frame;file('legitimate-magic.png',emu.takeScreenshot())else return{up=true,a=frame%2==1}end end
  if itemPhase==1 then if frame-itemAt<240 then return{}else itemPhase=2 end end
  if itemPhase==2 and x>420 and r(0x1d)<6 and r(0x21)>2 then itemMP=r(0x21);itemPhase=0;return{}end
  return{left=x>338,y=frame%48<8}
 end
 if profile=='walk-left' or profile=='walk-right' then return{[profile=='walk-left'and'left'or'right']=true,y=frame%24<8}end
 if profile=='duel' then local tx=tonumber(os.getenv('DUEL_X')or'576');local actor=tonumber(os.getenv('DUEL_ACTOR')or'0');if actor>0 then if(w(actor)&0x6000)~=0 then return{}end;tx=w(actor+2)end;local x=w(0x08a2);if x>tx+34 then return{left=true}end;if x<tx-34 then return{right=true}end;return{down=true,[x>=tx and'left'or'right']=true,y=frame%2==1}end
 if profile=='merman-phase' then
  local bx,by=w(0x12e2),w(0x12e4);local x=w(0x08a2);local ai=w(0x12fe);local tx=470
  if ai==0xe841 then
   tx=320
   if bx>=360 then if not merJumpAt then merJumpAt=frame end;if frame-merJumpAt<40 then return{right=true,b=true}end;tx=410 end
  else merJumpAt=nil;if bx>376 and by>400 then tx=410 elseif bx<=300 then tx=350 end end
  if x<tx-1 then return{right=true}end;if x>tx+1 then return{left=true}end
  if tx==410 then return{y=frame%2==1}end
  return{down=true}
 end
 if profile=='merman-right' then if w(0x08a2)<470 then return{right=true}end;return{down=true,left=true,y=frame%2==1}end
 if profile=='top-right' then if w(0x08a2)>=tonumber(os.getenv('TOP_TARGET')or'900') then return{down=true}end;return{right=true,b=frame%60<40}end
 if profile=='edge-jump' then
  if waterphase==0 then if w(0x08a2)<tonumber(os.getenv('EDGE_X')or'648') then return{right=true}end;if w(0x08b2)==0x9832 or w(0x08b2)==0x9884 then waterphase=1;waterAt=frame else return{}end end
  if waterphase==1 and frame-waterAt<18 then return{right=true,b=true}end
  if waterphase==1 and frame-waterAt<40 then return{b=true}end
  return{down=true}
 end
 if profile=='slide-cross' then
  if waterphase==0 and w(0x08a2)>=1145 and w(0x08a4)<1340 then waterphase=1;waterAt=frame end
  if waterphase==1 and frame-waterAt<10 then return{right=true,b=true}end
  if waterphase==1 and frame-waterAt<40 then return{b=true}end
  if waterphase==1 then waterphase=2 end
  return{}
 end
 if profile=='water' then
  local x,y=w(0x08a2),w(0x08a4);local px,py=w(0x0ee2),w(0x0ee4)
  if waterphase==0 and x>1190 and px-x>45 and px-x<125 then waterphase=1;waterAt=frame;file('water-jump1.png',emu.takeScreenshot())end
  if waterphase==1 and frame-waterAt<48 then return{right=true,b=true}end
  if waterphase==1 then waterphase=2;file('water-land1.png',emu.takeScreenshot())end
  if waterphase==2 and x>tonumber(os.getenv('WATER_TRIGGER')or'1434') and y<650 then waterphase=3;waterAt=frame;file('water-jump2.png',emu.takeScreenshot())end
  if waterphase==3 then local t=frame-waterAt;local walk=tonumber(os.getenv('WATER_WALK')or'8');local jump=tonumber(os.getenv('WATER_JUMP')or'55');if t<walk then return{right=true}end;if t<walk+jump then return{right=true,b=true}end end
  if waterphase==3 then return{right=true,y=frame%24<8}end
  return{y=frame%24<8}
 end
 if profile=='town-build'and r(0x18)==0 and r(0x19)==target then
  if w(0x7f9f8c)~=1 then
   if w(0x7f9215)==0 and w(0x7f9750)==0 then cool=90;return pulse(w(0x0201)<0x8000 and'y'or'b')end
   return{}
  end
  if w(0x7f9efa+(target-1)*2)<tonumber(os.getenv('ONLINE_BUILD_SOULS')or'0')then return{}end
  if not buildJobs then makePlan()end
  if w(0x7f9f80)~=1 then return pulse('select')end
  if buildApplied then buildApplied=false;buildJob=buildJob+1 end
  local j=buildJobs[buildJob];if not j then return{}end
  local x,y=w(0x7f9f82),w(0x7f9f84)
  if x<j.x then return pulse('right')elseif x>j.x then return pulse('left')elseif y<j.y then return pulse('down')elseif y>j.y then return pulse('up')end
  if w(0x7f9f86)~=j.t then return pulse('r')end
  buildApplied=true;return pulse('a')
 end
 if profile=='world'then
  if r(0x18)==0 and r(0x19)==9 and worldStage=='focus'then
   local tx=w(0x01b73c+(target-1)*4)+128;local ty=w(0x01b73e+(target-1)*4)+128
   local dx,dy=tx-w(0x0300),ty-w(0x0302)
   if math.abs(dx)>8 then return{[dx>0 and'right'or'left']=true}end
   if math.abs(dy)>8 then return{[dy>0 and'down'or'up']=true}end
   if r(0x0341)==target and enter~='none'then worldStage='menu';nextConfirm=frame+150;return pulse('b')end
  elseif worldStage=='menu' and frame>=nextConfirm then
   worldStage='choose';nextConfirm=frame+120;return pulse(enter=='fight'and'down'or'right')
  elseif worldStage=='choose' and frame>=nextConfirm then
   if enter=='observe'then worldStage='confirm';nextConfirm=frame+120;return pulse('right')end
   worldStage='confirm';nextConfirm=frame+120;return pulse('b')
  elseif worldStage=='confirm' and frame>=nextConfirm and not(r(0x18)==0 and r(0x19)==target and target~=7)then nextConfirm=frame+180;return pulse('b')end
 end
 if profile=='action-controls'and controlsReady and not controlsDone then
  local t=frame-controlsReady
  if t>=30 and t<38 then return{right=true}end
  if t>=110 and t<118 then return{b=true}end
  if t>=220 and t<228 then return{y=true}end
  if t>=330 and t<338 or t>=440 and t<448 then return{start=true}end
  if t>=550 and t<558 then return{left=true}end
 end
 if (profile=='action-bot' or profile=='northwall')and r(0x18)>=1 and r(0x18)<=7 and controlsReady then
  local x,y=w(0x08a2),w(0x08a4)
  local jump=frame%60<40
  if x>1900 and x<2120 and y>830 then jump=false end
  return{right=true,b=jump,y=frame%24<8}
 end
 local state={}
 if profile=='cold'then
  for _,at in ipairs({180,300})do if frame>=at and frame<at+8 then state.start=true end end
  for _,at in ipairs({540,900,1200})do if frame>=at and frame<at+8 then state.b=true end end
 end
 for _,s in ipairs(explicit)do if frame>=s.first and frame<s.first+s.duration then for k in pairs(s.keys)do state[k]=true end end end
 return state
end
emu.addEventCallback(function()
 local state=input();local keys={};for k,v in pairs(state)do if v then keys[#keys+1]=k end end;table.sort(keys)
 local key=table.concat(keys,'+');if key~=(last or'')then inputlog:write(frame..'\t'..key..'\n');inputlog:flush();last=key end
 emu.setInput(state,0)
end,emu.eventType.inputPolled)
local function finish()
 local ram={};for a=0,0x1ffff do ram[#ram+1]=string.char(emu.read(a,emu.memType.snesWorkRam))end;file('wram.bin',table.concat(ram))
 local sram={};local size=2^emu.read(0x7fd8,emu.memType.snesPrgRom)*1024;for a=0,size-1 do sram[#sram+1]=string.char(emu.read(a,emu.memType.snesSaveRam))end;file('sram.bin',table.concat(sram))
 file('state.mst',emu.createSavestate());file('final.png',emu.takeScreenshot())
 local modes={};for key in pairs(seen)do modes[#modes+1]='"'..key..'"'end;table.sort(modes)
 local towns={};for key in pairs(visited)do towns[#towns+1]=key end;table.sort(towns)
 local c=control
 local controls=controlsDone and c.right_x>c.start_x and c.left_x<c.right_x and c.min_y<c.start_y and jumps>0 and swords>0 and c.paused and c.resumed
 file('summary.json',string.format('{"frames":%d,"profile":"%s","native_continue_calls":%d,"native_completed_saves":%d,"modes_seen":[%s],"towns_visited":%s,"action_control_ready_frame":%d,"action_controls_verified":%s,"jumps":%d,"swords":%d,"credits_entries":%d,"ending_park_hits":%d,"professional_marker_present_at_end":%s,"death_heim_progress":%d,"baseline":%s,"entry":%s,"final":%s,"towns":%s}',frame,profile,nativeLoads,nativeSaves,table.concat(modes,','),csv(towns),controlsReady or -1,tostring(not not controls),jumps,swords,credits,endingPark,tostring(r(0x701ff0)==65 and r(0x701ff1)==67 and r(0x701ff2)==84),w(0x0347),snapjson(baseline),snapjson(entry),snapjson(snapshot()),townjson()))
 log:close();events:close();inputlog:close();file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(0)
end
emu.addEventCallback(function()
 frame=frame+1
 if resume and resume~=''and frame==30 then baseline=snapshot()end
 if nativeLoads>0 and not baseline and frame>=1200 and r(0x18)==0 then baseline=snapshot();file('continued.png',emu.takeScreenshot())end
 local key=r(0x18)..'/'..r(0x19);if not seen[key]then seen[key]=true;file('mode-'..r(0x18)..'-'..r(0x19)..'-'..frame..'.png',emu.takeScreenshot())end
 if r(0x18)==0 and r(0x19)>=1 and r(0x19)<=6 then visited[r(0x19)]=true end
 if not entry and r(0x18)==0 and r(0x19)>=1 and r(0x19)<=6 and w(0x7f9f8c)==1 then entry=snapshot();file('town-entry.png',emu.takeScreenshot())end
 if controlsReady then
  local t=frame-controlsReady
  if t==75 then control.right_x=w(0x08a2)end
  if t>=110 and t<=180 then control.min_y=math.min(control.min_y or 65535,w(0x08a4))end
  if t>=350 and t<=420 and r(0x0332)==1 then control.paused=true end
  if t>=460 and t<=520 and r(0x0332)==0 then control.resumed=true end
  if t==595 then control.left_x=w(0x08a2);controlsDone=true end
 end
 if frame%5==0 and r(0x18)==6 and r(0x19)==4 then bosslog:write(string.format('%d\t%d\t%d\t%d\t%04X\t%04X\t%d\t%d\t%d\t%04X\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n',frame,w(0x12e2),w(0x12e4),w(0x130c),w(0x12f2),w(0x1310),w(0x08a2),w(0x08a4),r(0x1d),w(0x12fe),w(0x12fa),w(0x1304),w(0x1314),w(0x1316),w(0x1318),w(0x131a),w(0x131e)));bosslog:flush()end
 if frame%10==0 then waterlog:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%d\t%04X\t%04X\n',frame,w(0x08a2),w(0x08a4),w(0x0ea2),w(0x0ee2),waterphase,r(0x21),w(0x08b2),w(0x08d0)));waterlog:flush()end
 if frame%30==0 then log:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%04X\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n',frame,r(0x18),r(0x19),r(0x0341),w(0x0300),w(0x0302),w(0x7f9f8c),w(0x7f9f80),w(0x0201),w(0xf4),w(0x08a2),w(0x08a4),r(0x1d),r(0x0332),w(0x0291),w(0x0218),w(0x0347)));log:flush()end
 if frame%300==0 then file('frame-'..frame..'.png',emu.takeScreenshot())end
 if os.getenv('ONLINE_STOP')=='cube-start' and r(0x18)==6 and r(0x19)==3 and w(0x08a2)>=420 and w(0x08a2)<450 and w(0x08a4)>1380 and(w(0x08d0)&0x0100)~=0 then maximum=frame end
 if os.getenv('ONLINE_STOP')=='cube-final-land' and waterphase==2 and w(0x08a2)>1180 and w(0x08a2)<1216 and w(0x08a4)==1288 and w(0x08b2)==0x9832 then maximum=frame end
 if os.getenv('ONLINE_STOP')=='top-guard' and w(0x08a2)>=826 and w(0x08a2)<844 and w(0x08a4)==152 then maximum=frame end
 if os.getenv('ONLINE_STOP')=='boss-entry' and r(0x18)==6 and r(0x19)>=4 then maximum=frame end
 if os.getenv('ONLINE_STOP')=='combat' and frame>60 and(r(0x1d)==0 or w(0x130c)==0)then maximum=frame end
 if frame>=maximum then local id;id=emu.addMemoryCallback(function()emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff);finish()end,emu.callbackType.exec,0x008000,0xffffff)end
end,emu.eventType.endFrame)
