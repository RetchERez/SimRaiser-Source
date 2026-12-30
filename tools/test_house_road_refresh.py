"""Real house placement/removal must preserve natural adjacent street artwork."""
from pathlib import Path
import subprocess,sys,json,os
root=Path(__file__).resolve().parents[1];prefix,rom=sys.argv[1:3]
def idx(x,y):return x//16*256+y//16*512+y%16*16+x%16
data={0x7f9f80:1,0x7f9f82:16,0x7f9f83:0,0x7f9f84:16,0x7f9f85:0,0x7f9f86:1,0x7f9f87:0}
for y in range(15,18):
 for x in range(15,18):data[0x7f2000+idx(x,y)]=8
data[0x7f2000+idx(15,16)]=0xd1;data[0x7f2000+idx(15,15)]=0xd1
state=Path(os.environ.get('SIM_TEST_STATE',str(root/'playtest/roadsctl2_entry/state.mst')))
results=[]
for label,expected in (('place',0xd1),('remove',0xd1)):
 fixture=root/'tools'/(prefix+'_'+label+'.fixture');fixture.write_text(''.join(f'{k:06X} {v:02X}\n' for k,v in data.items()))
 name=prefix+'_'+label
 subprocess.run([sys.executable,str(root/'tools/run_probe.py'),name,'--rom',rom,'--resume',str(state),'--fixture',str(fixture),'--frames','120','--inputs','30:a'],check=True,stdout=subprocess.DEVNULL)
 folder=root/'playtest'/name;ram=(folder/'wram.bin').read_bytes()
 actual=ram[0x12000+idx(15,16)];assert actual==expected,(label,hex(actual),hex(expected))
 assert ram[0x12000+idx(16,16)]==(0xe0 if label=='place' else 8)
 results.append({'case':name,'adjacent_road':actual,'expected':expected})
 state=folder/'state.mst';data={0x7f9f86:2,0x7f9f87:0}
(root/'playtest'/(prefix+'_assertions.json')).write_text(json.dumps(results,indent=2))
print('PASS native house placement/removal road redraw')
