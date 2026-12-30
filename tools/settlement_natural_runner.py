"""Controller-only Fillmore growth/lairs with no food-placement jobs."""
from pathlib import Path
import os

ROOT=Path(__file__).resolve().parents[1]
source=(ROOT/'tools/ctest_natural_controller.lua').read_text()
start=source.index('-- Food production and vacant homes')
end=source.index('-- Connected roads reach',start)
source=source[:start]+'''-- No food jobs: houses flank the connected road at x14.
for y=18,26,2 do build(13,y,1);build(15,y,1)end
'''+source[end:]
source=source.replace("local held,pressFrames=nil,0", "local held,pressFrames=nil,0\nlocal tier2Job,tier3Job=false,false")
needle="local j=jobs[job];if not j then stage='waiting';return {}end"
assert needle in source
source=source.replace(needle,"""-- React to genuinely earned native civilization levels with new homes.
 if w(0x7e022e)==2 and not tier2Job then
  table.insert(jobs,job,{x=13,y=17,t=1});tier2Job=true;stage='move'
 elseif w(0x7e022e)>=3 and not tier3Job then
  table.insert(jobs,job,{x=15,y=17,t=1});tier3Job=true;stage='move'
 end
 """+needle)
# Native clocks, Angel, souls, actors and progression remain unmodified.
source+='''
local frames,peopleSeen,arrivalSounds,forwarded=0,0,0,0
local audio=assert(io.open(out..'/settlement-audio.tsv','w'))
audio:write('frame\\taddress\\tvalue\\tpopulation\\n')
for _,addr in ipairs({0x00035a,0x002142})do
 emu.addMemoryCallback(function(a,v)
  if v==0x9c then if a==0x00035a then arrivalSounds=arrivalSounds+1 else forwarded=forwarded+1 end end
  audio:write(string.format('%d\\t%06X\\t%02X\\t%d\\n',frames,a,v,w(0x7e021c)));audio:flush()
 end,emu.callbackType.write,addr)
end
emu.addEventCallback(function()
 frames=frames+1
 for a=0x7e0a00,0x7e0abe,0x26 do if w(a+14)==0 and(w(a+16)&0xc000)==0 and w(a+20)==0x5354 then peopleSeen=peopleSeen+1;break end end
 if frames==tonumber(os.getenv('SIM_FRAMES'))then
  local fields,houses,occupied=0,0,0
  for n=0,127 do local f=r(0x7f6be9+n*4);if(f&0x8f)==0x80 then houses=houses+1;if r(0x7fa600+n)==0 then occupied=occupied+1 end elseif(f&0x80)~=0 and(f&15)>=2 and(f&15)<=5 then fields=fields+1 end end
  local seals=0;for n=0,3 do if(w(0x7f95c8+n*2)&0x8000)~=0 then seals=seals+1 end end
  local h=assert(io.open(out..'/settlement-natural.json','w'));h:write(string.format('{"population":%d,"houses":%d,"occupied":%d,"food_structures":%d,"native_person_frames":%d,"cue_requests":%d,"apu_forwards":%d,"lairs_sealed":%d,"civilization":%d,"bridge":%d,"act2_request":%d}',w(0x7e021c),houses,occupied,fields,peopleSeen,arrivalSounds,forwarded,seals,w(0x7e022e),r(0x7f919e),w(0x7e0205)));h:close();audio:close()
 end
end,emu.eventType.endFrame)
'''
if os.environ.get('SIM_TRACE_SAMPLE_BASE')=='1':
    source+=(ROOT/'tools/settlement_sample_base.lua').read_text()
# A distinct generated script is copied into the fresh runtime for provenance.
generated=ROOT/'playtest/settlement_natural_controller_generated.lua'
generated.write_text(source)
p=ROOT/'tools/run_probe.py'
s=p.read_text()
s=s.replace("env['SIM_AI_SCRIPT']=(ROOT/'tools/ai_scenarios.lua').as_posix()", "env['SIM_AI_SCRIPT']=(ROOT/'playtest/settlement_natural_controller_generated.lua').as_posix()")
s=s.replace("shutil.copy2(script,out/'probe.lua')", "(out/'probe.lua').write_text(script.read_text().replace('emu.setInput(state,0)', 'if campaignInput then state=campaignInput(state) end; emu.setInput(state,0)'));shutil.copy2(ROOT/'playtest/settlement_natural_controller_generated.lua',out/'controller.lua')")
s=s.replace("'method':'Mesen headless controller-driven diagnostic; not a human manual playthrough'", "'method':'Controller-only Fillmore growth, roads, houses and lairs; no food jobs, memory/CPU writes or cheats after the disclosed seed'")
exec(compile(s,str(p),'exec'),{'__name__':'__main__','__file__':str(p)})
