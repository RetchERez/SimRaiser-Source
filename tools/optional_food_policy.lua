-- Pure policy API contracts: no walker time, occupancy mutation or save writes.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local caps={922,890,906,754,538,650};local bases={698,674,708,570,410,490}
local scenarios={
 {name='none',flags={},boost=0},{name='field',flags={0x82},boost=32},
 {name='wheat',flags={0x92},boost=48},{name='stopped_field',flags={0xc2},boost=0},
 {name='stopped_wheat',flags={0xd2},boost=0},{name='windmill',flags={0x83},boost=72},
 {name='stopped_windmill',flags={0xc3},boost=0},{name='workshop',flags={0x84},boost=72},
 {name='workshop_flag40_native_productive',flags={0xc4},boost=72},
 {name='pen',flags={0x85},boost=32},{name='bridge',flags={0x81},boost=0},
 {name='inactive_field',flags={2},boost=0},{name='house',flags={0x80},boost=0},
 {name='many_fields',flags={0x82,0x82,0x82,0x82,0x82,0x82,0x82,0x82,0x82,0x82},boost=320},
 {name='many_windmills',flags={0x83,0x83,0x83,0x83,0x83,0x83,0x83,0x83,0x83,0x83},boost=720},
 {name='bridges_not_food',flags={0x81,0x81,0x81,0x81,0x81,0x81,0x81,0x81,0x82},boost=32}}
local cases={}
for town=0,5 do
 for _,s in ipairs(scenarios)do for _,ps in ipairs({4,0x8d})do cases[#cases+1]={town=town,kind='capacity',s=s,ps=ps}end end
 for _,si in ipairs({1,2,15})do
  local s=scenarios[si];local cap=math.min(caps[town+1],bases[town+1]+s.boost)
  for _,family in ipairs({4,6,8})do
   for _,pop in ipairs({2,cap-family-1,cap-family,cap-family+1,cap,cap+80,65535})do
    cases[#cases+1]={town=town,kind='eligible',s=s,family=family,pop=pop,ps=(#cases%2==0 and 4 or 0x8d)}
   end
  end
 end
end
for _,town in ipairs({6,65535})do for _,kind in ipairs({'capacity','eligible'})do cases[#cases+1]={town=town,kind=kind,s=scenarios[1],family=8,pop=2,ps=0x8d}end end
local index,frame,failed,active,skip,saved=1,0,0,false,false,nil
local beforeSupport,beforePop,beforeFlags={},{},{}
local log=assert(io.open(out..'/policy.tsv','w'));log:write('case\tkind\ttown\tscenario\tfamily\tpopulation\tactual\texpected\tabi\tpure\tpass\n')
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true
 word(0x7f7bf9,c.town);word(0x7f7bfb,(c.town*2)&65535)
 for a=0x7f6be7,0x7f77e6 do b(a,0)end
 for t=0,5 do word(0x7f6b26+t*2,0x1234+t);word(0x7e021c+t*2,2);word(0x7f7cef+t*2,1);word(0x7f9efa+t*2,0)end
 if c.town<6 then
  word(0x7e021c+c.town*2,c.pop or 2)
  for n,flags in ipairs(c.s.flags)do local a=0x7f6be7+c.town*512+(n-1)*4;b(a,n);b(a+1,n);b(a+2,flags);b(a+3,0x80)end
 end
 for dp=0,14,2 do word(0x7e0000+dp,0xa500+dp)end
 beforeSupport={};beforePop={};beforeFlags={}
 for t=0,11 do beforeSupport[t]=r(0x7f6b26+t);beforePop[t]=r(0x7e021c+t)end
 for n=0,3071 do beforeFlags[n]=r(0x7f6be7+n)end
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 local addr=tonumber(os.getenv(c.kind=='capacity'and'OPTIONAL_CAPACITY' or'OPTIONAL_ELIGIBLE'),16)
 emu.setState({['cpu.k']=addr>>16,['cpu.pc']=addr&65535,['cpu.ps']=c.ps,['cpu.dbr']=0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=c.family or 0x1357,['cpu.x']=0x1234,['cpu.y']=0x5678})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 local c=cases[index];local s=emu.getState();local expectedCap=c.town<6 and math.min(caps[c.town+1],bases[c.town+1]+c.s.boost)or 0
 local expected=c.kind=='capacity'and expectedCap or(c.town<6 and c.pop+c.family<=expectedCap and 1 or 0)
 local actual=c.kind=='capacity'and s['cpu.a']or(s['cpu.ps']&1)
 local abi=s['cpu.x']==0x1234 and s['cpu.y']==0x5678 and s['cpu.dbr']==0x7f and s['cpu.d']==0 and s['cpu.sp']==0x1e2
 if c.kind=='capacity'then abi=abi and s['cpu.ps']==c.ps else abi=abi and s['cpu.a']==c.family and(s['cpu.ps']&0xfe)==(c.ps&0xfe)end
 for dp=0,14,2 do if w(0x7e0000+dp)~=0xa500+dp then abi=false end end
 local pure=true
 for n=0,11 do if r(0x7f6b26+n)~=beforeSupport[n]or r(0x7e021c+n)~=beforePop[n]then pure=false end end
 for n=0,3071 do if r(0x7f6be7+n)~=beforeFlags[n]then pure=false;break end end
 local pass=actual==expected and abi and pure;if not pass then failed=failed+1 end
 log:write(string.format('%d\t%s\t%d\t%s\t%d\t%d\t%d\t%d\t%s\t%s\t%s\n',index,c.kind,c.town,c.s.name,c.family or 0,c.pop or 2,actual,expected,tostring(abi),tostring(pure),tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x1f8712)
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.clearCheats();emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=4000 then log:close();file('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame));file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
