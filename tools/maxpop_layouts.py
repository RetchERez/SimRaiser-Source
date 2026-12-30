"""Prepare disclosed dense layouts on native completed-town maps, retaining rivers.

Only existing structure footprints become grass. Original roads, bridges,
temple, mountains, rivers and other natural terrain remain. Extra homes use
existing grass beside the temple road component. Native census computes pop.
"""
from pathlib import Path
from collections import deque
import json,math,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from food_capacity import CEILINGS,BASELINES
from roads import TILES
NAMES=('fillmore','bloodpool','kasandora','aitos','marahna','northwall')
def idx(x,y):return(x&15)+(y&15)*16+(x&16)*16+(y&16)*32
def romword(rom,a):i=(a>>16)*0x8000+(a&65535)-0x8000;return int.from_bytes(rom[i:i+2],'little')

def prepare(town,vacant=12):
 n=NAMES[town];seed=ROOT/'playtest'/(f'v12_completed_t{town+1}_ack'if town in(0,5)else f'online_v12_max_seeds01_t{town+1}_free')
 r=(seed/'wram.bin').read_bytes();assert r[0x19]==town+1 and r[0x19f8c]==1
 rom=(ROOT/'recovery/clean_base.sfc').read_bytes();root=(romword(rom,0x03d2e2+town*2)*4+2,romword(rom,0x03d2ee+town*2)*4+2)
 original={(x,y):r[0x12000+town*1024+idx(x,y)]for y in range(32)for x in range(32)};tiles=original.copy()
 records=[tuple(r[0x16be7+town*512+i*4:0x16beb+town*512+i*4])for i in range(128)]
 bridges=[v for v in records if v[2]&0x8f==0x81];oldhomes=[];oldfood=[]
 for x,y,flags,action in records:
  if not flags&128:continue
  kind=flags&15
  if kind==0:oldhomes.append((x,y));size=1
  elif 2<=kind<=5:oldfood.append((x,y,flags));size=2
  else:continue
  for dy in range(size):
   for dx in range(size):
    p=x+dx,y+dy;assert p in tiles
    assert tiles[p]not in(0xc2,0xc3,0xca,0xcb,0x3a,0xa2,0x41,0xa9,0xe1,0xe2),(n,'protected footprint',p,hex(tiles[p]))
    tiles[p]=8
 def boost(flags):return 72 if flags&15 in(3,4)else 32 if flags&15==5 else 48 if flags&16 else 32
 typ=max((f for x,y,f in oldfood),key=boost)&~0x40
 needed=math.ceil((CEILINGS[town]-BASELINES[town])/boost(typ));foods=[]
 for x,y,f in sorted(oldfood,key=lambda v:((v[2]&~0x40)!=typ,(v[0]-root[0])**2+(v[1]-root[1])**2)):
  footprint={(x+dx,y+dy)for dx in(0,1)for dy in(0,1)}
  if all(tiles[p]==8 for p in footprint):
   foods.append((x,y,typ,0))
   for p in footprint:tiles[p]=0xef
  if len(foods)==needed:break
 assert len(foods)==needed,(n,'insufficient valid native food sites')
 def directions(p):return((p[0]+1,p[1]),(p[0]-1,p[1]),(p[0],p[1]+1),(p[0],p[1]-1))
 # Imported vanilla saves have no custom road layer. Rebuild a connected
 # network over grass, avoiding all original house sites and natural terrain.
 reserved=set(oldhomes);parents={root:None};q=deque([root])
 while q:
  p=q.popleft()
  for v in directions(p):
   if v in parents or v not in tiles or v in reserved:continue
   t=tiles[v];dx=v[0]-p[0];dy=v[1]-p[1]
   if t==8 or t in(0xc2,0xc3,0xca,0xcb)or 0xd0<=t<=0xda or t==0xe1 and dy or t==0xe2 and dx:
    if tiles[p]==0xe1 and dx or tiles[p]==0xe2 and dy:continue
    parents[v]=p;q.append(v)
 def distance(p):
  d=0
  while parents[p]is not None:d+=1;p=parents[p]
  return d
 for home in oldhomes:
  neighbors=[p for p in directions(home)if p in parents]
  if not neighbors:continue
  p=min(neighbors,key=distance)
  while parents[p]is not None:
   if tiles[p]==8:tiles[p]=0xd0
   p=parents[p]
 q=deque([root]);dist={root:0}
 while q:
  p=q.popleft()
  for v in directions(p):
   if v in dist or v not in tiles:continue
   tile=tiles[v];dx=v[0]-p[0];dy=v[1]-p[1]
   if tile in(0xc2,0xc3,0xca,0xcb)or 0xd0<=tile<=0xda or tile==0xe1 and dy!=0 or tile==0xe2 and dx!=0:
    # Restrict departing an existing bridge to its actual span too.
    if tiles[p]==0xe1 and dx or tiles[p]==0xe2 and dy:continue
    dist[v]=dist[p]+1;q.append(v)
 candidates=[p for p,t in tiles.items()if t==8 and any(v in dist for v in directions(p))]
 candidates.sort(key=lambda p:(p not in oldhomes,min(dist[v]for v in directions(p)if v in dist),p[1],p[0]))
 target=(CEILINGS[town]-2)//8;assert len(candidates)>=target+1,(n,'not enough connected house sites',len(candidates),target+1)
 homes=candidates[:target+1];homes.sort(key=lambda p:min(dist[v]for v in directions(p)if v in dist))
 # Include one extra empty home to prove admissions stop at the actual cap.
 occupied=target-vacant;assert occupied>=1
 new=[(x,y,0xa0,0)for x,y in homes]+foods+bridges;assert len(new)<=128
 data={}
 def word(a,v):data[a]=v&255;data[a+1]=v>>8
 for slot in range(128):
  for off,v in enumerate(new[slot]if slot<len(new)else(0,0,0,0)):data[0x7f6be7+town*512+slot*4+off]=v
  data[0x7fa600+town*128+slot]=int(occupied<=slot<len(homes))
 # Clear old structure visuals in semantic data, retain native natural terrain.
 for p,t in tiles.items():
  i=town*1024+idx(*p)
  if t==0xef:t=8
  data[0x7f2000+i]=t
  if 0xd0<=t<=0xda:data[0x7f3800+i]=r[0x13800+i]|1
  edit=1 if 0xd0<=t<=0xda else 2 if t==8 and original[p]!=8 else 0
  addr=0x7fa000+i//4;value=data.get(addr,r[0x1a000+i//4]);shift=(i%4)*2;data[addr]=(value&~(3<<shift))|(edit<<shift)
 # Records redraw their own footprints. Those cells have no grass/road override.
 for x,y,f,action in new:
  if f&15==1:continue
  size=1 if f&15==0 else 2
  for dx in range(size):
   for dy in range(size):
    i=town*1024+idx(x+dx,y+dy);addr=0x7fa000+i//4;data[addr]=data.get(addr,r[0x1a000+i//4])&~(3<<((i%4)*2))
 for addr,v in [(0x7f9f80,0),(0x7f9f8e,0),(0x7f9f90,0),(0x7f9f92,0),(0x7f9efa+town*2,0),(0x7f7cef+town*2,0)]:word(addr,v)
 # Match the installed road artwork table, including oriented bridge ends.
 for (x,y),t in tiles.items():
  if not 0xd0<=t<=0xda:continue
  bits=0
  for dx,dy,bit in((0,-1,1),(1,0,2),(0,1,4),(-1,0,8)):
   nt=tiles.get((x+dx,y+dy),-1)
   if 0xd0<=nt<=0xda or nt==0xe1 and dy or nt==0xe2 and dx:bits|=bit
  data[0x7f2000+town*1024+idx(x,y)]=TILES[bits]
 for a in range(0x7e0b30,0x7e103c,0x26):
  if 0x12<=r[a-0x7e0000+14]<=0x15:word(a+16,0x4000)
 dest=ROOT/'playtest'/f'maxpop_layout_v12_{n}';dest.mkdir(exist_ok=False)
 (dest/'initial.fixture').write_text(''.join(f'{a:06X} {v:02X}\n'for a,v in data.items()))
 report={'town':town,'name':n,'seed':str(seed),'target_population':CEILINGS[town],'initial_occupied_homes':occupied,'expected_initial_population':2+occupied*8,'vacant_to_cap':vacant,'extra_cap_guard_homes':1,'houses':len(homes),'food_buildings':len(foods),'food_flags':typ,'food_boost':boost(typ),'bridges':len(bridges),'active_records':len(new),'homes':homes,'foods':foods,'bridge_records':bridges,'method':__doc__,'setup_has_population_write':False,'initial_growth_credits':0}
 (dest/'layout.json').write_text(json.dumps(report,indent=2)+'\n');print(n,'homes',len(homes),'food',len(foods),'bridges',len(bridges),'total',len(new),'initial',report['expected_initial_population'],'target',CEILINGS[town],flush=True)
 return report
if __name__=='__main__':
 for town in range(6):prepare(town)
