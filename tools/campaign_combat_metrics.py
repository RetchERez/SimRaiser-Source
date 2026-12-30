"""Summarize read-only Mesen combat observations, including incomplete runs."""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('runs', nargs='+')
p.add_argument('--out', type=Path)
args = p.parse_args()
report = {}
for name in args.runs:
    folder = ROOT/'playtest'/name
    manifest = json.loads((folder/'run.json').read_text())
    trace = folder/'angel-trace.tsv'
    if not trace.exists():
        trace = folder/'health-native.tsv'
    rows = list(csv.DictReader(trace.open(), delimiter='\t'))
    samples = [row for row in rows if row['event'] == 'sample']
    frames = list(csv.DictReader((folder/'frames.tsv').open(), delimiter='\t'))
    damage = [row for row in rows if row['event'] == 'native' and row['pc'] == '01B0D9']
    report[name] = {
        'rom_sha256':manifest['rom_sha256'], 'completed':manifest['completed'],
        'observed_frames':int(frames[-1]['frame']),
        'damage_events':len(damage),
        'modal_damage_events':sum(row.get('free') == '0' for row in damage),
        'hp_samples':len(samples),
        'minimum_sampled_hp':min(int(row['hp']) for row in samples),
        'zero_hp_samples':sum(row['hp'] == '0' for row in samples),
        'ending_sampled_hp':int(samples[-1]['hp']),
        'mean_sampled_hp':sum(int(row['hp']) for row in samples)/len(samples),
        'kills':int(frames[-1]['kills']),
    }
if args.out:
    args.out.write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
