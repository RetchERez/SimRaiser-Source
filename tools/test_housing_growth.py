import os
"""Actual controller placement and normal clock; no population/food/clock seeding.
Only monsters are suppressed to isolate admission from building destruction.
"""
from pathlib import Path
import argparse,csv,json,os,subprocess,sys
root=Path(__file__).resolve().parents[1]
TEST_STATE=Path(os.environ.get('SIM_TEST_STATE',str(root/'simraiser_v1_0_release/simraiser_v1_0_fillmore.mst')))
p=argparse.ArgumentParser();p.add_argument('prefix');p.add_argument('rom');a=p.parse_args()
env={**os.environ,'SIM_HEALTH_SCRIPT':str(root/'tools/population_isolated.lua')}
def run(suffix,state,frames,inputs):
 name=a.prefix+'_'+suffix
 subprocess.run([sys.executable,'tools/test_health_runner.py',name,'--rom',a.rom,'--resume',str(state),'--frames',str(frames),'--inputs',inputs,'--ai-scenarios','--intro-bot'],cwd=root,env=env,check=True,stdout=subprocess.DEVNULL)
 return root/'playtest'/name
# Leave a clear one-cell gap outside the native temple loop. This remains
# genuinely disconnected whether the initial loop is present or absent.
house=run('house',root/str(TEST_STATE),2400,'30:select,90:left,150:down,210:down,270:down,330:r,390:a')
rows=list(csv.DictReader((house/'population.tsv').open(),delimiter='\t'))
assert any(int(r['houses'])==1 and int(r['empty'])==1 for r in rows),'House not allocated empty'
assert all(int(r['population'])==2 for r in rows),'Disconnected house admitted without a road route'
assert sum(r['event']=='after_hourglass' for r in rows)>=2,'Normal clock did not cycle'
ram=(house/'wram.bin').read_bytes();hud=''.join(chr(ram[i]) for i in range(0x1b180,0x1b200,2))
assert not hud.replace('\x00',' ').strip(),('Former growth rows must stay clear',hud)
field=run('connected',house/'state.mst',3600,'30:up,90:l,150:a,240:up,300:a')
rows2=list(csv.DictReader((field/'population.tsv').open(),delimiter='\t'));transitions=[(int(r['frame']),int(r['population']),int(r['food']),int(r['empty'])) for r in rows2 if r['event']=='after_hourglass']
assert any(pop==6 and food==0 and empty==0 for frame,pop,food,empty in transitions),('Connected house did not populate without food',transitions)
ram=(field/'wram.bin').read_bytes();hud=''.join(chr(ram[i]) for i in range(0x1b1c0,0x1b200,2))
assert hud.replace('\x00',' ').strip()=='',('Growth status persists after all houses filled',hud)
# Compare the lower native house artwork after actual controller placement/admission.
house_ram=(house/'wram.bin').read_bytes()
for slot in range(128):
 o=0x16be7+slot*4
 if house_ram[o+2]&0x8f==0x80:
  x,y=house_ram[o:o+2];tile=(y&15)*128+(x&15)*4+(x&16)*128+(y&16)*256
  before=[int.from_bytes(house_ram[0x10000+tile+d:0x10002+tile+d],'little') for d in (64,66)]
  after=[int.from_bytes(ram[0x10000+tile+d:0x10002+tile+d],'little') for d in (64,66)]
  assert all(v&0x1c00==0x1400 for v in before) and before!=after,('Vacancy art did not repaint',before,after)
(root/'playtest'/(a.prefix+'_assertions.json')).write_text(json.dumps(dict(house_starts_empty=True,disconnected_stays_empty=True,food_optional=True,compact_hud=True,clock_seeded=False,food_seeded=False,population_seeded=False,monster_suppression_only=True,transitions=transitions),indent=2))
print('PASS empty placement, disconnected wait, connected food-free settlement and compact HUD')
