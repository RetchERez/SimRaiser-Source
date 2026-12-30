"""Minimal solved-town credit exhaustion reproduction, actual placement and clocks."""
from pathlib import Path
import argparse,os,subprocess,sys,csv,json
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT
p=argparse.ArgumentParser();p.add_argument('prefix');p.add_argument('--credits',type=int,default=0);p.add_argument('--rom',type=Path,default=BASE/'candidate_v11qa02/simraiser_v11qa02.sfc');a=p.parse_args()
seed=ROOT/'playtest/v12_aitos_free_seed';ram=(seed/'wram.bin').read_bytes();town=3
assert int.from_bytes(ram[0x19f8c:0x19f8e],'little')==1,'Seed must be free SIM'
def idx(x,y):return(x&15)+(y&15)*16+(x&16)*16+(y&16)*32
# Find an empty cell beside an existing road, in the temple's component.
queue=[(int.from_bytes(ram[0x19f82:0x19f84],'little'),int.from_bytes(ram[0x19f84:0x19f86],'little'))];seen=set(queue);candidates=[]
while queue:
 x,y=queue.pop(0)
 for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
  xx,yy=x+dx,y+dy
  if not(0<=xx<32 and 0<=yy<32)or(xx,yy)in seen:continue
  t=ram[0x12000+town*1024+idx(xx,yy)]
  if t==8:candidates.append((xx,yy))
  elif 0xd0<=t<=0xda or t in (0xc2,0xc3,0xca,0xcb,0xe1,0xe2):seen.add((xx,yy));queue.append((xx,yy))
assert candidates,'No connected grass candidate';x,y=candidates[0];data={}
def word(addr,v):data[addr]=v&255;data[addr+1]=v>>8
for addr,v in [(0x7f9f80,1),(0x7f9f82,x),(0x7f9f84,y),(0x7f9f86,1),(0x7f9f8e,0),(0x7f9f90,0),(0x7f9f92,0),(0x7f9efa+town*2,a.credits),(0x7f7cef+town*2,0)]:word(addr,v)
fixture=ROOT/'tools'/(a.prefix+'.fixture');fixture.write_text(''.join(f'{k:06X} {v:02X}\n'for k,v in data.items()))
env={**os.environ,'SIM_HEALTH_SCRIPT':str(ROOT/'tools/maxpop_observe.lua')}
subprocess.run([sys.executable,'tools/test_health_runner.py',a.prefix,'--rom',str(a.rom),'--resume',str(seed/'state.mst'),'--sram',str(seed/'sram.bin'),'--fixture',str(fixture),'--frames','5400','--timeout','300','--inputs','90/30:a,180/20:b','--ai-scenarios'],cwd=ROOT,env=env,check=True,stdout=subprocess.DEVNULL)
rows=list(csv.DictReader((ROOT/'playtest'/a.prefix/'maxpop.tsv').open(),delimiter='\t'))
print(json.dumps({'cursor':[x,y],'initial_credits':a.credits,'first':rows[3],'last':rows[-1]},indent=2))
