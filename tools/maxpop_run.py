"""Actual Mesen growth from prepared dense native maps to each population cap."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import argparse,hashlib,json,os,shutil,subprocess,time,uuid
ROOT=Path(__file__).resolve().parents[1];NAMES=('fillmore','bloodpool','kasandora','aitos','marahna','northwall')
p=argparse.ArgumentParser();p.add_argument('--rom',required=True,type=Path);p.add_argument('--prefix',required=True);p.add_argument('--towns',type=int,nargs='+',default=list(range(6)));p.add_argument('--frames',type=int,default=60000);p.add_argument('--jobs',type=int,default=3);a=p.parse_args();a.rom=a.rom.resolve()
def run(town):
 name=a.prefix+'_'+NAMES[town];out=ROOT/'playtest'/name;out.mkdir(exist_ok=False)
 layoutdir=ROOT/'playtest'/('maxpop_layout_v12_'+NAMES[town]);layout=json.loads((layoutdir/'layout.json').read_text());seed=Path(layout['seed'])
 runtime=out/'runtime';runtime.mkdir();exe=runtime/'Mesen.exe';shutil.copyfile(ROOT/'tools/mesen/Mesen.exe',exe)
 (runtime/'settings.json').write_text(json.dumps({'Snes':{'Port1':{'Type':'SnesController'}},'Debug':{'ScriptWindow':{'AllowIoOsAccess':True,'ScriptTimeout':30}}}))
 (runtime/'Saves').mkdir();shutil.copyfile(seed/'sram.bin',runtime/'Saves'/(a.rom.stem+'.srm'))
 script=out/'growth.lua';shutil.copyfile(ROOT/'tools/maxpop_run.lua',script);nonce=str(uuid.uuid4());started=time.monotonic()
 env={**os.environ,'SIM_OUT':out.as_posix(),'SIM_RESUME':(seed/'state.mst').as_posix(),'SIM_NONCE':nonce,'SIM_FRAMES':str(a.frames),'MAX_TOWN':str(town),'MAX_TARGET':str(layout['target_population']),'MAX_INITIAL':str(layout['expected_initial_population']),'MAX_FIXTURE':(layoutdir/'initial.fixture').as_posix()}
 result=subprocess.run([str(exe),'--testRunner','--enableStdout','--timeout=900',str(a.rom),str(script)],cwd=runtime,env=env,capture_output=True,timeout=920,creationflags=subprocess.CREATE_NO_WINDOW)
 (out/'process.txt').write_bytes(result.stdout+result.stderr);summary=json.loads((out/'summary.json').read_text())if(out/'summary.json').exists()else{}
 complete=(out/'complete.txt').exists()and(out/'complete.txt').read_text()==nonce
 row={'town':town,'passed':complete and result.returncode==0 and summary.get('passed',False),'completed':complete,'exit_code':result.returncode,'rom_sha256':hashlib.sha256(a.rom.read_bytes()).hexdigest(),'fixture_sha256':hashlib.sha256((layoutdir/'initial.fixture').read_bytes()).hexdigest(),'seed':str(seed),'layout':layout,'seconds':round(time.monotonic()-started,2),'observations':summary}
 (out/'run.json').write_text(json.dumps(row,indent=2)+'\n');print(NAMES[town],row['passed'],summary,flush=True);return row
rows=[]
with ThreadPoolExecutor(max_workers=a.jobs)as pool:
 for future in as_completed([pool.submit(run,t)for t in a.towns]):
  rows.append(future.result());(ROOT/'playtest'/(a.prefix+'_report.json')).write_text(json.dumps({'passed':len(rows)==len(a.towns)and all(r['passed']for r in rows),'runs':rows,'method':__doc__},indent=2)+'\n')
raise SystemExit(0 if all(r['passed']for r in rows)else 1)
