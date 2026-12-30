-- Independent native-hourglass selection checks. CPU is launched once per
-- fixture; no product calls, branches, actor updates or waits are stubbed.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function ww(a,v)b(a,v);b(a+1,v>>8)end
local function idx(x,y)return(x&15)+(y&15)*16+(x&16)*16+(y&16)*32 end
local function linear(x,y)return y*32+x end
local function tile(x,y,v)b(0x7f2000+idx(x,y),v)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local cases={'later_connected','fork_horizontal','fork_vertical'}
local index,frames,active,skip,failed=1,0,false,false,0
local saved,attempts,searches,expectedSlot,expectedCount,expectedBadX,expectedBadY,goodX,goodY
local rows={}
emu.addMemoryCallback(function()if active then attempts=attempts+1 end end,emu.callbackType.exec,0x208000)
emu.addMemoryCallback(function()if active then searches=searches+1 end end,emu.callbackType.exec,0x208721)
local function house(n,x,y)
 local a=0x7f6be7+n*4;b(a,x);b(a+1,y);ww(a+2,0x8080);b(0x7fa600+n,1);tile(x,y,0xe0)
end
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true;attempts=0;searches=0
 ww(0x7f7bf9,0);ww(0x7f7bfb,0);b(0x7e0018,0);b(0x7e0019,1)
 ww(0x7f9f8c,1);ww(0x7f9215,0);ww(0x7f9750,0);ww(0x7fae00,0)
 ww(0x7fa900,0x484f);ww(0x7f7cef,0);ww(0x7f9efa,1000);ww(0x7f9f57,0)
 ww(0x7f6b18,1);ww(0x7e022e,1);ww(0x7e021c,2);ww(0x7f6b26,0)
 for a=0x7f6be7,0x7f77e6 do b(a,0)end
 for a=0x7fa600,0x7fa8ff do b(a,0)end
 for a=0x7f2000,0x7f23ff do b(a,8)end
 for dy=0,1 do for dx=0,1 do tile(13+dx,13+dy,0xc2+dx+dy*8)end end
 for a=0x7e0a00,0x7e0abe,0x26 do ww(a+16,0x8000)end
 for n=0,15 do house(n,n,30)end
 expectedBadX,expectedBadY=nil,nil
 if c=='later_connected'then
  tile(15,14,0xd0);tile(15,15,0xd0);house(16,16,15)
  expectedSlot=16;expectedCount=17;goodX,goodY=15,15
 else
  local horizontal=c=='fork_horizontal'
  tile(15,14,0xd0);tile(16,14,horizontal and 0xe2 or 0xe1);tile(17,14,0xd0)
  tile(14,15,0xd0);tile(14,16,horizontal and 0xe2 or 0xe1);tile(14,17,0xd0)
  if horizontal then house(16,14,18);house(17,18,14);expectedBadX,expectedBadY=14,17;goodX,goodY=17,14
  else house(16,18,14);house(17,14,18);expectedBadX,expectedBadY=17,14;goodX,goodY=14,17 end
  expectedSlot=17;expectedCount=18
 end
 for n=0,3 do ww(0x7f95c8+n*2,0x8000)end
 ww(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=0x1f,['cpu.pc']=0xc400,['cpu.ps']=4,['cpu.dbr']=0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0,['cpu.x']=0,['cpu.y']=0})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 local c=cases[index];local vacancies=0;for n=0,expectedCount-1 do vacancies=vacancies+r(0x7fa600+n)end
 local ptr=w(0x705806);local phase=w(0x705802)
 local bad=expectedBadX and r(0x7fa980+linear(expectedBadX,expectedBadY))or 0
 local good=r(0x7fa980+linear(goodX,goodY))
 local pass=ptr==0x6be7+expectedSlot*4 and phase==1 and attempts==expectedCount and searches==1 and vacancies==expectedCount and w(0x7e021c)==2 and w(0x7f9efa)==1000 and bad==0 and good~=0
 if not pass then failed=failed+1 end
 rows[#rows+1]=string.format('{"case":"%s","selected_house":"%04X","expected_slot":%d,"phase":%d,"enqueue_attempts":%d,"target_bfs_count":%d,"vacancies":%d,"population":%d,"souls":%d,"bad_branch_visited":%d,"good_branch_visited":%d,"passed":%s}',c,ptr,expectedSlot,phase,attempts,searches,vacancies,w(0x7e021c),w(0x7f9efa),bad,good,tostring(pass))
 file('selection.json','['..table.concat(rows,',\n')..']\n')
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x1f8712)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frames=frames+1
 if index>#cases or frames>=1000 then
  file('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frames))
  file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)
 end
end,emu.eventType.endFrame)
