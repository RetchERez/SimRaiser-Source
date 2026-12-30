"""Independent audit of dynamic early-story cases and final-ROM SRAM continuations."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

from online_campaign_sram import classify
from remaining_story_smoke import CASES

ROOT = Path(__file__).resolve().parents[1]
PLAY = ROOT / 'playtest'
FINAL = '3de3b7f5e0e9e8e8c3972df39d2f8d4768db10a050eb8114e3e7ed236d6e3cf0'
NAMES = ('teddy', 'crop_discovery', 'crop_use', 'music', 'plague', 'herb_chain', 'pyramid', 'tablet_take', 'tablet_use', 'tablet_finish')
DESCRIPTIONS = {
    'teddy': 'Bread grant, Take Offering, native target picker, Bread consumption, Teddy return, Magic Skull and hold release',
    'crop_discovery': 'Population producer, crop discovery/reward, native collection and persistent Wheat knowledge',
    'crop_use': 'Controller-built ordinary field, actual targeting, native 82->92 conversion, Wheat consumption and knowledge',
    'music': 'Kasandora Music grant/collection, world travel, Bloodpool disputes, native Music/audio use and hold release',
    'plague': 'Focused native Herb use, consumption, plague event completion and hold release',
    'herb_chain': 'Marahna native Herb discovery/collection, travel, Kasandora plague, actual Herb use and hold release',
    'pyramid': 'Native Rain menu, targeting/effect/SP debit, Pyramid exposure and Act II request',
    'tablet_take': 'Collect the actually earned Kasandora Tablet after ordinary inventory-slot management',
    'tablet_use': 'Travel to Marahna, native Tablet use/consumption and quest prerequisite activation',
    'tablet_finish': 'Wait through the actual native adventure timer, next-event activation and dialogue',
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def word(data, offset):
    return int.from_bytes(data[offset:offset + 2], 'little')


def held(data, item):
    return data[0x2a2:0x2aa].count(item)


def markers(case, data, obs):
    if case == 'teddy':
        return data[0x1918d] == 1 and bool(data[0x19123] & 2) and word(data, 0x17cf1) == 0 and held(data, 7) == 0 and data[0x255:0x25d].count(14) == 1
    if case in ('plague', 'herb_chain'):
        return data[0x1919a] == 1 and bool(data[0x19128] & 8) and word(data, 0x17cf3) == 0 and held(data, 9) == 0
    if case == 'music':
        return data[0x191a5] == 1 and bool(data[0x19124] & 0x80) and bool(data[0x19127] & 8) and word(data, 0x17cf1) == 0 and held(data, 11) == 0
    if case == 'pyramid':
        return bool(data[0x19110] & 0x80) and bool(data[0x19128] & 0x80) and word(data, 0x209) == 1 and word(data, 0x16b1c) == 1
    if case == 'crop_discovery':
        return data[0x19193] == 1 and bool(data[0x19123] & 4) and held(data, 8) == 1
    if case == 'crop_use':
        field = obs['new_field']
        off = field['address'] - 0x7e0000
        return data[0x19193] == 1 and held(data, 8) == 0 and data[off] == field['x'] and data[off + 1] == field['y'] and data[off + 2] & 0x9f == 0x92
    if case == 'tablet_take':
        return held(data, 13) == 1 and 13 not in data[0x25e:0x266]
    if case == 'tablet_use':
        return held(data, 13) == 0 and bool(data[0x19117] & 8)
    if case == 'tablet_finish':
        return held(data, 13) == 0 and bool(data[0x1912f] & 8) and bool(data[0x19117] & 4)
    raise ValueError(case)


def contracts(case, obs):
    calls = obs['callbacks']
    count = lambda name: calls.get(name, 0)
    uses = obs['native_use_items']
    if case == 'teddy':
        return obs['hold_seen'] and obs['native_reward_seen'] and uses.get('7') == 1 and all(count(pc) > 0 for pc in ('018D15', '0193DC', '019D44', '03EA97', '03EAD5'))
    if case == 'crop_discovery':
        return obs['native_reward_seen'] and count('03EA72') == 1 and count('018D15') > 0
    if case == 'crop_use':
        return uses.get('8') == 1 and count('0193DC') == 1 and count('03BEA3') == 1 and obs['new_field']['flags_before'] == 0x82 and obs['new_field']['flags_after'] & 0x9f == 0x92
    if case == 'music':
        return obs['hold_seen'] and obs['native_reward_seen'] and uses.get('11') == 1 and all(count(pc) == 1 for pc in ('03ECF3', '019E82', '019EA6', '03EB44'))
    if case in ('plague', 'herb_chain'):
        return obs['hold_seen'] and uses.get('9') == 1 and all(count(pc) == 1 for pc in ('019E03', '019E1D', '03EDE3')) and (case != 'herb_chain' or obs['native_reward_seen'] and count('03F0F6') == 1)
    if case == 'pyramid':
        return count('019754') == 1 and count('0197E5') == 1 and count('03FAB8') == 1 and obs['initial']['sp'] - obs['final']['sp'] == 20
    if case == 'tablet_take':
        return count('018D15') > 0 and bytes.fromhex(obs['initial']['held_hex']).count(13) == 0 and bytes.fromhex(obs['final']['held_hex']).count(13) == 1
    if case == 'tablet_use':
        before, after = Counter(bytes.fromhex(obs['initial']['held_hex'])), Counter(bytes.fromhex(obs['final']['held_hex']))
        before[13] -= 1
        before[0] += 1
        return uses.get('13') == 1 and count('019EB8') == 1 and count('019ED6') == 1 and before == after and not obs['initial']['marahna_tablet_prerequisite'] and obs['final']['marahna_tablet_prerequisite']
    if case == 'tablet_finish':
        return count('03F180') == 1 and count('03F14C') >= 500
    return False


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--smoke', nargs='+', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--text', type=Path, required=True)
    a = p.parse_args()
    smokes = [json.loads(path.read_text()) for path in a.smoke]
    smoke_rows = {row['case']: row for report in smokes for row in report['runs']}
    checks, rows = {}, []

    def check(name, passed, detail=None):
        checks[name] = {'passed': bool(passed), 'detail': detail}

    for report in smokes:
        check('final_rom_smoke_' + Path(report['runs'][0]['cold']).name, report['passed'] and report['rom_sha256'] == FINAL)
    for case in NAMES:
        run, town = CASES[case]
        path = PLAY / run
        m = json.loads((path / 'run.json').read_text())
        obs = m['observations']
        data = (path / 'wram.bin').read_bytes()
        script = (path / 'controller.lua').read_text()
        fixture = list(csv.DictReader((path / 'fixture.tsv').open(), delimiter='\t'))
        seed = obs['seeded_prerequisites']
        check(case + '_completed_identified_native_run', m['completed'] and obs['passed'] and m['input_sram_unchanged']
              and not m['cheats'] and sha(path / 'controller.lua') == m['script_sha256']
              and all(token not in script for token in ('emu.setState(', 'emu.addCheat(')))
        check(case + '_prerequisites_fully_declared', bool(m['fixtures']) == seed and len(fixture) == obs['fixture_byte_writes']
              and all(row['frame'] == '10' for row in fixture) and (len(fixture) > 0 if seed else len(fixture) == 0),
              {'seeded': seed, 'byte_writes': len(fixture), 'fixture_file': str(path / 'fixture.tsv')})
        check(case + '_actual_dialogue_controller_commit', contracts(case, obs) and markers(case, data, obs), obs['callbacks'])
        check(case + '_real_native_save_checksum', obs['completed_native_saves'] == 1 and obs['callbacks'].get('03A837') == 1
              and classify(path / 'sram.bin')['checksum_valid'])
        smoke = smoke_rows[case]
        cp, ep = Path(smoke['cold']), Path(smoke['entry'])
        cm, em = (json.loads((where / 'run.json').read_text()) for where in (cp, ep))
        cold, entered = (where.joinpath('wram.bin').read_bytes() for where in (cp, ep))
        check(case + '_final_q03_fresh_native_continue', smoke['completed'] and smoke['native_continue_calls'] == 1
              and cm['resume'] is None and cm['rom_sha256'] == FINAL and em['rom_sha256'] == FINAL
              and cm['sram']['sha256'] == sha(path / 'sram.bin') and not cm['fixtures'] and not em['fixtures']
              and markers(case, cold, obs))
        check(case + '_final_q03_native_reentry_preserves_quest', smoke['entered_town'] and markers(case, entered, obs)
              and town in em['observations']['towns_visited'])
        rows.append({'case': case, 'setup': 'Seeded early prerequisites; inventory/flags listed in fixture.tsv' if seed else 'No new fixture writes; controller-derived earned Tablet checkpoint chain',
                     'fixture_byte_writes': len(fixture), 'description': DESCRIPTIONS[case],
                     'source_run': str(path), 'source_rom_sha256': m['rom_sha256'], 'source_checkpoint': m['resume'],
                     'source_checkpoint_sha256': m['resume_sha256'], 'native_frames': obs['frames'],
                     'native_save': True, 'final_rom_cold_continue': str(cp), 'final_rom_reentry': str(ep),
                     'callbacks': obs['callbacks']})

    q1 = ROOT / 'candidate_v10finalqa01/simraiser_v10finalqa01.sfc'
    q3 = ROOT / 'candidate_v10finalqa03/simraiser_v10finalqa03.sfc'
    b1, b3 = q1.read_bytes(), q3.read_bytes()
    def span(first, last):
        off = lambda x: (x >> 16) * 32768 + (x & 65535) - 32768
        return slice(off(first), off(last) + 1)
    same = {f'{first:06X}-{last:06X}': b1[span(first, last)] == b3[span(first, last)]
            for first, last in ((0x018c00, 0x01a0ff), (0x03e092, 0x03fcff), (0x03a656, 0x03aa1f), (0x1f9e00, 0x1f9fff))}
    check('native_story_offering_save_and_wheat_code_unchanged_q01_to_q03', all(same.values()), same)
    report = {'passed': all(c['passed'] for c in checks.values()), 'case_count': len(rows),
              'seeded_case_count': sum(row['fixture_byte_writes'] > 0 for row in rows),
              'zero_fixture_case_count': sum(row['fixture_byte_writes'] == 0 for row in rows),
              'final_rom_sha256': FINAL, 'cases': rows, 'checks': checks,
              'limits': ['Seeded early prerequisites are dynamic integration tests, not naturally replayed early campaigns.',
                         'Fixtures only establish the declared early quest/inventory seam; menus, dialogue, targeting, native rewards, hold release and saves execute normally afterward.',
                         'No CPU teleports, skipped dialogue/effects, ongoing healing, monster suppression, growth-credit, population or clock injection is used; seeded inventory seams are explicitly listed.',
                         'The zero-fixture Tablet chain follows the previously genuinely earned Kasandora Tablet; its earlier online author campaign history remains unknown.',
                         'Final q03 checks cold-load actual saved SRAM, then reenter towns; they do not resume old-ROM instruction stacks.',
                         'Blocked navigator, targeting and obsolete-observer experiments remain separate and are excluded. No product defect was established by those attempts.']}
    with a.output.open('x', encoding='utf-8') as h:
        h.write(json.dumps(report, indent=2) + '\n')
    lines = ['SimRaiser remaining native story tests', '', 'Final q03 ROM SHA-256: ' + FINAL, '',
             f"{len(rows)} dynamic cases; {report['seeded_case_count']} explicitly seeded prerequisite cases, {report['zero_fixture_case_count']} zero-fixture Tablet cases.",
             f"Independent assertions: {sum(c['passed'] for c in checks.values())}/{len(checks)}.", '',
             'Interactive runs span q01/q02/q03 as identified per case. Native story/offering/save/Wheat code compares unchanged across those candidates.',
             'Every listed case completes an actual native Progress Log write, then fresh q03 cold Continue and real Observe People reentry.', '']
    for row in rows:
        lines += [row['case'] + ': ' + row['description'], '  Setup: ' + row['setup'] + f" ({row['fixture_byte_writes']} fixture bytes).",
                  '  Native gameplay ROM SHA-256: ' + row['source_rom_sha256'],
                  '  Evidence: ' + row['source_run'], '  Final continuation: ' + row['final_rom_reentry'], '']
    lines += ['Limits:'] + ['- ' + text for text in report['limits']]
    with a.text.open('x', encoding='utf-8') as h:
        h.write('\n'.join(lines) + '\n')
    print(json.dumps({'passed': report['passed'], 'cases': len(rows), 'checks': len(checks),
                      'failed': [name for name, result in checks.items() if not result['passed']]}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
