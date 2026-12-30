"""Fresh native Progress Log, controller construction and isolated extension tests."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def word(d, a, v):
    d[a], d[a + 1] = v & 255, v >> 8


def index(x, y):
    return x // 16 * 256 + y // 16 * 512 + y % 16 * 16 + x % 16


def snapshot(folder):
    ram = (folder / 'wram.bin').read_bytes()
    save = (folder / 'sram.bin').read_bytes()
    houses = []
    for n in range(128):
        a = 0x16be7 + n * 4
        if ram[a + 2] & 0x8f == 0x80:
            houses.append({'slot': n, 'record': ram[a:a + 4].hex(), 'vacant': bool(ram[0x1a600 + n])})
    return {'population': int.from_bytes(ram[0x21c:0x21e], 'little'),
            'houses': houses, 'vacancy': [n for n, b in enumerate(ram[0x1a600:0x1a900]) if b],
            'roads_sha256': hashlib.sha256(ram[0x1a000:0x1a600]).hexdigest(),
            'occupancy_sha256': hashlib.sha256(ram[0x1a600:0x1a900]).hexdigest(),
            'decor_sha256': hashlib.sha256(save[0x4000:0x4c00]).hexdigest(),
            'food': int.from_bytes(ram[0x16b26:0x16b28], 'little'),
            'souls': int.from_bytes(ram[0x19efa:0x19efc], 'little'),
            'mode': ram[0x18], 'map': ram[0x19],
            'free': int.from_bytes(ram[0x19f8c:0x19f8e], 'little')}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rom', type=Path, required=True)
    p.add_argument('--state', type=Path, required=True)
    p.add_argument('--sram', type=Path, required=True)
    p.add_argument('--prefix', required=True)
    p.add_argument('--phase', choices=('quickstart', 'controller', 'matrix', 'all'), default='all')
    a = p.parse_args()
    if not re.fullmatch(r'final_save[A-Za-z0-9_-]*', a.prefix):
        p.error('--prefix must begin final_save and contain only letters, digits, _ or -')
    a.rom, a.state, a.sram = (path.resolve() for path in (a.rom, a.state, a.sram))
    for path in (a.rom, a.state, a.sram):
        if not path.is_file():
            p.error('Missing input: ' + str(path))
    report_path = ROOT / 'playtest' / (a.prefix + '_report.json')
    if report_path.exists():
        p.error('Refusing to reuse report: ' + str(report_path))
    report = {'inputs': {name: {'path': str(getattr(a, name)), 'sha256': sha(getattr(a, name))}
                         for name in ('rom', 'state', 'sram')},
              'phase': a.phase, 'status': 'running', 'runs': [], 'checks': {},
              'disclosures': [
                  'Seed was built through controller New Game and assisted native Act1 clear; see seed-provenance.json.',
                  'Controller construction fixtures position the planner cursor and tool only; bridge eligibility is explicitly seeded.',
                  'Observer suppresses native monsters during construction/save isolation, without changing house/population/resource/clock data.',
                  'All-six extension patterns and corruption/legacy inputs are synthetic; no native save header or checksum is forged.',
                  'This establishes bounded native Save/Continue behavior, not natural campaign completion.'
              ]}

    def persist():
        report_path.write_text(json.dumps(report, indent=2) + '\n')

    def run(name, state=None, sram=None, frames=1500, inputs='', fixture=None, observe=True, freeze=False, native_save=False):
        name = a.prefix + '_' + name
        out = ROOT / 'playtest' / name
        if out.exists():
            raise RuntimeError('Refusing reused test output: ' + str(out))
        runner='native_save_runner.py' if native_save else 'test_health_runner.py' if observe else 'run_probe.py'
        cmd = [sys.executable, str(ROOT / 'tools' / runner),
               name, '--rom', str(a.rom), '--sram', str(sram or a.sram),
               '--frames', str(frames), '--inputs', inputs, '--timeout', '300']
        if observe:
            cmd += ['--ai-scenarios']
        if state:
            cmd += ['--resume', str(state)]
        if fixture:
            path = ROOT / 'tools' / ('rebuild_save_' + name + '.fixture')
            path.write_text(''.join(f'{ad:06X} {v:02X}\n' for ad, v in fixture.items()))
            cmd += ['--fixture', str(path)]
        env = {**os.environ, 'SIM_HEALTH_SCRIPT': str(ROOT / 'tools/rebuild_save_observe.lua') if observe else '',
               'SIM_SAVE_FREEZE_CLOCK': '1' if freeze else '0'}
        result = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=320)
        if result.returncode:
            raise RuntimeError('Probe failed: ' + name + '\n' + result.stdout[-3000:] + result.stderr[-3000:])
        manifest = json.loads((out / 'run.json').read_text())
        report['runs'].append({'name': name, 'manifest': str(out / 'run.json'),
                               'state_sha256': manifest['state_sha256'], 'sram_sha256': sha(out / 'sram.bin')})
        persist()
        print('Completed', name, flush=True)
        return out

    def check(name, value, detail=None):
        report['checks'][name] = {'pass': bool(value), 'detail': detail}
        persist()
        print(name, bool(value), flush=True)

    def save(name, state, active=False, fixture=None, freeze=False, observe=True):
        return run(name, state, frames=2300, inputs='', fixture=fixture, freeze=freeze, observe=observe, native_save=True)

    def cold_entry(name, saved):
        s = saved / 'sram.bin'
        c = run(name + '_cold', sram=s, inputs='180:start,300:start,540:b,900:b,1200:b')
        d = run(name + '_descend', c / 'state.mst', s, frames=900, inputs='30:b,330:b')
        e = run(name + '_entry', d / 'state.mst', s, frames=600, inputs='30:right,90:right,150:b')
        return c, e

    def compare(name, before, after):
        b, e = snapshot(before), snapshot(after)
        fields = ('population', 'houses', 'vacancy', 'roads_sha256', 'occupancy_sha256', 'decor_sha256')
        check(name, all(b[k] == e[k] for k in fields) and e['mode'] == 0 and e['map'] == 1,
              {'before': b, 'after': e, 'equal': {k: b[k] == e[k] for k in fields}})

    def cursor(x, y, tool, active=None):
        d = {}
        for ad, v in ((0x7f9f82, x), (0x7f9f84, y), (0x7f9f86, tool)):
            word(d, ad, v)
        if active is not None:
            word(d, 0x7f9f80, active)
        return d

    persist()
    try:
        quick = save('quickstart_write', a.state, observe=False)
        cold, clean = cold_entry('quickstart', quick)
        qs = snapshot(clean)
        check('quickstart_native_save_continue', qs['mode'] == 0 and qs['map'] == 1 and qs['free'] == 1 and qs['population'] == 2 and not qs['houses'], qs)
        report['quickstart'] = {'native_save': str(quick / 'sram.bin'), 'reentered_state': str(clean / 'state.mst'),
                                'sram_sha256': sha(quick / 'sram.bin'), 'state_sha256': sha(clean / 'state.mst')}
        persist()
        if a.phase in ('controller', 'all'):
            f = run('placed_decor', clean / 'state.mst', quick / 'sram.bin', frames=270,
                    inputs='30:a,90:right,150:r,210:a', fixture=cursor(16, 15, 9, 1))
            d = (f / 'sram.bin').read_bytes()
            check('controller_tree_and_rock', (d[0x4000 + index(16, 15) // 2] >> ((index(16, 15) % 2) * 4)) & 15 == 1
                  and (d[0x4000 + index(17, 15) // 2] >> ((index(17, 15) % 2) * 4)) & 15 == 2)
            f = run('placed_road', f / 'state.mst', frames=90, inputs='30:a', fixture=cursor(16, 16, 0))
            check('controller_road', (f / 'wram.bin').read_bytes()[0x1a000 + index(16, 16) // 4] != 0)
            # Leave a grass gap beyond the native temple loop so the vacant
            # roundtrip is tested before this home has a route to the temple.
            f = run('placed_house', f / 'state.mst', frames=90, inputs='30:a', fixture=cursor(13, 17, 1))
            check('controller_vacant_house', len(snapshot(f)['houses']) == 1 and len(snapshot(f)['vacancy']) == 1, snapshot(f))
            bridge = cursor(6, 10, 8)
            bridge[0x7f919e] = 1
            f = run('placed_bridge_v', f / 'state.mst', frames=90, inputs='30:a', fixture=bridge)
            f = run('placed_bridge_h', f / 'state.mst', frames=90, inputs='30:a', fixture=cursor(9, 14, 8))
            ram = (f / 'wram.bin').read_bytes()
            records = [ram[0x16be7 + n * 4:0x16beb + n * 4] for n in range(128)]
            check('controller_both_bridge_axes', any(x[2] == 0x81 for x in records) and any(x[2] == 0x91 for x in records), [x.hex() for x in records if x[2] & 0x80])
            vacant = save('vacant_write', f / 'state.mst', active=True)
            _, entry = cold_entry('vacant', vacant)
            compare('vacant_payload_roundtrip', vacant, entry)
            # Connect the saved vacant home through actual controller roads.
            connected = run('connected_road1', entry / 'state.mst', vacant / 'sram.bin', frames=90,
                            inputs='30:a', fixture=cursor(13, 16, 0, 1))
            connected = run('connected_road2', connected / 'state.mst', frames=90,
                            inputs='30:a', fixture=cursor(13, 15, 0, 1))
            # Optional native food remains placeable; it is not an admission gate.
            field = run('placed_field', connected / 'state.mst', vacant / 'sram.bin', frames=1800,
                        inputs='30:a', fixture=cursor(17, 17, 3, 1))
            fs = snapshot(field)
            if fs['vacancy']:
                # Isolate Save/Continue from obtaining growth resources. The house,
                # occupancy byte, population and native save metadata stay native.
                resources = {}
                word(resources, 0x7f9efa, 263)
                report['disclosures'].append('Occupied-house case seeds souls263 only after controller roads/optional field; native hourglass starts the walker and arrival admits. No food/house/population/occupancy edits.')
                field = run('occupied_resources', field / 'state.mst', frames=1800, fixture=resources)
            osnap = snapshot(field)
            check('native_hourglass_occupied_controller_house', len(osnap['houses']) == 1 and not osnap['vacancy'] and osnap['population'] == 6, osnap)
            occupied = save('occupied_write', field / 'state.mst', active=True)
            _, oe = cold_entry('occupied', occupied)
            compare('occupied_payload_roundtrip', occupied, oe)
        if a.phase in ('matrix', 'all'):
            roads = bytes((n * 13 + 7) % 256 for n in range(0x600))
            occ = bytes(int(n % 3 == 0) for n in range(0x300))
            decor = bytes((n % 3) | (((n // 3) % 3) << 4) for n in range(0xc00))
            payload = {**{0x7fa000 + n: v for n, v in enumerate(roads)},
                       **{0x7fa600 + n: v for n, v in enumerate(occ)},
                       **{0x704000 + n: v for n, v in enumerate(decor)}}
            six = save('all_six_native_write', clean / 'state.mst', fixture=payload, freeze=True)
            sc = run('all_six_native_cold', sram=six / 'sram.bin', inputs='180:start,300:start,540:b,900:b,1200:b')
            rr, ss = (sc / 'wram.bin').read_bytes(), (sc / 'sram.bin').read_bytes()
            check('all_six_native_payload_roundtrip', rr[0x1a000:0x1a600] == roads and rr[0x1a600:0x1a900] == occ and ss[0x4000:0x4c00] == decor)
            base = bytearray((six / 'sram.bin').read_bytes())

            def put(s, start, data, header, magic):
                s[start:start + len(data)] = data
                s[header:header + 2] = magic.to_bytes(2, 'little')
                checksum = (sum(int.from_bytes(data[n:n + 2], 'little') for n in range(0, len(data), 2)) & 65535).to_bytes(2, 'little')
                if magic == 0x4443:
                    s[header + 2:header + 4] = checksum
                else:
                    s[header + 2:header + 4] = b'11'
                    s[header + 4:header + 6] = checksum

            # Only extension headers are synthesized below; native 8KiB is the
            # byte-for-byte output of the real Progress Log write above.
            put(base, 0x2000, roads, 0x27f0, 0x5253)
            put(base, 0x2800, occ, 0x2bf0, 0x484f)
            put(base, 0x3000, decor, 0x3ff0, 0x4443)
            cases = [('all_six', base, roads, occ, decor)]
            for name, off, expected in [('bad_road', 0x27f4, (bytes(0x600), occ, decor)),
                                        ('bad_occupancy', 0x2bf4, (roads, bytes(0x300), decor)),
                                        ('bad_decor', 0x3ff2, (roads, occ, bytes(0xc00)))]:
                s = bytearray(base); s[off] ^= 1
                cases.append((name, s, *expected))
            legacy = bytearray(base)
            legacy[0x2800:0x2c00] = bytes(0x400)
            legacy[0x3000:0x4000] = bytes(0x1000)
            put(legacy, 0x3000, occ, 0x33f0, 0x484f)
            cases.append(('legacy_occupancy16k', legacy[:0x4000], roads, occ, bytes(0xc00)))
            overlap = bytearray(base); overlap[0x2800:0x2c00] = bytes(0x400)
            put(overlap, 0x3000, occ, 0x33f0, 0x484f)
            cases.append(('legacy_overlapped_refused', overlap, roads, bytes(0x300), bytes(0xc00)))
            cases.append(('legacy_native8k', base[:0x2000], bytes(0x600), bytes(0x300), bytes(0xc00)))
            new = bytearray(base)
            new[0x3000:0x33f6] = legacy[0x3000:0x33f6]
            new[0x3ff0:0x3ff4] = bytes(4)
            cases.append(('prefer_new', new, roads, occ, bytes(0xc00)))
            bad = bytearray(new); bad[0x2bf4] ^= 1
            cases.append(('bad_new_no_legacy_revival', bad, roads, bytes(0x300), bytes(0xc00)))
            bad = bytearray(legacy[:0x4000]); bad[0x33f4] ^= 1
            cases.append(('bad_legacy_defaults_occupied', bad, roads, bytes(0x300), bytes(0xc00)))
            bad = bytearray(new); bad[0x2bf2] = ord('X')
            cases.append(('unknown_new_version_defaults_occupied', bad, roads, bytes(0x300), bytes(0xc00)))
            inputs_dir = ROOT / 'playtest' / (a.prefix + '_matrix_inputs')
            inputs_dir.mkdir(exist_ok=False)
            for name, data, er, eo, ed in cases:
                path = inputs_dir / (name + '.srm'); path.write_bytes(data)
                out = run('matrix_' + name, sram=path, inputs='180:start,300:start,540:b,900:b,1200:b')
                ram, sr = (out / 'wram.bin').read_bytes(), (out / 'sram.bin').read_bytes()
                parts = {'roads': ram[0x1a000:0x1a600] == er, 'occupancy': ram[0x1a600:0x1a900] == eo,
                         'decor': sr[0x4000:0x4c00] == ed}
                check('matrix_' + name, all(parts.values()), parts)
        report['status'] = 'complete'
        report['passed'] = all(x['pass'] for x in report['checks'].values())
        persist()
        print(report_path, flush=True)
        return 0 if report['passed'] else 1
    except Exception as exc:
        report['status'], report['error'], report['passed'] = 'failed', str(exc), False
        persist()
        raise


if __name__ == '__main__':
    sys.exit(main())
