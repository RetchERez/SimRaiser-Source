"""Normal-controller regression for Kasandora's food-free >700 progression."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

options=argparse.ArgumentParser(add_help=False)
options.add_argument('--prior-run',type=Path)
options.add_argument('--checkpoint-run',type=Path,help='Own timed-out run with a completed periodic checkpoint')
options.add_argument('--checkpoint-frame',type=int)
options.add_argument('--acknowledge',action='store_true')
known,remaining=options.parse_known_args()
os.environ['REMAINING_CAPACITY_ACK']='1' if known.acknowledge else '0'
assert not (known.prior_run and known.checkpoint_run)
os.environ['REMAINING_CAPACITY_CONTINUE']='1' if known.prior_run or known.checkpoint_run else '0'
prior_evidence=None
if known.prior_run:
    prior=known.prior_run.resolve()
    manifest=json.loads((prior/'run.json').read_text())
    summary=json.loads((prior/'summary.json').read_text())
    assert manifest['completed'] and summary['final']['food']==0
    assert summary['final']['houses']==110
    assert summary['controller_demolitions']==11 or manifest.get('capacity_prior_run')
    checkpoint=prior/'state.mst'
    assert Path(remaining[remaining.index('--resume')+1]).resolve()==checkpoint
    rom=Path(remaining[remaining.index('--rom')+1]).resolve()
    assert hashlib.sha256(rom.read_bytes()).hexdigest()==manifest['rom_sha256']
    prior_evidence={'path':str(prior),'manifest_sha256':hashlib.sha256((prior/'run.json').read_bytes()).hexdigest(),
                    'checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest()}
if known.checkpoint_run:
    prior=known.checkpoint_run.resolve()
    manifest=json.loads((prior/'run.json').read_text())
    assert not manifest['completed'] and manifest['exit_code']==4294967295
    assert known.checkpoint_frame and known.checkpoint_frame%6000==0
    checkpoint=prior/f'checkpoint-{known.checkpoint_frame}.mst'
    ram=(prior/f'checkpoint-{known.checkpoint_frame}-wram.bin').read_bytes()
    assert ram[0x18:0x1a]==bytes([0,3]) and int.from_bytes(ram[0x220:0x222],'little')==700
    assert not (ram[0x19128]&0x40)
    assert Path(remaining[remaining.index('--resume')+1]).resolve()==checkpoint
    rom=Path(remaining[remaining.index('--rom')+1]).resolve()
    assert hashlib.sha256(rom.read_bytes()).hexdigest()==manifest['rom_sha256']
    assert hashlib.sha256((prior/'controller.lua').read_bytes()).hexdigest()==manifest['script_sha256']
    prior_evidence={'path':str(prior),'partial_parent':True,'reason':'Mesen time limit after earned periodic checkpoint; no final result counted',
        'earned_checkpoint_frame':known.checkpoint_frame,'parent_exit_code':manifest['exit_code'],
        'manifest_sha256':hashlib.sha256((prior/'run.json').read_bytes()).hexdigest(),
        'checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        'checkpoint_wram_sha256':hashlib.sha256(ram).hexdigest()}
os.environ['REMAINING_CAPACITY_PRIOR']=json.dumps(prior_evidence)
sys.argv=[sys.argv[0],*remaining]
runner=Path(__file__).with_name('online_campaign_runner.py')
source=runner.read_text().replace("'tools/online_campaign_controller.lua'","'tools/remaining_capacity_controller.lua'")
source=source.replace("'fixtures': [], 'cheats': [],", "'fixtures': [], 'cheats': [], 'capacity_prior_run': json.loads(os.environ['REMAINING_CAPACITY_PRIOR']), 'capacity_acknowledge': os.environ['REMAINING_CAPACITY_ACK']=='1',")
exec(compile(source,str(runner),'exec'),{'__name__':'__main__','__file__':str(runner)})
