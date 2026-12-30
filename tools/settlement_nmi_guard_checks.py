"""Real CPU NMI guard/preview/input/cancel contracts; no hardware-NMI claim."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,sys,uuid
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--rom',type=Path,required=True);p.add_argument('--prefix',required=True);a=p.parse_args();rom=a.rom.resolve()
 sys.path.insert(0,str(ROOT/'src'));import build_simraiser_v1_1 as m
 guard=m.Asm(0xe000);m.nmi_stack_guard(guard,lambda a:None);guard.b(0x5c);guard.long(0x70e040);code=guard.resolve()
 data=rom.read_bytes();source=m.make_nmi_code(0x8000)
 assert data[m.lorom(0x22,0x8000):][:0x80]==source[:0x80]
 assert data[m.lorom(0x1f,0xf804):][:15]==code[:15]
 out=ROOT/'playtest'/a.prefix;out.mkdir(exist_ok=False);runtime=out/'runtime';runtime.mkdir();exe=runtime/'Mesen.exe'
 try:os.link(ROOT/'tools/mesen/Mesen.exe',exe)
 except OSError:shutil.copyfile(ROOT/'tools/mesen/Mesen.exe',exe)
 (runtime/'settings.json').write_text(json.dumps({'Snes':{'Port1':{'Type':'SnesController'}},'Debug':{'ScriptWindow':{'AllowIoOsAccess':True,'ScriptTimeout':30}}}))
 sram=ROOT/'playtest/rebuild_seed_native_free/sram.bin';state=ROOT/'playtest/rebuild_seed_native_free/state.mst';(runtime/'Saves').mkdir();shutil.copyfile(sram,runtime/'Saves'/(rom.stem+'.srm'))
 script=out/'probe.lua';shutil.copyfile(ROOT/'tools/settlement_nmi_guard.lua',script);nonce=str(uuid.uuid4());env={**os.environ,'SIM_OUT':out.as_posix(),'SIM_RESUME':state.as_posix(),'SIM_NONCE':nonce,'NMI_GUARD_HEX':code.hex()}
 result=subprocess.run([str(exe),'--testRunner','--enableStdout','--timeout=120',str(rom),str(script)],cwd=runtime,env=env,capture_output=True,timeout=135,creationflags=subprocess.CREATE_NO_WINDOW);(out/'process.txt').write_bytes(result.stdout+result.stderr)
 summary=dict(line.split('=',1)for line in(out/'summary.txt').read_text().splitlines())if(out/'summary.txt').exists()else{}
 completed=(out/'complete.txt').exists()and(out/'complete.txt').read_text()==nonce
 report={'passed':completed and result.returncode==0 and summary.get('cases')==summary.get('completed')=='145' and summary.get('failures')=='0','completed':completed,'exit_code':result.returncode,'summary':summary,'rom':{'path':str(rom),'sha256':sha(rom)},'script_sha256':sha(script),'method':'Isolated CPU/stack/owner/input fixtures. Generic guard bytes emitted by source verified against installed input and preview prefixes; actual relocated input/preview/cancel routines executed from ROM. Each case restores prior savestate.','limits':['No real hardware-NMI overlap, long playthrough or SPC transition proof. Input borrowed fallback intentionally follows native caller ABI and may changeA/P; native outer NMI restores interruptedA/P.','The two-NMI case supplies an already latched80 bit, runs the actual borrowed-stack free-input routine, then changes ownership and invokes the actual safe-stack routine. It tests consumption/scope, not physical button acquisition.']}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
