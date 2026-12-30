import os
"""Mesen controller tests, with explicitly seeded terrain fixtures."""
from pathlib import Path
import argparse,csv,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('name');p.add_argument('rom');p.add_argument('state');a=p.parse_args()
results=[]
def idx(x,y):return x//16*256+y//16*512+y%16*16+x%16
def run(label,inputs,tool=0,terrain=None,frames=240):
    data={0x7e0282:0,0x7e0283:0,0x7f9f80:1,0x7f9f81:0,0x7f9f82:16,0x7f9f83:0,0x7f9f84:16,0x7f9f85:0,0x7f9f86:tool,0x7f9f87:0}
    for y in range(14,19):
        for x in range(14,19):data[0x7f2000+idx(x,y)]=8
    for (x,y),tile in (terrain or {}).items():data[0x7f2000+idx(x,y)]=tile
    fixture=ROOT/'tools'/(a.name+'_'+label+'.fixture')
    fixture.write_text(''.join(f'{address:06X} {value:02X}\n' for address,value in sorted(data.items())))
    name=a.name+'_'+label
    subprocess.run([sys.executable,str(ROOT/'tools/run_probe.py'),name,'--rom',a.rom,'--resume',a.state,'--fixture',str(fixture),'--frames',str(frames),'--inputs',inputs],check=True,stdout=subprocess.DEVNULL)
    folder=ROOT/'playtest'/name;ram=(folder/'wram.bin').read_bytes()
    assert ram[0x332]==0
    assert not list(csv.DictReader((folder/'costs.tsv').open(),delimiter='\t'))
    results.append({'case':name,'center_tile':ram[0x12000+idx(16,16)],'tool':ram[0x19f86],'active':ram[0x19f80],'feedback':ram[0x19f90]})
    return ram
ports=json.loads((Path(os.environ['SIM_ROAD_PORTS'])).read_text())
for mask in range(16):
    terrain={(16+dx,16+dy):0xd0 for dx,dy,bit in ((0,-1,1),(1,0,2),(0,1,4),(-1,0,8)) if mask&bit}
    r=run(f'mask{mask:02}', '30:a',terrain=terrain)
    actual=ports[str(r[0x12000+idx(16,16)])]
    expected=10 if mask in (0,2,8) else 5 if mask in (1,4) else mask
    assert actual==expected,(mask,actual,expected)
    print('PASS native artwork ports',mask,actual,flush=True)
r=run('safe_keys','30:x,90:y,150:a,210:x,270:y,330:b,390:a',frames=450)
assert r[0x12000+idx(16,16)]==0xd0 and r[0x19f86]==0 and r[0x19f80]==0
assert r[0x19f8c]==1,'B must leave Build mode without opening the native menu'
for label,tile,feedback in (('forest',1,2),('temple',0xcb,8),('river',0x3a,11)):
    r=run(label,'30:x,90:y,150:a',terrain={(16,16):tile},frames=180)
    assert r[0x19f90]==feedback and r[0x19f86]==0 and r[0x12000+idx(16,16)]==tile,(label,r[0x19f90])
r=run('explicit_remove','30:a',tool=2,terrain={(16,16):0xd0},frames=120)
assert r[0x12000+idx(16,16)]==8 and r[0x19f86]==2
r=run('temple_join','30:a',terrain={(16,15):0xcb,(17,16):0xd0})
assert ports[str(r[0x12000+idx(16,16)])]==10,'Temple adjacency must not create a road spur'
r=run('house_join','30:a',terrain={(16,15):0xe0,(17,16):0xd0})
assert ports[str(r[0x12000+idx(16,16)])]==10,'House adjacency must not create a road spur'
(ROOT/'playtest'/(a.name+'_assertions.json')).write_text(json.dumps(results,indent=2))
print('PASS 23 road artwork, destination, controls and feedback cases')
