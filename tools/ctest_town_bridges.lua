-- Isolated synthetic all-six bridge transactions. Direct original CPU calls; no campaign claim.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function binary(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local function idx(x,y)return(x&15)+(y&15)*16+((x&16)~=0 and 256 or 0)+((y&16)~=0 and 512 or 0)end
local cases={}
for town=0,5 do
 for _,tile in ipairs({0x3a,0xa2,0x41,0xa9})do
  for _,kind in ipairs({'place','locked','wrong_axis','duplicate'})do cases[#cases+1]={town=town,tile=tile,kind=kind}end
 end
 for _,tile in ipairs({0xe1,0xe2})do cases[#cases+1]={town=town,tile=tile,kind='protected'}end
 for _,tile in ipairs({0xe1,0xe2})do cases[#cases+1]={town=town,tile=tile,kind='existing_tile'}end
end
local log=assert(io.open(out..'/bridges.tsv','w'));log:write('case\ttown\tkind\triver\tx\ty\tfeedback\tmetadata\trecords\tsp\tpass\n')
local frame,index,failures,active,skip,saved=0,1,0,false,false,nil
local c,bit,meta,before
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 if active or not cases[index]then return end
 c=cases[index];saved=emu.createSavestate();active=true
 local vertical=c.tile==0x41 or c.tile==0xa9 or c.tile==0xe1
 c.x=vertical and(c.kind=='wrong_axis'and 9 or 10)or 10
 c.y=not vertical and(c.kind=='wrong_axis'and 9 or 10)or 10
 bit=vertical and 0x100 or 0x80
 meta=0x7f6800+c.town*128+(c.y>>2)*16+(c.x>>2)*2
 b(0x7e0019,c.town+1);word(0x7f7bf9,c.town);word(0x7f7bfb,c.town*2)
 for a=0x7f6be7,0x7f77e6 do b(a,0)end
 for a=0x7f6800,0x7f6aff do b(a,0)end
 for a=0x7f2000,0x7f37ff do b(a,8)end
 word(0x7f6b18+c.town*2,1);word(0x7f9f82,c.x);word(0x7f9f84,c.y);word(0x7f9f86,8);word(0x7f9f90,0);word(0x7e0282,100)
 b(0x7f919e+c.town,c.kind=='locked'and 0 or 1)
 b(0x7f2000+c.town*1024+idx(c.x,c.y),c.tile)
 if c.kind=='duplicate'then word(meta,bit)end
 if c.kind=='protected'then local a=0x7f6be7+c.town*512;b(a,c.x);b(a+1,c.y);word(a+2,vertical and 0x8091 or 0x8081);word(0x7f9f86,2)end
 before=w(meta)
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=0x1f,['cpu.pc']=c.kind=='protected'and 0xe800 or 0xe200,['cpu.ps']=4,['cpu.dbr']=0x7f,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0,['cpu.x']=0,['cpu.y']=0})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 local records=0
 for n=0,127 do local a=0x7f6be7+c.town*512+n*4;if(r(a+2)&0x8f)==0x81 then records=records+1 end end
 local feedback,actual,sp=w(0x7f9f90),w(meta),w(0x7e0282)
 local expectedFeedback=c.kind=='place'and 1 or c.kind=='locked'and 6 or c.kind=='protected'and 7 or c.kind=='wrong_axis'and 16 or 17
 local metadataPass=c.kind=='place'and(actual&0x180)==bit or c.kind~='place'and actual==before
 local pass=feedback==expectedFeedback and metadataPass and records==((c.kind=='place'or c.kind=='protected')and 1 or 0) and sp==100
 if not pass then failures=failures+1 end
 log:write(string.format('%d\t%d\t%s\t%02X\t%d\t%d\t%d\t%04X\t%d\t%d\t%s\n',index,c.town,c.kind,c.tile,c.x,c.y,feedback,actual,records,sp,tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x1f8712)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=2000 then log:close();binary('final.png',emu.takeScreenshot());local s=string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failures,frame);binary('summary.txt',s);emu.log(s);binary('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failures==0 and 0 or 1)end
end,emu.eventType.endFrame)
