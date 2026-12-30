-- Pure policy API contracts: no walker time, occupancy mutation or save writes.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local caps={922,890,906,754,538,650};local bases={698,674,708,570,410,490}
-- Kasandora strict >700 event must be reachable by any native family size.
-- Prerequisite fixture: no food; exact boundary populations; direct native API.
local none={name='food_free_story_threshold',flags={},boost=0}
local cases={{town=2,kind='capacity',s=none,ps=4}}
for _,family in ipairs({4,6,8})do
 for pop=694,704,2 do cases[#cases+1]={town=2,kind='eligible',s=none,family=family,pop=pop,ps=4}end
end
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
 local addr=(c.kind=='capacity'and 0x218000 or 0x218200)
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
