-- Independent worst-case search budget measurement; synthetic native fixture.
-- Product ROM is never modified. Calls the real hourglass entry once per case.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function ww(a,v)b(a,v);b(a+1,v>>8)end
local function idx(x,y)return(x&15)+(y&15)*16+(x&16)*16+(y&16)*32 end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local cases={0,1,16,64,128};local rows={};local index,frames,active,skip=1,0,false,false
local entry=tonumber(os.getenv('SETTLEMENT_BUDGET_ENTRY')or'1fc400',16)
local roadrows=tonumber(os.getenv('SETTLEMENT_BUDGET_ROAD_ROWS')or'27')
local roadstart=(28-roadrows)//2
local layout=os.getenv('SETTLEMENT_BUDGET_LAYOUT')or'disconnected'
local saved,start,entryFrame,attempts
local searches=0
local searchpc=os.getenv('SETTLEMENT_BUDGET_BFS')
if searchpc then emu.addMemoryCallback(function()if active then searches=searches+1 end end,emu.callbackType.exec,tonumber(searchpc,16))end
emu.addMemoryCallback(function()if active then attempts=attempts+1 end end,emu.callbackType.exec,0x208000)
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 if active or not cases[index]then return end
 saved=emu.createSavestate();active=true;attempts=0;searches=0
 ww(0x7f7bf9,0);ww(0x7f7bfb,0);b(0x7e0018,0);b(0x7e0019,1)
 ww(0x7f9f8c,1);ww(0x7f9215,0);ww(0x7f9750,0);ww(0x7fae00,0)
 ww(0x7fa900,0x484f);ww(0x7f7cef,0);ww(0x7f9efa,1000);ww(0x7f9f57,0)
 ww(0x7f6b18,1);ww(0x7e022e,1);ww(0x7e021c,2);ww(0x7f6b26,0)
 for a=0x7f6be7,0x7f77e6 do b(a,0)end
 for a=0x7fa600,0x7fa8ff do b(a,0)end
 -- A centered road rectangle; grass row27 isolates128 possible house cells.
 for y=0,31 do for x=0,31 do b(0x7f2000+idx(x,y),y>=roadstart and y<roadstart+roadrows and 0xd0 or 8)end end
 for dy=0,1 do for dx=0,1 do b(0x7f2000+idx(13+dx,13+dy),0xc2+dx+dy*8)end end
 for n=0,cases[index]-1 do
  local x,y=n%32,28+n//32;local a=0x7f6be7+n*4
  b(a,x);b(a+1,y);ww(a+2,0x8080);b(0x7fa600+n,1);b(0x7f2000+idx(x,y),0xe0)
 end
 if layout=='pool_busy'then
  for y=0,31 do for x=0,31 do b(0x7f2000+idx(x,y),0xd0)end end
  for dy=0,1 do for dx=0,1 do b(0x7f2000+idx(13+dx,13+dy),0xc2+dx+dy*8)end end
  for n=0,cases[index]-1 do
   local x,y=1+n%31,(n//31)*2;local a=0x7f6be7+n*4
   b(a,x);b(a+1,y);ww(a+2,0x8080);b(0x7fa600+n,1);b(0x7f2000+idx(x,y),0xe0)
  end
  for a=0x7e0a00,0x7e0abe,0x26 do ww(a+14,0x000c);ww(a+16,0x4000)end
 end
 for n=0,3 do ww(0x7f95c8+n*2,0x8000)end
 ww(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=entry>>16,['cpu.pc']=entry&65535,['cpu.ps']=4,['cpu.dbr']=0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0,['cpu.x']=0,['cpu.y']=0})
 start=emu.getState();entryFrame=frames
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 local s=emu.getState();local empties=0;for n=0,cases[index]-1 do empties=empties+r(0x7fa600+n)end
 rows[#rows+1]=string.format('{"layout":"%s","road_rows":%d,"entry":"%06X","houses":%d,"enqueue_attempts":%d,"target_bfs_count":%d,"cpu_cycle_count_delta":%d,"ppu_frame_count_delta":%d,"endframe_callbacks":%d,"start_scanline":%d,"end_scanline":%d,"population":%d,"souls":%d,"vacant_count":%d}',layout,roadrows,entry,cases[index],attempts,searches,s['cpu.cycleCount']-start['cpu.cycleCount'],s['ppu.frameCount']-start['ppu.frameCount'],frames-entryFrame,start['ppu.scanline'],s['ppu.scanline'],w(0x7e021c),w(0x7f9efa),empties)
 file('budget-progress.json','['..table.concat(rows,',\n')..']\n')
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x1f8712)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frames=frames+1
 if index>#cases or frames>=20000 then
  file('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,index>#cases and 0 or 1,frames))
  file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and 0 or 1)
 end
end,emu.eventType.endFrame)
