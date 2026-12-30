"""Patch round trips must support expanded native code banks."""
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('engine',ROOT/'src/build_simraiser_v1_1.py')
engine=importlib.util.module_from_spec(spec);spec.loader.exec_module(engine)

class IpsExpansionTests(unittest.TestCase):
    def test_same_size_roundtrip(self):
        base=bytes(range(64));new=bytearray(base);new[12:15]=b'ABC'
        self.assertEqual(engine.apply_ips(base,engine.make_ips(base,new)),bytes(new))

    def test_expanded_ff_banks_and_code_roundtrip(self):
        base=b'\x55'*0x100000
        new=bytearray(base+b'\xff'*0x100000)
        new[0x100000:0x100008]=bytes.fromhex('08C230A912346828')
        new[0x108000:0x108008]=b'new-bank'
        patch=engine.make_ips(base,new)
        self.assertEqual(engine.apply_ips(base,patch),bytes(new))
        self.assertLess(len(patch),0x10000,'Repeated FF banks should use standard IPS RLE')

    def test_external_sparse_extension_zero_fills_gap(self):
        patch=b'PATCH'+(16).to_bytes(3,'big')+b'\x00\x02ABEOF'
        self.assertEqual(engine.apply_ips(b'1234',patch),b'1234'+bytes(12)+b'AB')

    def test_truncated_record_rejected(self):
        with self.assertRaises(ValueError):engine.apply_ips(b'',b'PATCH\0\0\x01\0\x04AB')

    def test_invalid_header_rejected(self):
        with self.assertRaises(ValueError):engine.apply_ips(b'',b'WRONGEOF')

    def test_standard_final_size_trailer(self):
        self.assertEqual(engine.apply_ips(b'abcdefgh',b'PATCHEOF\0\0\x04'),b'abcd')

    def test_rle_split_cannot_start_at_eof_sentinel(self):
        k=0x454f46;base=bytearray(k+8);new=base.copy()
        new[k-8:k]=b'A'*8;new[k:k+8]=b'B'*8
        self.assertEqual(engine.apply_ips(base,engine.make_ips(base,new)),bytes(new))

    def test_generated_truncation_roundtrip(self):
        self.assertEqual(engine.apply_ips(b'abcdef',engine.make_ips(b'abcdef',b'abc')),b'abc')

if __name__=='__main__':unittest.main()
