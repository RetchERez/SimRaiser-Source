"""Real Mesen visual admission test; --expect-red records missing settlers."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('rom','state','sram'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--prefix',required=True)
    p.add_argument('--expect-red',action='store_true')
    a=p.parse_args()
    env={**os.environ,'SIM_HEALTH_SCRIPT':str(ROOT/'tools/settlement_visual.lua')}
    result=subprocess.run([sys.executable,str(ROOT/'tools/test_health_runner.py'),a.prefix,
        '--rom',str(a.rom.resolve()),'--sram',str(a.sram.resolve()),'--resume',str(a.state.resolve()),
        '--frames','900','--inputs','30:a,90:a,150:a','--ai-scenarios','--timeout','120'],cwd=ROOT,env=env,check=True)
    out=ROOT/'playtest'/a.prefix
    report=json.loads((out/'settlement.json').read_text())
    audio=[r for r in csv.DictReader((out/'settlement-audio.tsv').open(),delimiter='\t')if r['value']=='9C']
    request=[r for r in audio if r['address']in('00035A','7E035A')]
    forwarded=[r for r in audio if r['address']=='002142']
    report['native_growth_audio']={'events':audio,'passed':len(request)==1 and len(forwarded)==1 and int(request[0]['frame'])>=report['occupied_frame']-1 and int(forwarded[0]['frame'])>=int(request[0]['frame']) and request[0]['population']=='6'}
    report['pass']=report['native_person_seen']and report['native_person_moved']and report['movement_before_occupancy']and report['occupied']and report['population']==6
    report['expected_red']=a.expect_red
    report['rom_sha256']=hashlib.sha256(a.rom.read_bytes()).hexdigest()
    if not a.expect_red:report['pass']=report['pass']and report['native_growth_audio']['passed']
    (out/'settlement.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    if a.expect_red:
        assert not report['pass'] and report['occupied'] and not report['native_person_seen'], 'RED must show real admission without a walker'
    else:
        assert report['pass'], 'House must remain vacant until a real native person walks to it'


if __name__=='__main__':main()
