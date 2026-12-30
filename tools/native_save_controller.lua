-- Controller-only native Progress Log navigation; no CPU/RAM/save writes.
local observer=os.getenv('SIM_HEALTH_SCRIPT')
if observer and observer~=''then dofile(observer)end
local out=assert(os.getenv('SIM_OUT'));local frame=0;local stage='await_free';local due=30;local nav=1;local held=nil;local untilFrame=0;local saved=-1
local function r(a)return emu.read(a,emu.memType.snesDebug)end
local function w(a)return r(a)+r(a+1)*256 end
local log=assert(io.open(out..'/native-save-inputs.tsv','w'));log:write('frame\tstage\tbutton\tfree\tactive\tmask\tmap\n')
local plan={'down','down','down','down','down','right','b','b','b','b'}
local function pulse(key)
 held=key;untilFrame=frame+8
 log:write(string.format('%d\t%s\t%s\t%d\t%d\t%04X\t%d\n',frame,stage,key,w(0x7f9f8c),w(0x7f9f80),w(0xf4),r(0x19)));log:flush()
 return{[key]=true}
end
function nativeSaveInput(state)
 if held and frame<untilFrame then return{[held]=true}end;held=nil
 if frame<due then return{}end
 if stage=='await_free'then
  if r(0x18)~=0 or r(0x19)<1 or r(0x19)>6 or w(0x7f9f8c)~=1 or w(0x7f9215)~=0 or w(0x7f9750)~=0 then return{}end
  if w(0x7f9f80)~=0 then due=frame+60;return pulse('select')end
  if(w(0xf4)&0x8000)==0 then return{}end
  stage='await_menu';due=frame+150;return pulse('b')
 elseif stage=='await_menu'then
  if w(0x7f9f8c)==1 then
   if(w(0xf4)&0x8000)~=0 then due=frame+90;return pulse('b')end
   return{}
  end
  stage='progress_log';nav=1
 end
 if stage=='progress_log'then
  local key=plan[nav]
  if key then nav=nav+1;due=frame+(key=='b'and 330 or 60);return pulse(key)end
  stage='done'
 end
 return{}
end
emu.addMemoryCallback(function()if saved<0 then saved=frame end end,emu.callbackType.exec,0x03a656)
emu.addEventCallback(function()
 frame=frame+1
 local f=assert(io.open(out..'/native-save-controller.json','w'));f:write(string.format('{"frame":%d,"stage":"%s","native_save_frame":%d,"native_save_called":%s,"method":"Controller only; wait for native B mask, confirm native menu ownership, then five DOWN, RIGHT and B confirmations."}',frame,stage,saved,tostring(saved>=0)));f:close()
end,emu.eventType.endFrame)
