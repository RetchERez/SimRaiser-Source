-- Synthetic world-menu eligibility only; native menu/transition/load/controllers.
-- No CPU teleport, stage RAM edit, HP cheat, or stage-clear claim.
local out=assert(os.getenv('SIM_OUT'))
local town=assert(tonumber(os.getenv('CTEST_ACTION_TOWN')))
local act=assert(tonumber(os.getenv('CTEST_ACTION_ACT')))
local frame,ready,fixture=0,nil,false
local loadHits,groundHits,jumpHits,swordHits=0,0,0,0
local pauseSeen,resumeSeen=false,false
local startX,startY,rightX,leftX,minJumpY=nil,nil,nil,nil,nil
local function r(a) return emu.read(a,emu.memType.snesDebug) end
local function w(a) return r(a)+256*r(a+1) end
local function b(a,v) emu.write(a,v&255,emu.memType.snesDebug) end
local function word(a,v) b(a,v); b(a+1,v>>8) end
local function binary(n,s) local f=assert(io.open(out..'/'..n,'wb')); f:write(s); f:close() end
local log=assert(io.open(out..'/action.tsv','w'))
log:write('frame\tcontrol_frame\tmode\tmap\tplayerx\tplayery\thp\tpause\tinput\tmask\thandler\tanimation\tjump_entries\tsword_entries\n')
local events=assert(io.open(out..'/native-events.tsv','w')); events:write('frame\tpc\tx\tmode\tmap\n')
for _,pc in ipairs({0x01986a,0x0186a0,0x0186ef,0x018745,0x0092cb,0x008325,0x0290a0}) do
 emu.addMemoryCallback(function(address)
  events:write(string.format('%d\t%06X\t%04X\t%d\t%d\n',frame,address,emu.getState()['cpu.x'],r(0x7e0018),r(0x7e0019)));events:flush()
  if address==0x0092cb then loadHits=loadHits+1 end
 end,emu.callbackType.exec,pc)
end
emu.addMemoryCallback(function()
 if emu.getState()['cpu.x']~=0x08a0 then return end
 groundHits=groundHits+1
 if not ready and r(0x7e0018)==town+1 and (town~=3 or act~=2 or r(0x7e0332)==0) then ready=frame;startX=w(0x7e08a2);startY=w(0x7e08a4);binary('entry.png',emu.takeScreenshot()) end
end,emu.callbackType.exec,0x009843)
emu.addMemoryCallback(function() if ready and emu.getState()['cpu.x']==0x08a0 then jumpHits=jumpHits+1 end end,emu.callbackType.exec,0x0098d9)
emu.addMemoryCallback(function() if ready and emu.getState()['cpu.x']==0x08a0 then swordHits=swordHits+1 end end,emu.callbackType.exec,0x009a6e)
emu.clearCheats()
local f=assert(io.open(assert(os.getenv('SIM_RESUME')),'rb'));local data=f:read('*a');f:close();local id
id=emu.addMemoryCallback(function()assert(emu.loadSavestate(data));emu.removeMemoryCallback(id,emu.callbackType.exec,0x008000,0xffffff)end,emu.callbackType.exec,0x008000,0xffffff)
emu.addEventCallback(function()
 local input={}
 if ready then
  local t=frame-ready
  if t>=30 and t<(town==3 and act==2 and 38 or 70) then input.right=true end
  if t>=110 and t<118 then input.b=true end
  if t>=220 and t<228 then input.y=true end
  if t>=330 and t<338 or t>=440 and t<448 then input.start=true end
  if t>=550 and t<(town==3 and act==2 and 558 or 590) then input.left=true end
 else
  if frame>=30 and frame<38 then input.right=true end
  for _,first in ipairs({120,390,690,990,1290,1590,1890}) do if frame>=first and frame<first+8 then input.b=true end end
 end
 emu.setInput(input,0)
end,emu.eventType.inputPolled)
local done=false
emu.addEventCallback(function()
 frame=frame+1
 if frame==10 and not fixture then
  -- Explicit synthetic eligibility and selected-town focus. Native Fight router
  -- computes action-root fields itself after the later controller confirmation.
  word(0x7e0341,town+1); word(0x7e0291,16)
  word(0x7f6b18+town*2,act-1);word(0x7e0205+town*2,act==2 and 1 or 0)
  word(0x7e0300,w(0x01b73c+town*4)+128);word(0x7e0302,w(0x01b73e+town*4)+128)
  fixture=true
 end
 local t=ready and frame-ready or -1
 if ready then
  if t==75 then rightX=w(0x7e08a2) end
  if t>=110 and t<=180 then minJumpY=math.min(minJumpY or 65535,w(0x7e08a4)) end
  if t>=350 and t<=420 and r(0x7e0332)==1 then pauseSeen=true end
  if t>=460 and t<=520 and r(0x7e0332)==0 then resumeSeen=true end
  if t==595 then leftX=w(0x7e08a2) end
  if t==140 then binary('jump.png',emu.takeScreenshot()) end
  if t==230 then binary('sword.png',emu.takeScreenshot()) end
  if t==370 then binary('pause.png',emu.takeScreenshot()) end
  if t==480 then binary('resumed.png',emu.takeScreenshot()) end
 end
 if frame%5==0 then
  log:write(string.format('%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%04X\t%04X\t%04X\t%d\t%d\t%d\n',frame,t,r(0x7e0018),r(0x7e0019),w(0x7e08a2),w(0x7e08a4),r(0x7e001d),r(0x7e0332),w(0x7e00a0),w(0x7e00f4),w(0x7e08b2),w(0x7e08ba),jumpHits,swordHits));log:flush()
 end
 if not done and (t>=670 or frame>=3200) then
  done=true
  local movement=rightX and startX and rightX>startX and leftX and leftX<rightX
  local jump=jumpHits>0 and minJumpY and minJumpY<startY
  local sword=swordHits>0
  local pass=ready and loadHits>0 and movement and jump and sword and pauseSeen and resumeSeen
  local summary=string.format('town=%d\nact=%d\nframes=%d\nready_frame=%s\nnative_loads=%d\nstart_x=%s\nright_x=%s\nleft_x=%s\nstart_y=%s\nminimum_jump_y=%s\njump_entries=%d\nsword_entries=%d\npause_seen=%s\nresume_seen=%s\npass=%s\n',town,act,frame,tostring(ready),loadHits,tostring(startX),tostring(rightX),tostring(leftX),tostring(startY),tostring(minJumpY),jumpHits,swordHits,tostring(pauseSeen),tostring(resumeSeen),tostring(pass))
  binary('summary.txt',summary);binary('final.png',emu.takeScreenshot());log:close();events:close();binary('complete.txt',assert(os.getenv('SIM_NONCE')));emu.log(summary);emu.stop(pass and 0 or 1)
 end
end,emu.eventType.endFrame)
