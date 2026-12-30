"""Gate, package and stage v1.2; no publishing and no ROM in public artifacts."""
from pathlib import Path
import csv,hashlib,io,json,shutil,sys,zipfile,zlib
from PIL import Image,ImageChops
ROOT=Path(__file__).resolve().parents[1];PLAY=ROOT/'playtest';OUT=ROOT/'artifacts/v1_2_final'
ROM=ROOT/'candidate_v1_2/simraiser_v1_2.sfc';SHA='d48e734b1d5ad8b54dff7bed7ec08859a358d384a4e04fb0c42b79d194ee337b'
REPO='https://github.com/RetchERez/SimRaiser-Patch'
NAMES=('fillmore','bloodpool','kasandora','aitos','marahna','northwall')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def stage():
 gates={}
 def gate(name,ok):gates[name]=bool(ok);assert ok,name
 gate('exact_ROM',sha(ROM)==SHA)
 reports={'maximum_population_all_six':'maxpop_v12_final01_report.json','independent_maximum_oracle':'maxpop_v12_final01_oracle.json','max_save_towns_0_2':'online_v12_max_save01_report.json','max_save_towns_3_5':'online_v12_max_save02_report.json','counter_all_six_after_reload':'v12_counter_reloaded_report.json','counter_eleven_boundaries':'v12_counter_full01_report.json','planner_six_groups':'v12_planner01_assertions.json','food_policy_574':'optional_food_v12_01/report.json','native_progression_1159':'optional_food_v12_story01/report.json','native_focused_1921':'v12_campaign01_report.json','NMI_145':'v12_nmi01/report.json','action_entries_12':'v12_action01_report.json','save_20':'final_save_v12_01_report.json','save_oracle_7':'final_save_v12_01_payload_oracle.json','hint_ownership_6':'v12_hint01_assertions.json','placement_fifteen':'v12_placement01_report.json','timing':'v12_timing_report.json','binary_scope':'v12_binary_scope.json'}
 for name,path in reports.items():gate(name,read(PLAY/path)['passed'])
 for folder,count in [('v12_growth_access01',1730),('v12_arrival_gates02',1152),('v12_demolition01',72)]:
  m=read(PLAY/folder/'run.json');s=dict(line.split('=',1)for line in(PLAY/folder/'summary.txt').read_text().splitlines())
  gate(folder,m['completed']and m['rom_sha256']==SHA and s['cases']==s['completed']==str(count)and s['failures']=='0')
 maxima=read(PLAY/'maxpop_v12_final01_report.json');gate('six_completed_cap_runs',len(maxima['runs'])==6)
 for row in maxima['runs']:
  n=NAMES[row['town']];o=row['observations'];gate(n+'_exact_ROM_and_actual_growth',row['rom_sha256']==SHA and row['passed']and o['growth_steps']==o['sound_requests']==o['apu_forwards']==12 and o['cap_extra_hourglasses']>=3 and not o['overflow'])
 for n in NAMES:
  m=read(PLAY/('v12_counter_reloaded_'+n)/'run.json');gate(n+'_restored_counter_ROM',m['completed']and m['rom_sha256']==SHA)
 gate('portable_rebuild_exact',(ROOT/'rebuilt_v1_2_final/simraiser_v1_2.sfc').read_bytes()==ROM.read_bytes())
 sys.path.insert(0,str(ROOT/'portable_v1_2_final'));import engine
 base=(ROOT/'recovery/clean_base.sfc').read_bytes();patch=ROOT/'candidate_v1_2/patch_only/simraiser_v1_2.ips'
 gate('clean_base',hashlib.sha1(base).hexdigest()=='e8365852cc20178d42c93cd188a7ae9af45369d7')
 gate('IPS_roundtrip',engine.apply_ips(base,patch.read_bytes())==ROM.read_bytes())
 b=bytearray(ROM.read_bytes());engine.fix_checksum(b);gate('SNES_checksum',bytes(b)==ROM.read_bytes())
 capture=PLAY/'fillmore_v12_final02';r=read(capture/'report.json');gif=OUT/'media/simraiser_v1_2_building_10s.gif'
 gate('fresh_GIF_and_real_road_house_arrival',r['rom_sha256']==SHA and r['gif_sha256']==sha(gif)and r['roads_connected']and r['houses']==1 and r['final_population']==6 and r['native_person_positions']>=4)
 raw=sorted((capture/'frames').glob('*.png'))[100:300:2]
 with Image.open(gif)as im:
  duration=source=0
  for n in range(im.n_frames):
   im.seek(n);d=im.info['duration'];assert im.size==(256,224)
   while source*100<duration+d:
    assert ImageChops.difference(im.convert('RGB'),Image.open(raw[source]).convert('RGB')).getbbox()is None;source+=1
   duration+=d
  gate('10s_native_pixel_exact_GIF',duration==10000 and source==100)
 screens={'01_fillmore_temple.png':capture/'after-observe.png','02_connected_road.png':capture/'still-315.png','03_green_house_preview.png':capture/'still-550.png','04_new_empty_home.png':capture/'frames/215.png','05_settled_home.png':capture/'still-899.png','06_aitos_town.png':PLAY/'v12_max_photo_aitos/final.png','07_northwall_town.png':PLAY/'v12_max_photo_northwall/final.png'}
 for sub in ('screenshots','max_population'):(OUT/'media'/sub).mkdir(parents=True,exist_ok=True)
 for name,source in screens.items():
  with Image.open(source)as im:gate(name+'_native',im.size==(256,224))
  shutil.copyfile(source,OUT/'media/screenshots'/name)
 for n in NAMES:
  source=PLAY/('v12_max_photo_'+n)/'final.png';m=read(source.parent/'run.json')
  with Image.open(source)as im:gate(n+'_maximum_native_screenshot',im.size==(256,224)and m['completed']and m['rom_sha256']==SHA and read(PLAY/'v12_max_photos_report.json')['passed'])
  shutil.copyfile(source,OUT/'media/max_population'/(n+'.png'))
 (OUT/'media/README.txt').write_text('SimRaiser v1.2 - By Retch\nSeven fresh native 256x224 screenshots, six maximum-town screenshots and a\nten-second native 256x224/10fps GIF. All from ROM SHA-256 '+SHA+'\nMaximum towns use prepared late-game layouts, twelve actual families each,\nthen native Save/cold Continue/reentry. See TESTING.txt for scope/setup.\n',encoding='utf-8')
 package=OUT/'package';(package/'patch_only').mkdir(parents=True,exist_ok=True);shutil.copyfile(patch,package/'patch_only/simraiser_v1_2.ips')
 text='''SIMRAISER v1.2
By Retch

A native ActRaiser (USA) town-planning hack. You place the town while the
Angel patrols and fights. Original action stages remain. No gameplay Lua.

NEW IN v1.2
Completed towns keep filling homes after all four lairs are sealed, even
when leftover growth credits run out. Before sealing, the normal credit
requirement remains. Roads, story holds and population/food caps still apply.

BUILDINGS n/128 shows used native building slots in the existing two-row
Build HUD. /128 stays right-aligned; the label moves left at 10 and 100.
Houses (including empty homes), production and bridges count. Roads, trees,
rocks and the temple do not use these slots. Clear a building to free one.

INSTALL
Apply patch_only/simraiser_v1_2.ips to your own clean unheadered ActRaiser
(USA) ROM, 1,048,576 bytes. CRC32 EAC3358D.
Base SHA-1: E8365852CC20178D42C93CD188A7AE9AF45369D7
Apply to a clean ROM, not over another SimRaiser version.
The patched ROM is 2,097,152 bytes with 32 KiB SRAM. Keep the IPS inside
patch_only/ so your emulator does not automatically apply it twice.

SAVES
Existing v1.0/v1.1 battery saves are compatible. Back up the save, then use
native Progress Log and Continue. If the ROM filename changes, copy/rename
the battery save to match the new ROM basename or use the emulator's save
import option. Do not migrate emulator save states between ROM versions.

CONTROLS
SELECT or the native Build menu: enter/leave Build Mode.
L+R together: backup toggle. D-pad: move the separate cell cursor/camera.
L/R: choose an unlocked tool. A: place. Hold A to paint roads or clear.
B: leave Build Mode. X: acknowledge an unlock notice.
Occupied homes require a short A hold to confirm clearing.
SELECT = BUILD appears during free town play. Native menus/dialogue retain
their normal controls. Building is free; miracles keep native SP costs.

BUILDING AND PEOPLE
Place roads, empty homes, native production buildings, unlocked bridges,
trees and rocks. Green/red previews show valid/blocked footprints. Production
buildings need all four cells of a 2x2 area clear. Roads join other roads and
bridge ends; homes sit beside them. Each temple has its original road loop.
Saved edits to that loop remain yours. Ruins can be rebuilt directly.
Rivers and the temple are protected. Bridges require the native unlock and
a suitable crossing; move along the river until the preview turns green.

New homes start empty. At the hourglass, villagers walk from the temple over
connected roads and fill homes on arrival, with the original growth sound.
Disconnected houses remain empty. Native story holds still stop growth.
Food is optional for ordinary progression, and needed for full population.
Level-3 homes hold eight residents. Existing homes retain their tier until
you clear/rebuild them. The town does not place buildings automatically.

Food-free/full population caps:
Fillmore 698/922; Bloodpool 674/890; Kasandora 708/906;
Aitos 570/754; Marahna 410/538; Northwall 490/650.
These are SimRaiser caps, not original-game maximum-population claims.
Lairs seal at population 10 or more when a temple-connected road reaches
their area. An occupied home beside a lair is not required.

TESTING
All six towns reach their caps in Mesen through twelve actual families each,
then retain population/buildings/roads after native Save/cold Continue and
reentry. Prepared late-game layouts supply the initial conditions; growth,
walking, sound and clocks run normally without ongoing resource/population
injections. This is not six new campaigns from population two.
Counter transitions, food/progression, native menus, action entry, NMI,
Save/Continue and preview timing pass fresh regressions. Details, exact scope
and limitations are in TESTING.txt on GitHub. No zero-bug/perfect-defense claim.

PATCHED ROM IDENTIFICATION
CRC32: 63EF45A9
SHA-256: '''+SHA+'\nIPS SHA-256: '+sha(patch)+'''

This ZIP contains only the patch and this README. No game ROM, save,
emulator state, emulator or gameplay Lua is distributed.
'''
 (package/'README.txt').write_text(text,encoding='utf-8')
 for src,dst in [('docs/v1_2_testing.txt','TESTING.txt'),('docs/v1_2_bug_report.txt','BUG_REPORT.txt')]:shutil.copyfile(ROOT/src,OUT/dst)
 rhdn=(ROOT/'docs/rhdn_description_bbcode.txt').read_text(encoding='utf-8');gate('RHDN_supported_format','[img]'not in rhdn.lower()and 'v1.2'in rhdn and '/v1.1/'not in rhdn)
 (OUT/'romhacking_net_bbcode.txt').write_text(rhdn,encoding='utf-8')
 rgt=(ROOT/'docs/retrogametalk_v1_2_bbcode.txt').read_text(encoding='utf-8')
 (OUT/'retrogametalk_bbcode.txt').write_text(rgt,encoding='utf-8')
 # Keep the public release list short. Optional media, forum text and detailed
 # notes share one kit; the main patch ZIP remains byte-identical.
 for sub in ('forum_posts','documentation'):(OUT/'media'/sub).mkdir(parents=True,exist_ok=True)
 for name in ('romhacking_net_bbcode.txt','retrogametalk_bbcode.txt'):shutil.copyfile(OUT/name,OUT/'media/forum_posts'/name)
 for name in ('TESTING.txt','BUG_REPORT.txt'):shutil.copyfile(OUT/name,OUT/'media/documentation'/name)
 kit_readme=(OUT/'media/README.txt').read_text(encoding='utf-8')
 kit_readme+='\nOPTIONAL MEDIA AND FORUM KIT\nScreenshots: screenshots/ and max_population/\nAnimated preview: simraiser_v1_2_building_10s.gif\nReady-to-copy posts: forum_posts/\nDetailed testing and fixes: documentation/\nTo play, download simraiser_v1_2_release.zip separately.\n'
 (OUT/'media/README.txt').write_text(kit_readme,encoding='utf-8')
 checksum_files=sorted(p for p in (OUT/'media').rglob('*')if p.is_file()and p.name!='SHA256SUMS.txt')
 (OUT/'media/SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.relative_to(OUT/'media').as_posix()+'\n'for p in checksum_files),encoding='utf-8')
 for dest,folder in [('simraiser_v1_2_release.zip',package),('simraiser_v1_2_media.zip',OUT/'media')]:
  with zipfile.ZipFile(OUT/dest,'w',zipfile.ZIP_DEFLATED)as z:
   for p in sorted(folder.rglob('*')):
    if p.is_file():
     info=zipfile.ZipInfo(p.relative_to(folder).as_posix(),date_time=(2026,12,4,12,0,0));info.external_attr=0o100644<<16;z.writestr(info,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
  with zipfile.ZipFile(OUT/dest)as z:assert z.testzip()is None
 with zipfile.ZipFile(OUT/'simraiser_v1_2_release.zip')as z:gate('patch_README_only',sorted(z.namelist())==['README.txt','patch_only/simraiser_v1_2.ips'])
 release_files=[OUT/'simraiser_v1_2_release.zip',OUT/'simraiser_v1_2_media.zip',gif]
 (OUT/'SHA256SUMS.txt').write_text(''.join(sha(p)+'  '+p.name+'\n'for p in release_files),encoding='utf-8')
 summary={'passed':True,'version':'1.2','credit':'By Retch','rom_sha256':SHA,'rom_crc32':'63EF45A9','gates':gates,'reports':reports,'release_zip_sha256':sha(OUT/'simraiser_v1_2_release.zip'),'media_zip_sha256':sha(OUT/'simraiser_v1_2_media.zip'),'ips_sha256':sha(patch),'GIF_bytes':gif.stat().st_size}
 (OUT/'validation.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps({'passed':True,'gates':len(gates),'ROM':SHA,'GIF_bytes':gif.stat().st_size},indent=2))
if __name__=='__main__':stage()
