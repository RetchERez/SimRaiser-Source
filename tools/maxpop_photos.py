"""Fresh native photos, move cursor off the temple using only D-pad input."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse,json,os,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];NAMES=('fillmore','bloodpool','kasandora','aitos','marahna','northwall')
p=argparse.ArgumentParser();p.add_argument('--rom',type=Path,required=True);a=p.parse_args()
def idx(x,y):return(x&15)+(y&15)*16+(x&16)*16+(y&16)*32
def word(r,o):return int.from_bytes(r[o:o+2],'little')
def run(case):
 town,n=case;base=ROOT/'playtest'/('v12_counter_reloaded_'+n);r=(base/'wram.bin').read_bytes();cx,cy=word(r,0x19f82),word(r,0x19f84);sx,sy=word(r,0x22),word(r,0x24)
 candidates=[(x,y)for y in range(32)for x in range(32)if r[0x12000+town*1024+idx(x,y)]==8 and 0<=x*16-sx<=240 and 48<=y*16-sy<=208]
 x,y=min(candidates,key=lambda p:abs(p[0]-cx)+abs(p[1]-cy));name='v12_max_photo_'+n
 subprocess.run([sys.executable,'tools/maxpop_photo_runner.py',name,'--rom',str(a.rom),'--resume',str(base/'state.mst'),'--sram',str(base/'sram.bin'),'--frames','360','--ai-scenarios'],cwd=ROOT,env={**os.environ,'MAX_PHOTO_X':str(x),'MAX_PHOTO_Y':str(y)},check=True,stdout=subprocess.DEVNULL)
 final=(ROOT/'playtest'/name/'wram.bin').read_bytes();ok=word(final,0x19f82)==x and word(final,0x19f84)==y and final[0x12000:0x13800]==r[0x12000:0x13800]and final[0x21c+town*2:0x21e+town*2]==r[0x21c+town*2:0x21e+town*2]
 print(n,ok,'cursor',x,y,flush=True);return {'town':n,'passed':ok,'cursor':[x,y]}
with ThreadPoolExecutor(max_workers=3)as pool:results=list(pool.map(run,enumerate(NAMES)))
(ROOT/'playtest/v12_max_photos_report.json').write_text(json.dumps({'passed':all(r['passed']for r in results),'results':results,'method':__doc__},indent=2)+'\n');assert all(r['passed']for r in results)
