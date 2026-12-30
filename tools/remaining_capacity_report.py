"""Audit the native RED/GREEN boundary and earned 700-to-708 Tablet fix."""
from pathlib import Path
import csv
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
read=lambda p:json.loads(Path(p).read_text())
oldrom=ROOT/'local_simraiser_v1_0/simraiser_v1_0.sfc'
rom=ROOT/'candidate_v10finalqa01/simraiser_v10finalqa01.sfc'
expected=sha(rom)
checks={}
def check(name,value,detail=None):
    checks[name]={'passed':bool(value),'detail':detail}
    assert value,name

red=ROOT/'playtest/remaining_capacity_red01'
green=ROOT/'playtest/remaining_capacity_green01'
rr=read(red/'run.json');gr=read(green/'run.json')
rows=list(csv.DictReader((red/'policy.tsv').open(),delimiter='\t'))
check('old_rom_reproduces_700_plus8_refusal',rr['exit_code']==1 and any(r['kind']=='eligible' and r['population']=='700' and r['family']=='8' and r['actual']=='0' and r['expected']=='1' for r in rows))
rows=list(csv.DictReader((green/'policy.tsv').open(),delimiter='\t'))
check('same_native_regression_passes19',gr['completed'] and gr['rom_sha256']==expected and rr['script_sha256']==gr['script_sha256'] and len(rows)==19 and all(r['pass']=='true'for r in rows))
a,b=oldrom.read_bytes(),rom.read_bytes()
diff=[{'offset':i,'before':x,'after':y}for i,(x,y)in enumerate(zip(a,b))if x!=y]
check('only_policy_byte_and_header_checksum_change',len(a)==len(b)==0x200000 and [d['offset']for d in diff]==[0x7fdc,0x7fde,0x1080d8],diff)
policy=read(ROOT/'playtest/optional_food_finalqa02/report.json')
progress=read(ROOT/'playtest/optional_food_progression_finalqa01/report.json')
check('full_policy574',policy['passed'] and policy['tested_rom_sha256']==expected and policy['summary']['completed']=='574')
check('native_progression1159',progress['passed'] and progress['tested_rom']['sha256']==expected and progress['accepted_cases']==1159)

prefix=ROOT/'playtest/online_capacity_natural01'
continued=ROOT/'playtest/online_capacity_natural01_cont01'
ack=ROOT/'playtest/online_capacity_natural01_ack01'
pm=read(prefix/'run.json');cm=read(continued/'run.json');am=read(ack/'run.json')
parent=cm['capacity_prior_run']
check('periodic_checkpoint_owned_before_timeout',parent['partial_parent'] and parent['earned_checkpoint_frame']==54000 and parent['manifest_sha256']==sha(prefix/'run.json') and parent['checkpoint_sha256']==sha(prefix/'checkpoint-54000.mst') and cm['resume_sha256']==parent['checkpoint_sha256'])
check('completed_continuation_and_acknowledgement',cm['completed'] and am['completed'] and cm['observations']['passed'] and am['observations']['passed'])
for path,m in [(prefix,pm),(continued,cm),(ack,am)]:
    text=(path/'controller.lua').read_text()
    check(path.name+'_unchanged_source_and_no_gameplay_writes',m['rom_sha256']==expected and m['script_sha256']==sha(path/'controller.lua') and m['sram']['sha256']==sha(m['sram']['path']) and m['input_sram_unchanged'] and not m['fixtures'] and not m['cheats'] and all(t not in text for t in ('emu.write(','emu.setState(','emu.addCheat(')))

before=(ROOT/'playtest/online_peter_kasandora_entry01/wram.bin').read_bytes()
after=(ack/'wram.bin').read_bytes()
houses=[]
for i in range(128):
    p=0x16fe7+i*4
    if before[p+2]&0x8f==0x80:
        houses.append(i)
        assert before[p:p+4]==after[p:p+4]
check('all85_original_house_records_unchanged',len(houses)==85)
c=cm['observations'];f=am['observations']['final']
check('actual708_no_food_no_upgrade',c['initial']['population']==700 and f['population']==708 and f['food']==f['support']==f['hold']==f['vacant']==0 and f['houses']==110 and f['growth_credit']==323 and c['arrival_counter']==25,f)
check('native_walker_arrival_and_sound',c['native_person_positions']>=4 and c['arrival_sound_requests']==c['arrival_apu_forwards']==1)
check('actual_tablet_grant_and_dialogue_release',c['native_tablet_callback_calls']==1 and am['observations']['native_tablet_callback_calls']==0 and list(after[0x25e:0x266]).count(13)==1 and after[0x19128]&0x40 and int.from_bytes(after[0x19f8c:0x19f8e],'little')==1)
report={'passed':all(c['passed']for c in checks.values()),'rom_sha256':expected,'checks':checks,
    'source_sram_sha256':pm['sram']['sha256'],'normal_controller_chain':[str(prefix),str(continued),str(ack)],
    'method':'Native API RED/GREEN fixtures plus normal controller construction, original-save earned checkpoint continuation, native clocks/people/sound/story/dialogue. No home upgrade, gameplay data/CPU/resource edits or cheats in the earned chain.',
    'limits':['The 65000-frame first segment hit Mesen wall-clock timeout after an intact earned 54000-frame checkpoint. It is not marked complete or counted as a passing final run; the exact checkpoint prefix and completed continuation establish the result.','Boundary suites deliberately seed diagnostic prerequisites; they are distinct from normal-controller gameplay.']}
(ROOT/'playtest/remaining_capacity_report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'passed':report['passed'],'checks':len(checks),'population':f['population'],'original_homes_preserved':len(houses),'no_food':f['food']==0,'tablet':f['tablet_in_town_inventory']},indent=2))
