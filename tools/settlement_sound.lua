-- Product native-audio queue contracts, isolated from timing/route tests.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local kinds={'request_empty','request_busy','poll_idle','poll_busy','poll_empty','poll_invalid','cancel'}
local cases={};for _,db in ipairs({0,1,0x7f})do for _,ps in ipairs({4,0x8d})do for _,kind in ipairs(kinds)do cases[#cases+1]={kind=kind,db=db,ps=ps}end end end
local idx,frames,failed,active,skip,saved=1,0,0,false,false,nil
local expectedPending,expectedQueue,expectedSession,expectedPosts,posts
local log=assert(io.open(out..'/sound.tsv','w'));log:write('case\tkind\tDB\tpending\tqueue\tposts\tabi\tpass\n')
emu.addMemoryCallback(function(_,value)if active and value==0x9c then posts=posts+1 end end,emu.callbackType.write,0x00035a)
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[idx];if active or not c then return end
 saved=emu.createSavestate();active=true;posts=0
 local pending=0x9c;local queue=0;local session=0x5354;local pc=0x9280
 expectedPending=0;expectedQueue=0;expectedSession=session;expectedPosts=0
 if c.kind=='request_empty'then pc=0x9200;pending=0;expectedPending=0x9c
 elseif c.kind=='request_busy'then pc=0x9200;pending=0;queue=0x42;expectedPending=0x9c;expectedQueue=queue
 elseif c.kind=='poll_idle'then expectedQueue=0x9c;expectedPosts=1
 elseif c.kind=='poll_busy'then queue=0x42;expectedQueue=queue;expectedPending=pending
 elseif c.kind=='poll_empty'then pending=0
 elseif c.kind=='poll_invalid'then session=0;queue=0x42;expectedQueue=queue;expectedSession=0
 elseif c.kind=='cancel'then pc=0x9380;queue=0x42;expectedQueue=queue;expectedSession=0 end
 word(0x7fae00,session);word(0x7fae02,pending);word(0x705802,0);b(0x7e035a,queue)
 for dp=0,14,2 do word(0x7e0000+dp,0xa500+dp)end
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=0x21,['cpu.pc']=pc,['cpu.ps']=c.ps,['cpu.dbr']=c.db,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0x1234,['cpu.x']=0x3456,['cpu.y']=0x5678})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 local c=cases[idx];local s=emu.getState()
 local abi=s['cpu.a']==0x1234 and s['cpu.x']==0x3456 and s['cpu.y']==0x5678 and s['cpu.dbr']==c.db and s['cpu.d']==0 and s['cpu.sp']==0x1e2 and s['cpu.ps']==c.ps
 for dp=0,14,2 do if w(0x7e0000+dp)~=0xa500+dp then abi=false end end
 local pass=w(0x7fae02)==expectedPending and r(0x7e035a)==expectedQueue and w(0x7fae00)==expectedSession and posts==expectedPosts and abi
 if not pass then failed=failed+1 end
 log:write(string.format('%d\t%s\t%02X\t%02X\t%02X\t%d\t%s\t%s\n',idx,c.kind,c.db,w(0x7fae02),r(0x7e035a),posts,tostring(abi),tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;idx=idx+1
end,emu.callbackType.exec,0x1f8712)
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.clearCheats();emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frames=frames+1
 if idx>#cases or frames>=1000 then log:close();file('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,idx-1,failed,frames));file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(idx>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
