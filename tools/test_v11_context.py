"""Controller retries/recovery on the v1.1 building-limit and bridge messages."""
from pathlib import Path
import argparse,json,os,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--rom',type=Path,required=True);p.add_argument('--prefix',required=True);a=p.parse_args()
seed=ROOT/'playtest/settlement_towns_clean_starter_finalqa03_fillmore/state.mst'
sram=ROOT/'playtest/final_save_finalqa04_quickstart_write/sram.bin'
results=[]
def run(label,inputs,state=seed,fixture=None,frames=600):
 name=a.prefix+'_'+label
 cmd=[sys.executable,'tools/test_health_runner.py',name,'--rom',str(a.rom),'--resume',str(state),'--sram',str(sram),'--frames',str(frames),'--inputs',inputs,'--ai-scenarios']
 if fixture:cmd+=['--fixture',str(fixture)]
 subprocess.run(cmd,cwd=ROOT,env={**os.environ,'SIM_HEALTH_SCRIPT':str(ROOT/'tools/bug_report_placement_observer.lua')},check=True,stdout=subprocess.DEVNULL)
 d=ROOT/'playtest'/name;r=(d/'wram.bin').read_bytes();return d,r
def check(label,ok):results.append({'case':label,'passed':bool(ok)});print(label,ok,flush=True);assert ok,label
def word(r,n):return int.from_bytes(r[n:n+2],'little')

source=ROOT/'tools/v11_placement_final_house_128.fixture'
_,r=run('switch_to_road','90/30:a,180:l',fixture=source,frames=300)
check('valid road selection clears building-limit message',word(r,0x19f86)==0 and word(r,0x19f90)==0 and word(r,0x19f92)==0)

data={int(line.split()[0],16):int(line.split()[1],16)for line in source.read_text().splitlines()}
data.update({0x7f6be7:18,0x7f6be8:15,0x7f6be9:0x80,0x7f6bea:0,0x7fa600:1})
data.update({0x7f9f84:15,0x7f9f86:2})
idx=256+15*16+2;data[0x7f2000+idx]=0xe0
fixture=ROOT/'tools'/(a.prefix+'_recover.fixture');fixture.write_text(''.join(f'{addr:06X} {v:02X}\n'for addr,v in data.items()))
cleared,r=run('clear_vacant','90/40:a',fixture=fixture,frames=240)
check('controller clearing a vacant house frees a record',sum(bool(r[0x16be9+n*4]&128)for n in range(128))==127)
# Dense synthetic records can miss short D-pad pulses. Position only the
# cursor/tool for the second transaction; do not supply or free any record.
cursor=ROOT/'tools'/(a.prefix+'_cursor.fixture')
cursor.write_text('7F9F82 12\n7F9F83 00\n7F9F84 0E\n7F9F85 00\n7F9F86 01\n7F9F87 00\n7F9F90 00\n7F9F91 00\n7F9F92 00\n7F9F93 00\n')
_,r=run('recover','90/40:a',state=cleared/'state.mst',fixture=cursor,frames=240)
count=sum(bool(r[0x16be9+n*4]&128)for n in range(128))
check('clear vacant house then reuse freed slot',count==128 and r[0x16be7:0x16be9]==bytes([18,14]) and r[0x16be9]&0x8f==0x80 and r[0x1a600]==1 and word(r,0x19f90)==0)

state=ROOT/'playtest/v11_placement_final_bridge_0/state.mst'
_,r=run('existing_bridge','90/30:a',state=state,frames=240)
check('retry on actually built bridge reports existing bridge',word(r,0x19f90)==17 and sum(bool(r[0x16be9+n*4]&128)for n in range(128))==1)
report={'passed':all(t['passed']for t in results),'checks':results,'method':__doc__,'rom':str(a.rom)}
(ROOT/'playtest'/(a.prefix+'_report.json')).write_text(json.dumps(report,indent=2)+'\n')
