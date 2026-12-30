"""Fresh native story contracts with optional-food policy and zero support."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
SUITES=(
    ('food_free_quests','optional_food_progression.lua',182),
    ('population_road_producers','campaign_audit_probe.lua',130),
    ('native_act2_gates','campaign_native_gates.lua',27),
    ('native_offerings','campaign_offering_capacity.lua',271),
    ('extended_story','ctest_story_extended.lua',429),
    ('lair_road_bridge','ctest_town_lair_graph.lua',120),
)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rom',type=Path,required=True)
    p.add_argument('--state',type=Path,required=True)
    p.add_argument('--sram',type=Path,required=True)
    p.add_argument('--prefix',required=True)
    p.add_argument('--fixture-policy',action='store_true',help='Inject policy only into an isolated copy; not a product build')
    p.add_argument('--only',choices=[s[0]for s in SUITES])
    p.add_argument('--jobs',type=int,choices=(1,2,3),default=2)
    a=p.parse_args();inputs={k:getattr(a,k).resolve()for k in('rom','state','sram')}
    assert all(p.is_file()for p in inputs.values())
    assert a.prefix.startswith('optional_food_')and all(c.isalnum()or c in '_-'for c in a.prefix)
    output=ROOT/'playtest'/a.prefix;output.mkdir(exist_ok=False)
    sys.path.insert(0,str(ROOT/'src'))
    import build_simraiser_v1_1 as m
    from food_capacity import make_food_capacity, BASELINES, CEILINGS
    blocks,hooks=make_food_capacity(m)
    rom=inputs['rom']
    if a.fixture_policy:
        data=bytearray(rom.read_bytes())
        if len(data)<0x200000:data.extend(b'\xff'*(0x200000-len(data)))
        for addr,code in blocks.items():
            off=m.lorom(addr>>16,addr&65535);assert data[off:off+len(code)]==b'\xff'*len(code);data[off:off+len(code)]=code
        data[0x7fd7]=11;m.fix_checksum(data);rom=output/'policy_only_fixture.sfc';rom.write_bytes(data)
    for addr,code in blocks.items():
        off=m.lorom(addr>>16,addr&65535);assert rom.read_bytes()[off:off+len(code)]==code,'Policy source/ROM mismatch; use --fixture-policy only on original baseline'
    selected=[s for s in SUITES if not a.only or s[0]==a.only]
    report={'passed':False,'status':'running','expected_cases':sum(s[2]for s in selected),'policy_only_fixture':a.fixture_policy,
            'inputs':{k:{'path':str(v),'sha256':sha(v)}for k,v in inputs.items()},'tested_rom':{'path':str(rom),'sha256':sha(rom)},'hooks':hooks,'runs':[],
            'method':'Fresh isolated native CPU/WRAM boundary fixtures. Support is explicitly zeroed before each setup. The new policy must permit every authored strict population threshold without food; native quests, holds, offerings, road/lair gates and ActII requests execute with synthetic prerequisites.',
            'limits':['Not a naturally played campaign, controller UI proof, earned population/resources, or full stage/boss completion.',
                      'Offering fixtures bypass only documented modal UI/audio/aim returns. Wheat conversion intentionally creates target fields; one native census control uses22fields. These are retained compatibility controls, not assertions that food is required.',
                      'Full offering inventories may reject gifts under native capacity rules. The crop-full-inventory case preserves that known native limit; optional food does not change it.',
                      'Policy-only fixture mode does not integrate hourglass or walker callers. Parent product build must rerun this tool without --fixture-policy.']}
    data=rom.read_bytes()
    def word_at(addr):
        off=m.lorom(addr>>16,addr&65535);return int.from_bytes(data[off:off+2],'little')
    budgets=[]
    for town in range(6):
        level=word_at(0x018773+town*2);required=word_at(0x03b40e+(level-1)*2)
        available=sum(BASELINES[:town])if town else 2
        assert available>=required,(town,available,required)
        budgets.append({'town':town,'native_world_minimum_level':level,'native_population_threshold_for_level':required,'prior_town_food_free_budget':available})
    report['world_level_budget_analysis']={'towns':budgets,'all_food_free_budget':sum(BASELINES),'all_policy_ceiling_budget':sum(CEILINGS),'native_highest_level_population_threshold':4600,'scope':'Policy-permitted aggregate population budget, not a naturally earned campaign.'}
    report['food_quest_audit']={'required_field_dependency_found':False,'bread':'Native Bread/Teddy and crop grants execute with all structure records cleared and support0. Bread use checks Bloodpool and aim rectangle, not fields.','wheat':'Item8 needs a selected field only for its optional field-upgrade transaction; neither crop grant nor required story/lair/ActII gates require that upgrade.','holds':'Native Music, Tablet and Wind holds remain active and clear only through their real delivered-item/miracle conditions, even with no productive food records.','native_status':'Native855C48fixtures retain real quest holds and burned-field warnings but do not mutate population, souls or census bias and do not impose an extra eligibility gate. Preserved stale91DA10/40 bits may remain UI warnings; they are not a population clamp.'}
    def persist(): (output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    def run(spec):
        name,source,count=spec;script=output/(name+'.lua')
        # Existing audits own their synthetic records/prerequisites. This first
        # callback explicitly removes inherited support before each setup.
        prefix="""-- Explicit zero inherited food support for this fixture batch.
emu.addMemoryCallback(function()
 for t=0,5 do emu.write(0x7f6b26+t*2,0,emu.memType.snesDebug);emu.write(0x7f6b27+t*2,0,emu.memType.snesDebug)end
end,emu.callbackType.exec,0x1fb000)
"""
        script.write_text(prefix+(ROOT/'tools'/source).read_text(),encoding='utf-8')
        runname=a.prefix+'_'+name;folder=ROOT/'playtest'/runname
        result=subprocess.run([sys.executable,'-B',str(ROOT/'tools/campaign_audit_runner.py'),runname,'--rom',str(rom),'--resume',str(inputs['state']),'--sram',str(inputs['sram']),'--script',str(script)],cwd=ROOT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=165)
        (output/(name+'-runner.txt')).write_text(result.stdout+result.stderr)
        summary=dict(line.split('=',1)for line in(folder/'summary.txt').read_text().splitlines())if(folder/'summary.txt').exists()else{}
        manifest=json.loads((folder/'run.json').read_text())if(folder/'run.json').exists()else{}
        passed=result.returncode==0 and manifest.get('completed')is True and summary.get('cases')==summary.get('completed')==str(count)and summary.get('failures')=='0'and manifest.get('rom_sha256')==sha(rom)and manifest.get('script_sha256')==sha(script)
        return {'name':name,'source':'tools/'+source,'script_sha256':sha(script),'source_sha256':sha(ROOT/'tools'/source),'output':str(folder),'expected_cases':count,'passed':passed,'exit_code':result.returncode,'summary':summary,'manifest':manifest}
    persist()
    with ThreadPoolExecutor(max_workers=a.jobs)as pool:
        for f in as_completed([pool.submit(run,s)for s in selected]):
            row=f.result();report['runs'].append(row);persist();print(row['name'],row['summary'],'PASS'if row['passed']else'FAIL',flush=True)
    report['passed']=len(report['runs'])==len(selected)and all(r['passed']for r in report['runs']);report['status']='passed'if report['passed']else'failed';report['accepted_cases']=sum(r['expected_cases']for r in report['runs']if r['passed']);persist()
    print('Fresh native progression:',report['accepted_cases'],'/',report['expected_cases'],report['status'],output/'report.json',flush=True)
    return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
