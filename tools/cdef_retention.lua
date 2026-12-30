-- Synthetic CPU/cache/native-OAM integration fixtures. No ROM writes.
-- Run actual finalize + preview VBlank dispatcher + DMA leaves; restore each
-- complete emulator snapshot. VBlank timing itself is tested elsewhere.
local out=assert(os.getenv('SIM_OUT'))
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+256*r(a+1)end
local function b(a,v)emu.write(a,v&255,emu.memType.snesDebug)end
local function word(a,v)b(a,v);b(a+1,v>>8)end
local function binary(n,s)local f=assert(io.open(out..'/'..n,'wb'));f:write(s);f:close()end
local function memory(mt)local a={};for i=0,emu.getMemorySize(mt)-1 do a[i]=emu.read(i,mt)end;return a end
local log=assert(io.open(out..'/retention.tsv','w'));log:write('case\tconflict\tinitialprogress\tphase\tblock\tpal\tprogress\towned\tstage\tready\tcompose\tdma\tpass\n')
local dlog=assert(io.open(out..'/dma.tsv','w'));dlog:write('case\tphase\tmode\tbbus\tvram\tcgram\tsource\tbytes\tpass\n')
local cases={};for _,kind in ipairs({'none','palette','block'})do for _,p in ipairs({1,2})do cases[#cases+1]={kind=kind,progress=p}end end
local index,failed,frame,active,skip,saved=1,0,0,false,false,nil
local phase,good,composes,dmas,baseV,baseC,baseO,usedPal,usedBlock,chosenBlock,chosenPal,writeVA,writeCA
local vram=assert(emu.memType.snesVideoRam);local cgram=assert(emu.memType.snesCgRam);local oam=assert(emu.memType.snesSpriteRam)
local function resourceOracle()
 local pals,blocks={},{}
 for i=0,w(0x7e0098)-1,4 do
  local attr=r(0x7e0383+i);pals[(attr>>1)&7]=true
  if (attr&1)~=0 then
   local tile=r(0x7e0382+i);local tx,ty=tile%16,tile//16
   for dy=0,1 do for dx=0,1 do
    -- Native16x16 sprite footprint occupies2x2tiles; cache blocks4x4tiles.
    blocks[(((ty+dy)%16)//4)*4+(((tx+dx)%16)//4)]=true
   end end
  end
 end
 return pals,blocks
end
local function blockIndex(tile)return ((tile&255)//64)*4+((tile%16)//4)end
local function freeAllocation()return not usedPal[w(0x704c10)]and not usedBlock[blockIndex(w(0x704c0e))]end
local function launch(pc)
 word(0x7e01e0,0x8711);b(0x7e01e2,0x1f)
 emu.setState({['cpu.k']=pc>>16,['cpu.pc']=pc&65535,['cpu.ps']=4,['cpu.dbr']=0,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0x1234,['cpu.x']=0,['cpu.y']=0})
end
local function record(pass)
 local c=cases[index]
 good=good and pass
 log:write(string.format('%d\t%s\t%d\t%d\t%04X\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%s\n',index,c.kind,c.progress,phase,w(0x704c0e),w(0x704c10),w(0x704c7c),w(0x704c0c),w(0x704c02),w(0x704c7e),composes,dmas,tostring(pass)));log:flush()
end
emu.addMemoryCallback(function()
 if skip then skip=false;return end
 local c=cases[index];if active or not c then return end
 saved=emu.createSavestate();active=true;phase=0;good=true;composes=0;dmas=0;writeVA=0;writeCA=0

 for i=0,543 do b(0x7e0380+i,0);emu.write(i,0,oam)end
 b(0x7e0380,64);b(0x7e0381,64);b(0x7e0382,0);b(0x7e0383,0x30)
 word(0x7e0098,c.kind=='none'and 4 or 8)
 if c.kind~='none'then
  b(0x7e0384,80);b(0x7e0385,80)
  b(0x7e0386,c.kind=='block'and 0xc4 or 0)
  b(0x7e0387,c.kind=='palette'and 0x38 or 0x31)
 end
 for i=0,543 do emu.write(i,r(0x7e0380+i),oam)end
 for a=0x704c00,0x704cff do b(a,0)end
 word(0x7fa97c,0x5052);word(0x704c02,3);word(0x704c06,1);word(0x704c08,1)
 word(0x704c0c,0);word(0x704c0e,0x1c4);word(0x704c10,4)
 word(0x704c72,0x1c4);word(0x704c74,4);word(0x704c76,0x2000);word(0x704c7a,1);word(0x704c7c,c.progress)
 word(0x704c80,6);word(0x704c82,7);word(0x7e0022,0);word(0x7e0024,0)
 b(0x7e0018,0);b(0x7e0019,1);word(0x7f9f80,1);word(0x7f9f8c,1);word(0x7f9215,0);word(0x7f9750,0)
 for i=0,511 do b(0x704f00+i,(i*37+11)&255);b(0x705200+i,0xa5)end
 baseV=memory(vram);baseC=memory(cgram);baseO=memory(oam)
 -- Legitimate pending backup: earlier rows belong to the retained block.
 for row=0,c.progress-1 do for i=0,127 do b(0x705200+row*128+i,baseV[0x4000+0x1c4*32+row*512+i])end end
 usedPal,usedBlock=resourceOracle()
 -- Execute an existing native STA$2100 as an explicit forced-blank fixture.
 -- Debug writes to PPU registers have no execution side effects in Mesen.
 emu.setState({['cpu.k']=0,['cpu.pc']=0x8256,['cpu.ps']=0x24,['cpu.dbr']=0,['cpu.d']=0,['cpu.sp']=0x1df,['cpu.a']=0x80,['cpu.x']=0,['cpu.y']=0})
end,emu.callbackType.exec,0x1fb000)
-- Decode the installed finalizer JSL, rather than a stale assembled offset.
local finalizer=nil
for addr=0x1f8f00,0x1f8f30 do
 if r(addr)==0x22 and r(addr+3)==0x1f then finalizer=r(addr+1)+r(addr+2)*256+0x1f0000 end
end
assert(finalizer and finalizer>=0x1f8000 and finalizer<0x1f8f00,'Missing installed preview finalizer')
emu.addMemoryCallback(function()if active and phase==0 then launch(finalizer)end end,emu.callbackType.exec,0x008259)
emu.addMemoryCallback(function()
 if active then composes=composes+1;good=good and freeAllocation()end
end,emu.callbackType.exec,0x1fbe0c)
emu.addMemoryCallback(function(address,value)
 if not active then return end
 if address==0x2116 then writeVA=(writeVA&0xff00)|value
 elseif address==0x2117 then writeVA=(writeVA&255)|(value<<8)
 elseif address==0x2121 then writeCA=value end
end,emu.callbackType.write,0x002116,0x002121)
emu.addMemoryCallback(function(_,value)
 if not active or value~=1 then return end
 dmas=dmas+1
 local mode,bbus=r(0x004300),r(0x004301);local va=writeVA;local ca=writeCA
 local source=w(0x004302)+65536*r(0x004304);local count=w(0x004305)
 local pass=freeAllocation()
 if bbus==0x18 or bbus==0x39 then
  local row=(va-(0x2000+chosenBlock*16))//256
  pass=pass and row>=0 and row<4 and va==0x2000+chosenBlock*16+row*256 and count==128
 elseif bbus==0x22 or bbus==0x3b then pass=pass and ca==128+chosenPal*16 and count==32
 elseif bbus==4 then pass=pass and composes>0 and count==16
 else pass=false end
 good=good and pass
 dlog:write(string.format('%d\t%d\t%02X\t%02X\t%04X\t%02X\t%06X\t%d\t%s\n',index,phase,mode,bbus,va,ca,source,count,tostring(pass)));dlog:flush()
end,emu.callbackType.write,0x00420b)
emu.addMemoryCallback(function()
 if not active then return end
 local c=cases[index]
 if phase==0 then
  chosenBlock=w(0x704c0e);chosenPal=w(0x704c10)
  local retained=c.kind=='none'
  local pass=freeAllocation()and w(0x704c7e)==1 and w(0x704c0c)==0 and dmas==0 and composes==0
  pass=pass and (retained and chosenBlock==0x1c4 and chosenPal==4 and w(0x704c7c)==c.progress or not retained and chosenBlock==0x1c0 and chosenPal==3 and w(0x704c7c)==0)
  record(pass);phase=1;launch(0x1ff804);return
 end
 if phase==1 then
  local expected=c.kind=='none'and c.progress+1 or 1
  local pass=w(0x704c7c)==expected and w(0x704c0c)==0 and composes==0
  -- A conflicting retained allocation must restart backup at new row0.
  if c.kind~='none'then for i=0,127 do pass=pass and r(0x705200+i)==baseV[0x4000+chosenBlock*32+i]end end
  for i,v in pairs(baseV)do pass=pass and emu.read(i,vram)==v end
  for i,v in pairs(baseC)do pass=pass and emu.read(i,cgram)==v end
  for i,v in pairs(baseO)do pass=pass and emu.read(i,oam)==v end
  record(pass)
 end
 if composes==0 and phase<12 then phase=phase+1;launch(0x1ff804);return end
 local debug={};for k,v in pairs(emu.getState())do if tostring(k):find('ppu')then debug[#debug+1]=tostring(k)..'='..tostring(v)end end
 local pass=composes==1 and w(0x704c0c)==1 and w(0x704c02)==4 and freeAllocation()
 for i,v in pairs(baseV)do
  local expected=v
  for row=0,3 do local first=0x4000+chosenBlock*32+row*512;if i>=first and i<first+128 then expected=r(0x704f00+row*128+i-first)end end
  if emu.read(i,vram)~=expected and #debug<140 then debug[#debug+1]=string.format('VRAMdiff %04X actual%02X expected%02X',i,emu.read(i,vram),expected)end
  pass=pass and emu.read(i,vram)==expected
 end
 for i,v in pairs(baseC)do
  local first=256+chosenPal*32;local expected=i>=first and i<first+32 and r(0x705620+i-first)or v
  pass=pass and emu.read(i,cgram)==expected
 end
 for i,v in pairs(baseO)do if i<496 or i>=512 and i<543 then pass=pass and emu.read(i,oam)==v end end
 pass=pass and emu.read(496,oam)==96 and emu.read(497,oam)==112 and emu.read(498,oam)==(chosenBlock&255)and emu.read(499,oam)==0x31+chosenPal*2
 record(pass)
 binary('case'..index..'-debug.txt',table.concat(debug,'\n'))
 if not good then failed=failed+1 end
 assert(emu.loadSavestate(saved));active=false;skip=true;index=index+1
end,emu.callbackType.exec,0x1f8712)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()emu.setInput({},0)end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if index>#cases or frame>=600 then log:close();dlog:close();binary('summary.txt',string.format('cases=%d\ncompleted=%d\nfailures=%d\n',#cases,index-1,failed));binary('complete.txt',assert(os.getenv('SIM_NONCE')));emu.stop(index>#cases and failed==0 and 0 or 1)end
end,emu.eventType.endFrame)
