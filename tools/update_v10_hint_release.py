"""Stage the tested v1.0 hint refresh and entirely fresh media; never publish."""
from pathlib import Path
import hashlib,io,json,shutil,sys,zipfile,zlib
from PIL import Image,ImageChops

ROOT=Path(__file__).resolve().parents[1];PLAY=ROOT/'playtest'
OUT=ROOT/'artifacts/v1_0_hint_final';PREV=ROOT/'artifacts/v1_0_final'
ROM=ROOT/'candidate_v10finalqa07/simraiser_v10finalqa07.sfc'
SHA='a7a1a05062e54c56912390d119b6e3956c8ff2255006ef2165f709dcd8785a6b'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def stage():
 gates={}
 def gate(name,ok):gates[name]=bool(ok);assert ok,name
 gate('exact_final_ROM',sha(ROM)==SHA)
 gate('previous_50_release_gates',read(PREV/'validation.json')['passed'])
 gate('only_reviewed_UI_bytes_changed',read(PLAY/'hint07_binary_scope.json')['passed'])
 for name in ('final_planner_finalqa07_assertions.json','final_focused_finalqa07_report.json'):
  r=read(PLAY/name);gate(name,r['passed']and(r.get('rom_sha256')or r['inputs']['rom']['sha256'])==SHA)
 r=read(PLAY/'remaining_nmi_guard_finalqa07/report.json');gate('NMI145',r['passed']and r['rom']['sha256']==SHA)
 gate('six_actual_hint_controller_checks',read(PLAY/'hint_green07_assertions.json')['passed'])
 for label in ('idle','persistent','select','back','native_menu','native_back'):
  r=read(PLAY/('hint_green07_'+label)/'run.json');gate('hint_'+label,r['completed']and r['rom_sha256']==SHA)
 monitor=read(PLAY/'hint_native_save07/hint-monitor.json')
 gate('native_save_dialogue_ownership',monitor['native_completed_saves']==1 and monitor['modal_frames']>500 and monitor['hinted_free_frames']>0 and monitor['modal_hint_violations']==0)
 for name in ('hint_native_save07','online_hint07_save_cold','online_hint07_save_reentry'):
  r=read(PLAY/name/'run.json');gate(name,r['completed']and r['rom_sha256']==SHA)
 gate('native_cold_continue',read(PLAY/'online_hint07_save_cold/summary.json')['native_continue_calls']==1)
 ram=(PLAY/'online_hint07_save_reentry/wram.bin').read_bytes()
 text=''.join('='if ram[i]==0xc6 else chr(ram[i])for i in range(0x1b6a2,0x1b6be,2))
 gate('native_reentry_restores_visible_hint',text=='SELECT = BUILD'and ram[0x18]==0 and ram[0x19]==1)
 gate('portable_rebuild_exact',(ROOT/'rebuilt_finalqa07/simraiser_v1_0.sfc').read_bytes()==ROM.read_bytes())
 sys.path.insert(0,str(ROOT/'portable_settlement_v10_finalqa07'));import engine
 patch=ROOT/'candidate_v10finalqa07/patch_only/simraiser_v10finalqa07.ips'
 gate('IPS_recreates_exact_final',engine.apply_ips(Path('D:/SNES/Roms/ActRaiser (USA).sfc').read_bytes(),patch.read_bytes())==ROM.read_bytes())
 capture=PLAY/'fillmore_build_native15s_finalqa07'
 r=read(capture/'report.json');gate('fresh_connected_road_house_walking_arrival',r['rom_sha256']==SHA and r['roads_connected']and r['houses']==1 and r['final_population']==6 and r['native_person_positions']>=4)
 gif=OUT/'media/simraiser_v1_0_building_10s.gif'
 gate('fresh_GIF_digest',sha(gif)==r['gif_sha256'])
 raw=sorted((capture/'frames').glob('*.png'))[100:300:2]
 with Image.open(gif)as im:
  duration=0;source=0
  for n in range(im.n_frames):
   im.seek(n);d=im.info['duration'];gate('GIF_native_'+str(n),im.size==(256,224))
   while source*100<duration+d:
    assert ImageChops.difference(im.convert('RGB'),Image.open(raw[source]).convert('RGB')).getbbox()is None
    source+=1
   duration+=d
  gate('GIF10seconds100pixel_exact_selected_frames',duration==10000 and source==100)
 screenshots={
 '01_fillmore_temple.png':capture/'after-observe.png',
 '02_connected_road.png':capture/'still-315.png',
 '03_green_house_preview.png':capture/'still-550.png',
 '04_new_empty_home.png':capture/'frames/215.png',
 '05_settled_home.png':capture/'still-899.png',
 '06_aitos_town.png':PLAY/'online_hint07_aitos_ack/fresh-town.png',
 '07_northwall_town.png':PLAY/'online_hint07_northwall_entry/fresh-town.png'}
 for name in ('online_hint07_aitos_ack','online_hint07_northwall_entry'):
  r=read(PLAY/name/'run.json');gate(name+'_fresh_final_ROM',r['completed']and r['rom_sha256']==SHA)
 screenout=OUT/'media/screenshots';screenout.mkdir(exist_ok=True)
 for name,source in screenshots.items():
  with Image.open(source)as im:gate(name+'_native_size',im.size==(256,224))
  gate(name+'_replaced_old_picture',sha(source)!=sha(PREV/'media/screenshots'/name))
  shutil.copyfile(source,screenout/name)
 package=OUT/'package';(package/'patch_only').mkdir(parents=True,exist_ok=False)
 shutil.copyfile(patch,package/'patch_only/simraiser_v1_0.ips')
 text=(PREV/'package/README.txt').read_text()
 text=text.replace('CRC32: BC8CC637','CRC32: D9FD2C31').replace('cd9797a766f246c1e0f37d0cbd6867d2f6b22d84e7171147d671156919db3127',SHA).replace('92c732c91b3f4ed5c7faf84cdf26c13434d8ac03852ceecc8990a36a77a4c30e',sha(patch))
 text=text.replace('TOWN CONTROLS\n','TOWN CONTROLS\nA small SELECT = BUILD hint appears at the bottom right during free town play.\nIt hides while building or using native menus/dialogue.\n')
 (package/'README.txt').write_text(text,encoding='utf-8')
 testing=(ROOT/'docs/v1_0_final_testing.txt').read_text().replace('BC8CC637','D9FD2C31').replace('cd9797a766f246c1e0f37d0cbd6867d2f6b22d84e7171147d671156919db3127',SHA).replace('92c732c91b3f4ed5c7faf84cdf26c13434d8ac03852ceecc8990a36a77a4c30e',sha(patch))
 testing=testing.replace('EXACT FINAL-ROM CHECKS IN MESEN 2.1.1','PREVIOUS COMPLETE VALIDATION IN MESEN 2.1.1\nThe following broader campaign results retain their original recorded ROM\nhashes. They are carried forward by the byte-scope audit, not relabelled as\nfresh full-campaign playthroughs. Planner/56-focused/145-NMI groups were\nalso freshly repeated on this update.')
 update='''FINAL UI REFRESH
The current ROM adds a small SELECT = BUILD hint at the bottom right in
free SIM. It hides in Build Mode, native menus, dialogue and pickers, and
returns on exit. The SP text program now terminates before its removed row;
old literal blanks could wrap over the B in BUILD MODE.

Fresh on the current exact ROM: six controller hint/ownership checks, six
planner groups, 56 focused Angel/preview cases, 145 NMI cases, actual native
Save/cold Continue/reentry and a read-only 2,300-frame ownership monitor
with zero modal hint violations. Portable rebuild and IPS roundtrip match.
Relative to the preceding tested ROM only 817 bytes change: 803 custom
planner bytes, ten native HUD-string bytes, and four header-checksum bytes.
All other story/action/settlement/roads/AI/save bytes remain unchanged.

ALL media is freshly captured from this updated ROM: seven native 256x224
PNG screenshots and a ten-second 256x224/10fps GIF. Every retained GIF frame
matches its new raw game capture. Aitos/Northwall screenshots cold-load
native SRAM before new town entry; earlier screenshots are not reused.

'''
 testing=testing.replace('FINAL CORRECTIONS\n',update+'FINAL CORRECTIONS\n')
 (OUT/'TESTING.txt').write_text(testing,encoding='utf-8')
 media_text=(PREV/'media/README.txt').read_text()+'\nAll media refreshed from the SELECT = BUILD hint ROM.\nROM SHA-256: '+SHA+'\n'
 (OUT/'media/README.txt').write_text(media_text,encoding='utf-8')
 for name in ('romhacking_net_bbcode.txt','retrogametalk_bbcode.txt'):
  text=(PREV/name).read_text().replace('[b]Controls[/b]\n','[b]Controls[/b]\nA small SELECT = BUILD hint on the town screen shows how to start.\n')
  text=text.replace('.png[/img]','.png?v=1.0-hint[/img]').replace('.gif[/img]','.gif?v=1.0-hint[/img]')
  if name=='romhacking_net_bbcode.txt':text=(ROOT/'docs/rhdn_description_bbcode.txt').read_text()
  (OUT/name).write_text(text,encoding='utf-8')
 for dest,folder in [('simraiser_v1_0_release.zip',package),('simraiser_v1_0_media.zip',OUT/'media')]:
  with zipfile.ZipFile(OUT/dest,'w',zipfile.ZIP_DEFLATED)as z:
   for p in sorted(folder.rglob('*')):
    if p.is_file():z.write(p,p.relative_to(folder).as_posix())
  with zipfile.ZipFile(OUT/dest)as z:assert z.testzip()is None
 with zipfile.ZipFile(OUT/'simraiser_v1_0_release.zip')as z:gate('patch_README_only',sorted(z.namelist())==['README.txt','patch_only/simraiser_v1_0.ips'])
 report={'passed':True,'version':'1.0','rom_sha256':SHA,'rom_crc32':'D9FD2C31','previous_validation':str(PREV/'validation.json'),'gates':gates,'screenshots':{k:str(v)for k,v in screenshots.items()},'GIF_bytes':gif.stat().st_size,'release_zip_sha256':sha(OUT/'simraiser_v1_0_release.zip'),'media_zip_sha256':sha(OUT/'simraiser_v1_0_media.zip')}
 (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({'passed':True,'ROM':SHA,'fresh_screenshots':7,'GIF_bytes':gif.stat().st_size},indent=2))
if __name__=='__main__':stage()
