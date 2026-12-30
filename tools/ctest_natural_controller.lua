-- Native game memory is read only. All game actions are controller presses.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+r(a+1)*256 end
local function idx(x,y)return (x//16)*256+(y//16)*512+(y%16)*16+x%16 end
local function tile(x,y)return r(0x7f2000+w(0x7f7bf9)*1024+idx(x,y))end
local jobs={}
local function build(x,y,t)jobs[#jobs+1]={x=x,y=y,t=t}end
-- Food production and vacant homes are explicitly placed by the planner.
for _,p in ipairs({{11,6},{15,6},{17,6},{11,9},{15,9},{17,9},{11,11},{15,11}})do build(p[1],p[2],3)end
for y=18,26,2 do for x=10,13 do build(x,y,1)end end
-- Connected roads reach the three eastern/northern bat lair plots.
for y=15,28 do build(14,y,0)end
for x=15,16 do build(x,28,0)end
for y=12,4,-1 do build(14,y,0)end
for x=13,4,-1 do build(x,4,0)end
for x=15,24 do build(x,8,0)end
for y=9,12 do build(19,y,0)end
for x=15,19 do build(x,12,0)end
-- Go around the eastern permanent forest rather than clearing its base tiles.
for x=15,24 do build(x,7,0)end
build(24,8,0)
-- Bridge technology is earned from the three bat lairs before this crossing.
build(9,14,8)
for x=12,10,-1 do build(x,14,0)end
for x=8,3,-1 do build(x,14,0)end
for y=15,16 do build(3,y,0)end
local n,job,stage,cool,lastfree=0,1,'move',0,0
local held,pressFrames=nil,0
local log=assert(io.open(out..'/natural.tsv','w'));log:write('frame\tjob\tstage\tpopulation\tfood\tsouls\thold\tbridge\tlairs\tflags\n')
local acts=assert(io.open(out..'/actions.tsv','w'));acts:write('frame\tjob\tx\ty\ttool\tsemantic\taction\n')
local function pulse(k)
 cool=5
 held=k;pressFrames=7
 acts:write(string.format('%d\t%d\t%d\t%d\t%d\t%02X\t%s\n',n,job,w(0x7f9f82),w(0x7f9f84),w(0x7f9f86),tile(w(0x7f9f82),w(0x7f9f84)),k));acts:flush()
 return {[k]=true}
end
local function selectTool(t)
 if w(0x7f9f86)~=t then return pulse('r')end
end
function campaignInput(unused)
 n=n+1
 if n%60==0 then
  local ls={};for k=0,3 do ls[#ls+1]=string.format('%04X',w(0x7f95c8+k*2))end
  local fs={};for a=0x7f9107,0x7f911e do fs[#fs+1]=string.format('%02X',r(a))end
  log:write(string.format('%d\t%d\t%s\t%d\t%d\t%d\t%d\t%d\t%s\t%s\n',n,job,stage,w(0x7e021c),w(0x7f6b26),w(0x7f9efa),w(0x7f7cef),r(0x7f919e),table.concat(ls,','),table.concat(fs)));log:flush()
 end
 if pressFrames>0 then pressFrames=pressFrames-1;return {[held]=true}end
 if cool>0 then cool=cool-1;return {}end
 if r(0x7e0018)==0 and r(0x7e0019)==8 then local k=pulse('b');cool=60;return k end
 if r(0x7e0018)~=0 or r(0x7e0019)~=1 then return {}end
 if w(0x7f9f8c)~=1 then
  -- B advances ordinary native dialogue; pickers/effects remain observable.
  if w(0x7f9215)==0 and w(0x7f9750)==0 then
   local k=pulse(w(0x7e0201)<0x8000 and 'y' or 'b');cool=45;return k
  end
  return {}
 end
 if w(0x7f9f80)~=1 then return pulse('select')end
 local j=jobs[job];if not j then stage='waiting';return {}end
 if j.t==8 and r(0x7f919e)==0 then stage='await bridge discovery';return {}end
 local x,y=w(0x7f9f82),w(0x7f9f84)
 if x<j.x then return pulse('right')elseif x>j.x then return pulse('left')elseif y<j.y then return pulse('down')elseif y>j.y then return pulse('up')end
 if stage=='applied' then job=job+1;stage='move';return {}end
 -- Clear only native forest/rock cells; buildings and rivers are preserved.
 for dy=0,(j.t==3 and 1 or 0)do for dx=0,(j.t==3 and 1 or 0)do
  local v=tile(x+dx,y+dy)
  if v~=8 and j.t~=2 and j.t~=8 then
   if j.t==0 and v>=0xd0 and v<=0xda then job=job+1;return {}end
   if v==1 or v==0x61 or v==0x69 or v==0x6a or v==0x6b then
    -- Queue an exact-cell CLEAR job before retrying the requested footprint.
    table.insert(jobs,job,{x=x+dx,y=y+dy,t=2});j=jobs[job];stage='move'
    return {}
   elseif j.t~=2 then
    acts:write(n..'\t'..job..'\t'..x..'\t'..y..'\t'..j.t..'\t'..v..'\tSKIP BLOCKED\n');acts:flush();job=job+1;return {}
   end
  end
 end end
 local k=selectTool(j.t);if k then return k end
 stage='applied';return pulse('a')
end
