import os
"""Mesen native-art coverage for all construction tools and large footprints."""
from pathlib import Path
import argparse,subprocess,sys,json
from PIL import Image
root=Path(__file__).resolve().parents[1]
TEST_STATE=Path(os.environ.get('SIM_TEST_STATE',str(root/'simraiser_v1_0_release/simraiser_v1_0_fillmore.mst')))
p=argparse.ArgumentParser();p.add_argument('prefix');p.add_argument('rom');a=p.parse_args()
def idx(x,y):return x//16*256+y//16*512+y%16*16+x%16
cases=[('tool'+str(t),t,None) for t in (0,1,3,4,5,6,7,8,9,10)]
cases += [('blocked'+str(c),3,c) for c in range(4)]
results=[]
for label,tool,blocked in cases:
 data={};town={5:3,7:3}.get(tool,0)
 def byte(addr,v):data[addr]=v
 def word(addr,v):byte(addr,v&255);byte(addr+1,v>>8)
 byte(0x7e0019,town+1);word(0x7f7bf9,town);word(0x7f7bfb,town*2)
 word(0x7f9f80,1);word(0x7f9f82,16);word(0x7f9f84,16 if tool!=8 else 18);word(0x7f9f86,tool)
 word(0x7e022e+town*2,3);byte(0x7f9192+town,1)
 for n,(x,y) in enumerate(((16,16),(17,16),(16,17),(17,17))):
  byte(0x7f2000+town*1024+idx(x,y),1 if blocked==n else 8);byte(0x7fd000+town*1024+idx(x,y),8)
 if tool==8:byte(0x7f2000+idx(16,18),0x3a);byte(0x7f919e,1)
 name=a.prefix+'_'+label;fixture=root/'tools'/(name+'.fixture');fixture.write_text(''.join(f'{k:06X} {v:02X}\n' for k,v in data.items()))
 subprocess.run([sys.executable,str(root/'tools/run_probe.py'),name,'--rom',a.rom,'--resume',str(root/str(TEST_STATE)),'--fixture',str(fixture),'--frames','180'],check=True,stdout=subprocess.DEVNULL)
 folder=root/'playtest'/name;ram=(folder/'wram.bin').read_bytes();cache=(folder/'sram.bin').read_bytes();size=2 if tool in range(3,8) else 1
 assert int.from_bytes(cache[0x4c06:0x4c08],'little')==size,(name,'wrong size')
 assert int.from_bytes(cache[0x4c08:0x4c0a],'little')==(blocked is None),(name,'wrong validity')
 assert int.from_bytes(cache[0x4c02:0x4c04],'little')==4,(name,'preview not uploaded')
 im=Image.open(folder/'final.png').convert('RGB');x=int.from_bytes(ram[0x19f82:0x19f84],'little')*16-int.from_bytes(ram[0x22:0x24],'little');y=int.from_bytes(ram[0x19f84:0x19f86],'little')*16-int.from_bytes(ram[0x24:0x26],'little')
 pixels=list(im.crop((x,y,x+16*size,y+16*size)).getdata());tone=lambda c:c[1]>c[0]*1.5 and c[1]>c[2]*1.5 if blocked is None else c[0]>c[1]*1.5 and c[0]>c[2]*1.5
 count=sum(tone(c) for c in pixels);assert count>=40,(name,'missing tint',count)
 for address,value in data.items():
  if 0x7f2000<=address<0x7f3800:assert ram[address-0x7e0000]==value,(name,'preview changed semantic cell')
 results.append(dict(case=name,tool=tool,size=size,valid=blocked is None,tinted_pixels=count));print('PASS',name,flush=True)
(root/'playtest'/(a.prefix+'_assertions.json')).write_text(json.dumps(results,indent=2))
