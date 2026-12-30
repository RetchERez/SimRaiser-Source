import os
"""Only tool/controls at top; contextual messages have no timeout."""
from pathlib import Path
import argparse,subprocess,sys,json
p=argparse.ArgumentParser();p.add_argument('prefix');p.add_argument('rom');a=p.parse_args();root=Path(__file__).resolve().parents[1]
TEST_STATE=Path(os.environ.get('SIM_TEST_STATE',str(root/'simraiser_v1_0_release/simraiser_v1_0_fillmore.mst')))
def idx(x,y):return x//16*256+y//16*512+y%16*16+x%16
def run(kind,inputs,frames):
 data={0x7f9f80:1,0x7f9f81:0,0x7f9f82:16,0x7f9f83:0,0x7f9f84:16,0x7f9f85:0,0x7f9f86:3,0x7f9f87:0,0x7f9f90:0,0x7f9f91:0,0x7f9f92:0,0x7f9f93:0}
 # The injected clutter models a legacy HUD, not an already-clean compact HUD.
 data.update({0x7f9f94:1,0x7f9f95:0})
 for x,y in ((16,16),(17,16),(16,17),(17,17)):data[0x7f2000+idx(x,y)]=1 if (x,y)==(17,17) else 8;data[0x7fd000+idx(x,y)]=8
 # Deliberately dirty former rows: loading older states must clear clutter.
 for k in range(0x7fb140,0x7fb2c0,2):data[k]=ord('Z');data[k+1]=0x20
 fixture=root/'tools'/(a.prefix+'_'+kind+'.fixture');fixture.write_text(''.join(f'{k:06X} {v:02X}\n' for k,v in data.items()))
 name=a.prefix+'_'+kind;subprocess.run([sys.executable,'-B','tools/run_probe.py',name,'--rom',a.rom,'--resume',str(TEST_STATE),'--fixture',str(fixture),'--frames',str(frames),'--inputs',inputs],check=True,cwd=root,stdout=subprocess.DEVNULL)
 return (root/'playtest'/name/'wram.bin').read_bytes()
def line(r,o):return ''.join('='if r[i]==0xc6 else chr(r[i]) for i in range(o,o+64,2)).replace(chr(0),' ')
r=run('idle','',90)
assert all(r[i] in (0,32) for i in range(0x1b140,0x1b2c0,2)), 'Persistent growth/stats/access rows must disappear'
assert 'FIELD' in line(r,0x1b0c0) and 'L/R' in line(r,0x1b0c0) and 'BUILDINGS ' in line(r,0x1b100)
assert not line(r,0x1b680).strip(),'Idle red preview must not narrate its blocker'
r=run('blocked','30:a',90)
assert 'L/R' in line(r,0x1b0c0) and 'A PLACE B BACK' in line(r,0x1b100), 'Controls must remain visible during a toast'
assert 'CLEAR TREES' in line(r,0x1b680), 'Blocked action gets one brief bottom message'
r=run('persistent','30:a',600);assert 'CLEAR TREES' in line(r,0x1b680),'Relevant placement problem must survive without a timer'
r=run('resolved','30:a,90:left',150);assert not line(r,0x1b680).strip(),'Moving to a valid footprint must clear the problem'
r=run('changed_tool','30:a,90:r',150);assert not line(r,0x1b680).strip(),'Changing tool must clear the old problem'
r=run('exit','30:a,90:b',150)
assert all(r[i] in (0,32) for i in range(0x1b0c0,0x1b2c0,2)),'All Build rows must clear on B'
assert line(r,0x1b680).strip()=='SELECT = BUILD','Free SIM must restore its small entry shortcut'
print('PASS compact top HUD, persistent contextual message, resolution/tool/exit clearing')
(root/'playtest'/(a.prefix+'_assertions.json')).write_text(json.dumps(dict(top_rows=2,persistent_stats=False,idle_messages=False,no_timeout=True,clear_when_resolved=True,clear_on_tool_change=True,clear_on_exit=True),indent=2))
