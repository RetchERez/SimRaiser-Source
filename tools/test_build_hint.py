"""Actual Mesen controller tests for the free-SIM shortcut and native ownership."""
from pathlib import Path
import argparse, json, os, subprocess, sys

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('prefix');p.add_argument('rom',type=Path)
p.add_argument('--state',type=Path,required=True);p.add_argument('--sram',type=Path,required=True)
a=p.parse_args();results=[]
def run(kind,state,inputs,frames=120):
    name=a.prefix+'_'+kind
    subprocess.run([sys.executable,'tools/run_probe.py',name,'--rom',str(a.rom),
                    '--resume',str(state),'--sram',str(a.sram),'--frames',str(frames),
                    '--inputs',inputs],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    folder=ROOT/'playtest'/name
    return folder,(folder/'wram.bin').read_bytes()
def word(r,n):return int.from_bytes(r[n:n+2],'little')
def bottom(r):return ''.join('='if r[n]==0xc6 else chr(r[n])for n in range(0x1b680,0x1b6c0,2)).replace('\0',' ').strip()
def check(name,value):
    assert value,name
    results.append(name);print('PASS',name,flush=True)

idle,r=run('idle',a.state,'')
check('exact small shortcut in free SIM',bottom(r)=='SELECT = BUILD' and word(r,0x19f80)==0 and word(r,0x19f8c)==1)
_,r=run('persistent',idle/'state.mst','',600)
check('shortcut persists while idle',bottom(r)=='SELECT = BUILD')
build,r=run('select',idle/'state.mst','30:select')
check('Select opens Build and hides idle shortcut',word(r,0x19f80)==1 and 'SELECT = BUILD' not in bottom(r) and 'BUILD MODE: ROAD' in ''.join(chr(r[n])for n in range(0x1b0c0,0x1b100,2)))
_,r=run('back',build/'state.mst','30:b')
check('leaving Build restores shortcut',word(r,0x19f80)==0 and bottom(r)=='SELECT = BUILD')
menu,r=run('native_menu',idle/'state.mst','30:b',180)
check('native menu owns screen without shortcut',word(r,0x19f8c)==0 and 'SELECT = BUILD' not in bottom(r))
_,r=run('native_back',menu/'state.mst','30:y',180)
check('native cancel restores shortcut and free control',word(r,0x19f8c)==1 and bottom(r)=='SELECT = BUILD')
(ROOT/'playtest'/(a.prefix+'_assertions.json')).write_text(json.dumps({'passed':True,'checks':results,'rom':str(a.rom),'state':str(a.state),'method':'Actual controller presses, no test fixtures or game-memory writes; initial state lineage is documented separately.'},indent=2)+'\n')
