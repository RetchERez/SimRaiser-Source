"""Verify the packaged ROM, file manifest, IPS location and optional clean base."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zlib

root=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--base',type=Path)
args=p.parse_args()
manifest=json.loads((root/'manifest.json').read_text())
for name,expected in manifest['files'].items():
    actual=hashlib.sha256((root/name).read_bytes()).hexdigest()
    assert actual==expected,f'File digest mismatch: {name}'
stem='simraiser_v'+manifest['version'].replace('.','_')
rom=(root/(stem+'.sfc')).read_bytes()
assert len(rom)==0x100000
assert f'{zlib.crc32(rom)&0xffffffff:08X}'==manifest['rom_crc32']
assert hashlib.sha1(rom).hexdigest().upper()==manifest['rom_sha1']
assert hashlib.sha256(rom).hexdigest()==manifest['rom_sha256']
checksum=int.from_bytes(rom[0x7fde:0x7fe0],'little')
complement=int.from_bytes(rom[0x7fdc:0x7fde],'little')
assert checksum^complement==0xffff and sum(rom)&0xffff==checksum
ips_path=root/('patch_only/'+stem+'.ips')
assert ips_path.exists() and not (root/(stem+'.ips')).exists()
assert all(p.parent==root/'patch_only' for p in root.rglob('*.ips'))
assert not list(root.rglob('*.lua')),'Gameplay package should not need Lua'
assert (root/(stem+'.srm')).stat().st_size==manifest.get('sram_bytes',16384)
assert 2**rom[0x7fd8]*1024==manifest.get('sram_bytes',16384)
if args.base:
    sys.path.insert(0,str(root/'builder'))
    import engine
    base=args.base.read_bytes()
    assert len(base)==0x100000
    assert zlib.crc32(base)&0xffffffff==0xEAC3358D
    assert hashlib.sha1(base).hexdigest()=='e8365852cc20178d42c93cd188a7ae9af45369d7'
    assert engine.apply_ips(base,ips_path.read_bytes())==rom,'IPS round-trip differs'
print('SimRaiser v'+manifest['version']+' package verification: PASS')
print('CRC32='+manifest['rom_crc32'])
print('SHA-256='+manifest['rom_sha256'])
