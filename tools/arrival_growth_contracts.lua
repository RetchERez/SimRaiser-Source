-- Installed arrival transaction: peaceful growth still respects holds/food/UI/vacancy.
local out=assert(os.getenv('SIM_OUT'));local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local caps={922,890,906,754,538,650};local cases={}
for town=0,5 do for sealed=0,1 do for _,credits in ipairs({0,7,8})do for hold=0,1 do for food=0,1 do for vacant=0,1 do for free=0,1 do for modal=0,1 do
 cases[#cases+1]={town=town,sealed=sealed,credits=credits,hold=hold,food=food,vacant=vacant,free=free,modal=modal}
end end end end end end end end
local index,frame,failed,active,skip,saved=1,0,0,false,false,nil;local c,ptr,pop
local log=assert(io.open(out..'/arrival-gates.tsv','w'));log:write('case\ttown\tsealed\tcredits\thold\tfood\tvacant\tfree\tmodal\tadmitted\texpected\tpopulation\tpass\n')
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 if active or not cases[index]then return end
 c=cases[index];saved=emu.createSavestate();active=true;ptr=0x6be7+c.town*512;pop=caps[c.town+1]-8
 b(0x7e0018,0);b(0x7e0019,c.town+1);word(0x7f7bf9,c.town);word(0x7f7bfb,c.town*2);word(0x7f9f8c,c.free);word(0x7f9215,c.modal);word(0x7f9750,0)
 word(0x7f6b18+c.town*2,2) -- A real town census requires native Act I eligibility.
 word(0x7f7cef+c.town*2,c.hold);word(0x7f9efa+c.town*2,c.credits);word(0x7e021c+c.town*2,pop);word(0x7fa900,0x484f)
 for n=0,3 do word(0x7f95c8+c.town*8+n*2,c.sealed==1 and 0x8003 or 3)end
 local occupied=(caps[c.town+1]-2)//8-1
 for n=0,127 do
  local addr=0x7f0000+ptr+n*4
  b(addr,n%28+1);b(addr+1,n//28+10);b(addr+2,n<=occupied and 0xa0 or c.food==1 and n<=occupied+8 and 0x82 or 0);b(addr+3,0);b(0x7fa600+c.town*128+n,n==0 and c.vacant or 0)
 end
 -- The target's retained animation is not initialized in this isolated fixture.
 word(0x7f77ed,0)
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=0x21,['cpu.pc']=0x8800,['cpu.ps']=4,['cpu.dbr']=0x01,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0,['cpu.x']=ptr,['cpu.y']=0x2468})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 local s=emu.getState();local actual=(s['cpu.ps']&1)~=0;local expected=c.hold==0 and c.food==1 and c.vacant==1 and c.free==1 and c.modal==0 and(c.credits>=8 or c.sealed==1)
 local pass=actual==expected and w(0x7e021c+c.town*2)==pop+(expected and 8 or 0)and w(0x7f9efa+c.town*2)==(expected and math.max(0,c.credits-8)or c.credits)and r(0x7fa600+c.town*128)==(expected and 0 or c.vacant)
 if not pass then failed=failed+1 end
 log:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%s\t%s\t%d\t%s\n',index,c.town,c.sealed,c.credits,c.hold,c.food,c.vacant,c.free,c.modal,tostring(actual),tostring(expected),w(0x7e021c+c.town*2),tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x1f8712)
emu.clearCheats();local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=12000 then log:close();file('final.png',emu.takeScreenshot());file('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame));file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
