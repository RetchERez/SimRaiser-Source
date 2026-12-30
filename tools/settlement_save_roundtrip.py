"""Cold Continue after a native Progress Log write interrupted a settler trip."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rom',type=Path,required=True)
    p.add_argument('--save',type=Path,required=True)
    p.add_argument('--prefix',required=True)
    a=p.parse_args()
    state=None;runs=[]
    for suffix,frames,inputs in (
      ('cold',1500,'180:start,300:start,540:b,900:b,1200:b'),
      ('descend',900,'30:b,330:b'),('entry',600,'30:right,90:right,150:b')):
        name=a.prefix+'_'+suffix
        cmd=[sys.executable,str(ROOT/'tools/run_probe.py'),name,'--rom',str(a.rom.resolve()),
             '--sram',str(a.save.resolve()),'--frames',str(frames),'--inputs',inputs,'--timeout','120']
        if state:cmd+=['--resume',str(state)]
        subprocess.run(cmd,cwd=ROOT,check=True,stdout=subprocess.DEVNULL,timeout=140)
        folder=ROOT/'playtest'/name;state=folder/'state.mst';runs.append(str(folder))
        print(name,'completed',flush=True)
    ram=(folder/'wram.bin').read_bytes();save=(folder/'sram.bin').read_bytes()
    checks={'native_town_reentered':ram[0x18]==0 and ram[0x19]==1,
            'population_two':int.from_bytes(ram[0x21c:0x21e],'little')==2,
            'house_still_vacant':ram[0x1a600]==1,
            'souls_not_debited':int.from_bytes(ram[0x19efa:0x19efc],'little')==8,
            'settler_phase_zero':int.from_bytes(save[0x5802:0x5804],'little')==0,
            'session_cleared':ram[0x1ae00:0x1ae02]==bytes(2),
            'all_native_people_retired':all(int.from_bytes(ram[i+16:i+18],'little')&0x8000 for i in range(0xa00,0xabf,0x26))}
    report={'rom_sha256':hashlib.sha256(a.rom.read_bytes()).hexdigest(),
            'native_save_sha256':hashlib.sha256(a.save.read_bytes()).hexdigest(),
            'runs':runs,'checks':checks,'passed':all(checks.values()),
            'method':'Unmodified native Progress Log SRAM from an interrupted trip; controller-only cold Continue, Observe People and native town entry. No fixtures or CPU injection in this roundtrip.'}
    (ROOT/'playtest'/(a.prefix+'_roundtrip.json')).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    assert report['passed']


if __name__=='__main__':main()
