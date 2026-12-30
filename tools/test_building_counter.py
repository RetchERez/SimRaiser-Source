"""Actual HUD/controller tests for right-aligned 0..128 building counts."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse,hashlib,json,os,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--rom',type=Path,required=True);p.add_argument('--prefix',required=True);a=p.parse_args()
seed=ROOT/'playtest/settlement_towns_clean_starter_finalqa03_fillmore'
def run(case):
 count,remove=case;name=a.prefix+'_'+str(count)+('_remove'if remove else'');d={}
 def word(addr,v):d[addr]=v&255;d[addr+1]=v>>8
 for addr,v in [(0x7f9f80,1),(0x7f9f82,18),(0x7f9f84,14),(0x7f9f86,1),(0x7f9f8e,0),(0x7f9f90,0),(0x7f9f92,0),(0x7e022e,3)]:word(addr,v)
 for n in range(128):
  addr=0x7f6be7+n*4;d.update({addr:n%32,addr+1:n//32,addr+2:0x81 if n<count else 0,addr+3:0})
 i=256+14*16+2;d[0x7f2000+i]=8;d[0x7fd000+i]=8
 if remove:d.update({0x7f9f86:2,0x7f6be7:18,0x7f6be8:14,0x7f6be9:0x80,0x7fa600:1,0x7f2000+i:0xe0})
 fixture=ROOT/'tools'/(name+'.fixture');fixture.write_text(''.join(f'{k:06X} {v:02X}\n'for k,v in d.items()))
 env={**os.environ,'SIM_HEALTH_SCRIPT':str(ROOT/'tools/counter_observe.lua')}
 subprocess.run([sys.executable,'tools/test_health_runner.py',name,'--rom',str(a.rom),'--resume',str(seed/'state.mst'),'--sram',str(seed/'sram.bin'),'--frames','240','--fixture',str(fixture),'--inputs','90/40:a','--ai-scenarios'],cwd=ROOT,env=env,check=True,stdout=subprocess.DEVNULL)
 folder=ROOT/'playtest'/name;r=(folder/'wram.bin').read_bytes();before=(folder/'counter-before.txt').read_text();after=''.join(chr(r[n])for n in range(0x1b100,0x1b140,2));final=count-1 if remove else min(count+1,128)
 def fits(text,n):return text.endswith('BUILDINGS '+str(n)+'/128')and text.index('BUILDINGS ')==32-len('BUILDINGS '+str(n)+'/128')
 help='A CLEAR B BACK'if remove else'A PLACE B BACK'
 checks={'before_right_aligned':fits(before,count),'after_right_aligned':fits(after,final),'count_matches_active_records':sum(bool(r[0x16be9+n*4]&128)for n in range(128))==final,'no_overlap_with_help':before.startswith(help)and after.startswith(help),'old_label_erased':after.count('BUILDINGS')==1 and after[len(help):after.index('BUILDINGS')].strip()==''}
 result={'initial':count,'final':final,'before':before,'after':after,'passed':all(checks.values()),'checks':checks};print(count,'PASS'if result['passed']else'FAIL',repr(before),repr(after),flush=True);return result
with ThreadPoolExecutor(max_workers=3)as pool:results=list(pool.map(run,[(n,False)for n in(0,1,9,10,99,100,127,128)]+[(n,True)for n in(1,10,100)]))
report={'passed':all(r['passed']for r in results),'rom_sha256':hashlib.sha256(a.rom.read_bytes()).hexdigest(),'results':results,'method':__doc__}
(ROOT/'playtest'/(a.prefix+'_report.json')).write_text(json.dumps(report,indent=2)+'\n');raise SystemExit(0 if report['passed']else 1)
