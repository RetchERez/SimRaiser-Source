local out=assert(os.getenv('SIM_OUT'));local frame=0;local loaded=false;local armed=false;local index=0;local age=0;local records={};local current=nil;local pending=false
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+r(a+1)*256 end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function sw(a,v)b(a,v);b(a+1,v>>8)end
local function output(name,s)local f=assert(io.open(out..'/'..name,'w'));f:write(s);f:close()end
local log=assert(io.open(out..'/hardware.tsv','w'));log:write('frame\tcase\tSP\tbase\tdefer\tmagic\tx\traw\tnative\tinputhits\tpreviewhits\n')
local cases={}
for _,sp in ipairs({0x37f,0x380,0x390,0x3bf,0x4ff,0x57f,0x600})do cases[#cases+1]={name=string.format('borrowed_%04X',sp),sp=sp,free=1}end
cases[#cases+1]={name='modal_b',sp=0x37f,free=0,button='b'}
cases[#cases+1]={name='picker_b',sp=0x37f,free=1,picker=1,button='b'}
cases[#cases+1]={name='deferred_one_frame_right',sp=0x37f,free=1,button='right',defer=true}
cases[#cases+1]={name='safe_normal',sp=0x1ed,free=1}
local id
id=emu.addMemoryCallback(function()
 if not loaded then local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();loaded=true;assert(emu.loadSavestate(data))end
 emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)
end,emu.callbackType.exec,0x008000,0xffffff)
local function start()
 index=index+1;current=cases[index]
 if not current then
  local passed=true;local rows={}
  for _,v in ipairs(records)do passed=passed and v.passed;rows[#rows+1]=string.format('{"name":"%s","sp":%d,"nmis":%d,"input_hits":%d,"preview_hits":%d,"canary_ok":%s,"sp_ok":%s,"deferred_seen":%s,"cursor":%d,"native_b_seen":%s,"passed":%s}',v.name,v.sp,v.nmis,v.input,v.preview,tostring(v.canary),tostring(v.spok),tostring(v.deferred),v.x,tostring(v.nativeb),tostring(v.passed))end
  output('hardware.json','{"passed":'..tostring(passed)..',"cases":['..table.concat(rows,',')..']}');log:close();emu.stop(passed and 0 or 1);return
 end
 age=0;current.nmis=0;current.input=0;current.preview=0;current.canary=true;current.spok=true;current.deferred=false;current.nativeb=false
 for a=0x350,0x35f do b(a,0xa5)end;sw(0x358,0x795f)
 sw(0x7f9f8a,0x5349);sw(0x7f9f80,0);sw(0x7f9f82,14);sw(0x7f9f84,14);sw(0x7f9f88,0);sw(0x7f9f8c,current.free);sw(0x7f9215,current.picker or 0);sw(0x7f9750,0);sw(0x7fae04,0);sw(0x7fae06,0);sw(0xf4,0xffff);sw(0x18,0x0100)
 b(0x4200,0x81)
 current.canary=true
 emu.setState({['cpu.k']=0x23,['cpu.pc']=0x8000,['cpu.sp']=current.sp,['cpu.ps']=4,['cpu.d']=0,['cpu.dbr']=0,['cpu.a']=0x1234,['cpu.x']=0x5678,['cpu.y']=0x9abc})
 armed=true
end
local loopId=nil
local function loopEvent()
 emu.removeMemoryCallback(loopId,emu.callbackType.exec,0x238000);loopId=nil
 if not armed and frame>=10 then start();return end
 if not current then return end
 if emu.getState()['cpu.sp']~=(current.safe and 0x1ed or current.sp)then current.spok=false end
 if current.defer and current.deferred and not current.safe then current.safe=true;emu.setState({['cpu.sp']=0x1ed})end
 if pending then pending=false;start()end
end
emu.addMemoryCallback(function()if current then current.nmis=current.nmis+1 end end,emu.callbackType.exec,0x008520)
local armId=nil
armId=emu.addMemoryCallback(function()
 if frame>=10 and not armed then
  emu.removeMemoryCallback(armId,emu.callbackType.exec,0x01b282)
  start()
 end
end,emu.callbackType.exec,0x01b282)
emu.addMemoryCallback(function()if current then current.input=current.input+1 end end,emu.callbackType.exec,0x1f9000)
emu.addMemoryCallback(function()if current then current.preview=current.preview+1 end end,emu.callbackType.exec,0x1ff800)
emu.addMemoryCallback(function(ad,value)if current and(ad==0x358 or ad==0x359 or ad==0x7e0358 or ad==0x7e0359)then current.canary=false end end,emu.callbackType.write,0x358,0x359)
-- Observe native input after custom handler returns to NMI.
emu.addMemoryCallback(function()if current and(w(0xa0)&0x8000)~=0 then current.nativeb=true end end,emu.callbackType.exec,0x02ac58)
emu.addEventCallback(function()
 local state={};if current and current.button and age==1 then state[current.button]=true end;emu.setInput(state,0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame>=10 and not loopId then loopId=emu.addMemoryCallback(loopEvent,emu.callbackType.exec,0x238000)end
 if current then
  age=age+1
  if w(0x358)~=0x795f then current.canary=false end
  if(w(0x7fae04)&0x100)~=0 and w(0x7fae06)==0x4e49 then current.deferred=true end
  log:write(string.format('%d\t%s\t%04X\t%04X\t%04X\t%04X\t%d\t%04X\t%04X\t%d\t%d\n',frame,current.name,emu.getState()['cpu.sp'],w(0x358),w(0x7fae04),w(0x7fae06),w(0x7f9f82),w(0x4218),w(0xa0),current.input,current.preview));log:flush()
  if age>=8 then
   current.x=w(0x7f9f82);current.passed=current.canary and current.spok and current.input>=5 and current.preview>=5
   if current.defer then current.passed=current.passed and current.deferred and current.x==15 and w(0x7fae04)==0 and w(0x7fae06)==0 end
   if current.button=='b'then current.passed=current.passed and current.nativeb and not current.deferred end
   records[#records+1]=current;pending=true
  end
 end
 if frame>150 then output('timeout.txt','hardware loop did not finish');emu.stop(2)end
end,emu.eventType.endFrame)
