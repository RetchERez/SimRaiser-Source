-- Static native enemy vectors and native Angel movement/arrow updates.
-- Synthetic CPU/WRAM transactions only; each restores the complete snapshot.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function binary(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local log=assert(io.open(out..'/alignment.tsv','w'));log:write('case\tkind\tdx\tdy\tphase\tx\ty\tinput\tdistance\tarrow\tarrowvx\tarrowvy\tpass\n')
local cases={}
for _,v in ipairs({{24,24},{40,16},{16,40}})do for _,sx in ipairs({-1,1})do for _,sy in ipairs({-1,1})do
 cases[#cases+1]={kind='align',x=224,y=224,dx=v[1]*sx,dy=v[2]*sy}
end end end
for _,sx in ipairs({-1,1})do for _,sy in ipairs({-1,1})do cases[#cases+1]={kind='emergency',x=224,y=224,dx=8*sx,dy=8*sy}end end
for _,c in ipairs({{x=8,y=224,dx=24,dy=24},{x=488,y=224,dx=-24,dy=24},{x=224,y=8,dx=24,dy=24},{x=224,y=488,dx=24,dy=-24}})do c.kind='boundary';cases[#cases+1]=c end
local index,failed,frame,active,skip,saved=1,0,0,false,false,nil
local phase,consumed,good,seenArrow,ex,ey,firstDistance
local function launch()
 consumed=0;word(0x7e00a0,0x8000)
 emu.setState({['cpu.k']=0,['cpu.pc']=0x80fa,['cpu.ps']=4,['cpu.dbr']=1,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0x1234,['cpu.x']=0x0ae4,['cpu.y']=0})
end
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true;phase=0;good=true;seenArrow=false
 for a=0x7e0a00,0x7e1061 do b(a,0)end
 for a=0x7fa910,0x7fa92f do b(a,0)end
 for a=0x7f6be7,0x7f77e6 do b(a,0)end
 for a=0x7fa600,0x7fa8ff do b(a,0)end
 b(0x7e0018,0);b(0x7e0019,1);word(0x7f7bf9,0);word(0x7f7bfb,0);word(0x7f9f8c,0)
 word(0x7f9215,0);word(0x7f9750,0)
 word(0x7fa910,0x4149);word(0x7fa914,c.x);word(0x7fa916,c.y);word(0x7fa91a,0xffff)
 word(0x7e0aee,c.x);word(0x7e0af0,c.y);word(0x7e0af6,0)
 ex=c.x+c.dx;ey=c.y+c.dy;firstDistance=math.abs(c.dx)+math.abs(c.dy)
 word(0x7e0b3e,0x13);word(0x7e0b40,0);word(0x7e0b3a,ex);word(0x7e0b3c,ey)
 b(0x7e0286,2);b(0x7e0287,8);b(0x7e0b04,0);b(0x7e0b05,0);word(0x7f9f98,0)
 launch()
end,emu.callbackType.exec,0x1fb000)
emu.addMemoryCallback(function()if active then consumed=w(0x7e00a0)end end,emu.callbackType.exec,0x019beb)
emu.addMemoryCallback(function()
 if not active then return end
 local c=cases[index];local x,y=w(0x7e0aee),w(0x7e0af0)
 local distance=math.abs(ex-x)+math.abs(ey-y)
 local arrow=(w(0x7e0b1c)&0x7fff)~=0;seenArrow=seenArrow or arrow
 local passed=w(0x7e00a0)==0x8000
 if phase==0 then
  passed=passed and distance>=firstDistance
  if c.kind=='align' then
   local horizontal=(x-c.x)*c.dx<0 and (y-c.y)*c.dy>0
   local vertical=(y-c.y)*c.dy<0 and (x-c.x)*c.dx>0
   if math.abs(c.dx)>math.abs(c.dy)then passed=passed and horizontal
   elseif math.abs(c.dx)<math.abs(c.dy)then passed=passed and vertical
   else passed=passed and (horizontal or vertical)end
  elseif c.kind=='emergency'then passed=passed and (x-c.x)*c.dx<0 and (y-c.y)*c.dy<0
  elseif c.x<16 then passed=passed and x>=c.x and y<c.y
  elseif c.x>480 then passed=passed and x<=c.x and y<c.y
  elseif c.y<16 then passed=passed and y>=c.y and x<c.x
  else passed=passed and y<=c.y and x<c.x end
 end
 local avx,avy=w(0x7e0b24),w(0x7e0b26)
 if arrow and c.kind=='align'then
  local vx=avx>=32768 and avx-65536 or avx;local vy=avy>=32768 and avy-65536 or avy
  passed=passed and (math.abs(c.dx)>=math.abs(c.dy)and vx*c.dx>0 and vy==0 or math.abs(c.dx)<=math.abs(c.dy)and vy*c.dy>0 and vx==0)
 end
 good=good and passed
 log:write(string.format('%d\t%s\t%d\t%d\t%d\t%d\t%d\t%04X\t%d\t%d\t%04X\t%04X\t%s\n',index,c.kind,c.dx,c.dy,phase,x,y,consumed,distance,arrow and 1 or 0,avx,avy,tostring(passed)));log:flush()
 if c.kind=='align'and not arrow and phase<80 then phase=phase+1;launch();return end
 if c.kind=='align'and not seenArrow then good=false end
 if not good then failed=failed+1 end
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x0080fe)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=600 then log:close();binary('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\n',#cases,index-1,failed));binary('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
