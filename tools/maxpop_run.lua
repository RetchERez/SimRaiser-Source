-- Prepared native-map layout, then unmodified clocks/settlers/census/resources.
local out=assert(os.getenv('SIM_OUT'));local town=assert(tonumber(os.getenv('MAX_TOWN')))
local target=assert(tonumber(os.getenv('MAX_TARGET')));local initial=assert(tonumber(os.getenv('MAX_INITIAL')))
local limit=assert(tonumber(os.getenv('SIM_FRAMES')));local frame,stage=0,'waiting'
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local function dump()
 local ram={};for a=0,0x1ffff do ram[#ram+1]=string.char(emu.read(a,emu.memType.snesWorkRam))end;file('wram.bin',table.concat(ram))
 local sr={};for a=0,32767 do sr[#sr+1]=string.char(emu.read(a,emu.memType.snesSaveRam))end;file('sram.bin',table.concat(sr));file('state.mst',emu.createSavestate())
end
local saved,stack,callindex=nil,nil,0
local calls={0x1fb1f0,0x1fb1d0,0x1fb1e0,0x1fb1a0,0x1fcc00}
local function launch(addr)
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=addr>>16,['cpu.pc']=addr&65535,['cpu.ps']=4,['cpu.dbr']=0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0,['cpu.x']=0,['cpu.y']=0})
end
emu.addMemoryCallback(function()
 if stage~='waiting'or frame<10 then return end
 assert(r(0x19)==town+1 and w(0x7f9f8c)==1,'Seed is not the requested free native town')
 local s=emu.getState();saved={}
 for _,k in ipairs({'a','x','y','ps','d','dbr','sp','k','pc'})do saved['cpu.'..k]=s['cpu.'..k]end
 stack={};for a=0x7e0100,0x7e01ff do stack[a]=r(a)end
 local f=assert(io.open(assert(os.getenv('MAX_FIXTURE')),'r'))
 for line in f:lines()do local a,v=line:match('^(%x+)%s+(%x+)');if a then b(tonumber(a,16),tonumber(v,16))end end;f:close()
 stage='setup';callindex=1;launch(calls[callindex])
end,emu.callbackType.exec,0x1fb000)
local started,hours,requests,forwards,poses,steps,capframe,caphours,previous,overflow=0,0,0,0,{},0,nil,nil,nil,false
local observedInitial,unexpected=nil,false
emu.addMemoryCallback(function()
 if stage~='setup'then return end
 callindex=callindex+1
 if calls[callindex]then launch(calls[callindex]);return end
 for a,v in pairs(stack)do b(a,v)end
 emu.setState(saved);stage='growth';started=frame;previous=w(0x7e021c+town*2);observedInitial=previous
 file('initial.png',emu.takeScreenshot());file('setup-complete.txt',tostring(previous))
end,emu.callbackType.exec,0x1f8712)
emu.addMemoryCallback(function()if stage=='growth'then hours=hours+1 end end,emu.callbackType.exec,0x1fc400)
for _,addr in ipairs({0x00035a,0x7e035a,0x002142})do emu.addMemoryCallback(function(a,v)
 if stage=='growth'and v==0x9c then if a==0x002142 then forwards=forwards+1 else requests=requests+1 end end
end,emu.callbackType.write,addr)end
local log=assert(io.open(out..'/growth.tsv','w'))
log:write('frame\tpopulation\tcredits\thourglasses\toccupied\tempty\tfood\tphase\treason\tfree\thold\n')
local openat=nil
emu.addEventCallback(function()
 local keys={}
 if stage=='growth'and w(0x7f9f8c)==0 and w(0x7f9215)==0 and frame%90<16 then keys.b=true
 elseif openat and frame>=openat and frame<openat+8 then keys.select=true end
 emu.setInput(keys,0)
end,emu.eventType.inputPolled)
local function finish(ok)
 if stage=='finishing'then return end
 stage='finishing'
 -- Mesen savestates must be taken from a CPU callback, not endFrame.
 local callback
 callback=emu.addMemoryCallback(function()
 emu.removeMemoryCallback(callback,emu.callbackType.exec,0x008000,0xffffff)
 local pos=0;for _ in pairs(poses)do pos=pos+1 end
 file('final.png',emu.takeScreenshot());dump()
 file('summary.json',string.format('{"passed":%s,"town":%d,"expected_initial":%d,"initial":%d,"target":%d,"final_population":%d,"frames":%d,"hourglasses":%d,"growth_steps":%d,"walker_positions":%d,"sound_requests":%d,"apu_forwards":%d,"cap_frame":%d,"cap_extra_hourglasses":%d,"overflow":%s,"no_writes_after_setup":true}',tostring(ok),town,initial,tonumber(assert(io.open(out..'/setup-complete.txt','r')):read('*a')),target,w(0x7e021c+town*2),frame,hours,steps,pos,requests,forwards,capframe or -1,caphours and hours-caphours or 0,tostring(overflow)))
 log:close();file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(ok and 0 or 1)
 end,emu.callbackType.exec,0x008000,0xffffff)
end
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.clearCheats()
emu.addEventCallback(function()
 frame=frame+1
 if stage=='growth'then
  local pop=w(0x7e021c+town*2)
  if pop>target then overflow=true end
  if pop~=previous then
   if pop==previous+8 then steps=steps+1 else unexpected=true;file('unexpected-population-step.txt',previous..' -> '..pop)end
   previous=pop
  end
  local phase=w(0x705802);local actor=w(0x70580c)
  if phase==2 and actor>=0xa00 and actor<=0xabe then poses[w(0x7e000a+actor)..','..w(0x7e000c+actor)]=true end
  local occupied,empty=0,0
  for n=0,127 do if(r(0x7f6be9+town*512+n*4)&0x8f)==0x80 then if r(0x7fa600+town*128+n)==0 then occupied=occupied+1 else empty=empty+1 end end end
  if frame%120==0 then log:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n',frame,pop,w(0x7f9efa+town*2),hours,occupied,empty,w(0x7f6b26+town*2),phase,w(0x705834),w(0x7f9f8c),w(0x7f7cef+town*2)));log:flush()end
  if frame%3000==0 then file('progress-'..frame..'.png',emu.takeScreenshot())end
  if pop==target and not capframe then capframe=frame;caphours=hours;file('reached-cap.png',emu.takeScreenshot())end
  if capframe and hours>=caphours+3 and not openat then openat=frame+30 end
  if openat and frame>=openat+60 then
   local pos=0;for _ in pairs(poses)do pos=pos+1 end
   finish(not overflow and not unexpected and observedInitial==initial and pop==target and empty==1 and occupied==(target-2)//8 and steps==(target-initial)//8 and pos>=4 and requests==steps and forwards==steps)
  end
 end
 if frame>=limit then finish(false)end
end,emu.eventType.endFrame)
