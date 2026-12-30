-- Synthetic graph and native-seal dispatch gates. Native sealing is intercepted before effects.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function binary(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local function idx(x,y)return(x&15)+(y&15)*16+((x&16)~=0 and 256 or 0)+((y&16)~=0 and 512 or 0)end
local cases={}
for town=0,5 do
 for lair=0,3 do for _,population in ipairs({9,10})do for _,connected in ipairs({false,true})do cases[#cases+1]={town=town,kind='lair_dispatch',lair=lair,population=population,connected=connected}end end end
 for _,axis in ipairs({1,2})do for _,correct in ipairs({false,true})do cases[#cases+1]={town=town,kind='bridge_graph',axis=axis,correct=correct,population=9}end end
end
local log=assert(io.open(out..'/lair-bridge-graph.tsv','w'));log:write('case\ttown\tkind\tlair\tpopulation\tconnected\taxis\tcorrect_axis\tvisited_target\tdispatched\tdispatch_x\tdispatch_y\tpass\n')
local frame,index,failed,active,skip,saved=0,1,0,false,false,nil
local c,tx,ty,dispatched,dispatchx,dispatchy
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 if active or not cases[index]then return end
 c=cases[index];saved=emu.createSavestate();active=true;dispatched=false;dispatchx=-1;dispatchy=-1
 b(0x7e0019,c.town+1);word(0x7f7bf9,c.town);word(0x7f7bfb,c.town*2);word(0x7e021c+c.town*2,c.population)
 for a=0x7f95c8,0x7f95f6,2 do word(a,0x8000)end
 for a=0x7f2000,0x7f37ff do b(a,8)end
 local sx,sy=w(0x03d2e2+c.town*2)*4+1,w(0x03d2ee+c.town*2)*4+1
 local function tile(x,y,t)b(0x7f2000+c.town*1024+idx(x,y),t)end
 for dy=0,1 do for dx=0,1 do tile(sx+dx,sy+dy,0xc2+dx+dy*8)end end
 local function road(x,y)local a=0x7f2000+c.town*1024+idx(x,y);local t=r(a);if not(t==0xc2 or t==0xc3 or t==0xca or t==0xcb)then b(a,0xd0)end end
 if c.kind=='lair_dispatch'then
  local rec=0x03b825+(c.town*4+c.lair)*9
  local lx,ly=r(rec),r(rec+1)
  tx,ty=(lx>>2)*4+1,(ly>>2)*4+1
  word(0x7f9568+c.town*8+c.lair*2,lx);word(0x7f9598+c.town*8+c.lair*2,ly);word(0x7f95c8+c.town*8+c.lair*2,0)
  road(tx,ty)
  if c.connected then local x,y=sx,sy;while x~=tx do x=x+(x<tx and 1 or -1);road(x,y)end;while y~=ty do y=y+(y<ty and 1 or -1);road(x,y)end end
 else
  tx,ty=sx,sy
  if c.axis==1 then ty=sy<16 and 29 or 1 else tx=sx<16 and 29 or 1 end
  local x,y=sx,sy;while x~=tx do x=x+(x<tx and 1 or -1);road(x,y)end;while y~=ty do y=y+(y<ty and 1 or -1);road(x,y)end
  local bx,by=math.floor((sx+tx)/2),math.floor((sy+ty)/2)
  tile(bx,by,c.correct and(c.axis==1 and 0xe1 or 0xe2)or(c.axis==1 and 0xe2 or 0xe1))
 end
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=0x1f,['cpu.pc']=0xcc00,['cpu.ps']=4,['cpu.dbr']=0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0,['cpu.x']=0,['cpu.y']=0})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 dispatched=true;dispatchx=w(0x7f7c19);dispatchy=w(0x7f7c1b)
 -- Observe the actual custom/native boundary, but do not run story/rewards in fixtures.
 emu.setState({['cpu.k']=0x1f,['cpu.pc']=0x8712,['cpu.ps']=4,['cpu.dbr']=0x7f,['cpu.d']=0,['cpu.sp']=0x1df})
end,emu.callbackType.exec,0x1fb1b0)
emu.addMemoryCallback(function()
 if not active then return end
 local visited=r(0x7fa980+ty*32+tx)~=0
 local expected=c.kind=='lair_dispatch'and c.connected or c.kind=='bridge_graph'and c.correct
 local expectedDispatch=c.kind=='lair_dispatch'and c.connected and c.population>=10
 local pass=visited==expected and dispatched==expectedDispatch
 if dispatched then pass=pass and dispatchx==tx>>2 and dispatchy==ty>>2 and w(0x7f9f8c)==0 end
 if not pass then failed=failed+1 end
 log:write(string.format('%d\t%d\t%s\t%d\t%d\t%s\t%d\t%s\t%s\t%s\t%d\t%d\t%s\n',index,c.town,c.kind,c.lair or -1,c.population,tostring(c.connected),c.axis or -1,tostring(c.correct),tostring(visited),tostring(dispatched),dispatchx,dispatchy,tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x1f8712)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=2000 then log:close();binary('final.png',emu.takeScreenshot());local s=string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame);binary('summary.txt',s);emu.log(s);binary('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
