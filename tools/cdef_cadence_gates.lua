-- Isolated originalCPU calls to the shared shot gate; noROMwrites.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function binary(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local cases={{name='zero_hp',hp=0,arrow=0,shot=0,off=0,wantshot=0,wantoff=0,wantinput=0x0200},{name='busy_arrow',hp=8,arrow=1,shot=0,off=0,wantshot=0,wantoff=0,wantinput=0x0200},{name='shared_cooldown',hp=8,arrow=0,shot=1,off=0,wantshot=1,wantoff=0,wantinput=0x0200},{name='accepted',hp=8,arrow=0,shot=0,off=0,wantshot=64,wantoff=96,wantinput=0x4200}}
local index,failed,frame,active,skip,saved=1,0,0,false,false,nil
local log=assert(io.open(out..'/gates.tsv','w'));log:write('case\thp\tarrow\tshot\toffshot\tinput\tpass\n')
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true
 b(0x7e0286,c.hp);word(0x7e0b1c,c.arrow);word(0x7fa91c,c.shot);word(0x7fa92a,c.off);word(0x7e000e,0x0200);word(0x7e00a0,0xabcd)
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=0x1f,['cpu.pc']=0xf5c0,['cpu.ps']=4,['cpu.dbr']=1,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0x1234,['cpu.x']=0,['cpu.y']=0})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 local c=cases[index];local pass=r(0x7e0286)==c.hp and w(0x7e0b1c)==c.arrow and w(0x7fa91c)==c.wantshot and w(0x7fa92a)==c.wantoff and w(0x7e000e)==c.wantinput and w(0x7e00a0)==0xabcd
 if not pass then failed=failed+1 end
 log:write(string.format('%s\t%d\t%d\t%d\t%d\t%04X\t%s\n',c.name,r(0x7e0286),w(0x7e0b1c),w(0x7fa91c),w(0x7fa92a),w(0x7e000e),tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x1f8712)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=600 then log:close();binary('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\n',#cases,index-1,failed));binary('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
