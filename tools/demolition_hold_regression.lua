-- Synthetic controller/record prerequisites; execute the installed hold API.
-- No natural campaign claim. The original state is restored after each case.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+r(a+1)*256 end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local cases={}
for town=0,5 do for _,slot in ipairs({0,1,127})do for vacant=0,1 do for _,phase in ipairs({'tap','confirm'})do
 cases[#cases+1]={town=town,slot=slot,vacant=vacant,phase=phase}
end end end end
local index,frame,failed,active,skip=1,0,0,false,false
local saved
local log=assert(io.open(out..'/hold.tsv','w'))
log:write('case\ttown\tslot\tvacant\tphase\thold\tpending\tfeedback\texpected_hold\texpected_pending\tABI\tpass\n')
emu.clearCheats()
local h=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=h:read('*a');h:close()
local id;id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true
 for a=0x7f6be7,0x7f77e6 do b(a,0)end
 for a=0x7fa600,0x7fa8ff do b(a,0)end
 word(0x7f9f80,1);word(0x7f9f8c,1);word(0x7f9f86,2)
 word(0x7f9f82,16);word(0x7f9f84,16);word(0x7f9f88,0x80)
 word(0x7f7bf9,c.town);word(0x7f9f90,0);word(0x7f9f92,0)
 local rec=0x7f6be7+c.town*512+c.slot*4
 word(rec,0x1010);word(rec+2,0x80);b(0x7fa600+c.town*128+c.slot,c.vacant)
 word(0x7fa960,c.phase=='tap'and 0 or 29);word(0x7fa962,0x1010);word(0x7fa964,c.town)
 word(0x7f9f8e,c.phase=='tap'and 3 or 0)
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=0x1f,['cpu.pc']=0xdad0,['cpu.ps']=0x8c,['cpu.dbr']=0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0x4321,['cpu.x']=0x1234,['cpu.y']=0x5678})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 local c=cases[index];local s=emu.getState()
 local eh=c.vacant==1 and 0 or c.phase=='tap'and 1 or 65535
 local ep=c.vacant==1 and(c.phase=='tap'and 3 or 0)or c.phase=='tap'and 0 or 3
 local ef=c.vacant==0 and c.phase=='tap'and 13 or 0
 local abi=s['cpu.a']==0x4321 and s['cpu.x']==0x1234 and s['cpu.y']==0x5678 and s['cpu.ps']==0x8c and s['cpu.dbr']==0x7f and s['cpu.d']==0 and s['cpu.sp']==0x1e2
 local pass=w(0x7fa960)==eh and w(0x7f9f8e)==ep and w(0x7f9f90)==ef and abi
 if not pass then failed=failed+1 end
 log:write(string.format('%d\t%d\t%d\t%d\t%s\t%d\t%d\t%d\t%d\t%d\t%s\t%s\n',index,c.town,c.slot,c.vacant,c.phase,w(0x7fa960),w(0x7f9f8e),w(0x7f9f90),eh,ep,tostring(abi),tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x1f8712)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=3000 then
  log:close();file('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame))
  file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)
 end
end,emu.eventType.endFrame)
