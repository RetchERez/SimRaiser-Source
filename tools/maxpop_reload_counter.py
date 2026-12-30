"""Controller opens Build after native cap Save/Continue/reentry in all towns."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];NAMES=('fillmore','bloodpool','kasandora','aitos','marahna','northwall')
p=argparse.ArgumentParser();p.add_argument('--rom',type=Path,required=True);p.add_argument('--prefix',required=True);a=p.parse_args()
def run(town):
 n=NAMES[town];saved='online_v12_max_save01'if town<3 else'online_v12_max_save02';base=ROOT/'playtest'/(saved+'_'+n+'_ack');name=a.prefix+'_'+n
 subprocess.run([sys.executable,'tools/run_probe.py',name,'--rom',str(a.rom),'--resume',str(base/'state.mst'),'--sram',str(base/'sram.bin'),'--frames','180','--inputs','30/16:select'],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
 r=(ROOT/'playtest'/name/'wram.bin').read_bytes();count=sum(bool(r[0x16be9+town*512+s*4]&128)for s in range(128));row=''.join(chr(r[i])for i in range(0x1b100,0x1b140,2));text='BUILDINGS '+str(count)+'/128'
 result={'town':n,'records':count,'row':row,'passed':r[0x19]==town+1 and r[0x19f80]==1 and row.endswith(text)and row.index('BUILDINGS ')==32-len(text)};print(n,result,flush=True);return result
with ThreadPoolExecutor(max_workers=3)as pool:results=list(pool.map(run,range(6)))
(ROOT/'playtest'/(a.prefix+'_report.json')).write_text(json.dumps({'passed':all(r['passed']for r in results),'results':results,'method':__doc__},indent=2)+'\n');assert all(r['passed']for r in results)
