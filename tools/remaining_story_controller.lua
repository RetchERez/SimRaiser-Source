-- Native story tests. No CPU changes or skipped dialogue/effects.
-- Declared early-prerequisite writes happen once; every subsequent action is a
-- real controller press. fixture.tsv identifies every seeded byte exactly.
local out=assert(os.getenv('SIM_OUT'));local maximum=assert(tonumber(os.getenv('SIM_FRAMES')))
local scenario=assert(os.getenv('REMAINING_STORY_CASE'));local seed=os.getenv('REMAINING_STORY_SEED')=='1'
local continuation=os.getenv('REMAINING_STORY_CONTINUE')=='1'
local frame,held,left,cool=0,nil,0,0
local stage='await_prerequisite';local action=nil;local initial=nil;local prepared=false;local goalAt=nil
local fixtureWrites=0;local callbackCounts={};local routerItems={};local holdSeen=false;local rewardSeen=false;local preparedSave=false
local targetField=nil;local fieldBefore=nil;local savedCalls=0;local saveAt=nil;local result=false;local errorText=nil
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function file(n,s)local h=assert(io.open(out..'/'..n,'wb'));h:write(s);h:close()end
local function hex(a,n)local t={};for i=0,n-1 do t[#t+1]=string.format('%02x',r(a+i))end;return table.concat(t)end
local function has(a,n,item)for i=0,n-1 do if r(a+i)==item then return true end end;return false end
local function heldItem(item)return has(0x02a2,8,item)end
local function townItem(town,item)return has(0x024c+(town-1)*9,8,item)end
local function town()return r(0x19)end
local function activeTown()return math.max(0,math.min(5,w(0x7f7bf9)))+1 end
local function currentHold()return w(0x7f7cef+(activeTown()-1)*2)end
local function snapshot()
 return string.format('{"mode":%d,"map":%d,"free":%d,"selected_location":%d,"population":%d,"hold":%d,"sp":%d,"held_hex":"%s","town_offerings_hex":"%s","enabled_hex":"%s","fired_hex":"%s","teddy_return":%d,"bloodpool_music":%d,"kasandora_herb":%d,"marahna_tablet_prerequisite":%s,"kasandora_pyramid":%s,"kasandora_act2_request":%d}',r(0x18),town(),w(0x7f9f8c),r(0x0341),w(0x021c+(activeTown()-1)*2),currentHold(),w(0x0282),hex(0x02a2,8),hex(0x024c,54),hex(0x7f9107,24),hex(0x7f911f,24),r(0x7f918d),r(0x7f91a5),r(0x7f919a),tostring((r(0x7f9117)&8)~=0),tostring((r(0x7f9110)&0x80)~=0),w(0x0209))
end
local fixture=assert(io.open(out..'/fixture.tsv','w'));fixture:write('frame\taddress\tbefore\tafter\treason\n')
local log=assert(io.open(out..'/story.tsv','w'));log:write('frame\tstage\taction\tmap\tfree\ttext\tmenu\tselection\tpicker\tangel_x\tangel_y\thold\theld\tmarker\n')
local events=assert(io.open(out..'/native-events.tsv','w'));events:write('frame\tpc\tmap\thold\theld\tsp\taim_x\taim_y\tcpu_x\trecord_flags\n')
local inputlog=assert(io.open(out..'/inputs.tsv','w'));inputlog:write('frame\tstage\taction\tbutton\tduration\n')
local function byte(a,v,reason)
 local before=r(a);emu.write(a,v&255,emu.memType.snesDebug);fixtureWrites=fixtureWrites+1
 fixture:write(string.format('%d\t%06X\t%02X\t%02X\t%s\n',frame,a,before,v&255,reason));fixture:flush()
end
local function word(a,v,reason)byte(a,v,reason);byte(a+1,v>>8,reason)end
local function clearbit(a,mask,reason)byte(a,r(a)&(~mask&255),reason)end
local function empty(a,n,reason)for i=0,n-1 do byte(a+i,0,reason)end end
local function seedOnce()
 initial=snapshot()
 if not seed then return end
 empty(0x02a2,8,'early fixture: available held inventory slots')
 if scenario=='teddy'then
  empty(0x0255,8,'early fixture: Bloodpool offering slots before Bread grant')
  clearbit(0x7f910b,2,'re-enable Teddy through real population producer')
  clearbit(0x7f9123,2,'early fixture: Teddy event not yet completed')
  clearbit(0x7f913b,2,'early fixture: no retained Teddy dispatch')
  clearbit(0x7f9100,0x20,'early fixture: Bread not previously granted')
  clearbit(0x7f9102,0x40,'early fixture: Teddy scene not spawned')
  byte(0x7f918d,0,'early fixture: Teddy not returned')
 elseif scenario=='crops'or scenario=='crop_discovery'then
  empty(0x0255,8,'early fixture: Bloodpool offering slots before crop grant')
  clearbit(0x7f910b,4,'re-enable crop event through real population producer')
  clearbit(0x7f9123,4,'early fixture: crop discovery not completed')
  clearbit(0x7f913b,4,'early fixture: crop dispatch not retained')
  byte(0x7f9193,0,'early fixture: Bloodpool crop knowledge absent')
 elseif scenario=='crop_use'then
  byte(0x7f9193,0,'controlled ordinary-field setup: knowledge absent while the new field is built; discovery remains fired to isolate manual Use')
 elseif scenario=='music'then
  empty(0x025e,8,'early fixture: Kasandora offering slots before Music grant')
  clearbit(0x7f910f,8,'re-enable Music through real population producer')
  clearbit(0x7f9127,8,'early fixture: Kasandora Music not granted')
  clearbit(0x7f913f,8,'early fixture: Music dispatch not retained')
  byte(0x7f91a6,0,'early fixture: Music source flag absent')
  clearbit(0x7f9124,0x80,'early fixture: Bloodpool disputes unresolved')
  clearbit(0x7f913c,0x80,'early fixture: no retained dispute dispatch')
  byte(0x7f91a5,0,'early fixture: Music not yet delivered')
 elseif scenario=='plague'then
  clearbit(0x7f9128,8,'early fixture: Kasandora plague unresolved')
  clearbit(0x7f9140,8,'early fixture: no retained plague dispatch')
  clearbit(0x7f9102,0x20,'early fixture: plague scene not spawned')
  byte(0x7f919a,0,'early fixture: Herb not delivered')
  byte(0x02a2,9,'early fixture: Herb previously obtained from Marahna')
 elseif scenario=='herb_chain'then
  empty(0x0270,8,'early fixture: Marahna offerings before native Herb discovery')
  clearbit(0x7f9117,0x20,'re-enable Herb through real population producer')
  clearbit(0x7f912f,0x20,'early fixture: Marahna Herb not yet discovered')
  clearbit(0x7f9147,0x20,'early fixture: no retained Herb dispatch')
  clearbit(0x7f9128,8,'early fixture: Kasandora plague unresolved')
  clearbit(0x7f9140,8,'early fixture: no retained plague dispatch')
  clearbit(0x7f9102,0x20,'early fixture: plague scene not spawned')
  byte(0x7f919a,0,'early fixture: Herb not yet delivered to Kasandora')
 elseif scenario=='pyramid'then
  word(0x7f6b1c,1,'early fixture: Kasandora Act I cleared, Act II not cleared')
  word(0x0209,0,'early fixture: no Act II request before exposing Pyramid')
  clearbit(0x7f9110,0x80,'early fixture: Pyramid not exposed')
  clearbit(0x7f9128,0x80,'early fixture: Pyramid exposure not fired')
  clearbit(0x7f9140,0x80,'early fixture: Pyramid exposure not dispatched')
  clearbit(0x7f9127,0x80,'early fixture: Pyramid Act II request not fired')
  clearbit(0x7f913f,0x80,'early fixture: Pyramid request not dispatched')
 end
 file('after-fixture.json',snapshot())
end
for _,pc in ipairs({0x018d15,0x019c6e,0x019cf8,0x019d44,0x019d6f,0x019d9f,0x019da3,0x019e03,0x019e1d,0x019e82,0x019ea6,0x019eb8,0x019ed6,0x019754,0x0193dc,0x0197e5,0x03be77,0x03bea3,0x03e122,0x03ea72,0x03ea97,0x03ead5,0x03eb08,0x03eb44,0x03ecf3,0x03edcf,0x03ede3,0x03f0f5,0x03f0f6,0x03f14b,0x03f14c,0x03f180,0x03fab8,0x03eeC7,0x03ef45,0x03ef46,0x03ef70,0x03a656,0x03a837})do
 emu.addMemoryCallback(function(address)
  local key=string.format('%06X',address);callbackCounts[key]=(callbackCounts[key]or 0)+1
  if address==0x019c6e then local a=emu.getState()['cpu.a']&255;routerItems[a]=(routerItems[a]or 0)+1 end
  if address==0x018d15 and action then action.chooser=true end
  if address==0x03a837 then savedCalls=savedCalls+1;saveAt=frame end
  if address~=0x018d15 and address~=0x03e122 and address~=0x03eb08 and address~=0x03edcf and address~=0x03ea97 then
   local x=emu.getState()['cpu.x'];events:write(string.format('%d\t%06X\t%d\t%d\t%s\t%d\t%d\t%d\t%04X\t%02X\n',frame,address,town(),currentHold(),hex(0x02a2,8),w(0x0282),w(0x7f9208),w(0x7f920a),x,r(0x7f0002+x)));events:flush()
  end
 end,emu.callbackType.exec,pc)
end
emu.clearCheats()
local h=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local saved=h:read('*a');h:close();local resumeId
resumeId=emu.addMemoryCallback(function()assert(emu.loadSavestate(saved));emu.removeMemoryCallback(resumeId,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
dofile(assert(os.getenv('ONLINE_SAVE_SCRIPT')))
local function pulse(k,duration,delay)
 duration=duration or 8;held=k;left=duration-1;cool=delay or 52
 inputlog:write(string.format('%d\t%s\t%s\t%s\t%d\n',frame,stage,action and action.phase or'',k,duration));inputlog:flush()
 return{[k]=true}
end
local function begin(kind,item,aim)
 action={kind=kind,item=item,aim=aim,phase='normalize',nav=1,due=frame,closes=0,routerBefore=routerItems[item]or 0}
end
local function itemIndex(take,item)
 local base=take and(0x024c+(activeTown()-1)*9)or 0x02a2
 for i=0,7 do if r(base+i)==item then return i end end
 return nil
end
local function routeAction()
 local a=action
 if frame<a.due then return{}end
 if a.kind=='field'then
  if w(0x7f9f8c)~=1 then return pulse('b')end
  if w(0x7f9f80)~=1 then return pulse('select')end
  if not a.field then
   local rootx=w(0x03d2e2+(activeTown()-1)*2)*4+2;local rooty=w(0x03d2ee+(activeTown()-1)*2)*4+2;local best=nil;local distance=9999
   local function idx(x,y)return x//16*256+y//16*512+y%16*16+x%16 end
   for y=0,30 do for x=0,30 do local clear=true
    for dy=0,1 do for dx=0,1 do if r(0x7f2000+(activeTown()-1)*1024+idx(x+dx,y+dy))~=8 then clear=false end end end
    local d=math.abs(x-rootx)+math.abs(y-rooty)
    if clear and d<distance then best={x=x,y=y};distance=d end
   end end
   if not best then errorText='No clear native2x2 field site';stage='blocked';return{}end
   a.field=best
  end
  local x,y=w(0x7f9f82),w(0x7f9f84)
  if x<a.field.x then return pulse('right')elseif x>a.field.x then return pulse('left')elseif y<a.field.y then return pulse('down')elseif y>a.field.y then return pulse('up')end
  if w(0x7f9f86)~=3 then return pulse('r')end
  for slot=0,127 do local rec=0x7f6be7+(activeTown()-1)*512+slot*4
   if r(rec)==x and r(rec+1)==y and(r(rec+2)&0x8f)==0x82 then
    targetField={address=rec,x=x,y=y};fieldBefore=r(rec+2);action=nil;stage='field_built';return pulse('select')
   end
  end
  a.due=frame+120;return pulse('a')
 end
 if a.phase=='travel_palace'then
  if town()==9 then a.phase='world_focus';return{}end
  if town()==7 then a.phase='palace_move';a.nav=1;a.due=frame+240;return{}end
  a.due=frame+180;return pulse('b')
 elseif a.phase=='palace_move'then
  local plan={'right','b'};local k=plan[a.nav]
  if k then a.nav=a.nav+1;a.due=frame+180;return pulse(k)end
  if town()==9 then a.phase='world_focus';return{}end
  a.due=frame+180;return pulse('b')
 elseif a.phase=='world_focus'then
  if town()~=9 then return{}end
  local tx=w(0x01b73c+(a.item-1)*4)+128;local ty=w(0x01b73e+(a.item-1)*4)+128
  if math.abs(w(0x0300)-tx)>8 then return{[w(0x0300)<tx and'right'or'left']=true}end
  if math.abs(w(0x0302)-ty)>8 then return{[w(0x0302)<ty and'down'or'up']=true}end
  a.phase='world_menu';a.nav=1;a.due=frame+180;return pulse('b')
 elseif a.phase=='world_menu'then
  local plan={'right','right','b'};local k=plan[a.nav]
  if k then a.nav=a.nav+1;a.due=frame+180;return pulse(k)end
  a.phase='world_confirm';return{}
 elseif a.phase=='world_confirm'then
  if r(0x18)==0 and town()==a.item and w(0x7f9f8c)==1 then action=nil;file('travel-arrived-'..a.item..'.png',emu.takeScreenshot());return{}end
  a.due=frame+180;return pulse('b')
 end
 if a.phase=='normalize'then
  if w(0x7f9f80)~=0 then return pulse('select')end
  if w(0x7f9f8c)==1 and w(0x0201)<0x8000 and not a.normalized then a.normalized=true;a.due=frame+120;return pulse('y')end
  if w(0x7f9f8c)==1 then a.phase='wait_menu';a.due=frame+180;return pulse('b')end
  -- A resumed native menu can already own input; cancel to a normal town first.
  a.due=frame+120;return pulse('y')
 elseif a.phase=='wait_menu'then
  if w(0x7f9f8c)==0 and w(0x033a)==0xf32e then a.phase='menu';a.nav=1;return{}end
  a.due=frame+180;return pulse('b')
 elseif a.phase=='menu'then
  local plan=a.kind=='rain'and{'down','down','right','right','b'}or{'down','down','down','right'}
  if a.kind=='travel'then plan={'right','b'}end
  if a.kind=='use'then plan={'down','down','down','right','right','b'}elseif a.kind=='take'then plan={'down','down','down','right','b'}end
  local k=plan[a.nav]
  if k then a.nav=a.nav+1;a.due=frame+(k=='b'and 240 or 90);return pulse(k)end
  a.phase=a.kind=='travel'and'travel_palace'or a.kind=='rain'and'respond'or'choose';a.due=frame+90;return{}
 elseif a.phase=='choose'then
  if not a.chooser then a.due=frame+120;return pulse('b')end
  local wanted=itemIndex(a.kind=='take',a.item)
  if a.kind=='take'and heldItem(a.item)then a.phase='close';return{}end
  if not wanted then errorText='Requested item absent from native chooser';stage='blocked';return{}end
  local selected=r(0x0a)
  if selected~=wanted then a.due=frame+90;return pulse('right')end
  a.phase='respond';a.due=frame+180;return pulse('b')
 elseif a.phase=='respond'then
  local done=a.kind=='take'and heldItem(a.item)or a.kind=='use'and not heldItem(a.item)and(routerItems[a.item]or 0)>a.routerBefore
  if a.kind=='rain'then done=(r(0x7f9110)&0x80)~=0 end
  if done then a.phase='close';a.due=frame+120;file('transaction-'..stage..'.png',emu.takeScreenshot());return{}end
  if w(0x7f9215)~=0 and a.aim then
   local x=w(0x0aee)+(a.kind=='rain'and 0 or 16);local y=w(0x0af0)
   if math.abs(x-a.aim[1])>5 then a.settle=nil;return pulse(x<a.aim[1]and'right'or'left',4,24)end
   if math.abs(y-a.aim[2])>5 then a.settle=nil;return pulse(y<a.aim[2]and'down'or'up',4,24)end
   if not a.settle then a.settle=frame+60;return{}end
   if frame<a.settle then return{}end
   a.due=frame+180;return pulse('b')
  end
  if w(0x7f9750)~=0 then return{}end
  a.due=frame+150;return pulse('b')
 elseif a.phase=='close'then
  if a.closes<3 then a.closes=a.closes+1;a.due=frame+150;return pulse('y')end
  action=nil;return{}
 end
 return{}
end
local function controller()
 if frame<20 then return{}end
 if left>0 then left=left-1;return{[held]=true}end
 if cool>0 then cool=cool-1;return{}end
 if stage=='blocked'then return{}end
 if stage=='save'then return nativeSaveInput({})end
 if stage=='goal_settle'then
  if r(0x18)==0 and(town()==8 or w(0x7f9f8c)~=1)then return pulse('b',8,112)end
  if frame-goalAt>=900 and r(0x18)==0 and town()>=1 and town()<=6 and w(0x7f9f8c)==1 then
   if w(0x0201)<0x8000 and not preparedSave then preparedSave=true;return pulse('y',8,112)end
   stage='save'
  end
  return{}
 end
 if action then return routeAction()end
 if r(0x18)==0 and town()==8 then return pulse('b',8,112)end
 if r(0x18)~=0 or town()<1 or town()>6 then return{}end
 if w(0x7f9f8c)~=1 then
  if w(0x7f9215)==0 and w(0x7f9750)==0 then return pulse('b',8,112)end
  return{}
 end
 if scenario=='teddy'then
  if stage=='await_prerequisite'and townItem(2,7)and currentHold()==1 then holdSeen=true;rewardSeen=true;stage='take_bread';begin('take',7)
  elseif stage=='take_bread'and heldItem(7)then stage='use_bread';begin('use',7,{160,304})
  elseif stage=='use_bread'and r(0x7f918d)==1 and not heldItem(7)and(r(0x7f9123)&2)~=0 and currentHold()==0 and townItem(2,14)then result=true end
 elseif scenario=='plague'then
  if stage=='await_prerequisite'and currentHold()==1 then holdSeen=true;stage='use_herb';begin('use',9)
  elseif stage=='use_herb'and r(0x7f919a)==1 and not heldItem(9)and(r(0x7f9128)&8)~=0 and currentHold()==0 then result=true end
 elseif scenario=='herb_chain'then
  if stage=='await_prerequisite'and townItem(5,9)then rewardSeen=true;stage='take_herb';begin('take',9)
  elseif stage=='take_herb'and heldItem(9)then stage='travel_herb';begin('travel',3)
  elseif stage=='travel_herb'and town()==3 and currentHold()==1 then holdSeen=true;stage='use_herb';begin('use',9)
  elseif stage=='use_herb'and r(0x7f919a)==1 and not heldItem(9)and(r(0x7f9128)&8)~=0 and currentHold()==0 then result=true end
 elseif scenario=='pyramid'then
  if stage=='await_prerequisite'then stage='cast_rain';begin('rain',0,{328,72})
  elseif stage=='cast_rain'and(r(0x7f9110)&0x80)~=0 and(r(0x7f9128)&0x80)~=0 and w(0x0209)==1 then result=true end
 elseif scenario=='tablet_take'then
  if stage=='await_prerequisite'then stage='take_tablet';begin('take',13)
  elseif stage=='take_tablet'and heldItem(13)and not townItem(3,13)then result=true end
 elseif scenario=='tablet_use'then
  if stage=='await_prerequisite'and town()~=5 then stage='travel_tablet';begin('travel',5)
  elseif(stage=='await_prerequisite'or stage=='travel_tablet')and town()==5 then stage='use_tablet';begin('use',13)
  elseif stage=='use_tablet'and not heldItem(13)and(r(0x7f9117)&8)~=0 and(callbackCounts['019ED6']or 0)>0 then result=true end
 elseif scenario=='tablet_finish'then
  if(r(0x7f912f)&8)~=0 and(r(0x7f9117)&4)~=0 and not heldItem(13)then result=true end
 elseif scenario=='music'then
  if stage=='await_prerequisite'and townItem(3,11)then rewardSeen=true;stage='take_music';begin('take',11)
  elseif stage=='take_music'and heldItem(11)then stage='travel_music';begin('travel',2)
  elseif stage=='travel_music'and town()==2 and currentHold()==1 then holdSeen=true;stage='use_music';begin('use',11)
  elseif stage=='use_music'and r(0x7f91a5)==1 and not heldItem(11)and(r(0x7f9124)&0x80)~=0 and currentHold()==0 then result=true end
 elseif scenario=='crop_discovery'then
  if stage=='await_prerequisite'and townItem(2,8)and r(0x7f9193)==1 then rewardSeen=true;stage='take_crop';begin('take',8)
  elseif stage=='take_crop'and heldItem(8)then result=true end
 elseif scenario=='crop_use'then
  if stage=='await_prerequisite'and townItem(2,8)then stage='take_crop';begin('take',8)
  elseif stage=='take_crop'and heldItem(8)then stage='build_field';begin('field',0)
  elseif stage=='field_built'then stage='use_crop';begin('use',8,{targetField.x*16+16,targetField.y*16+16})
  elseif stage=='use_crop'and not heldItem(8)and targetField and(r(targetField.address+2)&0x1f)==0x12 and r(0x7f9193)==1 and(callbackCounts['03BEA3']or 0)>0 then result=true end
 elseif scenario=='crops'then
  if stage=='await_prerequisite'and townItem(2,8)and r(0x7f9193)==1 then rewardSeen=true;stage='take_crop';begin('take',8)
  elseif stage=='take_crop'and heldItem(8)then stage='travel_crop';begin('travel',4)
  elseif stage=='travel_crop'and town()==4 then stage='build_field';begin('field',0)
  elseif stage=='field_built'then stage='use_crop';begin('use',8,{targetField.x*16+16,targetField.y*16+16})
  elseif stage=='use_crop'and not heldItem(8)and targetField and(r(targetField.address+2)&0x1f)==0x12 and(callbackCounts['03BE77']or 0)>0 then result=true end
 end
 if result and not goalAt then goalAt=frame;file('goal.png',emu.takeScreenshot());file('goal.json',snapshot());stage='goal_settle';return{}end
 return{}
end
emu.addEventCallback(function()emu.setInput(controller(),0)end,emu.eventType.inputPolled)
local function finish()
 local ram={};for a=0,0x1ffff do ram[#ram+1]=string.char(emu.read(a,emu.memType.snesWorkRam))end;file('wram.bin',table.concat(ram))
 local s={};for a=0,32767 do s[#s+1]=string.char(emu.read(a,emu.memType.snesSaveRam))end;file('sram.bin',table.concat(s));file('state.mst',emu.createSavestate());file('final.png',emu.takeScreenshot())
 local counts={};for k,v in pairs(callbackCounts)do counts[#counts+1]='"'..k..'":'..v end;table.sort(counts)
 local items={};for k,v in pairs(routerItems)do items[#items+1]='"'..k..'":'..v end;table.sort(items)
 local err=errorText and('"'..errorText..'"')or'null'
 local pass=result and savedCalls>0
 local field=targetField and string.format('{"address":%d,"x":%d,"y":%d,"flags_before":%d,"flags_after":%d}',targetField.address,targetField.x,targetField.y,fieldBefore,r(targetField.address+2))or'null'
 file('summary.json',string.format('{"passed":%s,"scenario":"%s","seeded_prerequisites":%s,"fixture_byte_writes":%d,"frames":%d,"stage":"%s","error":%s,"hold_seen":%s,"native_reward_seen":%s,"goal_frame":%d,"completed_native_saves":%d,"callbacks":{%s},"native_use_items":{%s},"new_field":%s,"initial":%s,"final":%s,"method":"Declared one-time prerequisites only, then genuine native menus, dialogue, targeting, effects, event callbacks and Progress Log; no CPU teleport or dialogue bypass."}',tostring(pass),scenario,tostring(seed),fixtureWrites,frame,stage,err,tostring(holdSeen),tostring(rewardSeen),goalAt or-1,savedCalls,table.concat(counts,','),table.concat(items,','),field,initial or'null',snapshot()))
 fixture:close();log:close();events:close();inputlog:close();file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(0)
end
emu.addEventCallback(function()
 frame=frame+1
 if frame==10 and not prepared then seedOnce();prepared=true end
 if currentHold()==1 then holdSeen=true end
 if frame%30==0 then log:write(string.format('%d\t%s\t%s\t%d\t%d\t%04X\t%04X\t%d\t%d\t%d\t%d\t%d\t%s\t%d\n',frame,stage,action and action.phase or'',town(),w(0x7f9f8c),w(0x0201),w(0x033a),r(0x29),w(0x7f9215),w(0x0aee),w(0x0af0),currentHold(),hex(0x02a2,8),r(0x7f918d)));log:flush()
  file('progress.json',string.format('{"frame":%d,"stage":"%s","action":"%s","current":%s}',frame,stage,action and action.phase or'',snapshot()))
 end
 if frame==600 or frame%1800==0 then file('frame-'..frame..'.png',emu.takeScreenshot())end
 if frame>=maximum or stage=='blocked'or savedCalls>0 and frame>(saveAt or frame)+600 then
  local id;id=emu.addMemoryCallback(function()emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff);finish()end,emu.callbackType.exec,0x008000,0xffffff)
 end
end,emu.eventType.endFrame)
