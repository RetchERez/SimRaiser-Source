-- Explicit isolated CPU/WRAM fixtures; restore whole snapshot after each call.
-- Exercise the actual full native Angel callsites, never ROM writes.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function binary(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local log=assert(io.open(out..'/angel-wrapper.tsv','w'))
local detail=assert(io.open(out..'/phases.tsv','w'))
detail:write('case\tphase\tinput\tconsumed\tstate\tflags\tarrow\tvx\tvy\ta\tnativea\tpass\n')
log:write('case\tsite\tmode\tmap\tfree\tpicker\teffect\tinput\tconsumed\tvx\tvy\tarrow\tvalid\ta\tps\tsp\tpass\n')
local cases={}
for _,site in ipairs({0x0080fa,0x01946a,0x019498,0x03b230})do
 for _,free in ipairs({0,1})do for _,ps in ipairs({4,0x25})do
  cases[#cases+1]={site=site,mode=0,map=1,free=free,ps=ps,shoot=true}
 end end
end
for _,c in ipairs({{mode=0,map=1,picker=1},{mode=0,map=1,effect=1},{mode=1,map=1},{mode=7,map=6},{mode=0,map=8},{mode=0,map=0}})do
 c.site=0x0080fa;c.free=1;c.ps=4;c.shoot=false;cases[#cases+1]=c
end
local index,failed,frame,active,skip,saved=1,0,0,false,false,nil
local nativeA,nativeX,nativeY,nativeDB,nativeD,consumed,phase,phasePass,sawArrow
local function launch(c)
 nativeA=nil;consumed=nil;word(0x7e00a0,0x8000)
 emu.setState({['cpu.k']=c.site>>16,['cpu.pc']=c.site&0xffff,['cpu.ps']=c.ps,['cpu.dbr']=1,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0x1234,['cpu.x']=0x0ae4,['cpu.y']=0x5678})
end
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true;phase=0;phasePass=true;sawArrow=false
 for a=0x7e0a00,0x7e1061 do b(a,0)end
 for a=0x7fa910,0x7fa92f do b(a,0)end
 for a=0x7f6be7,0x7f77e6 do b(a,0)end
 for a=0x7fa600,0x7fa8ff do b(a,0)end
 b(0x7e0018,c.mode);b(0x7e0019,c.map)
 word(0x7f7bf9,0);word(0x7f7bfb,0);word(0x7f9f8c,c.free)
 word(0x7f9215,c.picker or 0);word(0x7f9750,c.effect or 0)
 word(0x7fa910,0x4149);word(0x7fa914,224);word(0x7fa916,224);word(0x7fa91a,0xffff)
 word(0x7e0aee,224);word(0x7e0af0,224);word(0x7e0af6,0)
 word(0x7e0b3e,0x13);word(0x7e0b40,0);word(0x7e0b3a,244);word(0x7e0b3c,224)
 b(0x7e0286,8);b(0x7e0287,8);b(0x7e0b04,0);b(0x7e0b05,0)
 word(0x7f9f98,0);word(0x7f9f82,14);word(0x7f9f84,14)
 launch(c)
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()if active then consumed=w(0x7e00a0)end end,emu.callbackType.exec,0x019beb)
for _,pc in ipairs({0x01b22e,0x01b239})do
 emu.addMemoryCallback(function()
  if active then local s=emu.getState();nativeA=s['cpu.a'];nativeX=s['cpu.x'];nativeY=s['cpu.y'];nativeDB=s['cpu.dbr'];nativeD=s['cpu.d']end
 end,emu.callbackType.exec,pc)
end
for _,site in ipairs({0x0080fa,0x01946a,0x019498,0x03b230})do
 emu.addMemoryCallback(function()
  if not active or cases[index].site~=site then return end
  local c=cases[index];local s=emu.getState()
  local arrow=(w(0x7e0b1c)&0x7fff)~=0
  sawArrow=sawArrow or arrow
  local vx=w(0x7e0afe);local vy=w(0x7e0b00)
  local same=s['cpu.a']==nativeA and s['cpu.x']==nativeX and s['cpu.y']==nativeY and s['cpu.dbr']==nativeDB and s['cpu.d']==nativeD and s['cpu.sp']==0x1df and s['cpu.ps']==c.ps
  local passed=w(0x7e00a0)==0x8000 and same
  if phase==0 then passed=passed and (c.shoot and vx==0xfffe and vy==0 and consumed==0x4200 and (w(0x7e0af6)&0x7fff)==1 or not c.shoot and not arrow and w(0x7f9f98)==0)end
  phasePass=phasePass and passed
  detail:write(string.format('%d\t%d\t%04X\t%04X\t%04X\t%04X\t%04X\t%04X\t%04X\t%04X\t%04X\t%s\n',index,phase,w(0x7e00a0),consumed or 0,w(0x7e0af6),w(0x7e0af4),w(0x7e0b1c),vx,vy,s['cpu.a'],nativeA or 0,tostring(passed)));detail:flush()
  if c.shoot and not arrow and phase<24 then phase=phase+1;launch(c);return end
  passed=phasePass and (not c.shoot or sawArrow)
  if not passed then failed=failed+1 end
  log:write(string.format('%d\t%06X\t%d\t%d\t%d\t%d\t%d\t%04X\t%04X\t%04X\t%04X\t%d\t%d\t%04X\t%02X\t%04X\t%s\n',index,site,c.mode,c.map,c.free,c.picker or 0,c.effect or 0,w(0x7e00a0),consumed or 0,vx,vy,sawArrow and 1 or 0,w(0x7f9f98),s['cpu.a'],s['cpu.ps'],s['cpu.sp'],tostring(passed)));log:flush()
  assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
 end,emu.callbackType.exec,site+4)
end
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=600 then
  log:close();binary('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\n',#cases,index-1,failed));binary('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)
 end
end,emu.eventType.endFrame)
