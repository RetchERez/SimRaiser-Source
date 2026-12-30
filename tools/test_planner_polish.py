import os
"""Controller tests: held-A road painting and occupied-house demolition guard."""
from pathlib import Path
import argparse,json,subprocess,sys
p=argparse.ArgumentParser();p.add_argument('prefix');p.add_argument('rom');p.add_argument('--case',default='all');a=p.parse_args()
root=Path(__file__).resolve().parents[1]
TEST_STATE=Path(os.environ.get('SIM_TEST_STATE',str(root/'simraiser_v1_0_release/simraiser_v1_0_fillmore.mst')))
def idx(x,y):return x//16*256+y//16*512+y%16*16+x%16
def run(name,tool,inputs,frames,occupied=False):
 d={0x7f9f80:1,0x7f9f82:10,0x7f9f84:10,0x7f9f86:tool}
 for addr in tuple(d):d[addr+1]=0
 for addr in (0x7f9f8e,0x7f9f90,0x7f9f92):d[addr]=d[addr+1]=0
 for x in range(9,15):
  for y in range(9,13):d[0x7f2000+idx(x,y)]=8;d[0x7fd000+idx(x,y)]=8
 for n in range(128):d[0x7f6be9+n*4]=0
 if occupied:
  d.update({0x7f6be7:10,0x7f6be8:10,0x7f6be9:0x80,0x7f6bea:0,0x7fa600:0,0x7f2000+idx(10,10):0xe0})
 fixture=root/'tools'/(a.prefix+'_'+name+'.fixture');fixture.write_text(''.join(f'{k:06X} {v:02X}\n' for k,v in d.items()))
 out=a.prefix+'_'+name
 subprocess.run([sys.executable,'-B','tools/run_probe.py',out,'--rom',a.rom,'--resume',str(TEST_STATE),'--fixture',str(fixture),'--frames',str(frames),'--inputs',inputs],check=True,cwd=root,stdout=subprocess.DEVNULL)
 return (root/'playtest'/out/'wram.bin').read_bytes()
results=[]
if a.case in ('all','paint'):
 r=run('paint',0,'30/100:a,60:right,90:right',150)
 cells=[r[0x12000+idx(x,10)] for x in (10,11,12)]
 assert all(0xd0<=v<=0xda for v in cells),('Held A must paint every moved-to road cell',cells)
 results.append(dict(case='paint',cells=cells));print('PASS held-A road painting')
if a.case in ('all','tap'):
 r=run('tap',2,'30:a',90,True)
 assert r[0x16be9]&0x80, 'A tap must not demolish an occupied home'
 results.append(dict(case='tap'));print('PASS occupied-home tap protection')
if a.case in ('all','hold'):
 r=run('hold',2,'30/90:a',140,True)
 assert not r[0x16be9]&0x80, 'Holding A must demolish occupied home after brief hold'
 results.append(dict(case='hold'));print('PASS occupied-home held demolition')
if a.case in ('all','cancel'):
 r=run('cancel',2,'30/18:a,65/18:a',110,True)
 assert r[0x16be9]&0x80, 'Releasing A must cancel hold progress'
 results.append(dict(case='cancel'));print('PASS release cancels demolition hold')
if a.case in ('all','mode_cancel'):
 r=run('mode_cancel',2,'30/120:a,55:b,85:select',130,True)
 assert r[0x16be9]&0x80, 'Leaving and reentering Build must cancel occupied-home hold'
 results.append(dict(case='mode_cancel'));print('PASS mode exit cancels demolition hold')
if a.case in ('all','empty_clear'):
 r=run('empty_clear',2,'30:a',90)
 text=''.join(chr(r[i]) for i in range(0x1b680,0x1b6c0,2))
 assert 'NOTHING TO CLEAR' in text,('Empty ground needs a sensible clearing message',text)
 results.append(dict(case='empty_clear'));print('PASS empty ground says nothing to clear')
(root/'playtest'/(a.prefix+'_assertions.json')).write_text(json.dumps(results,indent=2))
