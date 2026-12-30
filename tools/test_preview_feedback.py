import os
"""Red preview and A refusal explain the actual blocked footprint cell."""
from pathlib import Path
import argparse,json,subprocess,sys
root=Path(__file__).resolve().parents[1]
TEST_STATE=Path(os.environ.get('SIM_TEST_STATE',str(root/'simraiser_v1_0_release/simraiser_v1_0_fillmore.mst')))
p=argparse.ArgumentParser();p.add_argument('prefix');p.add_argument('rom');a=p.parse_args()
results=[]
for name,tile,wanted,tool in [('forest',1,'CLEAR TREES',3),('rock',0x61,'CLEAR TREES',3),('house',0xe0,'OCCUPIED',3),('river',0x3a,'BRIDGE',3),('temple',0xcb,'TEMPLE',3),('remove_grass',8,'NOTHING TO CLEAR',2),('remove_river',0x3a,'PROTECTED',2),('remove_bridge_h',0xe1,'PROTECTED',2),('remove_bridge_v',0xe2,'PROTECTED',2),('remove_temple',0xcb,'TEMPLE',2)]:
 data={0x7f9f80:1,0x7f9f81:0,0x7f9f82:16,0x7f9f83:0,0x7f9f84:16,0x7f9f85:0,0x7f9f86:tool,0x7f9f87:0,0x7f9f90:0,0x7f9f91:0,0x7f9f92:0,0x7f9f93:0}
 idx=lambda x,y:x//16*256+y//16*512+y%16*16+x%16
 for x,y in ((16,16),(17,16),(16,17),(17,17)):
  data[0x7f2000+idx(x,y)]=tile if (x,y)==((16,16) if tool==2 else (17,17)) else 8
  data[0x7fd000+idx(x,y)]=8
 fixture=root/'tools'/(a.prefix+'_'+name+'.fixture');fixture.write_text(''.join(f'{k:06X} {v:02X}\n' for k,v in data.items()))
 for phase,inputs in [('idle',''),('apply','30:a')]:
  run=a.prefix+'_'+name+'_'+phase
  subprocess.run([sys.executable,'tools/run_probe.py',run,'--rom',a.rom,'--resume',str(TEST_STATE),'--fixture',str(fixture),'--frames','90','--inputs',inputs],cwd=root,check=True,stdout=subprocess.DEVNULL)
  ram=(root/'playtest'/run/'wram.bin').read_bytes();hud=''.join(chr(ram[i]) for i in range(0x1b680,0x1b6c0,2))
  assert (wanted in hud if phase=='apply' else not hud.replace('\x00',' ').strip()),(name,phase,'Unclear or unsolicited blocked-cell feedback',hud)
  assert ram[0x12000+idx(*((16,16) if tool==2 else (17,17)))]==tile
  results.append(dict(case=run,hud=hud));print('PASS',run,hud.strip(),flush=True)
(root/'playtest'/(a.prefix+'_assertions.json')).write_text(json.dumps(results,indent=2))

