-- Isolated CPU fixtures. Interrupts, CPU, stack, input/owner and scratch are
-- deliberately seeded. Not hardware-NMI overlap or natural play evidence.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function file(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local cases={}
for _,ps in ipairs({4,0x24,0x14,0x34,0xcd,0xed,0xdd,0xfd})do
 for _,sp in ipairs({0x1df,0x302,0x303,0x36d,0x400,0x57f,0x602,0x603})do
  for _,dp in ipairs({0,0x120})do cases[#cases+1]={kind='generic',ps=ps,sp=sp,dp=dp}end
 end
end
for _,ps in ipairs({4,0x24,0x14,0x34})do
 for _,sp in ipairs({0x1df,0x36d})do cases[#cases+1]={kind='preview',ps=ps,sp=sp,dp=0}end
end
for _,kind in ipairs({'input_safe','input_free','input_modal','input_picker','input_effect','input_uninitialized','cancel','modal_stale','two_nmi_modal'})do
 cases[#cases+1]={kind=kind,ps=4,sp=kind=='input_safe'or kind=='cancel'or kind=='modal_stale'and 0x1df or 0x36d,dp=0}
end
-- Avoid Lua boolean precedence in the three normal-stack fixture selections.
for _,c in ipairs(cases)do if c.kind=='input_safe'or c.kind=='cancel'or c.kind=='modal_stale'then c.sp=0x1df end end
local index,frame,failed,active,skip,saved=1,0,0,false,false,nil
local dpBefore={};local inputExpected=0
local twoStep=false;local firstLatch=false
local log=assert(io.open(out..'/guard.tsv','w'));log:write('case\tkind\tps\tsp\tdp\troute\tabi\tDP\tinput\tdefer\tbase\tpass\n')
local function finish(route)
 if not active then return end
 local c=cases[index];local s=emu.getState();local x=(c.ps&0x10)~=0 and 0x34 or 0x1234;local y=(c.ps&0x10)~=0 and 0x78 or 0x5678
 if c.kind=='two_nmi_modal'and not twoStep then
  firstLatch=w(0x7fae04)==(inputExpected|0x80)and w(0x7fae06)==0x4e49 and w(0x7e00a0)==0
  twoStep=true;c.sp=0x1df;word(0x7f9f8c,0)
  word(0x7e0000+c.sp+1,0xe07f);b(0x7e0000+c.sp+3,0x70)
  emu.setState({['cpu.k']=0x22,['cpu.pc']=0x8000,['cpu.ps']=4,['cpu.dbr']=0,['cpu.d']=0,['cpu.sp']=c.sp,['cpu.a']=0xa135,['cpu.x']=0x1234,['cpu.y']=0x5678})
  return
 end
 local fullABI=c.kind=='generic'or c.kind=='preview'or c.kind=='input_safe'or c.kind=='cancel'or c.kind=='modal_stale'
 local abi=s['cpu.x']==x and s['cpu.y']==y and s['cpu.d']==c.dp and s['cpu.dbr']==0 and s['cpu.sp']==c.sp+(route=='safe'and 0 or 3)
 if fullABI then abi=abi and s['cpu.a']==0xa135 and s['cpu.ps']==c.ps end
 local dp=true;for n=0,15 do if r(0x7e0000+c.dp+n)~=dpBefore[n]then dp=false end end
 local input=true;local defer=true;local base=w(0x7e0358)==0x795f
 if c.kind=='generic'then local borrowed=c.sp-3>=0x300 and c.sp-3<0x600;input=route==(borrowed and'return'or'safe')
 elseif c.kind=='input_free'then input=w(0x7e00a0)==0;defer=w(0x7fae04)==inputExpected and w(0x7fae06)==0x4e49
 elseif c.kind=='input_safe'then defer=w(0x7fae04)==0 and w(0x7fae06)==0
 elseif c.kind=='cancel'then defer=w(0x7fae04)==0 and w(0x7fae06)==0 and w(0x7fae02)==0
 elseif c.kind=='modal_stale'then input=w(0x7e00a0)==inputExpected;defer=w(0x7fae04)==0 and w(0x7fae06)==0
 elseif c.kind=='two_nmi_modal'then input=firstLatch and w(0x7e00a0)==inputExpected;defer=w(0x7fae04)==0 and w(0x7fae06)==0
 elseif c.kind:sub(1,6)=='input_'then input=w(0x7e00a0)==inputExpected;defer=w(0x7fae04)==0 and w(0x7fae06)==0 end
 local pass=abi and dp and input and defer and base;if not pass then failed=failed+1 end
 log:write(string.format('%d\t%s\t%02X\t%04X\t%04X\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n',index,c.kind,c.ps,c.sp,c.dp,route,tostring(abi),tostring(dp),tostring(input),tostring(defer),tostring(base),tostring(pass)));log:flush()
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true;twoStep=false;firstLatch=false;b(0x004200,0)
 local hex=assert(os.getenv('NMI_GUARD_HEX'));for n=1,#hex,2 do b(0x70e000+(n-1)//2,tonumber(hex:sub(n,n+1),16))end
 for n=0,15 do b(0x7e0000+c.dp+n,0xa0+n)end;dpBefore={};for n=0,15 do dpBefore[n]=r(0x7e0000+c.dp+n)end
 word(0x7e0358,0x795f);word(0x7e00f4,0xffff);word(0x7e0018,0x0100);word(0x7f9f8c,0);word(0x7f9215,0);word(0x7f9750,0);word(0x7f9f8a,0x5349)
 word(0x7fae04,0);word(0x7fae06,0);word(0x7fae02,0);word(0x7f9f80,0);word(0x7fae00,0)
 inputExpected=w(0x004218)
 if c.kind=='input_free'then word(0x7f9f8c,1)end
 if c.kind=='two_nmi_modal'then word(0x7f9f8c,1);word(0x7fae04,0x80);word(0x7fae06,0x4e49)end
 if c.kind=='input_picker'then word(0x7f9f8c,1);word(0x7f9215,1)end
 if c.kind=='input_effect'then word(0x7f9f8c,1);word(0x7f9750,1)end
 if c.kind=='input_uninitialized'then word(0x7f9f8c,1);word(0x7f9f8a,0)end
 if c.kind=='input_safe'or c.kind=='cancel'or c.kind=='modal_stale'then word(0x7fae04,0x80);word(0x7fae06,0x4e49);word(0x7fae02,0x9c)end
 if c.kind=='input_safe'then word(0x7e0018,0x0101)end -- action-mode early return after latch clear
 local addr=c.kind=='generic'and 0x70e000 or c.kind=='preview'and 0x1ff804 or c.kind=='cancel'and 0x219380 or 0x228000
 word(0x7e0000+c.sp+1,0xe07f);b(0x7e0000+c.sp+3,0x70)
 local x=(c.ps&0x10)~=0 and 0x34 or 0x1234;local y=(c.ps&0x10)~=0 and 0x78 or 0x5678
 emu.setState({['cpu.k']=addr>>16,['cpu.pc']=addr&65535,['cpu.ps']=c.ps,['cpu.dbr']=0,['cpu.d']=c.dp,['cpu.sp']=c.sp,['cpu.a']=0xa135,['cpu.x']=x,['cpu.y']=y})
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()finish('return')end,emu.callbackType.exec,0x70e080)
emu.addMemoryCallback(function()finish('safe')end,emu.callbackType.exec,0x70e040)
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.clearCheats();emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=3000 then log:close();file('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\nframes=%d\n',#cases,index-1,failed,frame));file('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
