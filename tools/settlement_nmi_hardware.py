"""Actual PPU NMI regression with a test-only WAI foreground and borrowed SP."""
import argparse,hashlib,json,os,shutil,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('rom','state','sram'):p.add_argument('--'+key,type=Path,required=True)
 p.add_argument('--prefix',required=True);a=p.parse_args()
 out=ROOT/'playtest'/a.prefix;out.mkdir(exist_ok=False)
 data=bytearray(a.rom.read_bytes());off=0x118000;before=data[off:off+4].hex();data[off:off+4]=bytes.fromhex('cb4c0080')
 rom=out/'hardware-nmi-test-only.sfc';rom.write_bytes(data)
 runtime=out/'runtime';runtime.mkdir();exe=runtime/'Mesen.exe'
 try:os.link(ROOT/'tools/mesen/Mesen.exe',exe)
 except OSError as exc:
  if getattr(exc,'winerror',None)!=1142:raise
  shutil.copyfile(ROOT/'tools/mesen/Mesen.exe',exe)
 (runtime/'settings.json').write_text(json.dumps({'Snes':{'Port1':{'Type':'SnesController'}},'Debug':{'ScriptWindow':{'AllowIoOsAccess':True,'ScriptTimeout':30}}}))
 (runtime/'Saves').mkdir();shutil.copyfile(a.sram,runtime/'Saves'/(rom.stem+'.srm'))
 lua=out/'hardware.lua';shutil.copyfile(ROOT/'tools/settlement_nmi_hardware.lua',lua)
 env={**os.environ,'SIM_OUT':out.as_posix(),'SIM_RESUME':a.state.resolve().as_posix()}
 t=time.monotonic();r=subprocess.run([str(exe),'--testRunner','--enableStdout','--timeout=60',str(rom),str(lua)],cwd=runtime,env=env,capture_output=True,timeout=75,creationflags=subprocess.CREATE_NO_WINDOW)
 (out/'process.txt').write_bytes(r.stdout+r.stderr)
 report=json.loads((out/'hardware.json').read_text()) if(out/'hardware.json').exists()else{}
 report.update(source_rom_sha256=hashlib.sha256(a.rom.read_bytes()).hexdigest(),test_rom_sha256=hashlib.sha256(data).hexdigest(),test_only_patch={'offset':off,'before':before,'after':'cb4c0080','purpose':'WAI;JMP $8000 loop at23:8000; no foreground stack use'},exit_code=r.returncode,seconds=round(time.monotonic()-t,2),method='Initial seed loaded once. Explicit CPU/SP/owner/canary diagnostic setup; actual PPU NMI enabled by4200, no manual NMI invocation. Test-only foreground WAI loop. One-frame controller pulse through emu.setInput.')
 (out/'hardware.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2));assert r.returncode==0 and report.get('passed')
if __name__=='__main__':main()
