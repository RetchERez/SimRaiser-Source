"""Fresh cold Continue and native reentry for completed story SRAM on a new ROM."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CASES = {'teddy': ('online_remaining_teddy02', 2),
         'plague': ('online_remaining_plague02', 3),
         'pyramid': ('online_remaining_pyramid01', 3),
         'music': ('online_remaining_music02', 2),
         'tablet_take': ('online_remaining_tablet_take01', 3),
         'tablet_use': ('online_remaining_tablet_use01', 5),
         'crop_discovery': ('online_remaining_crop_discovery01', 2),
         'crop_use': ('online_remaining_crop_use02', 2),
         'herb_chain': ('online_remaining_herb_chain01', 3),
         'tablet_finish': ('online_remaining_tablet_finish02', 5)}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rom', type=Path, required=True)
    p.add_argument('--prefix', required=True)
    p.add_argument('--cases', nargs='+', choices=CASES, default=list(CASES))
    p.add_argument('--jobs', type=int, choices=(1, 2), default=2)
    a = p.parse_args()
    report_path = ROOT / 'playtest' / (a.prefix + '_smoke.json')
    if report_path.exists():
        p.error('Refusing an existing report')
    report = {'rom': str(a.rom.resolve()), 'rom_sha256': sha(a.rom), 'runs': [],
              'method': 'New process cold Continue, then actual controller world navigation and Observe People; no fixtures or old-ROM savestate at cold boot.'}

    def run_case(case):
        source_name, town = CASES[case]
        source = ROOT / 'playtest' / source_name
        original = json.loads((source / 'run.json').read_text())
        assert original['completed'] and original['observations']['passed'], case
        sram = source / 'sram.bin'
        cold = a.prefix + '_' + case + '_cold'
        entry = a.prefix + '_' + case + '_entry'
        base = [sys.executable, str(ROOT / 'tools/online_campaign_runner.py')]

        def invoke(name, options):
            result = subprocess.run(base + [name, '--rom', str(a.rom.resolve()), '--sram', str(sram),
                '--town', str(town)] + options, cwd=ROOT, capture_output=True, text=True, timeout=210)
            path = ROOT / 'playtest' / name
            manifest = json.loads((path / 'run.json').read_text()) if (path / 'run.json').exists() else {}
            return path, manifest, result.returncode

        cp, cm, ce = invoke(cold, ['--profile', 'cold', '--frames', '1800'])
        ep, em, ee = invoke(entry, ['--profile', 'world', '--enter', 'observe', '--frames', '3000', '--resume', str(cp / 'state.mst')])
        obs = em.get('observations', {})
        return {'case': case, 'source': str(source), 'source_run_sha256': sha(source / 'run.json'),
                'source_sram_sha256': sha(sram), 'cold': str(cp), 'entry': str(ep),
                'completed': ce == 0 and ee == 0 and cm.get('completed') and em.get('completed'),
                'native_continue_calls': cm.get('observations', {}).get('native_continue_calls', 0),
                'entered_town': town in obs.get('towns_visited', []) and obs.get('entry') is not None,
                'final_observations': obs}

    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for future in as_completed([pool.submit(run_case, case) for case in a.cases]):
            row = future.result()
            report['runs'].append(row)
            report['passed'] = len(report['runs']) == len(a.cases) and all(r['completed'] and r['native_continue_calls'] == 1 and r['entered_town'] for r in report['runs'])
            report_path.write_text(json.dumps(report, indent=2) + '\n')
            print(json.dumps({'case': row['case'], 'completed': row['completed'], 'entered': row['entered_town']}), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
