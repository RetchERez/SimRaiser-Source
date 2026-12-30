-- All-six town version of disclosed synthetic capacity fixture; no natural campaign claim.
-- Synthetic 110-record town and 850 native growth credits. Repeated ACTUAL
-- admission/census calls prove capacity, not earned scores or a natural layout.
-- Calls are made directly, bypassing the720-frame clock and periodic events.
local out=assert(os.getenv('SIM_OUT'))
local function r(a) return emu.read(a,emu.memType.snesDebug) end
local function w(a) return r(a)+256*r(a+1) end
local function b(a,v) emu.write(a,v&255,emu.memType.snesDebug) end
local function word(a,v) b(a,v); b(a+1,v>>8) end
local function binary(n,s) local f=assert(io.open(out..'/'..n,'wb')); f:write(s); f:close() end
local log=assert(io.open(out..'/growth-capacity.tsv','w')); log:write('town\ttick\tpopulation\tfood\tsouls\tempty\tpass\n')
local frame,tick,failed,initialized,active=0,0,0,false,false
local town,skip=0,false
local saved
local function launch()
 word(0x7e01e0,0x8711); b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=0x1f,['cpu.pc']=0xc400,['cpu.ps']=4,['cpu.dbr']=0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0,['cpu.x']=0,['cpu.y']=0})
end
emu.addMemoryCallback(function()
 if skip then skip=false; return end
 if initialized or town>5 then return end
 saved=emu.createSavestate()
 initialized=true; active=true
 word(0x7f7bf9,town); word(0x7f7bfb,town*2); word(0x7f6b18+town*2,2)
 for a=0x7f6be7,0x7f77e6 do b(a,0) end
 for a=0x7fa600,0x7fa8ff do b(a,0) end
 word(0x7fa900,0x484f)
 for n=0,109 do local a=0x7f6be7+town*512+n*4; b(a,n%16*2); b(a+1,math.floor(n/16)*2); word(a+2,n<88 and 0x80a0 or 0x8082); if n<88 then b(0x7fa600+town*128+n,1) end end
 word(0x7f7cef+town*2,0); word(0x7f9f57+town*2,0); word(0x7f9efa+town*2,850); word(0x7e021c+town*2,2); word(0x7f6b26+town*2,704)
 for a=0x7f90ff,0x7f914e do b(a,255) end
 for a=0x7f95c8,0x7f95f6,2 do word(a,0x8000) end
 launch()
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 tick=tick+1
 local empty=0; for n=0,87 do empty=empty+r(0x7fa600+town*128+n) end
 local admitted=math.min(tick,88)
 local pop,food,souls=w(0x7e021c+town*2),w(0x7f6b26+town*2),w(0x7f9efa+town*2)
 local pass=pop==2+admitted*8 and food==704 and souls==850-admitted*8 and empty==88-admitted
 if not pass then failed=failed+1 end
 log:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%s\n',town,tick,pop,food,souls,empty,tostring(pass))); log:flush()
 if tick<90 then launch() else active=false; assert(emu.loadSavestate(saved)); skip=true; town=town+1; tick=0; initialized=false end
end,emu.callbackType.exec,0x1f8712)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb')); local data=f:read('*a'); f:close(); local id
id=emu.addMemoryCallback(function() assert(emu.loadSavestate(data)); emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff) end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function() emu.setInput({},0) end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if town>5 or frame>=4000 then log:close(); binary('final.png',emu.takeScreenshot()); local s=string.format('cases=540\ncompleted=%d\nfailures=%d\nframes=%d\n',town*90+tick,failed,frame); binary('summary.txt',s); emu.log(s); binary('complete.txt',assert(os.getenv('SIM_NONCE'))); emu.stop(town>5 and failed==0 and 0 or 1) end
end,emu.eventType.endFrame)
