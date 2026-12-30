"""Export the current final emitters as a standalone clean-base builder."""
from pathlib import Path
import shutil

def export_builder(root: Path, destination: Path, version='1.0'):
    ROOT=root
    assert version in ('1.0','1.1','1.2')
    slug='v'+version.replace('.','_')
    destination.mkdir(parents=True,exist_ok=True)
    # Export exactly the same emitters with an explicit, portable command line.
    engine=(ROOT/'src/build_simraiser_v1_1.py').read_text()
    engine=engine[:engine.index('\ndef main():')]
    engine=engine[:engine.index('\ndef make_ai_code():')]+engine[engine.index('\ndef fix_checksum('):]
    engine='\n'.join(line for line in engine.split('\n') if not line.startswith(('BASE=','OUTDIR=','ZIP=','PREFIX=')))
    (destination/'engine.py').write_text(engine,encoding='utf-8')
    for source in (ROOT/'src').glob('*.py'):
        if source.name!='build_simraiser_v1_1.py':shutil.copy2(source,destination/source.name)
    source=(ROOT/'tools/build_candidate.py').read_text()
    imports='\n'.join(line for line in source.splitlines() if line.startswith('from ') and not line.startswith('from pathlib'))
    header='''"""Rebuild SimRaiser v1.0. By Retch."""
    import argparse,hashlib,zlib
    from pathlib import Path
    import engine as m
    '''+imports+'''
    p=argparse.ArgumentParser()
    p.add_argument('base',type=Path)
    p.add_argument('--output',type=Path,default=Path('rebuilt_v1_0'))
    args=p.parse_args()
    base=args.base.read_bytes()
    assert len(base)==0x100000,'Expected a clean unheadered1MiB ROM'
    assert zlib.crc32(base)&0xffffffff==0xEAC3358D
    assert hashlib.sha1(base).hexdigest()=='e8365852cc20178d42c93cd188a7ae9af45369d7'
    '''
    body=source[source.index('rom=bytearray(base)'):]
    first=body.index('version=');last=body.index('out.mkdir',first)
    body=body[:first]+"version='v1_0'\nout=args.output.resolve()\n"+body[last:]
    body=body.replace('out.mkdir(exist_ok=True)','out.mkdir(parents=True,exist_ok=True)')
    body=body.replace('Candidate built; emulator verification pending','SimRaiser v1.0 rebuilt')
    assert 'ROOT' not in body and 'sys.argv' not in body
    header='\n'.join(line[4:] if line.startswith('    ') else line for line in header.splitlines())+'\n'
    text=header+body
    if version!='1.0':text=text.replace('v1.0','v'+version).replace('v1_0',slug)
    (destination/('build_simraiser_'+slug+'.py')).write_text(text,encoding='utf-8')
