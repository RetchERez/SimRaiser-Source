"""Read-only USA ActRaiser SRAM classification; never repairs or rewrites saves.

Offsets independently checked against clean USA $03:A656-$03:A839.
Checksum documented by DerrickGold/ar-recomp docs/save-format.md.
"""
import argparse
import hashlib
import json
from pathlib import Path

TOWNS = ('fillmore', 'bloodpool', 'kasandora', 'aitos', 'marahna', 'northwall')


def word(data, offset):
    return int.from_bytes(data[offset:offset + 2], 'little')


def classify(path):
    path = Path(path).resolve()
    data = path.read_bytes()
    if len(data) not in (8192, 16384, 32768):
        raise ValueError(f'{path}: unsupported SRAM size {len(data)}')
    words = [word(data, n) for n in range(0, 0x1fec, 2)]
    xor = 0
    for value in words:
        xor ^= value
    calculated = (xor << 16) | (sum(words) & 65535)
    stored = int.from_bytes(data[0x1fec:0x1ff0], 'little')
    towns = []
    for n, name in enumerate(TOWNS):
        records = [data[0x600 + n * 512 + s * 4:0x604 + n * 512 + s * 4] for s in range(128)]
        acts = word(data, 0x1200 + n * 2)
        request = word(data, 0x13b6 + n * 2) & 1
        towns.append({'town': name, 'completed_acts': acts, 'act2_requested': bool(request),
                      'population': word(data, 0x1315 + n * 2),
                      'population_status_copy': word(data, 0x13cd + n * 2),
                      'civilization': word(data, 0x1309 + n * 2),
                      'development_hold': word(data, 0x1375 + n * 2),
                      'support': word(data, 0x1351 + n * 2),
                      'pending_growth': word(data, 0x1d53 + n * 2),
                      'offerings': list(data[0x13fd + n * 9:0x1405 + n * 9]),
                      'story_enabled_hex': data[0x120e + n * 4:0x1212 + n * 4].hex(),
                      'story_fired_hex': data[0x1226 + n * 4:0x122a + n * 4].hex(),
                      'sealed_lairs': sum(bool(word(data, 0x1513 + n * 8 + s * 2) & 0x8000) for s in range(4)),
                      'active_structures': sum(bool(r[2] & 0x80) for r in records),
                      'active_houses': sum(r[2] & 0x8f == 0x80 for r in records)})
    return {'path': str(path), 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'native8k_sha256': hashlib.sha256(data[:8192]).hexdigest(),
            'checksum_valid': calculated == stored, 'checksum_stored': f'{stored:08x}',
            'checksum_calculated': f'{calculated:08x}',
            'player_name': data[0x1439:0x1442].split(b'\0')[0].decode('ascii', errors='backslashreplace'),
            'level': word(data, 0x1442), 'master_hp': word(data, 0x1444),
            'master_mp': word(data, 0x1446), 'angel_sp': word(data, 0x1433),
            'angel_max_sp': word(data, 0x1435), 'angel_hp': data[0x1437],
            'angel_max_hp': data[0x1438], 'held_offerings': list(data[0x1453:0x145b]),
            'death_heim_saved_state': word(data, 0x120c),
            'death_heim_world_flags': list(data[0x123e:0x1246]),
            'professional_marker_present': data[0x1ff0:0x1ff3] == b'ACT',
            'towns': towns,
            'limits': ['Saved milestones are source state, not milestones earned by this test.',
                       'ACT marker proves existing unlock, not a newly tested ending.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sram', nargs='+', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = [classify(path) for path in args.sram]
    text = json.dumps(report, indent=2) + '\n'
    if args.output:
        with args.output.open('x', encoding='utf-8') as handle:
            handle.write(text)
    print(text)


if __name__ == '__main__':
    main()
