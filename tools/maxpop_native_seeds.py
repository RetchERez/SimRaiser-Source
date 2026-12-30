"""Cold native completed-game save; real Observe entry into each town."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse,subprocess,sys,json
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--rom',type=Path,required=True);p.add_argument('--prefix',required=True);a=p.parse_args()
sram=ROOT/'playtest/online_saves_inventory/darrenstruthers/ActRaiser (USA).srm'
cold=ROOT/'playtest/online_v12_completed_cold/state.mst'
def run(town):
 name=a.prefix+'_t'+str(town)
 common=['--rom',str(a.rom),'--sram',str(sram),'--town',str(town)]
 with (ROOT/'playtest'/(name+'_runner.txt')).open('w')as log:
  subprocess.run([sys.executable,'tools/online_campaign_runner.py',name+'_entry',*common,'--resume',str(cold),'--profile','world','--enter','observe','--frames','3000'],cwd=ROOT,check=True,stdout=log)
  subprocess.run([sys.executable,'tools/online_campaign_runner.py',name+'_free',*common,'--resume',str(ROOT/'playtest'/(name+'_entry')/'state.mst'),'--profile','town-build','--frames','900'],cwd=ROOT,check=True,stdout=log)
 folder=ROOT/'playtest'/(name+'_free');r=(folder/'wram.bin').read_bytes();ok=r[0x19]==town and r[0x19f8c]==1
 print(town,'free native town',ok,flush=True);return {'town':town,'folder':str(folder),'passed':ok}
with ThreadPoolExecutor(max_workers=3)as pool:results=list(pool.map(run,range(1,7)))
(ROOT/'playtest'/(a.prefix+'_report.json')).write_text(json.dumps({'passed':all(r['passed']for r in results),'results':results,'method':__doc__},indent=2)+'\n')
assert all(r['passed']for r in results)
