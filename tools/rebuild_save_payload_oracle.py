"""Read-only independent checks of fresh Save/Continue WRAM and SRAM artifacts."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def idx(x, y):
    return x // 16 * 256 + y // 16 * 512 + y % 16 * 16 + x % 16


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix', required=True)
    a = p.parse_args()
    if not a.prefix.startswith('final_save') or Path(a.prefix).name != a.prefix:
        p.error('Expected simple final_save prefix')
    play = ROOT / 'playtest'
    report = {'source_report': str(play / (a.prefix + '_report.json')), 'checks': {}, 'lineages': {}}
    source = json.loads(Path(report['source_report']).read_text())
    if source.get('status') != 'complete':
        p.error('Source run is not complete')
    expected = {(16, 15): 0x01, (17, 15): 0x61, (16, 16): 0xd0,
                (13, 17): 0xe0, (6, 10): 0xe1, (9, 14): 0xe2}
    for case in ('vacant', 'occupied'):
        before = (play / (a.prefix + '_' + case + '_write/wram.bin')).read_bytes()
        after = (play / (a.prefix + '_' + case + '_entry/wram.bin')).read_bytes()
        semantics = {str(k): {'expected': v, 'before': before[0x12000 + idx(*k)],
                              'after': after[0x12000 + idx(*k)]} for k, v in expected.items()}
        structures_before = before[0x16be7:0x16de7]
        structures_after = after[0x16be7:0x16de7]
        semantic_ok = all(x['before'] == x['after'] == x['expected'] for x in semantics.values())
        records = [after[0x16be7 + n * 4:0x16beb + n * 4] for n in range(128)]
        axes_ok = any(r[:3] == bytes((6, 10, 0x91)) for r in records) and any(r[:3] == bytes((9, 14, 0x81)) for r in records)
        report['checks'][case + '_semantic_tiles'] = semantic_ok
        report['checks'][case + '_all_128_native_structure_records'] = structures_before == structures_after
        report['checks'][case + '_bridge_record_axes'] = axes_ok
        report['lineages'][case] = {'tiles': semantics, 'structure_sha256': hashlib.sha256(structures_after).hexdigest(),
                                    'active_records': [r.hex() for r in records if r[2] & 0x80]}
    native = (play / (a.prefix + '_all_six_native_write/sram.bin')).read_bytes()[:0x2000]
    inputs = sorted((play / (a.prefix + '_matrix_inputs')).glob('*.srm'))
    report['matrix_native_prefix_checks'] = {p.name: p.read_bytes()[:0x2000] == native for p in inputs}
    report['checks']['eleven_matrix_native_8kb_headers_unchanged'] = len(inputs) == 11 and all(report['matrix_native_prefix_checks'].values())
    report['passed'] = all(report['checks'].values())
    target = play / (a.prefix + '_payload_oracle.json')
    target.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
