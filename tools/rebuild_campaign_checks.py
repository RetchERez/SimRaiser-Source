"""Run fresh synthetic campaign diagnostics against explicit ROM/save inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
# Inline mapping keeps this runner portable with tools/; no recovered reports
# or historical playtest directories supply results or scripts.
BOUNDARIES = (
    # Immediate-commit/mandatory-food fixtures predate walking settlement.
    # Current admission/capacity is covered by rebuild_planner_checks and
    # optional_food_policy_checks, including native arrival and pure policy.
    ('town_road_metadata', 'campaign_road_metadata.lua', 768),
    ('town_bridges', 'ctest_town_bridges.lua', 120),
    ('town_lair_graph', 'ctest_town_lair_graph.lua', 120),
    ('story_producers', 'campaign_audit_probe.lua', 130),
    ('story_gates', 'campaign_native_gates.lua', 27),
    ('story_offerings', 'campaign_offering_capacity.lua', 271),
    ('story_extended', 'ctest_story_extended.lua', 429),
)
FOCUSED = (
    ('angel_wrapper', 'ctest_angel_wrapper.lua', 22),
    ('angel_alignment', 'ctest_angel_alignment.lua', 20),
    ('angel_cadence', 'cdef_cadence.lua', 4),
    ('angel_cadence_gates', 'cdef_cadence_gates.lua', 4),
    ('preview_retention', 'cdef_retention.lua', 6),
)
LIMITATIONS = [
    'Synthetic CPU/WRAM fixtures execute native and patched routine boundaries; '
    'they do not establish natural six-town progression or campaign completion.',
    'Town tests seed records, growth credits, technology, roads and terrain. '
    'Lair dispatch is intercepted before story/reward effects.',
    'Story tests bypass selected modal UI/audio waits. They do not prove '
    'interactive cancellation, complete boss fights or save/load continuity.',
    'Focused tests seed CPU, combat and preview resource/cache state. Retention '
    'fixtures use forced blank and do not measure VBlank timing.',
    'All evidence is generated in fresh per-suite runtime folders with copied '
    'SRAM. No previous pass reports or aliased historical states are accepted.',
]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rom', type=Path, required=True)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('--sram', type=Path, required=True)
    parser.add_argument('--prefix', required=True)
    parser.add_argument('--suite', choices=('boundaries', 'focused', 'all'), default='boundaries')
    parser.add_argument('--jobs', type=int, choices=(1, 2, 3), default=2)
    parser.add_argument('--state-note', default='', help='Disclose how the supplied seed was produced')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,90}', args.prefix):
        parser.error('--prefix must be a simple unique folder prefix')
    inputs = {key: getattr(args, key).resolve() for key in ('rom', 'state', 'sram')}
    for path in [*inputs.values(), ROOT/'tools/mesen/Mesen.exe', ROOT/'tools/campaign_audit_runner.py']:
        if not path.is_file():
            parser.error('Missing input: '+str(path))
    suites = BOUNDARIES if args.suite == 'boundaries' else FOCUSED if args.suite == 'focused' else BOUNDARIES+FOCUSED
    output = ROOT/'playtest'
    output.mkdir(exist_ok=True)
    report_path = output/(args.prefix+'_report.json')
    destinations = [output/(args.prefix+'_'+name) for name, _, _ in suites]
    for path in [report_path, *destinations]:
        if path.exists():
            parser.error('Refusing to reuse previous output: '+str(path))
    scripts = {script: ROOT/'tools'/script for _, script, _ in suites}
    for path in scripts.values():
        if not path.is_file():
            parser.error('Missing diagnostic source: '+str(path))
    identities = {key: {'path': str(path), 'sha256': sha256(path)} for key, path in inputs.items()}
    script_hashes = {name: sha256(path) for name, path in scripts.items()}
    started = time.monotonic()
    report = {
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'suite': args.suite, 'inputs': identities,
        'expected_cases': sum(count for _, _, count in suites),
        'expected_suites': len(suites), 'completed_suites': 0,
        'status': 'running', 'passed': False, 'runs': [],
        'fixture_limitations': LIMITATIONS,
        'state_disclosure': args.state_note,
    }

    def save_report():
        report['elapsed_seconds'] = round(time.monotonic()-started, 3)
        report_path.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')

    def run_suite(spec):
        name, script, expected = spec
        run_name = args.prefix+'_'+name
        folder = output/run_name
        command = [sys.executable, '-B', str(ROOT/'tools/campaign_audit_runner.py'), run_name,
                   '--rom', str(inputs['rom']), '--resume', str(inputs['state']),
                   '--sram', str(inputs['sram']), '--script', str(scripts[script])]
        row = {'name': name, 'script': 'tools/'+script, 'script_sha256': script_hashes[script],
               'expected_cases': expected, 'output': str(folder), 'passed': False}
        tick = time.monotonic()
        try:
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                    encoding='utf-8', errors='replace', timeout=165)
            row['exit_code'] = result.returncode
            (output/(run_name+'_runner.txt')).write_text(result.stdout+result.stderr, encoding='utf-8')
            raw = (folder/'summary.txt').read_text(encoding='utf-8')
            summary = dict(line.split('=', 1) for line in raw.splitlines() if '=' in line)
            manifest = json.loads((folder/'run.json').read_text(encoding='utf-8'))
            row.update(raw_summary=raw, summary=summary, manifest=manifest)
            row['passed'] = (
                result.returncode == 0 and manifest.get('completed') is True
                and manifest.get('exit_code') == 0
                and int(summary.get('cases', -1)) == expected
                and int(summary.get('completed', -1)) == expected
                and int(summary.get('failures', -1)) == 0
                and manifest.get('rom_sha256') == identities['rom']['sha256']
                and manifest.get('resume_sha256') == identities['state']['sha256']
                and manifest.get('sram_sha256') == identities['sram']['sha256']
                and manifest.get('script_sha256') == script_hashes[script]
                and sha256(folder/'probe.lua') == script_hashes[script]
            )
        except Exception as error:
            row['error'] = type(error).__name__+': '+str(error)
        row['elapsed_seconds'] = round(time.monotonic()-tick, 3)
        return row

    save_report()
    print(f"Starting {len(suites)} suites / {report['expected_cases']} synthetic cases; ROM {identities['rom']['sha256']}", flush=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(run_suite, spec) for spec in suites]
        for future in as_completed(futures):
            row = future.result()
            report['runs'].append(row)
            report['completed_suites'] += 1
            save_report()
            print(f"[{report['completed_suites']}/{len(suites)}] {row['name']}: "
                  f"{'PASS' if row['passed'] else 'FAIL'} "
                  f"({row.get('summary', {}).get('completed', '?')}/{row['expected_cases']}, "
                  f"{row['elapsed_seconds']}s)", flush=True)
    report['runs'].sort(key=lambda row: next(i for i, spec in enumerate(suites) if spec[0] == row['name']))
    report['passed'] = all(row['passed'] for row in report['runs'])
    report['status'] = 'passed' if report['passed'] else 'failed'
    report['accepted_cases'] = sum(row['expected_cases'] for row in report['runs'] if row['passed'])
    save_report()
    print(f"{report['status'].upper()}: {report['accepted_cases']}/{report['expected_cases']} synthetic cases; {report_path}", flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
