"""Gate and stage the final patch, native media and forum text; never publishes."""
from pathlib import Path
import csv
import hashlib
import json
import shutil
import sys
import zipfile
import zlib
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PLAY = ROOT / 'playtest'
OUT = ROOT / 'artifacts/v1_0_final'
ROM = ROOT / 'candidate_v10finalqa04/simraiser_v10finalqa04.sfc'
EXPECTED = 'cd9797a766f246c1e0f37d0cbd6867d2f6b22d84e7171147d671156919db3127'
REPO = 'https://github.com/RetchERez/SimRaiser-Patch'
RAW = 'https://raw.githubusercontent.com/RetchERez/SimRaiser-Patch/main/media/'

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(name):
    return json.loads((PLAY / name).read_text())

def prepare():
    rom = ROM.read_bytes()
    assert digest(ROM) == EXPECTED
    gates = {}
    def gate(name, value):
        gates[name] = bool(value)
        assert value, name

    for name, path in {
        'planner_controls_previews_housing_roads': 'final_planner_finalqa04c_assertions.json',
        'save_continue_and_payload_matrix': 'final_save_finalqa04_report.json',
        'independent_save_semantics': 'final_save_finalqa04_payload_oracle.json',
        'food_policy_574': 'optional_food_finalqa04/report.json',
        'native_progression_1159': 'optional_food_progression_finalqa04/report.json',
        'angel_preview_56': 'final_focused_finalqa04_report.json',
        'NMI_stack_input_145': 'remaining_nmi_guard_finalqa04/report.json',
        'all_twelve_action_entries_controls': 'final_action_finalqa04b_report.json',
    }.items():
        report = read(path)
        gate(name, report['passed'])
        identity = report.get('rom_sha256') or report.get('inputs', {}).get('rom', {}).get('sha256') or report.get('rom', {}).get('sha256')
        if identity:
            gate(name + '_final_hash', identity == EXPECTED)
    hold = dict(line.split('=', 1) for line in (PLAY/'remaining_hold_green04/summary.txt').read_text().splitlines())
    gate('demolition_hold_72', hold['cases'] == hold['completed'] == '72' and hold['failures'] == '0')
    gate('demolition_hold_final_hash', read('remaining_hold_green04/run.json')['rom_sha256'] == EXPECTED)
    gate('all_six_natural_starter_loops', read('settlement_towns_natural_road_green03_report.json')['passed'])
    gate('all_six_visible_audible_growth_bounded_audit', read('settlement_towns_natural_growth_finalqa04_coverage_report.json')['passed'])
    gate('actual_kasandora_708_Tablet', read('remaining_capacity_report.json')['passed'])
    gate('ten_dynamic_story_cases_64_assertions', read('remaining_story_validation02.json')['passed'])
    story = read('online_remaining_finalqa04_smoke.json')
    gate('all_ten_story_saves_fresh_final_hash', story['passed'] and story['rom_sha256'] == EXPECTED and len(story['runs']) == 10)
    gate('Aitos_actual_ActII_clear_save_reload', read('online_aitos_act2_report/verification.json')['passed'])
    ending = read('online_endgame_report/report.json')
    gate('normal_resource_ending', ending['normal_resource_ending']['verified'])
    gate('final_hash_ending_compatibility', read('online_endgame_report/verification_qa04.json')['passed'])
    north = read('online_northwall_report.json')
    gate('Northwall_actual_boss_first_residents', north['source_unchanged'] and north['boss_cleared'] and north['new_town_handoff_verified'])
    gate('Northwall_completed_validation', north['status'] == 'passed' and north['final_candidate_sha256'] == EXPECTED and all(north[k] for k in ('actual_arrival_verified','native_save_verified','native_cold_continue_verified','reentry_verified')))
    ring_names = ('online_ring_clear_finalqa04', 'online_ring_save_finalqa04', 'online_ring_cold_finalqa04', 'online_ring_reentry_finalqa04')
    def index(x, y): return x//16*256+y//16*512+y%16*16+x%16
    for name in ring_names:
        gate(name, read(name+'/run.json')['completed'])
    for name in (ring_names[0], ring_names[3]):
        ram = (PLAY/name/'wram.bin').read_bytes()
        i = index(12,15)
        gate(name+'_native_grass_not_restamped', ram[0x12000+i] == 8 and (ram[0x1a000+i//4] >> (i%4*2))&3 == 2)
    gate('portable_rebuild_identical', (ROOT/'rebuilt_finalqa04/simraiser_v1_0.sfc').read_bytes() == rom)
    sys.path.insert(0, str(ROOT/'portable_settlement_v10_finalqa04'))
    import engine
    base = Path('D:/SNES/Roms/ActRaiser (USA).sfc').read_bytes()
    patch = ROOT/'candidate_v10finalqa04/patch_only/simraiser_v10finalqa04.ips'
    gate('clean_base_identity', len(base) == 0x100000 and zlib.crc32(base)&0xffffffff == 0xeac3358d and hashlib.sha1(base).hexdigest() == 'e8365852cc20178d42c93cd188a7ae9af45369d7')
    gate('IPS_roundtrip', engine.apply_ips(base, patch.read_bytes()) == rom)
    gate('SNES_checksum', int.from_bytes(rom[0x7fdc:0x7fde],'little') ^ int.from_bytes(rom[0x7fde:0x7fe0],'little') == 65535 and sum(rom)&65535 == int.from_bytes(rom[0x7fde:0x7fe0],'little'))
    capture = json.loads((ROOT/'artifacts/simraiser_v1_0_building_10s_capture.json').read_text())
    gate('purposeful_native_10s_GIF', capture['duration_ms'] == 10000 and capture['native_resolution'] == [256,224] and capture['pixel_exact_to_selected_raw_source_frames'] and capture['frame_rate'] == 10 and capture['rom_sha256'] == EXPECTED and capture['gif_sha256'] == digest(ROOT/'artifacts/simraiser_v1_0_building_10s.gif'))
    source = read('fillmore_build_native15s_finalqa04_v2/report.json')
    gate('recorded_road_house_walker_really_work', source['roads_connected'] and source['houses'] == 1 and source['final_population'] == 6 and source['native_person_positions'] >= 4)
    timing = PLAY/'remaining_native_continuous_finalqa01'
    gate('continuous_native_Fillmore_four_lairs_ActII', read('remaining_native_continuous_finalqa01/run.json')['native_act2_ground_reached'])
    for filename in ('preview-timing.tsv','dma-timing.tsv'):
        rows = list(csv.DictReader((timing/filename).open(),delimiter='\t'))
        gate(filename+'_sampled_VBlank', rows and all(225 <= int(r['scanline']) <= 261 or r['forced_blank'] == 'true' for r in rows))

    OUT.mkdir(exist_ok=False)
    package = OUT/'package'
    (package/'patch_only').mkdir(parents=True)
    shutil.copyfile(patch, package/'patch_only/simraiser_v1_0.ips')
    readme = (ROOT/'public_simraiser_v1_0/repository/README.txt').read_text()
    readme = readme.replace('Roads connect to neighboring roads and structures.', 'Road artwork joins neighboring roads and bridge ends; buildings sit beside it.\nLogical road access still reaches adjacent homes. Each town starts with the\noriginal road loop around its temple; saved edits to that loop are preserved.')
    readme = readme.replace('Kasandora 706/906', 'Kasandora 708/906')
    start = readme.index('VERIFICATION\n')
    end = readme.index('PATCHED ROM IDENTIFICATION\n',start)
    readme = readme[:start]+'''VERIFICATION
Tested in Mesen2.1.1: construction and previews, natural road corners/joins,
six-town starter loops, visible walking residents and native arrival sound,
optional-food story thresholds, bridges/rivers, native menus and offerings,
Angel combat/input, native Save/cold Continue and saved town edits.
Controller runs verified Fillmore lair progression/ActII entry, Kasandora's
food-free708/Tablet, Northwall ActI/first town/Sun/settlement/save, Aitos
ActII clear/save/reentry, and Death Heim/Tanzra/epilogue/credits/THE END.
Some earlier quests use explicitly seeded prerequisites; stage runs use
earned checkpoint retries. This is not a single uninterrupted six-town
playthrough or a guarantee of perfect defense or every possible layout.
See TESTING.txt in the GitHub repository for exact scope and limitations.
Very dense synthetic layouts can briefly pause at growth cycles.

'''+readme[end:]
    old = readme[readme.index('PATCHED ROM IDENTIFICATION\n'):readme.index('\nThis archive contains')]
    readme = readme.replace(old, f'PATCHED ROM IDENTIFICATION\nCRC32: {zlib.crc32(rom)&0xffffffff:08X}\nSHA-256: {EXPECTED}\nIPS SHA-256: {digest(patch)}\n')
    readme = readme.replace('preserved. Water', 'preserved.\nWater').replace('Mesen2.1.1','Mesen 2.1.1').replace('ActII','Act II').replace('ActI/','Act I/').replace('food-free708/Tablet', 'food-free population of 708 and Tablet')
    (package/'README.txt').write_text(readme,encoding='utf-8')
    with zipfile.ZipFile(OUT/'simraiser_v1_0_release.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(package.rglob('*')):
            if p.is_file(): z.write(p,p.relative_to(package).as_posix())
    with zipfile.ZipFile(OUT/'simraiser_v1_0_release.zip') as z:
        gate('ZIP_patch_README_only', sorted(z.namelist()) == ['README.txt','patch_only/simraiser_v1_0.ips'] and z.testzip() is None)
    media = OUT/'media'
    (media/'screenshots').mkdir(parents=True)
    shutil.copyfile(ROOT/'artifacts/simraiser_v1_0_building_10s.gif',media/'simraiser_v1_0_building_10s.gif')
    screens = {
        '01_fillmore_temple.png':'fillmore_build_native15s_finalqa04_v2/after-observe.png',
        '02_connected_road.png':'fillmore_build_native15s_finalqa04_v2/still-315.png',
        '03_green_house_preview.png':'fillmore_build_native15s_finalqa04_v2/still-550.png',
        '04_new_empty_home.png':'fillmore_build_native15s_finalqa04_v2/frames/215.png',
        '05_settled_home.png':'fillmore_build_native15s_finalqa04_v2/still-899.png',
        '06_aitos_town.png':'online_aitos_clear_sim_visible18/final.png',
        '07_northwall_town.png':'online_northwall_arrival_reentry_early04/final.png',
    }
    for name, path in screens.items():
        with Image.open(PLAY/path) as im: gate(name+'_native_size', im.size == (256,224))
        shutil.copyfile(PLAY/path,media/'screenshots'/name)
    (media/'README.txt').write_text('SimRaiser v1.0 media - By Retch\nAll images are unscaled 256x224 Mesen game captures from the final ROM.\nThe GIF is exactly 10 seconds at 10 fps: original capture seconds 5 to 15.\nEvery other 20 fps source frame is omitted; retained frames are pixel-exact.\nIt shows a road extension/bend, green preview, placed empty home, actual\nwalking villager and settlement 2->6. No gameplay edits during recording.\nFillmore setup derives from a disclosed assisted Act I seed; Aitos/Northwall\nare controller-derived online-save branches with checkpoint retries.\nNative disasters/enemy attacks remain active. No audio is encoded in GIF.\n',encoding='utf-8')
    with zipfile.ZipFile(OUT/'simraiser_v1_0_media.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(media.rglob('*')):
            if p.is_file(): z.write(p,p.relative_to(media).as_posix())
    features = '''You plan the town while the Angel independently patrols and fights.

[b]Features[/b]
- Place free roads, empty houses, native production buildings, unlocked bridges, trees and rocks.
- Separate free cursor and camera, with green/red placement previews.
- Natural road corners, junctions and crossings; the original temple road loop is present.
- Villagers walk along connected roads and move into empty houses at the hourglass. The native arrival sound plays.
- Food supports larger populations; ordinary progression does not require food placement.
- Native miracles, offerings, story events and action stages remain part of the game.

[b]Controls[/b]
Select or the native Build menu opens Build Mode. D-pad moves, L/R chooses a tool, A places it, B goes back. Hold A to paint roads; occupied-home demolition requires a short hold.

[b]Patching[/b]
Apply the IPS to your own clean unheadered ActRaiser(USA), CRC32 EAC3358D. No gameplay Lua is required. Keep the IPS in patch_only/ to avoid accidental double patching. The download contains only the patch and README.txt.

[b]Testing[/b]
Tested in Mesen with controller-driven settlement, save/reload, story and action checks, including a normal-resource ending using earned checkpoint retries. Some diagnostic prerequisites are seeded. This is not a claim of a single uninterrupted campaign or perfect Angel defense. Exact scope is documented on GitHub.
'''
    for site, intro in [('romhacking_net','SimRaiser v1.0 - ActRaiser(USA) city-planning hack'),('retrogametalk','SimRaiser v1.0: build your own ActRaiser towns')]:
        text = '[b]'+intro+'[/b]\nBy Retch\n\n'+features+f'\n[b]Download v1.0[/b]\n[url={REPO}/releases/tag/v1.0]GitHub release - IPS and README[/url]\n[url={REPO}/blob/main/TESTING.txt]Testing notes[/url]\n\n[b]10-second native-resolution demonstration[/b]\n[img]{RAW}simraiser_v1_0_building_10s.gif[/img]\n\n[b]Screenshots[/b]\n'
        text += '\n'.join('[img]'+RAW+'screenshots/'+n+'[/img]' for n in screens)
        if site=='romhacking_net':
            text=(ROOT/'docs/rhdn_description_bbcode.txt').read_text().rstrip()
        (OUT/(site+'_bbcode.txt')).write_text(text.replace('ActRaiser(USA)','ActRaiser (USA)')+'\n',encoding='utf-8')
    report = {'passed':True,'version':'1.0','credit':'By Retch','rom_sha256':EXPECTED,'gates':gates,
              'screenshots':screens,'release_zip_sha256':digest(OUT/'simraiser_v1_0_release.zip'),
              'media_zip_sha256':digest(OUT/'simraiser_v1_0_media.zip'),
              'scope':'Exact final-hash checks plus explicitly identified unchanged-code predecessor evidence. Not an uninterrupted full campaign or universal balance guarantee.'}
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':True,'gates':len(gates),'release':str(OUT/'simraiser_v1_0_release.zip'),'screenshots':len(screens)},indent=2))

if __name__ == '__main__':
    prepare()
