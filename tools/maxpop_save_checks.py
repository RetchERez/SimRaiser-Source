"""Native Save, cold Continue and actual town reentry at maximum population."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import argparse,hashlib,json,os,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from online_campaign_sram import classify
NAMES=('fillmore','bloodpool','kasandora','aitos','marahna','northwall')
p=argparse.ArgumentParser();p.add_argument('--rom',type=Path,required=True);p.add_argument('--prefix',required=True);p.add_argument('--growth-prefix',required=True);p.add_argument('--towns',type=int,nargs='+',default=list(range(6)));a=p.parse_args()
def run(town):
 n=NAMES[town];base=ROOT/'playtest'/(a.growth_prefix+'_'+n);name=a.prefix+'_'+n;report=json.loads((base/'run.json').read_text());assert report['passed'];cap=report['layout']['target_population']
 def cmd(script,suffix,*args):
  with(ROOT/'playtest'/(name+'_'+suffix+'_runner.txt')).open('w')as log:
   subprocess.run([sys.executable,'tools/'+script,name+'_'+suffix,'--rom',str(a.rom),*map(str,args)],cwd=ROOT,env={**os.environ,'SIM_HEALTH_SCRIPT':str(ROOT/'tools/maxpop_observe.lua')},check=True,stdout=log)
  return ROOT/'playtest'/(name+'_'+suffix)
 saved=cmd('native_save_runner.py','save','--resume',base/'state.mst','--sram',base/'sram.bin','--frames',2300,'--timeout',300,'--ai-scenarios')
 controller=json.loads((saved/'native-save-controller.json').read_text());sr=classify(saved/'sram.bin')
 assert controller['native_save_called']and sr['checksum_valid']and sr['towns'][town]['population']==cap
 cold=cmd('online_campaign_runner.py','cold','--sram',saved/'sram.bin','--profile','cold','--frames',1800)
 entry=cmd('online_campaign_runner.py','entry','--sram',saved/'sram.bin','--resume',cold/'state.mst','--profile','world','--town',town+1,'--enter','observe','--frames',3000)
 ack=cmd('maxpop_ack_runner.py','ack','--sram',saved/'sram.bin','--resume',entry/'state.mst','--frames',1800,'--ai-scenarios')
 r=(ack/'wram.bin').read_bytes();original=(base/'wram.bin').read_bytes();offset=0x16be7+town*512
 # Native render animation bytes may advance. Compare coordinates, class/tier,
 # vacancy and all exact road edit bits independently of that native VM state.
 def records(data):return[(data[offset+n*4],data[offset+n*4+1],data[offset+n*4+2]&0xbf)for n in range(128)]
 checks={'native_save_written':controller['native_save_called'],'battery_checksum_valid':sr['checksum_valid'],'saved_population':sr['towns'][town]['population']==cap,'cold_continue_executed':json.loads((cold/'summary.json').read_text())['native_continue_calls']==1,
 'actual_town_reentry':r[0x19]==town+1 and r[0x19f8c]==1,'population_still_at_cap':int.from_bytes(r[0x21c+town*2:0x21e+town*2],'little')==cap,'native_records_retained':records(r)==records(original),'vacancy_retained':r[0x1a600+town*128:0x1a680+town*128]==original[0x1a600+town*128:0x1a680+town*128],'roads_retained':r[0x1a000+town*256:0x1a100+town*256]==original[0x1a000+town*256:0x1a100+town*256]}
 result={'town':n,'passed':all(checks.values()),'checks':checks,'cap':cap,'rom_sha256':hashlib.sha256(a.rom.read_bytes()).hexdigest(),'native_sram_sha256':hashlib.sha256((saved/'sram.bin').read_bytes()).hexdigest()};print(n,result['passed'],checks,flush=True);return result
results=[]
with ThreadPoolExecutor(max_workers=2)as pool:
 for f in as_completed([pool.submit(run,t)for t in a.towns]):
  results.append(f.result());(ROOT/'playtest'/(a.prefix+'_report.json')).write_text(json.dumps({'passed':len(results)==len(a.towns)and all(r['passed']for r in results),'results':results,'method':__doc__},indent=2)+'\n')
assert all(r['passed']for r in results)
