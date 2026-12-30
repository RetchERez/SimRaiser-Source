-- Actual installed helper, exhaustive lair combinations and family/credit boundaries.
local out=assert(os.getenv('SIM_OUT'));local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local cases={}
for town=0,5 do for mask=0,15 do for _,credits in ipairs({0,3,4,7,8,9})do for _,size in ipairs({4,6,8})do
 cases[#cases+1]={town=town,mask=mask,credits=credits,size=size,ps=mask%2==0 and 0x04 or 0x8d,db=town%3==0 and 0 or town%3==1 and 1 or 0x7f}
end end end end
for _,town in ipairs({6,65535})do cases[#cases+1]={town=town,mask=15,credits=65535,size=8,ps=0x8d,db=1}end
local frame,index,failed,active,skip,saved=0,1,0,false,false,nil
local log=assert(io.open(out..'/growth-access.tsv','w'));log:write('case\ttown\tsealed_mask\tcredits\tfamily\tavailable\texpected\tabi\tpass\n')
local c,before
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 if active or not cases[index]then return end
 c=cases[index];saved=emu.createSavestate();active=true
 word(0x7f7bf9,c.town)
 if c.town<6 then
  word(0x7f9efa+c.town*2,c.credits)
  for n=0,3 do word(0x7f95c8+c.town*8+n*2,(c.mask&(1<<n))~=0 and 0x8003 or 3)end
 end
 before={};for a=0,15 do before[a]=(a*13+17)&255;b(a,before[a])end
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=0x21,['cpu.pc']=0x9a00,['cpu.ps']=c.ps,['cpu.dbr']=c.db,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=c.size,['cpu.x']=0x1357,['cpu.y']=0x2468})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 local s=emu.getState();local actual=(s['cpu.ps']&1)~=0
 local expected=c.town<6 and(c.credits>=c.size or c.mask==15)
 local abi=s['cpu.a']==c.size and s['cpu.x']==0x1357 and s['cpu.y']==0x2468 and s['cpu.dbr']==c.db and s['cpu.d']==0 and(s['cpu.ps']&0xfe)==(c.ps&0xfe)and s['cpu.sp']==0x1e2
 for a=0,15 do abi=abi and r(a)==before[a]end
 if c.town<6 then abi=abi and w(0x7f9efa+c.town*2)==c.credits end
 local pass=actual==expected and abi;if not pass then failed=failed+1 end
 log:write(string.format('%d\t%d\t%d\t%d\t%d\t%s\t%s\t%s\t%s\n',index,c.town,c.mask,c.credits,c.size,tostring(actual),tostring(expected),tostring(abi),tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x1f8712)
emu.clearCheats();local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=20000 then log:close();file('final.png',emu.takeScreenshot());file('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame));file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
