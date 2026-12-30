"""Mesen preview/controller regression for capacity and native bridge reasons.

The fixture supplies unlocks, terrain and record pressure; it is not a campaign
playthrough. The observer is read-only after the fixture is installed.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse,csv,hashlib,json,os,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--rom',required=True,type=Path);p.add_argument('--prefix',required=True)
a=p.parse_args()
STATE=ROOT/'playtest/settlement_towns_clean_starter_finalqa03_fillmore/state.mst'
SRAM=ROOT/'playtest/final_save_finalqa04_quickstart_write/sram.bin'
def idx(x,y):return x//16*256+y//16*512+y%16*16+x%16

def run(c):
 label,tool,count,x,y,reason=c;name=a.prefix+'_'+label;data={}
 def word(addr,v):data[addr]=v&255;data[addr+1]=v>>8
 for addr,v in [(0x7f9f80,1),(0x7f9f82,x),(0x7f9f84,y),(0x7f9f86,tool),(0x7f9f8e,0),(0x7f9f90,0),(0x7f9f92,0),(0x7e022e,3)]:word(addr,v)
 data[0x7f919e]=0 if label=='bridge_locked' else 1
 for slot in range(128):
  addr=0x7f6be7+slot*4;data[addr]=slot%32;data[addr+1]=slot//32;data[addr+2]=0x81 if slot<count else 0;data[addr+3]=0
 if tool==8:
  word(0x7f6800+(y//4)*16+(x//4)*2,0x100 if label=='bridge_duplicate' else 0)
 else:
  for dx,dy in [(0,0),(1,0),(0,1),(1,1)]:
   data[0x7f2000+idx(x+dx,y+dy)]=8;data[0x7fd000+idx(x+dx,y+dy)]=8
 fixture=ROOT/'tools'/(name+'.fixture');fixture.write_text(''.join(f'{addr:06X} {v:02X}\n'for addr,v in data.items()))
 env={**os.environ,'SIM_HEALTH_SCRIPT':str(ROOT/'tools/bug_report_placement_observer.lua')}
 subprocess.run([sys.executable,'tools/test_health_runner.py',name,'--rom',str(a.rom),'--resume',str(STATE),'--sram',str(SRAM),'--fixture',str(fixture),'--frames','240','--inputs','90/40:a','--ai-scenarios'],cwd=ROOT,env=env,check=True,stdout=subprocess.DEVNULL)
 folder=ROOT/'playtest'/name;r=(folder/'wram.bin').read_bytes();rows=list(csv.DictReader((folder/'placement.tsv').open(),delimiter='\t'));before=next(t for t in rows if t['frame']=='60')
 bottom=''.join(chr(r[i])for i in range(0x1b680,0x1b6c0,2)).replace('\0',' ').strip()
 feedback=int.from_bytes(r[0x19f90:0x19f92],'little')
 final_count=sum(bool(r[0x16be9+slot*4]&128)for slot in range(128))
 writes=list(csv.DictReader((folder/'action-feedback.tsv').open(),delimiter='\t'))
 # First nonzero write after A precedes preview/context normalization.
 action=next((int(t['value'])for t in writes if int(t['value'])!=0),0)
 expected_text={6:'TOOL LOCKED',9:'NO BRIDGE CROSSING HERE',15:'TOWN BUILDING LIMIT REACHED',16:'MOVE ALONG RIVER TO CROSS',17:'BRIDGE ALREADY BUILT'}
 checks={'initial_record_count':int(before['records'])==count,'preview_valid':int(before['valid'])==int(reason==0),'preview_reason':int(before['reason'])==reason,'record_allocation':final_count==count+(reason==0 and tool in (1,3,4,5,6,7,8)),'raw_action_reason':action==reason if reason else action in (1,12),'action_reason':feedback==reason if reason else feedback in (0,1,12),'message':bottom==expected_text[reason] if reason else bottom=='','refusal_does_not_edit_model':not reason or (folder/'after-action-model.bin').read_bytes()==(folder/'before-action-model.bin').read_bytes()}
 result={'case':label,'initial_records':count,'tool':tool,'cursor':[x,y],'expected_reason':reason,'before':before,'raw_action_reason':action,'feedback':feedback,'bottom':bottom,'final_records':final_count,'checks':checks,'passed':all(checks.values()),'manifest':str(folder/'run.json')}
 print(label,'PASS'if result['passed']else'FAIL',feedback,bottom,flush=True);return result

cases=[]
for tool,label,x,y in [(1,'house',18,14),(6,'workshop',18,14),(8,'bridge',6,10)]:
 for count in (0,127,128):cases.append((f'{label}_{count}',tool,count,x,y,15 if count==128 else 0))
cases.extend([('bridge_off_center',8,0,5,10,16),('bridge_duplicate',8,0,6,10,17),('bridge_on_land',8,0,18,14,9)])
cases.extend([(label,tool,128,18,14,0)for tool,label in [(0,'road_full_town'),(9,'trees_full_town'),(10,'rocks_full_town')]])
with ThreadPoolExecutor(max_workers=3)as pool:results=list(pool.map(run,cases))
report={'rom_sha256':hashlib.sha256(a.rom.read_bytes()).hexdigest(),'method':__doc__,'results':results,'passed':all(r['passed']for r in results)}
(ROOT/'playtest'/(a.prefix+'_report.json')).write_text(json.dumps(report,indent=2)+'\n')
raise SystemExit(0 if report['passed']else 1)
