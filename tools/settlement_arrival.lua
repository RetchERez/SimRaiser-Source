-- Isolated arrival transactions execute the product code and native census.
-- No route/animation claim: those are separate controller-driven tests.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local bases={698,674,708,570,410,490};local cases={}
local kinds={'accept','hold','no_souls','occupied','destroyed','wrong_map','action','picker','effect','not_free','below_record','after_record','unaligned','over_cap','legacy_overcap','exact_cap'}
for town=0,5 do for _,size in ipairs({4,6,8})do for _,kind in ipairs(kinds)do for _,db in ipairs({0,1,0x7f})do cases[#cases+1]={town=town,size=size,kind=kind,db=db}end end end end
local index,frames,failed,active,skip,saved=1,0,0,false,false,nil
local log=assert(io.open(out..'/arrival.tsv','w'));log:write('case\ttown\tsize\tkind\tcarry\tpop\tsouls\toccupancy\tabi\tpass\n')
local expectedPop,expectedSouls,ptr,inputX,inputA,oldpop
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true
 word(0x7f7bf9,c.town);word(0x7f7bfb,c.town*2);word(0x7e0018,(c.town+1)*256)
 word(0x7f9f8c,1);word(0x7f9215,0);word(0x7f9750,0);word(0x7fa900,0x484f)
 for a=0x7f6be7,0x7f77e6 do b(a,0)end
 for a=0x7fa600,0x7fa8ff do b(a,0)end
 for a=0x7f2000,0x7f37ff do b(a,8)end
 for t=0,5 do word(0x7f6b18+t*2,1);word(0x7e021c+t*2,2);word(0x7f9f57+t*2,0);word(0x7f7cef+t*2,0);word(0x7f9efa+t*2,16)end
 ptr=0x6be7+c.town*512;inputX=ptr;inputA=0x1234
 word(0x7f0000+ptr,0x0f10);b(0x7f0002+ptr,0x80+(c.size==8 and 0x20 or c.size==6 and 0x10 or 0));b(0x7fa600+c.town*128,1)
 local kind=c.kind
 if kind=='hold'then word(0x7f7cef+c.town*2,1)
 elseif kind=='no_souls'then word(0x7f9efa+c.town*2,c.size-1)
 elseif kind=='occupied'then b(0x7fa600+c.town*128,0)
 elseif kind=='destroyed'then b(0x7f0002+ptr,0)
 elseif kind=='wrong_map'then b(0x7e0019,7)
 elseif kind=='action'then b(0x7e0018,1)
 elseif kind=='picker'then word(0x7f9215,1)
 elseif kind=='effect'then word(0x7f9750,1)
 elseif kind=='not_free'then word(0x7f9f8c,0)
 elseif kind=='below_record'then inputX=ptr-4
 elseif kind=='after_record'then inputX=ptr+512
 elseif kind=='unaligned'then inputX=ptr+1
 elseif kind=='over_cap'then word(0x7e021c+c.town*2,bases[c.town+1]-c.size+1)
 elseif kind=='legacy_overcap'then word(0x7e021c+c.town*2,bases[c.town+1]+20)
 elseif kind=='exact_cap'then word(0x7e021c+c.town*2,bases[c.town+1]-c.size)end
 oldpop=w(0x7e021c+c.town*2)
 local admit=kind=='accept'or kind=='exact_cap'
 expectedPop=admit and 2+c.size or oldpop
 expectedSouls=w(0x7f9efa+c.town*2)-(admit and c.size or 0)
 for dp=0,14,2 do word(0x7e0000+dp,0xa500+dp)end
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=0x21,['cpu.pc']=0x8800,['cpu.ps']=0x8c,['cpu.dbr']=c.db,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=inputA,['cpu.x']=inputX,['cpu.y']=0x5678})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()
 if not active then return end
 local c=cases[index];local s=emu.getState();local admit=c.kind=='accept'or c.kind=='exact_cap';local carry=s['cpu.ps']&1
 local abi=s['cpu.a']==inputA and s['cpu.x']==inputX and s['cpu.y']==0x5678 and s['cpu.dbr']==c.db and s['cpu.d']==0 and s['cpu.sp']==0x1e2 and(s['cpu.ps']&0xfe)==0x8c
 for dp=0,14,2 do if w(0x7e0000+dp)~=0xa500+dp then abi=false end end
 local pop=w(0x7e021c+c.town*2);local souls=w(0x7f9efa+c.town*2);local occ=r(0x7fa600+c.town*128)
 local expectedOcc=(admit or c.kind=='occupied')and 0 or 1
 local pass=carry==(admit and 1 or 0)and pop==expectedPop and souls==expectedSouls and occ==expectedOcc and abi
 if not pass then failed=failed+1 end
 log:write(string.format('%d\t%d\t%d\t%s\t%d\t%d\t%d\t%d\t%s\t%s\n',index,c.town,c.size,c.kind,carry,pop,souls,occ,tostring(abi),tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x1f8712)
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.clearCheats();emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frames=frames+1
 if index>#cases or frames>=3000 then log:close();file('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frames));file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
