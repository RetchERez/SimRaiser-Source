-- Controlled, disclosed fixtures exercise the real 65816 routine, never gameplay AI.
local out=assert(os.getenv('SIM_OUT'))
local log=assert(io.open(out..'/ai-scenarios.tsv','w'))
log:write('scenario\tcall\tinput\tvalid\tface\ttarget\treaction\tchase\trest\thomex\thomey\tpreserved\tway\tdwell\n')
local function r(a) return emu.read(a,emu.memType.snesDebug) end
local function w(a) return r(a)+256*r(a+1) end
local function b(a,v) emu.write(a,v&255,emu.memType.snesDebug) end
local function word(a,v) b(a,v); b(a+1,v>>8) end
local names={'patrol','patrol_cycle','recovery_cycle','alternating_fast','alternating_slow','far','reaction','leash','pursuit','occupied_priority','empty_priority','return_home','moving_leash','sight_edge','outside_sight','edge_patrol','northwall','modal','picker','effect'}
local index,count,started=1,0,false
local snapshot={}
local cpuBefore,dpBefore
local function capture(first,last) for a=first,last do snapshot[a]=r(a) end end
emu.addMemoryCallback(function()
 if index>#names then return end
 if not started and w(0x7f9f8c)~=1 then return end
 started=true; count=count+1
 snapshot={}; capture(0x7e0a00,0x7e1061); capture(0x7f6be7,0x7f77e6); capture(0x7fa600,0x7fa8ff)
 for _,a in ipairs({0x7f9f8c,0x7f9215,0x7f9750,0x7e00a0,0x7f7bf9,0x7f7bfb}) do capture(a,a+1) end
 if count>(names[index]=='recovery_cycle' and 360 or 180) then index=index+1; count=1 end
 if index>#names then log:close(); return end
 local name=names[index]
 if count==1 then for a=0x7fa910,0x7fa94f do b(a,0) end end
 word(0x7f7bf9,0); word(0x7f7bfb,0)
 word(0x7f9f8c,1); word(0x7f9215,0); word(0x7f9750,0)
 word(0x7e0aee,224); word(0x7e0af0,224); word(0x7e00a0,0)
 -- Empty all native structures, then explicitly add a house for two cases.
 for a=0x7f6be7,0x7f77e6 do b(a,0) end
 for a=0x7fa600,0x7fa8ff do b(a,0) end
 for a=0x7e0a00,0x7e103c,0x26 do
  if a~=0x7e0ae4 then word(a+14,0); word(a+16,0x4000) end
 end
 local function enemy(slot,x,y) word(slot+14,0x12); word(slot+16,0); word(slot+10,x); word(slot+12,y) end
 if name=='patrol_cycle' then
  local phase=math.floor((count-1)/30)%4
  local points={{272,224},{224,272},{176,224},{224,176}}
  word(0x7e0aee,points[phase+1][1]); word(0x7e0af0,points[phase+1][2])
 end
 if name=='recovery_cycle' then word(0x7e0aee,count<20 and 400 or 224); enemy(0x7e0b30,280,224) end
 if name=='alternating_fast' or name=='alternating_slow' then
  local swap=math.floor((count-1)/(name=='alternating_fast' and 24 or 48))%2==1
  enemy(0x7e0b30,swap and 280 or 264,224); enemy(0x7e0b56,swap and 264 or 280,224)
 end
 if name=='far' then enemy(0x7e0b30,400,400) end
 if name=='reaction' or name=='pursuit' then enemy(0x7e0b30,280,224) end
 if name=='leash' then word(0x7e0aee,350); enemy(0x7e0b30,400,224) end
 if name=='occupied_priority' or name=='empty_priority' then
  b(0x7f6be7,18); b(0x7f6be8,14); b(0x7f6be9,0x80)
  if name=='empty_priority' then b(0x7fa600,1) end
  enemy(0x7e0b30,192,224); enemy(0x7e0b56,280,232)
 end
 if name=='return_home' then word(0x7e0aee,400) end
 if name=='moving_leash' then enemy(0x7e0b30,count<=50 and 280 or 400,224) end
 if name=='sight_edge' then enemy(0x7e0b30,320,224) end
 if name=='outside_sight' then enemy(0x7e0b30,321,224) end
 if name=='edge_patrol' then b(0x7f6be7,31); b(0x7f6be8,31); b(0x7f6be9,0x80); word(0x7e0aee,504); word(0x7e0af0,504) end
 if name=='northwall' then word(0x7f7bf9,5); word(0x7f7bfb,10); word(0x7e0aee,160); word(0x7e0af0,352) end
 if name=='modal' then word(0x7f9f8c,0); word(0x7e00a0,0x1234) end
 if name=='picker' then word(0x7f9215,1); word(0x7e00a0,0x1234) end
 if name=='effect' then word(0x7f9750,1); word(0x7e00a0,0x1234) end
 cpuBefore=emu.getState(); dpBefore={}
 for a=0,15 do dpBefore[a]=r(0x7e0000+a) end
end,emu.callbackType.exec,0x1fb100)
emu.addMemoryCallback(function()
 if not started or index>#names then return end
 local after=emu.getState(); local preserved=1
 for _,key in ipairs({'cpu.a','cpu.x','cpu.y','cpu.sp','cpu.ps','cpu.d','cpu.dbr'}) do if cpuBefore[key]~=after[key] then preserved=0 end end
 for a=0,15 do if dpBefore[a]~=r(0x7e0000+a) then preserved=0 end end
 log:write(string.format('%s\t%d\t%04X\t%d\t%d\t%04X\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n',names[index],count,w(0x7e00a0),w(0x7f9f98),w(0x7f9f96),w(0x7fa91a),w(0x7fa91e),w(0x7fa920),w(0x7fa922),w(0x7fa914),w(0x7fa916),preserved,w(0x7fa924),w(0x7fa926)))
 log:flush()
 for a,v in pairs(snapshot) do b(a,v) end
end,emu.callbackType.exec,0x1fb104)

