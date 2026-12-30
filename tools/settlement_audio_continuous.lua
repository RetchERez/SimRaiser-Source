-- Appended to the read-only natural controller. Only controller input changes.
local frames=0
local phase='build';local due=0;local nav=0;local heldButton=nil;local heldUntil=0
local readyFrame=-1;local groundFrame=-1;local uploadHits=0;local cues=0;local forwards=0
local trace=assert(io.open(out..'/continuous.tsv','w'));trace:write('frame\tphase\tmode\tmap\tpop\tseals\trequest\t0358\tPC\tX\tspcPC\t2140\t2141\t2142\t2143\n')
local navlog=assert(io.open(out..'/continuous-inputs.tsv','w'));navlog:write('frame\tphase\tbutton\tmode\tmap\tfree\n')
local writes=assert(io.open(out..'/sample-base-writes.tsv','w'));writes:write('frame\tphase\taddress\tvalue\tpre0358\tPC\tA\tX\tY\tP\tSP\tstack48\n')
local ports=assert(io.open(out..'/apu-writes.tsv','w'));ports:write('frame\taddress\tvalue\tPC\t0358\n')
local function file(name,data)local h=assert(io.open(out..'/'..name,'wb'));h:write(data);h:close()end
local function seals()local count=0;for i=0,3 do if(w(0x7f95c8+i*2)&0x8000)~=0 then count=count+1 end end;return count end
local function input(key,duration)
 heldButton=key;heldUntil=frames+(duration or 8)
 navlog:write(string.format('%d\t%s\t%s\t%d\t%d\t%d\n',frames,phase,key,r(0x7e0018),r(0x7e0019),w(0x7f9f8c)));navlog:flush()
 return{[key]=true}
end
local naturalInput=campaignInput
function campaignInput(state)
 if groundFrame>=0 or r(0x7e0018)~=0 then return{}end
 if heldButton and frames<heldUntil then return{[heldButton]=true}end
 heldButton=nil
 if phase=='build'then
  if r(0x7e0019)==1 and seals()==4 and w(0x7e021c)>=10 and w(0x7e0205)~=0 and job>#jobs and w(0x7f9f8c)==1 and w(0x7f9215)==0 and w(0x7f9750)==0 then
   phase='leave';readyFrame=frames;due=frames
  else return naturalInput(state)end
 end
 if phase=='leave'then
  if frames<due then return{}end
  if w(0x7f9f80)~=0 then due=frames+60;return input('select')end
  if(w(0x7e00f4)&0x8000)==0 then return{}end
  phase='open_menu';due=frames+90;return input('b')
 end
 if phase=='open_menu'then
  if frames<due then return{}end
  if w(0x7f9f8c)==1 then due=frames+90;return input('b')end
  phase='palace_menu';nav=1;due=frames
 end
 if phase=='palace_menu'then
  if r(0x7e0019)==7 then phase='palace_wait';due=frames+150;return{}end
  if frames<due then return{}end
  local plan={'up','right','b'};local key=plan[nav]
  if key then nav=nav+1;due=frames+90;return input(key)end
  return{}
 end
 if phase=='palace_wait'then
  if frames<due then return{}end
  phase='fight_menu';nav=1;due=frames
 end
 if phase=='fight_menu'then
  if frames<due then return{}end
  local plan={{'down',90},{'b',180},{'right',90},{'b',300}}
  local key=plan[nav]
  if key then nav=nav+1;due=frames+key[2];return input(key[1])end
  phase='fight_wait';due=frames
 end
 if phase=='fight_wait'and frames>=due then due=frames+300;return input('b')end
 return{}
end
for _,address in ipairs({0x000358,0x000359,0x7e0358,0x7e0359})do
 emu.addMemoryCallback(function(ad,value)
  local s=emu.getState();local stack={};for i=1,48 do stack[#stack+1]=string.format('%02X',r(0x7e0000+((s['cpu.sp']+i)&65535)))end
  writes:write(string.format('%d\t%s\t%06X\t%02X\t%04X\t%02X%04X\t%04X\t%04X\t%04X\t%02X\t%04X\t%s\n',frames,phase,ad,value,w(0x7e0358),s['cpu.k'],s['cpu.pc'],s['cpu.a'],s['cpu.x'],s['cpu.y'],s['cpu.ps'],s['cpu.sp'],table.concat(stack,' ')));writes:flush()
 end,emu.callbackType.write,address)
end
for address=0x2140,0x2143 do
 emu.addMemoryCallback(function(ad,value)
  local s=emu.getState();ports:write(string.format('%d\t%06X\t%02X\t%02X%04X\t%04X\n',frames,ad,value,s['cpu.k'],s['cpu.pc'],w(0x7e0358)));ports:flush()
  if ad==0x2142 and value==0x9c then forwards=forwards+1 end
 end,emu.callbackType.write,address)
end
emu.addMemoryCallback(function(ad,value)if value==0x9c then cues=cues+1 end end,emu.callbackType.write,0x00035a)
emu.addMemoryCallback(function()uploadHits=uploadHits+1 end,emu.callbackType.exec,0x029a03)
emu.addMemoryCallback(function()
 if r(0x7e0018)==1 and r(0x7e0019)==2 and groundFrame<0 then
  groundFrame=frames;continuousGround=frames;phase='action_ground'
 end
end,emu.callbackType.exec,0x009843)
local function inspect()
 local state=emu.getState();local keys={}
 for k,v in pairs(state)do if tostring(k):match('^cpu%.')or tostring(k):match('^spc%.')and not tostring(k):find('dsp')then keys[#keys+1]=k..'='..tostring(v)end end
 table.sort(keys);file('state-'..frames..'.txt',table.concat(keys,'\n'))
 local bytes={};for i=0,65535 do bytes[#bytes+1]=string.char(emu.read(i,emu.memType.spcRam))end
 file('aram-'..frames..'.bin',table.concat(bytes))
end
emu.addEventCallback(function()
 frames=frames+1
 if frames==1 or phase~='build'and frames%300==0 then inspect()end
 if frames%60==0 then
  local s=emu.getState();trace:write(string.format('%d\t%s\t%d\t%d\t%d\t%d\t%d\t%04X\t%02X%04X\t%04X\t%04X\t%02X\t%02X\t%02X\t%02X\n',frames,phase,r(0x7e0018),r(0x7e0019),w(0x7e021c),seals(),w(0x7e0205),w(0x7e0358),s['cpu.k'],s['cpu.pc'],s['cpu.x'],s['spc.pc'],r(0x2140),r(0x2141),r(0x2142),r(0x2143)));trace:flush()
  file('continuous.json',string.format('{"frame":%d,"phase":"%s","ready_frame":%d,"ground_frame":%d,"mode":%d,"map":%d,"population":%d,"seals":%d,"sample_base":%d,"cue_requests":%d,"apu_forwards":%d,"upload_wait_hits":%d,"one_process":true,"no_reload_after_initial_seed":true}',frames,phase,readyFrame,groundFrame,r(0x7e0018),r(0x7e0019),w(0x7e021c),seals(),w(0x7e0358),cues,forwards,uploadHits))
 end
 if groundFrame>=0 and frames==groundFrame+100 then file('action-ground.png',emu.takeScreenshot());inspect()end
end,emu.eventType.endFrame)
