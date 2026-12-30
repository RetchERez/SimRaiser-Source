-- Synthetic cadence transactions through full native Angel update/windup.
-- Actor positions and prior-arrow availability are explicit fixtures. HP is
-- held at its initial8 only by restoring each completed whole snapshot;
-- no healing/invulnerability cheat, no ROM writes, no natural-playthrough claim.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function binary(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local log=assert(io.open(out..'/cadence.tsv','w'));log:write('case\tfirst\tsecond\tupdates1\tupdates2\tdelta\texpected\tarrows\thp\tinput\tpass\n')
local trace=assert(io.open(out..'/attempts.tsv','w'));trace:write('case\tstage\tupdates\tinput\tshot\toffshot\tarrow\n')
local cases={{first='offense',second='offense',expected=96},{first='offense',second='defense',expected=64},{first='defense',second='offense',expected=96},{first='defense',second='defense',expected=64}}
local index,failed,frame,active,skip,saved=1,0,0,false,false,nil
local stage,updates,shot1,shot2,arrows,good,calls,originalInput
local function launch()
 word(0x7e00a0,0x8000)
 emu.setState({['cpu.k']=0,['cpu.pc']=0x80fa,['cpu.ps']=4,['cpu.dbr']=1,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0x1234,['cpu.x']=0x0ae4,['cpu.y']=0})
end
local function ready(kind)
 -- Prior projectile existence and positions cannot obscure the timer gate.
 word(0x7e0aee,224);word(0x7e0af0,224);word(0x7e0af6,0);word(0x7e0af4,0)
 word(0x7e0b1c,0);word(0x7e0b3e,0x13);word(0x7e0b40,0);word(0x7e0b3a,kind=='offense'and 280 or 244);word(0x7e0b3c,224)
 word(0x7fa914,224);word(0x7fa916,224);word(0x7fa91a,0x0b30);word(0x7fa91e,0);word(0x7fa918,1)
end
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true;stage='first';updates=0;shot1=nil;shot2=nil;arrows=0;good=true;calls=0
 for a=0x7e0a00,0x7e1061 do b(a,0)end
 for a=0x7fa910,0x7fa92f do b(a,0)end
 for a=0x7f6be7,0x7f77e6 do b(a,0)end
 for a=0x7fa600,0x7fa8ff do b(a,0)end
 b(0x7e0018,0);b(0x7e0019,1);word(0x7f7bf9,0);word(0x7f7bfb,0);word(0x7f9f8c,0)
 word(0x7f9215,0);word(0x7f9750,0);word(0x7fa910,0x4149)
 b(0x7e0286,8);b(0x7e0287,8);b(0x7e0b04,0);b(0x7e0b05,0);word(0x7f9f98,0)
 ready(c.first)
 -- Keep this CPU cadence transaction independent of asynchronous native
 -- controller polling: execute existing STA$4200 to suspend NMI temporarily.
 -- The complete saved state restores interrupt scheduling after each case.
 emu.setState({['cpu.k']=0,['cpu.pc']=0x8053,['cpu.ps']=0x24,['cpu.dbr']=0,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0,['cpu.x']=0,['cpu.y']=0})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()if active and updates==0 then launch()end end,emu.callbackType.exec,0x008056)
emu.addMemoryCallback(function()if active then updates=updates+1 end end,emu.callbackType.exec,0x1fa800)
emu.addMemoryCallback(function()
 if active then local s=emu.getState();originalInput=w(0x7e0000+s['cpu.sp']+1)end
end,emu.callbackType.exec,0x1fb146)
emu.addMemoryCallback(function()
 if active then good=good and w(0x7e00a0)==originalInput end
end,emu.callbackType.exec,0x1fb158)
emu.addMemoryCallback(function()
 if not active then return end
 local input=w(0x7e00a0)
 trace:write(string.format('%d\t%s\t%d\t%04X\t%d\t%d\t%04X\n',index,stage,updates,input,w(0x7fa91c),w(0x7fa92a),w(0x7e0b1c)));trace:flush()
 if (input&0x4000)~=0 then
  if stage=='first'then shot1=updates;stage='windup1'
  elseif stage=='second'then shot2=updates;stage='windup2'end
 end
end,emu.callbackType.exec,0x019beb)
emu.addMemoryCallback(function()
 if not active then return end
 local c=cases[index];calls=calls+1
 local kept=r(0x7e0286)==8
 good=good and kept
 local arrow=(w(0x7e0b1c)&0x7fff)~=0
 if arrow and stage=='windup1'then arrows=arrows+1;stage='second';ready(c.second)
 elseif arrow and stage=='windup2'then
  arrows=arrows+1
  local delta=shot2-shot1;local passed=good and delta==c.expected and arrows==2
  if not passed then failed=failed+1 end
  log:write(string.format('%d\t%s\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%04X\t%s\n',index,c.first,c.second,shot1,shot2,delta,c.expected,arrows,r(0x7e0286),w(0x7e00a0),tostring(passed)));log:flush()
  assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1;return
 elseif stage=='first'or stage=='second'then ready(stage=='first'and c.first or c.second)end
 if calls>160 then
  failed=failed+1;log:write(index..'\tTIMEOUT\n');log:flush();assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1;return
 end
 launch()
end,emu.callbackType.exec,0x0080fe)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=600 then log:close();trace:close();binary('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\n',#cases,index-1,failed));binary('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
