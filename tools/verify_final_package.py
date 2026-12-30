"""Add accepted evidence, verify a portable rebuild and extract-check the ZIP."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('--base',type=Path,required=True)
a=p.parse_args()
package=ROOT/'simraiser_v1_0_release'
manifest_path=package/'manifest.json'
assert manifest_path.is_file(),'Stage the package first'
towns=json.loads((ROOT/'playtest/final_towns_readiness_report.json').read_text())
assert towns['passed'] and towns['passed_towns']==6
for row in towns['runs']:
    folder=Path(row['path'])
    assert json.loads((folder/'integration.json').read_text())==row['observations']
    run=json.loads((folder/'run.json').read_text())
    o=row['observations']
    assert run['completed'] and all(o[key] for key in ('entered','house_seen','empty_seen','field_seen','growth_seen'))
    assert o['initial_population']>=2 and o['max_population']>o['initial_population'] and o['hourglasses']>0
    if 'gameplay_pass' in run:assert run['gameplay_pass'] is True
    assert run['inputs']['rom']['sha256']==towns['rom_sha256']
accepted=set()
def collect(value):
    if isinstance(value,dict):
        for child in value.values():collect(child)
    elif isinstance(value,list):
        for child in value:collect(child)
    elif isinstance(value,str) and 'playtest' in value and 'final_towns' in value:
        candidate=Path(value.replace('\\','/'))
        if candidate.is_file():candidate=candidate.parent
        if candidate.is_dir() and candidate.resolve().parent==ROOT/'playtest':accepted.add(candidate)
collect(towns)
assert len(accepted)>=6
for folder in accepted:
    dest=package/'evidence'/folder.name;dest.mkdir(exist_ok=True)
    for name in ('run.json','integration.json','town-integration.tsv','controller.tsv','planned-jobs.txt','native-sun-cast.txt','final.png','entry.png'):
        if (folder/name).is_file():shutil.copy2(folder/name,dest/name)
    for name in ('probe.lua','towns.lua'):
        if (folder/name).is_file():shutil.copy2(folder/name,dest/(name+'.txt'))
origin=ROOT/'recovery/native_northwall'
dest=package/'evidence/native_skull_earthquake';dest.mkdir(exist_ok=True)
for source in (origin/'native-origin-evidence.json',origin/'native-disassembly.txt',origin/'origin_trace/miracle-origin.tsv'):
    shutil.copy2(source,dest/source.name)
manifest=json.loads(manifest_path.read_text())
manifest['files']={file.relative_to(package).as_posix():hashlib.sha256(file.read_bytes()).hexdigest()
                   for file in sorted(package.rglob('*')) if file.is_file() and file.name!='manifest.json'}
manifest_path.write_text(json.dumps(manifest,indent=2))
rebuild=ROOT/'rebuilt_package_final'
assert not rebuild.exists()
subprocess.run([sys.executable,'-B',str(package/'builder/build_simraiser_v1_0.py'),str(a.base.resolve()),'--output',str(rebuild)],check=True)
assert (rebuild/'simraiser_v1_0.sfc').read_bytes()==(package/'simraiser_v1_0.sfc').read_bytes()
assert (rebuild/'patch_only/simraiser_v1_0.ips').read_bytes()==(package/'patch_only/simraiser_v1_0.ips').read_bytes()
subprocess.run([sys.executable,'-B',str(package/'verify_package.py'),'--base',str(a.base.resolve())],check=True)
archive=ROOT/'simraiser_v1_0_release.zip'
extracted=ROOT/'verify_zip_final_v10'
assert not archive.exists() and not extracted.exists()
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as bundle:
    for file in sorted(package.rglob('*')):
        if file.is_file() and '__pycache__' not in file.parts:
            bundle.write(file,Path(package.name)/file.relative_to(package))
with zipfile.ZipFile(archive) as bundle:
    assert bundle.testzip() is None
    bundle.extractall(extracted)
subprocess.run([sys.executable,'-B',str(extracted/package.name/'verify_package.py'),'--base',str(a.base.resolve())],check=True)
report={'passed':True,'rom_sha256':manifest['rom_sha256'],
        'zip_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
        'zip_bytes':archive.stat().st_size,'portable_rom_and_ips_identical':True,
        'manifest_verified':True,'clean_base_ips_roundtrip':True,'zip_integrity_and_extracted_verified':True,
        'accepted_town_evidence_folders':[path.name for path in sorted(accepted)]}
(ROOT/'evidence/package-verification.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
