-- Natural base/overlay geography retained outside each explicitly seeded road.
-- Synthetic roads/cleared target plot, all-six town indices, original CPU code.
local out=assert(os.getenv('SIM_OUT'))
local function r(a) return emu.read(a,emu.memType.snesDebug) end
local function w(a) return r(a)+256*r(a+1) end
local function b(a,v) emu.write(a,v&255,emu.memType.snesDebug) end
local function word(a,v) b(a,v); b(a+1,v>>8) end
local function binary(n,s) local f=assert(io.open(out..'/'..n,'wb')); f:write(s); f:close() end
local log=assert(io.open(out..'/road-metadata.tsv','w'))
log:write('case\ttown\tplot\tconnected_fixture\tflag_mismatches\tgraph_mismatches\tterrain_mutations\tbase_overlay_mutations\tscratch_canary_mutations\ttarget_word\n')
local frame,index,failed=0,1,0
local cases={}
for town=0,5 do for plot=0,63 do for _,connected in ipairs({false,true}) do cases[#cases+1]={town=town,plot=plot,connected=connected} end end end
if os.getenv('SIM_QUICK')=='1' then
 cases={}
 for _,pair in ipairs({{0,37},{1,39},{2,61},{3,22},{4,26},{2,30},{5,21},{5,22},{5,29},{5,30}}) do for _,connected in ipairs({false,true}) do cases[#cases+1]={town=pair[1],plot=pair[2],connected=connected} end end
end
if r(0x1f9c00)==0xff then cases={{town=0,plot=37,connected=false},{town=0,plot=37,connected=true}} end
local snapshot,expected,expectedVisit,terrain,base={}, {}, {}, {}, {}
local function remember(first,last) for a=first,last or first do snapshot[a]=r(a) end end
local function restore() for a,v in pairs(snapshot) do b(a,v) end; snapshot={} end
local function idx(x,y) return (x&15)+(y&15)*16+((x&16)~=0 and 256 or 0)+((y&16)~=0 and 512 or 0) end
local function pass(tile,axis)
 return tile>=0xd0 and tile<=0xda or tile==0xc2 or tile==0xc3 or tile==0xca or tile==0xcb or tile==0xe1 and axis==1 or tile==0xe2 and axis==2
end
local function setup(c)
 snapshot={}; remember(0x7f2000,0x7f37ff); remember(0x7fd800,0x7fffff); remember(0x7fa980,0x7fad80); remember(0x7fc7ff,0x7fd000)
 remember(0x7f6800,0x7f6aff); remember(0x7f7bf9,0x7f7bfc); remember(0x7e021c,0x7e0227); remember(0x7f95c8,0x7f95f7)
 word(0x7f7bf9,c.town); word(0x7f7bfb,c.town*2); word(0x7e021c+c.town*2,10)
 for a=0x7f95c8,0x7f95f6,2 do word(a,0x8000) end
 -- Reconstruct the native authored map from the already loaded base/overlay.
 for n=0,1023 do
  local tile=r(0x7fe800+c.town*1024+n)
  if tile==0 then tile=r(0x7fd800+c.town*1024+n) end
  b(0x7f2000+c.town*1024+n,tile)
 end
 local ox,oy=w(0x03d2e2+c.town*2)*4,w(0x03d2ee+c.town*2)*4
 for dy=0,3 do for dx=0,3 do b(0x7f2000+c.town*1024+idx(ox+dx,oy+dy),8) end end
 local temple={{1,1,0xc2},{2,1,0xc3},{1,2,0xca},{2,2,0xcb}}
 for _,t in ipairs(temple) do b(0x7f2000+c.town*1024+idx(ox+t[1],oy+t[2]),t[3]) end
 local tx,ty=(c.plot%8)*4+1,math.floor(c.plot/8)*4+1
 -- Only this target plot and road path are synthetically cleared. No blank map.
 for dy=0,3 do for dx=0,3 do
  local x,y=(c.plot%8)*4+dx,math.floor(c.plot/8)*4+dy
  local tile=r(0x7f2000+c.town*1024+idx(x,y)); if not(tile==0xc2 or tile==0xc3 or tile==0xca or tile==0xcb) then b(0x7f2000+c.town*1024+idx(x,y),8) end
 end end
 local function road(x,y) local a=0x7f2000+c.town*1024+idx(x,y); local t=r(a); if not(t==0xc2 or t==0xc3 or t==0xca or t==0xcb) then b(a,0xd0) end end
 road(tx,ty)
 if c.connected then local x,y=ox+1,oy+1; while x~=tx do x=x+(x<tx and 1 or -1); road(x,y) end; while y~=ty do y=y+(y<ty and 1 or -1); road(x,y) end end
 for p=0,63 do word(0x7f6800+c.town*128+p*2,0x204) end
 terrain={}; base={}; for n=0,6143 do terrain[n]=r(0x7f2000+n) end; for n=0,0x27ff do base[n]=r(0x7fd800+n) end
 b(0x7fa97f,0x65); b(0x7fad80,0x67); b(0x7fc7ff,0x69); b(0x7fd000,0x6b)
 expectedVisit={}; local queue={{ox+1,oy+1}}; expectedVisit[(oy+1)*32+ox+1]=true; local head=1
 while head<=#queue do local point=queue[head]; head=head+1; local x,y=point[1],point[2]; local t=terrain[c.town*1024+idx(x,y)]
  for _,d in ipairs({{0,-1,1},{1,0,2},{0,1,1},{-1,0,2}}) do local nx,ny=x+d[1],y+d[2]; if nx>=0 and nx<32 and ny>=0 and ny<32 and not expectedVisit[ny*32+nx] and pass(t,d[3]) and pass(terrain[c.town*1024+idx(nx,ny)],d[3]) then expectedVisit[ny*32+nx]=true; queue[#queue+1]={nx,ny} end end
 end
 expected={}
 for p=0,63 do local connected,obstacle=false,false
  for dy=0,3 do for dx=0,3 do local x,y=(p%8)*4+dx,math.floor(p/8)*4+dy; local n=idx(x,y); if expectedVisit[y*32+x] then connected=true end; local overlay=r(0x7fe800+c.town*1024+n); if overlay~=0 and overlay~=8 and overlay==terrain[c.town*1024+n] then obstacle=true end end end
  expected[p]=4+(connected and 0x800 or 0)+(obstacle and 0x200 or 0)
 end
end
local returnPc
for pc=0x1fc400,0x1fc7fb do if r(pc)==0x22 and r(pc+1)==0 and r(pc+2)==0xcc and r(pc+3)==0x1f then returnPc=pc+4; break end end
assert(returnPc,'Cannot locate existing road-access call return')
local active=false
emu.addMemoryCallback(function() local c=cases[index]; if c then setup(c); active=true end end,emu.callbackType.exec,0x1fcc00)
emu.addMemoryCallback(function()
 if not active then return end
 local c=cases[index]; local fm,gm,tm,bm,sm=0,0,0,0,0
 for p=0,63 do if w(0x7f6800+c.town*128+p*2)~=expected[p] then fm=fm+1 end end
 local visitedBase=r(0x1f9c00)==0xff and 0x7fe000 or 0x7fa980
 for n=0,1023 do if (r(visitedBase+n)~=0)~=(expectedVisit[n] or false) then gm=gm+1 end end
 for n=0,6143 do if r(0x7f2000+n)~=terrain[n] then tm=tm+1 end end
 for n=0,0x27ff do if r(0x7fd800+n)~=base[n] then bm=bm+1 end end
 for _,v in ipairs({{0x7fa97f,0x65},{0x7fad80,0x67},{0x7fc7ff,0x69},{0x7fd000,0x6b}}) do if r(v[1])~=v[2] then sm=sm+1 end end
 if fm+gm+tm+bm+sm>0 then failed=failed+1 end
 log:write(string.format('%d\t%d\t%d\t%s\t%d\t%d\t%d\t%d\t%d\t%04X\n',index,c.town,c.plot,tostring(c.connected),fm,gm,tm,bm,sm,w(0x7f6800+c.town*128+c.plot*2))); log:flush()
 restore(); active=false; index=index+1
end,emu.callbackType.exec,returnPc)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb')); local data=f:read('*a'); f:close(); local id
id=emu.addMemoryCallback(function() assert(emu.loadSavestate(data)); emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff) end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1; word(0x7f91fe,719)
 for a=0x7f911f,0x7f9136 do b(a,255) end
 if index>#cases or frame>=12000 then log:close(); binary('final.png',emu.takeScreenshot()); local s=string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame); binary('summary.txt',s); emu.log(s); binary('complete.txt',assert(os.getenv('SIM_NONCE'))); emu.stop(index>#cases and failed==0 and 0 or 1) end
end,emu.eventType.endFrame)
