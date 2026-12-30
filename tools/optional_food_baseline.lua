-- RED feature contracts plus native census controls. Isolated synthetic CPU/
-- WRAM fixtures; no ROM edits, gameplay claims, or settler animation waits.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local cases={}
for town=0,5 do
 for _,tier in ipairs({0,0x10,0x20})do
  for _,food in ipairs({0,32})do
   for _,kind in ipairs({'admission','ui'})do cases[#cases+1]={town=town,tier=tier,food=food,kind=kind}end
  end
  for _,empty in ipairs({0,1})do cases[#cases+1]={town=town,tier=tier,empty=empty,kind='census'}end
 end
 for _,bias in ipairs({0,2})do cases[#cases+1]={town=town,tier=0x20,bias=bias,kind='census'}end
 for _,spec in ipairs({{0x81,32},{0x82,32},{0x92,48},{0xc2,0},{0xd2,0},{0x83,72},{0xc3,0},{0x84,72},{0xc4,72},{0x85,32}})do
  cases[#cases+1]={town=town,flags=spec[1],support=spec[2],kind='support'}
 end
end
local log=assert(io.open(out..'/optional-food.tsv','w'))
log:write('case\tkind\ttown\ttier\tfood\tflags\tactual\texpected\tpass\n')
local frame,index,failed,active,skip,saved=0,1,0,false,false,nil
local function launch(addr)
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=addr>>16,['cpu.pc']=addr&65535,['cpu.ps']=4,['cpu.dbr']=0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0,['cpu.x']=0,['cpu.y']=0})
end
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true
 word(0x7f7bf9,c.town);word(0x7f7bfb,c.town*2)
 word(0x7f6b18+c.town*2,1);word(0x7e022e+c.town*2,1)
 for a=0x7f6be7,0x7f77e6 do b(a,0)end
 for a=0x7fa600,0x7fa8ff do b(a,0)end
 word(0x7fa900,0x484f)
 for a=0x7f95c8,0x7f95f6,2 do word(a,0x8000)end
 for a=0x7f2000,0x7f37ff do b(a,8)end
 word(0x7f7cef+c.town*2,0);word(0x7f9efa+c.town*2,1000)
 word(0x7f9f57+c.town*2,c.bias or 0)
 word(0x7e021c+c.town*2,2);word(0x7f6b26+c.town*2,c.food or 0)
 local rec=0x7f6be7+c.town*512
 if c.kind=='support'then
  b(rec,12);b(rec+1,12);b(rec+2,c.flags);b(rec+3,0x80)
 else
  b(rec,8);b(rec+1,8);b(rec+2,0x80|c.tier);b(rec+3,0x80)
  b(0x7fa600+c.town*128,c.kind=='census'and(c.empty or 0)or 1)
  if(c.food or 0)>0 then b(rec+4,12);b(rec+5,12);b(rec+6,0x82);b(rec+7,0x80)end
 end
 if c.kind=='admission'then launch(0x1fc400)
 elseif c.kind=='ui'then launch(0x1fc600)
 else launch(0x03c07e)end
end,emu.callbackType.exec,0x1fb000)
local function returned()
 if not active then return end
 local c=cases[index];local size=c.tier==0x20 and 8 or c.tier==0x10 and 6 or 4
 local actual,expected
 if c.kind=='admission'then
  actual=string.format('%d/%d',r(0x7fa600+c.town*128),w(0x7e021c+c.town*2))
  expected=string.format('0/%d',2+size)
 elseif c.kind=='ui'then actual=tostring(emu.getState()['cpu.a']);expected='14'
 elseif c.kind=='support'then actual=tostring(w(0x7f6b26+c.town*2));expected=tostring(c.support)
 else actual=tostring(w(0x7e021c+c.town*2));expected=tostring(2+((c.empty or 0)==0 and size or 0)-(c.bias or 0))end
 local pass=actual==expected;if not pass then failed=failed+1 end
 log:write(string.format('%d\t%s\t%d\t%d\t%d\t%02X\t%s\t%s\t%s\n',index,c.kind,c.town,c.tier or 0,c.food or 0,c.flags or 0,actual,expected,tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end
for _,pc in ipairs({0x1f8712,0x038712})do emu.addMemoryCallback(returned,emu.callbackType.exec,pc)end
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.clearCheats();emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=1600 then
  log:close();file('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame));file('complete.txt',assert(os.getenv('SIM_NONCE')))
  emu.stop(index>#cases and failed==0 and 0 or 1)
 end
end,emu.eventType.endFrame)
