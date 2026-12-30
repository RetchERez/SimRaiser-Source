"""Stage a reproducible v1.0 package only after explicit fresh verification."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
import zlib

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('--town-report',required=True,type=Path)
p.add_argument('--output',type=Path,default=ROOT/'simraiser_v1_0_release')
a=p.parse_args()
OUT=a.output.resolve()
assert OUT.parent==ROOT and not OUT.exists(),'Use a fresh project-local package folder'
P=ROOT/'playtest'
def load(name):return json.loads((P/name).read_text())
campaign=load('fresh_campaign_checks_report.json')
planner=load('final_planner_release_report.json')
actions=load('final_action_correct_menu_report.json')
saves=load('final_save_v1_report.json')
oracle=load('final_save_v1_payload_oracle.json')
towns=json.loads(a.town_report.read_text())
assert campaign['passed'] and campaign['accepted_cases']==2833
assert planner['passed'] and actions['passed'] and actions['cases']==12
assert saves['passed'] and oracle['passed']
assert towns.get('passed') is True,'Six-town integration requires explicit gameplay assertions'
assert len(towns['runs'])==6 and {row['town'] for row in towns['runs']}==set(range(6))
for row in towns['runs']:
    o=row['observations']
    assert all(o[key] for key in ('entered','house_seen','empty_seen','field_seen','growth_seen'))
    assert o['initial_population']>=2 and o['max_population']>o['initial_population'] and o['hourglasses']>0
rompath=ROOT/'candidate_v10recovered/simraiser_v10recovered.sfc'
rom=rompath.read_bytes();sha=hashlib.sha256(rom).hexdigest()
assert sha=='af0d2b76bfbe2bdca187044a457223768ec27c9e6d3c9b94c754ae7f7e958bc9'
assert actions['rom_sha256']==sha and planner['rom_sha256']==sha
assert campaign['inputs']['rom']['sha256']==sha
assert saves['inputs']['rom']['sha256']==sha
assert towns['rom_sha256']==sha
timing=list(csv.DictReader((P/'final_timing/preview-state.tsv').open(),delimiter='\t'))
lines=[int(r['line']) for r in timing if r['event']=='native_nmi_done']
assert len(lines)>=3000 and all(225<=n<=261 for n in lines)
growth=(P/'final_natural_2/wram.bin').read_bytes()
assert int.from_bytes(growth[0x21c:0x21e],'little')==70
assert growth[0x1919e]==1 and int.from_bytes(growth[0x205:0x207],'little')==1
assert all(int.from_bytes(growth[0x195c8+i*2:0x195ca+i*2],'little')&0x8000 for i in range(4))
act2=(P/'final_natural_act2_entry/wram.bin').read_bytes()
assert act2[0x18]==1 and act2[0x19]==2
quick=saves['quickstart']
starter=Path(quick['reentered_state']);save=Path(quick['native_save'])
assert hashlib.sha256(starter.read_bytes()).hexdigest()==quick['state_sha256']
assert hashlib.sha256(save.read_bytes()).hexdigest()==quick['sram_sha256']
assert len(save.read_bytes())==32768
OUT.mkdir();(OUT/'patch_only').mkdir();(OUT/'builder').mkdir();(OUT/'evidence').mkdir()
(OUT/'simraiser_v1_0.sfc').write_bytes(rom)
shutil.copy2(rompath.parent/'patch_only/simraiser_v10recovered.ips',OUT/'patch_only/simraiser_v1_0.ips')
shutil.copy2(starter,OUT/'simraiser_v1_0_fillmore.mst')
shutil.copy2(save,OUT/'simraiser_v1_0.srm')
shutil.copy2(ROOT/'tools/verify_release.py',OUT/'verify_package.py')

from export_builder import export_builder
export_builder(ROOT,OUT/'builder')

reports=['fresh_campaign_checks_report.json','final_planner_complete_assertions.json','final_planner_release_report.json',
 'final_housing_native_credits_assertions.json','final_action_correct_menu_report.json',
 'final_save_v1_report.json','final_save_v1_payload_oracle.json','final_save_v1_evidence.json',
 'final_combat_metrics.json']
for name in reports:shutil.copy2(P/name,OUT/'evidence'/name)
shutil.copy2(a.town_report,OUT/'evidence/six_town_integration.json')
shutil.copy2(ROOT/'evidence/reconstruction.json',OUT/'evidence/reconstruction.json')
shutil.copy2(P/'rebuild_seed_native_free/seed-provenance.json',OUT/'evidence/seed-provenance.json')
(OUT/'evidence/timing.json').write_text(json.dumps({'samples':len(lines),'min_scanline':min(lines),'max_scanline':max(lines),'all_in_vblank':True},indent=2))
# Retain raw fresh results without emulator executables, save snapshots or gameplay Lua.
for folder in P.iterdir():
    manifest=folder/'run.json'
    if not folder.is_dir() or not folder.name.startswith(('final_','rebuild_checks_20261203_')) or not manifest.exists():continue
    if not json.loads(manifest.read_text()).get('completed'):continue
    if folder.name.startswith(('final_action_town','final_planner_housing_','final_towns_native_','final_towns_native2_')):continue
    dest=OUT/'evidence'/folder.name;dest.mkdir()
    for file in folder.iterdir():
        if file.is_file() and (file.suffix in ('.json','.tsv') or file.name=='summary.txt'):
            shutil.copy2(file,dest/file.name)
    if (folder/'final.png').exists():shutil.copy2(folder/'final.png',dest/'final.png')
    if (folder/'probe.lua').exists():shutil.copy2(folder/'probe.lua',dest/'probe.lua.txt')

readme='''SimRaiser v1.0
By Retch

Open simraiser_v1_0.sfc. No patching or Lua needed.
Keep the IPS inside patch_only/ to avoid automatic double-patching.

CONTROLS
D-pad: move the independent cursor; the camera follows the cursor.
SELECT or L+R: toggle Build. The native town menu also offers Build.
L/R: choose an unlocked structure/tool. A: apply. B: leave Build.
Hold A and move to paint roads. Hold briefly to clear an occupied home.
X acknowledges unlock notices. X/Y never place or switch structures.
Native dialogue/menu/picker controls remain available.

BUILDING
Construction, decoration and demolition are free. Native miracles retain SP.
Houses start empty; native hourglass cycles admit residents when food,
returned souls and story conditions permit. The town never auto-builds.
Native structures unlock progressively. Trees and rocks are also placeable.
Green native-art preview means valid; red means blocked. Large structures
require their full2x2 footprint. Roads connect around destinations and bridge
axes. Rivers, the temple and bridges are protected. Bridges require unlocks.
Finished ruins can be built over. The Angel guards and fires cardinal arrows
while evading; it can take damage and briefly run out of health.

HUD
Top: selected tool and controls. Bottom: one short relevant message.
Blocked-action messages stay until resolved; unlock notices wait for X.

SAVE/QUICKSTART
Use native Progress Log. The included32KiB.srm is an optional clean Fillmore
quickstart, verified through cold Continue. Back up your own save before
copying it. The .mst is an optional Mesen2.1.1 starter for this exact ROM.
You can also start a normal New Game and play the action stages.

BUILD/TEST
Portable builder: python builder/build_simraiser_v1_0.py "clean_base.sfc"
Clean ActRaiser USA unheadered1MiB: CRC EAC3358D,
SHA1 E8365852CC20178D42C93CD188A7AE9AF45369D7.
See TEST_REPORT.txt for measured coverage and disclosed assistance.
'''
(OUT/'README.txt').write_text(readme,encoding='utf-8')
report=f'''SimRaiser v1.0 final verification â€” By Retch
Prepared December2,2026 (America/Los_Angeles)

ROM CRC32: {zlib.crc32(rom)&0xffffffff:08X}
ROM SHA256: {sha}
Reconstructed binary exactly matches the last recorded October v1.0.

FRESH MESEN2.1.1 CHECKS
2833 native/synthetic boundary checks passed:1920 town,857 story,
and56 Angel input/aim/cadence/preview-retention checks.
Planner controls, compact/persistent HUD, native-art green/red footprints,
blocked-cell feedback,23 road artwork/protection scenarios, and native
empty-house/admission checks passed. The housing test first earned returned
souls through ordinary Angel combat, then isolated admission from monsters;
food, population and clock were never seeded in that housing test.
12 native ActI/II menu/entry/control cases passed across all six regions.
27 save/payload checks passed across32 fresh emulator runs, including11
corruption/legacy/precedence cases. Native Save/Continue preserved vacant
and occupied houses, all128 native records, roads, trees, rocks and bridges.
Six-town native SIM/placement/admission integration results are recorded in
evidence/six_town_integration.json with explicit gameplay predicates.
Timing: {len(lines)} sampled native NMI finishes at scanlines{min(lines)}..{max(lines)}, all in VBlank.

CONTROLLER PROGRESSION
Fillmore progressed from population2to70, earned Bridge, placed a real
bridge, sealed all four lairs, triggered the native ActII request, and
entered native FillmoreActII through ordinary menus. No SIM memory/CPU,
growth-credit, population, eligibility or clock edits in this continuation.
The initial ActI seed used HP assistance and a single player-position fixture
before a native boss/CLEAR; subsequent native introduction/save were real.

MEASURED ANGEL LIMITS
In the first18000-frame controller scenario, Angel had10 native damage
events and24zero-HP samples out of600 (sampled every30frames), recovered
and ended at6HP. The second18000frames had no damage events, no zero-HP
samples and ended at8HP. It is capable and imperfect, not invulnerable.

SCOPE AND ASSISTANCE
Synthetic town/story/eligibility/preview cases are not natural campaign
completion. Save isolation suppressed monsters and seeded bridge eligibility;
the occupied-house save case additionally supplied native food/soul resources.
Six-town integration uses disclosed world-entry eligibility setup. Northwall
uses one-time level16 health/SP stats matching native level awards (23HP,
320SP), followed by actual Sun casts and native weather clearing. It receives
no ongoing healing, growth credits, food, population or clock edits. Native
Skull earthquakes remain active and can destroy low-grade structures.
Complete unassisted action stages/bosses, a natural start-to-ending campaign,
the final fight/ending and campaign-wide balance remain unverified.
Earlier failed harness runs are not accepted passes; their corrections are
documented in the authoritative reports. No claim of human manual testing.

REPRODUCIBILITY
Publication requires byte-identical portable rebuild, clean-base IPS round
trip, manifest digests, patch-only IPS placement, no gameplay Lua, ZIP
integrity/extracted verification and private GitHub visibility checks.
'''
(OUT/'TEST_REPORT.txt').write_text(report,encoding='utf-8')
manifest={'version':'1.0','credit':'By Retch','rom_crc32':f'{zlib.crc32(rom)&0xffffffff:08X}',
 'rom_sha1':hashlib.sha1(rom).hexdigest().upper(),'rom_sha256':sha,'state_rom_sha256':sha,'sram_bytes':32768}
manifest['files']={f.relative_to(OUT).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(OUT.rglob('*')) if f.is_file()}
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
print('Staged',OUT)
