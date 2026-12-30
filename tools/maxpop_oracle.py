"""Independent regrade of every raw population sample, native records and audio."""
from pathlib import Path
import argparse,csv,json
ROOT=Path(__file__).resolve().parents[1];NAMES=('fillmore','bloodpool','kasandora','aitos','marahna','northwall')
p=argparse.ArgumentParser();p.add_argument('--prefix',required=True);a=p.parse_args();results=[]
for town,name in enumerate(NAMES):
 d=ROOT/'playtest'/(a.prefix+'_'+name);summary=json.loads((d/'summary.json').read_text());manifest=json.loads((d/'run.json').read_text());layout=manifest['layout'];r=(d/'wram.bin').read_bytes()
 rows=list(csv.DictReader((d/'growth.tsv').open(),delimiter='\t'));pops=[int(t['population'])for t in rows];changes=[y-x for x,y in zip(pops,pops[1:])if y!=x]
 records=[r[0x16be7+town*512+n*4:0x16beb+town*512+n*4]for n in range(128)]
 occupied=[v for n,v in enumerate(records)if v[2]&0x8f==0x80 and not r[0x1a600+town*128+n]]
 vacant=[v for n,v in enumerate(records)if v[2]&0x8f==0x80 and r[0x1a600+town*128+n]]
 checks={'completed':manifest['passed']and summary['passed'],'native_initial_matches_layout':int((d/'setup-complete.txt').read_text())==layout['expected_initial_population']==pops[0],
 'all_changes_are_real_eight_person_steps':changes==[8]*layout['vacant_to_cap']and not(d/'unexpected-population-step.txt').exists(),
 'cap_not_exceeded':max(pops)==layout['target_population']==pops[-1],
 'native_occupied_records_explain_population':2+sum(8 if v[2]&0x30==0x20 else 6 if v[2]&0x30==0x10 else 4 for v in occupied)==layout['target_population'],
 'guard_home_stays_empty':len(vacant)==1,'all_expected_arrival_sounds':summary['sound_requests']==summary['apu_forwards']==summary['growth_steps']==layout['vacant_to_cap'],
 'three_extra_natural_hourglasses':summary['cap_extra_hourglasses']>=3,'no_injected_growth_resources':all(int(t['credits'])==0 for t in rows)}
 result={'town':name,'passed':all(checks.values()),'checks':checks,'initial':pops[0],'final':pops[-1],'growth_steps':len(changes),'records':sum(bool(v[2]&128)for v in records)}
 results.append(result);print(name,result['passed'],pops[0],'->',pops[-1],flush=True)
report={'passed':all(r['passed']for r in results),'results':results,'method':__doc__}
(ROOT/'playtest'/(a.prefix+'_oracle.json')).write_text(json.dumps(report,indent=2)+'\n');assert report['passed']
