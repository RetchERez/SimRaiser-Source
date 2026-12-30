local out=assert(os.getenv('SIM_OUT'))
local maximum=assert(tonumber(os.getenv('SIM_FRAMES')))
local frame=0
emu.clearCheats()
if os.getenv('SIM_ACTION_HP_CHEAT')=='1' then
    emu.addCheat(emu.cheatType.snesProActionReplay,'7E001D08')
end
local inputs={}
for first,duration,buttons in (os.getenv('SIM_INPUTS') or ''):gmatch('(%d+)([^:]*):([^,]+)') do
    local keys={}
    for key in buttons:gmatch('[^+]+') do keys[key]=true end
    inputs[#inputs+1]={first=tonumber(first),duration=tonumber(duration:match('/(%d+)')) or 8,keys=keys}
end
local function binary(name,data)
    local f=assert(io.open(out..'/'..name,'wb')); f:write(data); f:close()
end
local function r(a) return emu.read(a,emu.memType.snesDebug) end
local function w(a) return r(a)+256*r(a+1) end
local function cpustate(name)
 local f=assert(io.open(out..'/'..name,'w'))
 for k,v in pairs(emu.getState()) do
  if tostring(k):lower():find('cpu') then f:write(tostring(k)..'='..tostring(v)..'\n') end
 end
 f:close()
end
local corrupt=false
emu.addMemoryCallback(function(address,value)
 if frame>10 and value~=0 and not corrupt then corrupt=true; cpustate('mode-write.txt') end
end,emu.callbackType.write,0x7e0018)
local trace=assert(io.open(out..'/frames.tsv','w'))
local nmi=assert(io.open(out..'/nmi.tsv','w'))
nmi:write('frame\traw\tlast\tpending\tactive\tfree\n')
emu.addMemoryCallback(function()
    if frame<240 then nmi:write(string.format('%d\t%04X\t%04X\t%d\t%d\t%d\n',frame,w(0x004218),w(0x7f9f88),w(0x7f9f8e),w(0x7f9f80),w(0x7f9f8c))); nmi:flush() end
end,emu.callbackType.exec,0x1f9000)
if os.getenv('SIM_AI_SCENARIOS')=='1' then dofile(assert(os.getenv('SIM_AI_SCRIPT'))) end
local ext=assert(io.open(out..'/extensions.tsv','w'))
for _,pc in ipairs({0x03a83a,0x038000,0x1fd900,0x1fd9ee,0x1fda11,0x1fda14,0x1fd948,0x1fd98e,0x1fd99f}) do
 emu.addMemoryCallback(function(address) ext:write(string.format('%d\t%06X\t%04X\t%04X\t%04X\t%04X\n',frame,address,w(0x7027f0),w(0x7027f4),w(0x702022),w(0x7fa022))); ext:flush() end,emu.callbackType.exec,pc)
end
emu.addMemoryCallback(function()
 local state=emu.getState()
 ext:write(string.format('CMP frame%d A%04X sum%04X P%02X D%04X X%04X\n',frame,state['cpu.a'],w(0x7e0000),state['cpu.ps'],state['cpu.d'],state['cpu.x']));ext:flush()
end,emu.callbackType.exec,0x1fd976)
local checking=false
emu.addMemoryCallback(function() checking=true end,emu.callbackType.exec,0x1fd95a)
emu.addMemoryCallback(function() checking=false end,emu.callbackType.exec,0x1fd972)
emu.addMemoryCallback(function(address,value)
 if checking then local state=emu.getState(); if state['cpu.k']~=0x1f then ext:write(string.format('NATIVE WRITE frame%d K%02X PC%04X address%06X value%02X\n',frame,state['cpu.k'],state['cpu.pc'],address,value));ext:flush() end end
end,emu.callbackType.write,0x000000,0x000001)
local kills=0
emu.addMemoryCallback(function() kills=kills+1 end,emu.callbackType.exec,0x03bb04)
local costs=assert(io.open(out..'/costs.tsv','w'))
costs:write('frame\tbefore\tafter\tcost\n')
-- Observe the planner's real subtraction, separately from native kill/SP rewards.
for offset=0xf9800,0xff3ff do
    local signature={0x38,0xe5,0,0x8f,0x82,2,0x7e}
    local match=true
    for i,v in ipairs(signature) do
        if emu.read(offset+i-1,emu.memType.snesPrgRom)~=v then match=false; break end
    end
    if match then
        local before,amount
        local pc=0x1f8000+(offset%0x8000)+3
        emu.addMemoryCallback(function() before=w(0x7e0282); amount=w(0x7e0000) end,emu.callbackType.exec,pc)
        emu.addMemoryCallback(function() costs:write(string.format('%d\t%d\t%d\t%d\n',frame,before,w(0x7e0282),amount)); costs:flush() end,emu.callbackType.exec,pc+4)
    end
end
trace:write('frame\tmode\tmap\ttext\tpicker\teffect\tactive\tx\ty\ttool\tsp\tangelx\tangely\tnative_input\tmask\tpause\tenemies\tarrow\tplayerx\tplayery\thp\tangelhp\tkills\tcamerax\tcameray\tfree\tpopulation\tsupport\thourglass\n')
local function row()
    local enemies=0
    for slot=0x7e0a00,0x7e1062,0x26 do
        local cls=r(slot+14)
        if cls>=0x12 and cls<=0x15 and (w(slot+16)&0xc000)==0 then enemies=enemies+1 end
    end
    local values={frame,r(0x7e0018),r(0x7e0019),w(0x7e0201),w(0x7f9215),w(0x7f9750),w(0x7f9f80),w(0x7f9f82),w(0x7f9f84),w(0x7f9f86),w(0x7e0282),w(0x7e0aee),w(0x7e0af0),string.format('%04X',w(0x7e00a0)),string.format('%04X',w(0x7e00f4)),r(0x7e0332),enemies,w(0x7e0b1a),w(0x7e08a2),w(0x7e08a4),r(0x7e001d),r(0x7e0286),kills,w(0x7e0022),w(0x7e0024),w(0x7f9f8c),w(0x7e021c),w(0x7f6b26),w(0x7f91fe)}
    trace:write(table.concat(values,'\t')..'\n')
    trace:flush()
end
local resume=os.getenv('SIM_RESUME')
local fixture=os.getenv('SIM_FIXTURE')
local fixtureApplied=false
if resume and resume~='' then
    local f=assert(io.open(resume,'rb')); local data=f:read('*a'); f:close()
    local id
    id=emu.addMemoryCallback(function()
        assert(emu.loadSavestate(data)); emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)
    end,emu.callbackType.exec,0x008000,0xffffff)
end
local saved=false
local calls=assert(io.open(out..'/calls.tsv','w'))
calls:write('frame\tpc\n')
for _,pc in ipairs({0x0080f0,0x019288,0x01b282,0x019754}) do
    emu.addMemoryCallback(function(address)
        if frame<120 then calls:write(string.format('%d\t%06X\n',frame,address)); calls:flush() end
    end,emu.callbackType.exec,pc)
end
emu.addMemoryCallback(function()
    if frame>=maximum-1 and not saved then binary('state.mst',emu.createSavestate()); saved=true end
end,emu.callbackType.exec,0x02ac51)
emu.addEventCallback(function()
    local state={a=false,b=false,x=false,y=false,l=false,r=false,start=false,select=false,up=false,down=false,left=false,right=false}
    for _,segment in ipairs(inputs) do
        if frame>=segment.first and frame<segment.first+segment.duration then
            for button in pairs(segment.keys) do state[button]=true end
        end
    end
    if os.getenv('SIM_ACTION_BOT')=='1' and r(0x7e0018)>=1 and r(0x7e0018)<=7 then
        state.right=true
        local px,py=w(0x7e08a2),w(0x7e08a4)
        local danger=false
        for slot=0x7e0ae0,0x7e1a60,0x40 do
            if (w(slot)&0xc000)==0 and r(slot+42)>0 and math.abs(w(slot+2)-px)<80 and math.abs(w(slot+4)-py)<96 then danger=true end
        end
        state.y=danger and (frame%60>=12 and frame%60<20 or frame%60>=36 and frame%60<44)
        state.b=frame%60<8
        if px>=3900 then
            local bx=w(0x7e0ba2)
            state.right=bx-px>28; state.left=px-bx>28
            state.down=not state.right and not state.left
            state.b=false; state.y=frame%24<8
        end
    end
    if os.getenv('SIM_INTRO_BOT')=='1' and r(0x7e0018)==0 and r(0x7e0019)>=1 and r(0x7e0019)<=6 and w(0x7f9f8c)==0 then
        state.b=frame%180<8
    end
    emu.setInput(state,0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
    frame=frame+1
    if frame==10 and fixture and fixture~='' and not fixtureApplied then
        local f=assert(io.open(fixture,'r'))
        for line in f:lines() do
            local addr,value=line:match('^(%x+)%s+(%x+)')
            if addr then emu.write(tonumber(addr,16),tonumber(value,16),emu.memType.snesDebug) end
        end
        f:close(); fixtureApplied=true
    end
    if frame==maximum-1 and not saved then
        local id
        id=emu.addMemoryCallback(function()
            if not saved then binary('state.mst',emu.createSavestate()); saved=true end
            emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)
        end,emu.callbackType.exec,0x008000,0xffffff)
    end
    if frame%30==0 or frame<=5 then row() end
    if frame==120 or frame==300 or frame==6000 or frame==18000 or maximum<=3600 and frame%600==0 then binary('frame-'..frame..'.png',emu.takeScreenshot()) end
    if frame>=maximum then
        binary('final.png',emu.takeScreenshot()); cpustate('cpu-final.txt')
        local ram={}
        for a=0,0x1ffff do ram[#ram+1]=string.char(emu.read(a,emu.memType.snesWorkRam)) end
        binary('wram.bin',table.concat(ram))
        local sram={}
        local saveSize=2^emu.read(0x7fd8,emu.memType.snesPrgRom)*1024
        for a=0,saveSize-1 do sram[#sram+1]=string.char(emu.read(a,emu.memType.snesSaveRam)) end
        binary('sram.bin',table.concat(sram))
        row(); trace:close(); calls:close(); costs:close()
        if not saved then emu.log('ERROR: no final savestate'); emu.stop(1); return end
        binary('complete.txt',assert(os.getenv('SIM_NONCE')))
        emu.stop(0)
    end
end,emu.eventType.endFrame)
