"""Bind final release checks to the exact tested ROM and current emitters."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
ROM=ROOT/'candidate_v10settle10/simraiser_v10settle10.sfc'
SHA=hashlib.sha256(ROM.read_bytes()).hexdigest()
CHECKS={}

def read(path):return json.loads((ROOT/path).read_text())
def record(name,path,passed,detail=None):
    p=ROOT/path
    CHECKS[name]={'passed':bool(passed),'evidence':path,'evidence_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'detail':detail}
    assert passed,name
def standard(name,path,key='passed'):
    data=read(path)
    bound=data.get('rom_sha256')or data.get('tested_rom_sha256')or data.get('tested_rom',{}).get('sha256')or data.get('rom',{}).get('sha256')or data.get('inputs',{}).get('rom',{}).get('sha256')
    record(name,path,data[key]is True and bound==SHA)
    return data

def main():
    standard('food_policy','playtest/optional_food_policy_settle10/report.json')
    standard('story_progression','playtest/optional_food_progression_settle10/report.json')
    for key,folder,count in [('arrival_transactions','settlement_arrival10',864),('sound_queue','settlement_sound10',42)]:
        path=f'playtest/{folder}/run.json';data=read(path)
        summary=dict(line.split('=',1)for line in(ROOT/f'playtest/{folder}/summary.txt').read_text().splitlines())
        record(key,path,data['completed']and data['exit_code']==0 and data['rom_sha256']==SHA and summary['cases']==summary['completed']==str(count)and summary['failures']=='0',summary)
    standard('visible_settlement','playtest/settlement_final10/settlement.json','pass')
    life=standard('lifecycle','playtest/settlement_green_native10_cases.json');assert len(life['runs'])==17
    towns=standard('six_native_towns','playtest/settlement_towns_final10_report.json');assert towns['native_towns']['town_count']==6
    standard('nmi_guard_contracts','playtest/settlement_nmi_guard10/report.json')
    standard('hardware_nmi_and_scene_audio','playtest/settlement_final10_evidence.json')
    standard('planner','playtest/final_planner_settle10_assertions.json')
    saves=standard('saves','playtest/final_save_settle10_report.json');assert saves['status']=='complete'
    path='playtest/final_save_settle10_payload_oracle.json';oracle=read(path)
    record('save_payload_oracle',path,oracle['passed']and len(oracle['checks'])==7)
    standard('action_controls','playtest/final_action_settle10_report.json')
    path='playtest/final_focused_settle10_report.json';focused=read(path)
    record('focused_regressions',path,focused['passed']and SHA in json.dumps(focused))
    path='playtest/settlement_audio_watch10/run.json';run=read(path)
    ram=(ROOT/'playtest/settlement_audio_watch10/wram.bin').read_bytes()
    watch=read('playtest/settlement_audio_watch10/sample-base-review.json')
    houses=[ram[0x16be7+n*4:0x16beb+n*4]for n in range(128)if ram[0x16be9+n*4]&0x80]
    food=sum(2<=r[2]&15<=5 for r in houses)
    seals=sum(bool(int.from_bytes(ram[0x195c8+n*2:0x195ca+n*2],'little')&0x8000)for n in range(4))
    record('natural_fillmore',path,run['completed']and run['rom_sha256']==SHA and watch['frames']==36000 and watch['sample_base']==0x795f and not watch['corrupt_write_seen']and int.from_bytes(ram[0x21c:0x21e],'little')==44 and food==0 and seals==4 and any(r[2]==0x90 for r in houses)and any(r[2]==0xa0 for r in houses),{'population':44,'food_structures':food,'seals':seals,'native_6_and_8_person_houses':True})
    path='playtest/settlement_audio_continuous10_adaptive/run.json';run=read(path)
    action=read('playtest/settlement_audio_continuous10_adaptive/continuous.json')
    record('native_act2_entry',path,run['completed']and run['tested_rom_sha256']==SHA and action['phase']=='action_ground'and(action['mode'],action['map'])==(1,2)and action['sample_base']==0x795f and action['one_process']and action['no_reload_after_initial_seed']and action['cue_requests']==action['apu_forwards']and action['cue_requests']>0,action)
    path='playtest/settlement_preview10_review/timing-review.json';timing=read(path)
    record('preview_timing',path,timing['rom_sha256']==SHA and timing['frames']==6000 and timing['unblanked_dma_outside_225_to_261']==0 and timing['unblanked_dma_samples']>30000)
    old=(ROOT/'candidate_v10settle07/simraiser_v10settle07.sfc').read_bytes();new=ROM.read_bytes()
    regions=((0xfc400,236),(0xfcc00,598),(0x100000,2527))
    equivalent=all(old[o:o+n]==new[o:o+n]for o,n in regions)
    selection=read('playtest/settlement_selection07/selection.json')
    budgets=[read('playtest/'+folder+'/budget-progress.json')for folder in('settlement_budget07_roads192','settlement_budget07_roads864','settlement_budget07_busy')]
    record('search_budget','playtest/settlement_selection07/selection.json',equivalent and all(c['passed']for c in selection)and all(c['target_bfs_count']==0 for group in budgets for c in group),{'carried_from_candidate07_by_exact_code_byte_equality':regions,'dense_layout_limit':'about 0.95 seconds; not lag-free'})
    path='docs/reviews/2026-12-03-v1-settlement-review.txt';review=(ROOT/path).read_text()
    record('source_review',path,'Candidate10 final review' in review and 'no open blocking defect identified'in review and SHA in review)
    rebuilt=ROOT/'rebuilt_settlement_v10_final/simraiser_v1_0.sfc'
    record('portable_rebuild',str(rebuilt.relative_to(ROOT)),rebuilt.read_bytes()==ROM.read_bytes())
    result=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests','-v'],cwd=ROOT,capture_output=True,text=True)
    path='playtest/final_ips_unit_tests.txt';(ROOT/path).write_text(result.stdout+result.stderr)
    record('ips_unit_tests',path,result.returncode==0 and'Ran 8 tests'in result.stderr)
    report={'passed':True,'rom_sha256':SHA,'checks':CHECKS,'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted((ROOT/'src').glob('*.py'))},'limits':['Native controller runs and isolated prerequisite fixtures are distinguished in the evidence.','Initial town seed derives from previously disclosed assisted ActI clear.','No complete unassisted six-town campaign, every boss victory or ending claim.']}
    path=ROOT/'playtest/final_settlement_v10_verification.json';path.write_text(json.dumps(report,indent=2)+'\n')
    print(f'PASS {len(CHECKS)} release gates; ROM {SHA}; {path}')

if __name__=='__main__':main()
