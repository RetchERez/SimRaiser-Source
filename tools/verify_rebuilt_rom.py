"""Verify the recovered final binary, checksum and clean-base patch roundtrip."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import zlib

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('--base',required=True,type=Path)
p.add_argument('--rom',required=True,type=Path)
p.add_argument('--ips',required=True,type=Path)
p.add_argument('--out',type=Path)
a=p.parse_args()
base,rom,ips=a.base.read_bytes(),a.rom.read_bytes(),a.ips.read_bytes()
assert len(base)==len(rom)==0x100000
assert zlib.crc32(base)&0xffffffff==0xEAC3358D
assert hashlib.sha1(base).hexdigest()=='e8365852cc20178d42c93cd188a7ae9af45369d7'
spec=importlib.util.spec_from_file_location('engine',ROOT/'src/build_simraiser_v1_1.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
assert m.apply_ips(base,ips)==rom
checksum=int.from_bytes(rom[0x7fde:0x7fe0],'little')
assert checksum==(sum(rom)&0xffff)
assert checksum^int.from_bytes(rom[0x7fdc:0x7fde],'little')==0xffff
assert 2**rom[0x7fd8]*1024==32768
sha=hashlib.sha256(rom).hexdigest()
assert sha=='af0d2b76bfbe2bdca187044a457223768ec27c9e6d3c9b94c754ae7f7e958bc9'
report={'passed':True,'method':'Exact match to recorded final binary; SNES checksum and clean-base IPS roundtrip.',
        'rom_sha256':sha,'rom_sha1':hashlib.sha1(rom).hexdigest(),
        'rom_crc32':f'{zlib.crc32(rom)&0xffffffff:08X}',
        'ips_sha256':hashlib.sha256(ips).hexdigest(),'sram_bytes':32768}
if a.out:a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
