-- Only selected world town, Act-I eligibility, level and sky focus are seeded.
-- After that: controller input and read-only observations; native clock/Angel.
local out=assert(os.getenv('SIM_OUT'))
local town=assert(tonumber(os.getenv('REBUILD_TOWN')))
local continuing=os.getenv('REBUILD_CONTINUE')=='1'
local frame,held,left,cool=0,nil,0,0
local entered=false;local jobs={};local job=1;local applied=false
local houseSeen,emptySeen,fieldSeen,growthSeen=false,false,false,false
local hourglasses=0;local maxpop=0;local initialPop,initialX,initialY
local foodTool=3
local sunStart,sunCast,sunSP=nil,nil,nil
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local function idx(x,y)return(x&15)+(y&15)*16+(x&16)*16+(y&16)*32 end
local function tile(x,y)return r(0x7f2000+town*1024+idx(x,y))end
local log=assert(io.open(out..'/town-integration.tsv','w'))
log:write('frame\tmode\tmap\tfree\tpop\tfood\tsouls\thold\thouses\tempty\tfields\thourglasses\tjob\tx\ty\ttool\tfeedback\n')
local actions=assert(io.open(out..'/controller.tsv','w'));actions:write('frame\tjob\tx\ty\ttool\tbutton\n')
local health=assert(io.open(out..'/guard-health.tsv','w'));health:write('frame\thp\tmax_hp\thome_x\thome_y\tangel_x\tangel_y\tai_target\trest\tstate\tarrow\n')
local writes=assert(io.open(out..'/native-writes.tsv','w'));writes:write('frame\tpc\taddress\tvalue\thp\thome_x\thome_y\tangel_x\tangel_y\n')
local function writeEvent(addr,value)
 local s=emu.getState();writes:write(string.format('%d\t%02X%04X\t%06X\t%02X\t%d\t%d\t%d\t%d\t%d\n',frame,s['cpu.k'],s['cpu.pc'],addr,value,r(0x7e0286),w(0x7fa914),w(0x7fa916),w(0x7e0aee),w(0x7e0af0)));writes:flush()
end
emu.addMemoryCallback(writeEvent,emu.callbackType.write,0x7f6be7+town*512,0x7f6be7+town*512+511)
emu.addMemoryCallback(writeEvent,emu.callbackType.write,0x7e0286)
local callers=assert(io.open(out..'/erase-callers.tsv','w'));callers:write('frame\tpc\tx\ty\ta\tsp\td\tdbr\tflags\tstack_next32\trecord_x\trecord_y\tsemantic\n')
for _,pc in ipairs({0x03a44f,0x03a477})do
 emu.addMemoryCallback(function()
  local s=emu.getState();local stack={};for n=1,32 do stack[#stack+1]=string.format('%02X',r(0x7e0000+((s['cpu.sp']+n)&65535)))end
  local x,y=r(0x7f0000+s['cpu.x']),r(0x7f0001+s['cpu.x'])
  callers:write(string.format('%d\t%06X\t%04X\t%04X\t%04X\t%04X\t%04X\t%02X\t%02X\t%s\t%d\t%d\t%02X\n',frame,pc,s['cpu.x'],s['cpu.y'],s['cpu.a'],s['cpu.sp'],s['cpu.d'],s['cpu.dbr'],s['cpu.ps'],table.concat(stack,' '),x,y,tile(x,y)));callers:flush()
 end,emu.callbackType.exec,pc)
end
local function pulse(k)
 held=k;left=7;cool=5
 actions:write(string.format('%d\t%d\t%d\t%d\t%d\t%s\n',frame,job,w(0x7f9f82),w(0x7f9f84),w(0x7f9f86),k));actions:flush()
 return {[k]=true}
end
local function counts()
 local houses,empty,fields=0,0,0
 for n=0,127 do
  local a=0x7f6be7+town*512+n*4;local flags=r(a+2)
  if(flags&0x8f)==0x80 then houses=houses+1;if r(0x7fa600+town*128+n)~=0 then empty=empty+1 end end
  if(flags&0x80)~=0 and(flags&15)>=2 and(flags&15)<=5 then fields=fields+1 end
 end
 return houses,empty,fields
end
local function plan()
 local tx=w(0x03d2e2+town*2)*4+1;local ty=w(0x03d2ee+town*2)*4+1
 local pointer=w(0x0394b1+town*2);local class=r(0x030000+pointer)
 foodTool=({[2]=3,[3]=5,[4]=6,[5]=7})[class] or 3
 local reserved={};local candidates={}
 for y=1,29 do for x=1,29 do candidates[#candidates+1]={x=x,y=y,d=math.abs(x-tx)+math.abs(y-ty)}end end
 table.sort(candidates,function(a,b)if a.d==b.d then return a.y*32+a.x<b.y*32+b.x end;return a.d<b.d end)
 -- Basic fields are offered only on existing grass. No terrain/weather unlock
 -- is invented, and no CLEAR tool is applied to authored obstacles.
 local nf=0
 for _,c in ipairs(candidates)do
  local okay=c.d<14
  for dy=0,1 do for dx=0,1 do if tile(c.x+dx,c.y+dy)~=8 or reserved[(c.y+dy)*32+c.x+dx]then okay=false end end end
  if okay then
   jobs[#jobs+1]={x=c.x,y=c.y,t=foodTool};nf=nf+1
   for dy=0,1 do for dx=0,1 do reserved[(c.y+dy)*32+c.x+dx]=true end end
   if nf==3 then break end
  end
 end
 -- Exact native grass cells in the temple plot need no invented road network.
 -- Additional nearby homes make available native growth credits observable.
 local nh=0
 for _,c in ipairs(candidates)do
  if c.d<10 and tile(c.x,c.y)==8 and not reserved[c.y*32+c.x]then
   jobs[#jobs+1]={x=c.x,y=c.y,t=1};reserved[c.y*32+c.x]=true;nh=nh+1
   if nh==10 then break end
  end
 end
 file('planned-jobs.txt','fields='..nf..'\nhouses='..nh..'\ntemple_x='..tx..'\ntemple_y='..ty..'\nfood_tool='..foodTool..'\nnative_food_class='..class..'\n')
 if town==5 and nf==0 and not sunStart then jobs={};sunStart=frame;sunSP=w(0x7e0282)end
end
emu.addMemoryCallback(function()
 if entered and r(0x7e0018)==0 and r(0x7e0019)==town+1 then hourglasses=hourglasses+1 end
end,emu.callbackType.exec,0x0382df)
function campaignInput(unused)
 if left>0 then left=left-1;return {[held]=true}end
 if cool>0 then cool=cool-1;return {}end
 if sunStart then
  local t=frame-sunStart
  if not sunCast and w(0x7e0282)<=sunSP-30 and w(0x7f9215)==0 then sunCast=frame;file('native-sun-cast.txt','frame='..frame..'\nsp_before='..sunSP..'\nsp_after='..w(0x7e0282)..'\npicker=0\n');return {}end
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
 if not entered and not continuing then
  if frame==30 then return pulse('up')end
  if frame==90 or frame==150 then return pulse('right')end
  if frame>=210 and frame%180==30 then return pulse('b')end
 end
 if r(0x7e0018)==0 and r(0x7e0019)==8 then local k=pulse('b');cool=60;return k end
 if r(0x7e0018)~=0 or r(0x7e0019)~=town+1 then return {}end
 if w(0x7f9f8c)~=1 then
  if w(0x7f9215)==0 then local k=pulse(w(0x7e0201)<0x8000 and 'y' or 'b');cool=45;return k end
  return {}
 end
 if not entered then
  local tx=w(0x03d2e2+town*2)*4+2;local ty=w(0x03d2ee+town*2)*4+2
  -- Scene/map changes precede native first-folk initialization. The sky seed
  -- may still carry free=1 and an old cursor; never plan against that state.
  if w(0x7e021c+town*2)<2 or w(0x7f7bf9)~=town or not continuing and(frame<1200 or w(0x7f9750)~=0 or w(0x7f9f82)~=tx or w(0x7f9f84)~=ty)then return {}end
  entered=true;initialPop=w(0x7e021c+town*2);initialX=w(0x7f9f82);initialY=w(0x7f9f84)
  file('entry.png',emu.takeScreenshot());plan()
 end
 if sunStart then return {}end
 if w(0x7f9f80)~=1 then return pulse('select')end
 if applied then job=job+1;applied=false;return {}end
 local j=jobs[job];if not j then return {}end
 local x,y=w(0x7f9f82),w(0x7f9f84)
 if x<j.x then return pulse('right')elseif x>j.x then return pulse('left')elseif y<j.y then return pulse('down')elseif y>j.y then return pulse('up')end
 if w(0x7f9f86)~=j.t then return pulse('r')end
 applied=true;return pulse('a')
end
emu.addEventCallback(function()
 frame=frame+1
 if frame==10 and not continuing then
  word(0x7e0341,town+1);word(0x7e0291,16);word(0x7f6b18+town*2,1)
  if os.getenv('REBUILD_LEVEL_STATS')=='1'then b(0x7e001e,23);b(0x7e0286,23);b(0x7e0287,23);word(0x7e0282,320);word(0x7e0284,320)end
  word(0x7e0300,w(0x01b73c+town*4)+128);word(0x7e0302,w(0x01b73e+town*4)+128)
 end
 local houses,empty,fields=counts();local pop=w(0x7e021c+town*2)
 if entered then houseSeen=houseSeen or houses>0;emptySeen=emptySeen or empty>0;fieldSeen=fieldSeen or fields>0;growthSeen=growthSeen or pop>(initialPop or 2);maxpop=math.max(maxpop,pop)end
 if frame%60==0 then
  health:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%d\t%04X\t%d\t%04X\t%04X\n',frame,r(0x7e0286),r(0x7e0287),w(0x7fa914),w(0x7fa916),w(0x7e0aee),w(0x7e0af0),w(0x7fa91a),w(0x7fa926),w(0x7e0af6),w(0x7e0b1c)));health:flush()
  log:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n',frame,r(0x7e0018),r(0x7e0019),w(0x7f9f8c),pop,w(0x7f6b26+town*2),w(0x7f9efa+town*2),w(0x7f7cef+town*2),houses,empty,fields,hourglasses,job,w(0x7f9f82),w(0x7f9f84),w(0x7f9f86),w(0x7f9f90)));log:flush()
 end
 if frame==tonumber(os.getenv('SIM_FRAMES'))then
  file('integration.json',string.format('{"town":%d,"entered":%s,"initial_population":%d,"initial_cursor_x":%d,"initial_cursor_y":%d,"house_seen":%s,"empty_seen":%s,"field_seen":%s,"growth_seen":%s,"max_population":%d,"hourglasses":%d,"jobs_done":%d,"jobs_planned":%d,"final_food":%d,"final_souls":%d,"final_population":%d}\n',town,tostring(entered),initialPop or -1,initialX or -1,initialY or -1,tostring(houseSeen),tostring(emptySeen),tostring(fieldSeen),tostring(growthSeen),maxpop,hourglasses,job-1,#jobs,w(0x7f6b26+town*2),w(0x7f9efa+town*2),pop));log:close();actions:close()
 end
end,emu.eventType.endFrame)
