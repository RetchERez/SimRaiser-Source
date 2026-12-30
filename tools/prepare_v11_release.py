"""Verify and stage v1.1 patch, documentation and fresh native media locally."""
from pathlib import Path
import csv,hashlib,json,shutil,sys,zipfile,zlib
from PIL import Image,ImageChops
ROOT=Path(__file__).resolve().parents[1];PLAY=ROOT/'playtest';OUT=ROOT/'artifacts/v1_1_final'
ROM=ROOT/'candidate_v11qa02/simraiser_v11qa02.sfc';SHA='1251c76669b46dd137d74f0e6ba204846afe8d2273549c66dac6c5211df24068'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def stage():
 gates={}
 def gate(name,ok):gates[name]=bool(ok);assert ok,name
 gate('exact_ROM',sha(ROM)==SHA)
 reports={
  'placement_15':'v11_placement_final_report.json','context_recovery_4':'v11_context03_report.json',
  'planner_six_groups':'v11_planner_final_assertions.json','native_and_focused_1921':'v11_campaign_final_report.json',
  'save_continue_20':'final_save_v11_final_report.json','independent_payload_7':'final_save_v11_final_payload_oracle.json',
  'food_policy_574':'optional_food_v11_policy_final/report.json','progression_1159':'optional_food_v11_story_final/report.json',
  'native_action_entries_12':'v11_action_final_report.json','NMI_145':'v11_nmi_final/report.json',
  'hint_ownership_6':'v11_hint_final_assertions.json','binary_scope':'v11_binary_scope.json'}
 for name,path in reports.items():gate(name,read(PLAY/path)['passed'])
 red=read(PLAY/'v11_red_final_report.json')
 gate('six_reproduced_v10_failures',sum(not r['passed']for r in red['results'])==6 and not red['passed'])
 gate('reviewed_source_rebuild_exact',(ROOT/'rebuilt_v1_1_final/simraiser_v1_1.sfc').read_bytes()==ROM.read_bytes())
 sys.path.insert(0,str(ROOT/'portable_v1_1_final'));import engine
 base=(ROOT/'recovery/clean_base.sfc').read_bytes();patch=ROOT/'candidate_v11qa02/patch_only/simraiser_v11qa02.ips'
 gate('clean_base_identity',hashlib.sha1(base).hexdigest()=='e8365852cc20178d42c93cd188a7ae9af45369d7')
 gate('IPS_roundtrip',engine.apply_ips(base,patch.read_bytes())==ROM.read_bytes())
 test=bytearray(ROM.read_bytes());engine.fix_checksum(test);gate('SNES_checksum',bytes(test)==ROM.read_bytes())
 for folder in ('v11_bridges_final','v11_demolition_final'):
  r=read(PLAY/folder/'run.json');s=dict(line.split('=',1)for line in(PLAY/folder/'summary.txt').read_text().splitlines())
  gate(folder,r['completed']and r['rom_sha256']==SHA and s['failures']=='0'and s['cases']==s['completed'])
 timing=PLAY/'v11_preview_timing_final'
 for name in ('preview-timing.tsv','dma-timing.tsv'):
  rows=list(csv.DictReader((timing/name).open(),delimiter='\t'))
  gate(name,len(rows)>5000 and all(t['forced_blank']=='true'or 225<=int(t['scanline'])<=261 for t in rows))
 capture=PLAY/'fillmore_v11_final';r=read(capture/'report.json')
 gate('fresh_connected_road_home_walk_in',r['rom_sha256']==SHA and r['roads_connected']and r['houses']==1 and r['final_population']==6 and r['native_person_positions']>=4)
 gif=OUT/'media/simraiser_v1_1_building_10s.gif';gate('fresh_GIF_hash',sha(gif)==r['gif_sha256'])
 raw=sorted((capture/'frames').glob('*.png'))[100:300:2]
 with Image.open(gif)as im:
  duration=source=0
  for n in range(im.n_frames):
   im.seek(n);d=im.info['duration'];assert im.size==(256,224)
   while source*100<duration+d:
    assert ImageChops.difference(im.convert('RGB'),Image.open(raw[source]).convert('RGB')).getbbox()is None;source+=1
   duration+=d
  gate('native_10s_pixel_exact_GIF',duration==10000 and source==100)
 screens={'01_fillmore_temple.png':capture/'after-observe.png','02_connected_road.png':capture/'still-315.png','03_green_house_preview.png':capture/'still-550.png','04_new_empty_home.png':capture/'frames/215.png','05_settled_home.png':capture/'still-899.png','06_aitos_town.png':PLAY/'online_v11_aitos_ack/fresh-town.png','07_northwall_town.png':PLAY/'online_v11_northwall_entry/fresh-town.png'}
 for folder in ('online_v11_aitos_cold','online_v11_aitos_entry','online_v11_aitos_ack','online_v11_northwall_cold','online_v11_northwall_entry'):
  j=read(PLAY/folder/'run.json');gate(folder,j['completed']and j['rom_sha256']==SHA and j['fixtures']==[]and j['cheats']==[])
 screenout=OUT/'media/screenshots';screenout.mkdir(parents=True,exist_ok=True)
 for name,source in screens.items():
  with Image.open(source)as im:gate(name+'_native_size',im.size==(256,224))
  shutil.copyfile(source,screenout/name)
 (OUT/'media/README.txt').write_text('SimRaiser v1.1 - By Retch\nSeven fresh native 256x224 PNGs. Ten-second native 256x224/10fps optimized GIF.\nAll captured from ROM SHA-256 '+SHA+'\nSee TESTING.txt for assisted-seed and capture disclosures.\n',encoding='utf-8')
 package=OUT/'package';(package/'patch_only').mkdir(parents=True,exist_ok=True)
 shutil.copyfile(patch,package/'patch_only/simraiser_v1_1.ips')
 text=(ROOT/'artifacts/v1_0_hint_final/package/README.txt').read_text()
 text=text.replace('v1.0','v1.1').replace('v1_0','v1_1').replace('D9FD2C31',f'{zlib.crc32(ROM.read_bytes())&0xffffffff:08X}').replace('a7a1a05062e54c56912390d119b6e3956c8ff2255006ef2165f709dcd8785a6b',SHA).replace('a96fea70003d49fc723a739f332136148a899aeed68154b5425a5e06ebcb5302',sha(patch))
 update='''NEW IN v1.1
Fixed misleading placement errors when the native town building table is full.
Houses, production buildings and bridges share 128 structure slots per town.
The message now says TOWN BUILDING LIMIT REACHED; clear an unwanted structure
to free a slot. Roads, trees and rocks do not use those records.
Bridge messages now distinguish an unsuitable crossing position, an existing
bridge and the building limit. Move along the river until the preview is green.
These are placement messages, not instructions to enter a boss stage.
Action stages remain part of the original adventure.
Existing v1.0 battery saves are compatible. Back up your save and use the
native Progress Log/Continue, not an old emulator save state.

'''
 text=text.replace('INSTALL\n',update+'INSTALL\n').replace('Water and the temple\nare protected.','Water and the temple are protected.')
 text=text.replace('VERIFICATION\n','VERIFICATION\nFresh v1.1 placement, bridge, planner, progression, action-entry, Save/Continue,\ninput ownership and timing checks pass. The following broader campaign\nbranches were completed on v1.0; their relevant code remains byte-identical.\n')
 (package/'README.txt').write_text(text,encoding='utf-8')
 for src,dst in [('docs/v1_1_testing.txt','TESTING.txt'),('docs/v1_1_bug_report.txt','BUG_REPORT.txt'),('docs/v1_1_player_reply_bbcode.txt','player_reply_v1_1_bbcode.txt')]:shutil.copyfile(ROOT/src,OUT/dst)
 rhdn=(ROOT/'docs/rhdn_description_bbcode.txt').read_text().replace('?v=1.1-hint','?v=1.1')
 gate('RHDN_supported_format','[img]'not in rhdn and 'v1.0'not in rhdn and 'v1_0'not in rhdn)
 (OUT/'romhacking_net_bbcode.txt').write_text(rhdn,encoding='utf-8')
 rgt=rhdn+'\n[b]Building demonstration[/b]\n\n[img]https://raw.githubusercontent.com/RetchERez/SimRaiser-Patch/main/media/simraiser_v1_1_building_10s.gif[/img]\n\n[b]Screenshots[/b]\n\n'
 for name in screens:rgt+='[img]https://raw.githubusercontent.com/RetchERez/SimRaiser-Patch/main/media/screenshots/'+name+'?v=1.1[/img]\n\n'
 (OUT/'retrogametalk_bbcode.txt').write_text(rgt.rstrip()+'\n',encoding='utf-8')
 for dest,folder in [('simraiser_v1_1_release.zip',package),('simraiser_v1_1_media.zip',OUT/'media')]:
  with zipfile.ZipFile(OUT/dest,'w',zipfile.ZIP_DEFLATED)as z:
   for p in sorted(folder.rglob('*')):
    if p.is_file():
     info=zipfile.ZipInfo(p.relative_to(folder).as_posix(),date_time=(2026,12,4,12,0,0))
     info.external_attr=0o100644<<16
     z.writestr(info,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
  with zipfile.ZipFile(OUT/dest)as z:assert z.testzip()is None
 with zipfile.ZipFile(OUT/'simraiser_v1_1_release.zip')as z:gate('ZIP_patch_README_only',sorted(z.namelist())==['README.txt','patch_only/simraiser_v1_1.ips'])
 local=ROOT/'simraiser_v1_1_release';(local/'patch_only').mkdir(parents=True,exist_ok=True)
 shutil.copyfile(ROM,local/'simraiser_v1_1.sfc');shutil.copyfile(package/'README.txt',local/'README.txt');shutil.copyfile(patch,local/'patch_only/simraiser_v1_1.ips')
 report={'passed':True,'version':'1.1','credit':'By Retch','rom_sha256':SHA,'rom_crc32':'5AD8CC26','gates':gates,'reports':reports,'screenshots':{k:str(v)for k,v in screens.items()},'release_zip_sha256':sha(OUT/'simraiser_v1_1_release.zip'),'media_zip_sha256':sha(OUT/'simraiser_v1_1_media.zip'),'ips_sha256':sha(patch),'GIF_bytes':gif.stat().st_size}
 (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({'passed':True,'gates':len(gates),'ROM':SHA,'ZIP':report['release_zip_sha256'],'GIF_bytes':gif.stat().st_size},indent=2))
if __name__=='__main__':stage()
