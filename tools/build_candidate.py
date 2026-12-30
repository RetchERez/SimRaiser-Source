"""Build only from the verified clean base preserving the verified final v1.1 lineage."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import zlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from planner_polish import make_paint,make_hold,make_unlock,make_text,make_tool_names,make_action_text,make_clear_hud,make_context
from vacant_visual import make_vacant_visual
from footprint_fix import make_footprint_fix,make_ruin_normalizer
from planner_main import make_main_code
from angel_ai import make_ai_code,make_camera_code,make_focus_code,make_defense_code
from roads import make_roads,make_save
from occupancy import make_occupancy
from food_capacity import make_food_capacity
from settlement import make_settlement
from settlement_admission import make_arrival,ARRIVAL_ENTRY
from settlement_sound import make_settlement_sound
from road_access import make_road_access
from terrain_clear import make_terrain_clear
from offering_compat import make_wheat_code,make_wheat_lookup
from decorations import make_decorations
from build_preview import make_main as make_preview_main,make_nmi as make_preview_nmi,make_dma as make_preview_dma,art_table,block_masks,make_budget,make_retention
from road_progression import make_road_progression
from structures import make_available,make_structure_builder,make_demolition,make_hud,make_activate,make_marker,make_growth_text,make_cell_reason,make_feedback_text
from building_counter import make_building_counter
from growth_access import make_growth_access

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('builder',ROOT/'src/build_simraiser_v1_1.py')
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
base=Path(sys.argv[1]).read_bytes()
assert len(base)==0x100000
assert zlib.crc32(base)&0xffffffff==0xEAC3358D
assert hashlib.sha1(base).hexdigest()=='e8365852cc20178d42c93cd188a7ae9af45369d7'
rom=bytearray(base)+bytearray(b'\xff'*0x100000)
food,food_hooks=make_food_capacity(m)
settlement,settlement_hooks=make_settlement(m,commit_address=ARRIVAL_ENTRY)
sound,sound_hooks=make_settlement_sound(m,settlement_hooks)
def patch(offset,expected,replacement):
    assert rom[offset:offset+len(expected)]==expected,hex(offset)
    assert len(expected)==len(replacement)
    rom[offset:offset+len(replacement)]=replacement
def inject(address,data):
    off=m.lorom(address>>16,address&0xffff)
    patch(off,b'\xff'*len(data),data)
patch(0x7fd7,b'\x0a',b'\x0b') # Native LoROM header: expanded 2 MiB.
for blocks in (food,settlement,sound,make_arrival(m,food_hooks,sound_hooks)):
    for addr,data in blocks.items():inject(addr,data)
# Cancel before the native Return to Sky Palace transition retires town actors.
# Other menus/pickers keep their normal pause/resume behavior.
scene=m.Asm(0x9440);scene.b(0x22);scene.long(sound_hooks['cancel']);scene.b(0x22);scene.long(0x038168);scene.b(0x6b)
inject(0x219440,scene.resolve())
patch(0x8233,bytes.fromhex('22688103'),bytes.fromhex('22409421'))
assert len(m.make_nmi_code(0x8000))<=0x800
inject(0x228000,m.make_nmi_code(0x8000))
inject(0x1f9000,bytes.fromhex('5C008022'))
preview_dma,preview_hooks=make_preview_dma(m)
inject(0x1f8000,make_preview_main(m))
inject(0x1fbc00,preview_dma)
inject(0x1ff800,make_preview_nmi(m,preview_hooks))
inject(0x1fa500,art_table(base))
inject(0x1f9f00,make_growth_text(m))
inject(0x219600,block_masks())
inject(0x219800,make_building_counter(m))
inject(0x219a00,make_growth_access(m))
inject(0x21a000,make_feedback_text(m))
import build_preview
# Last SIM main-loop call: finish native work, validate preview, then enable NMI.
a=m.Asm(0x8f00);a.b(0x22,0x06,0xc2,0x02,0x22);a.long(settlement_hooks['tick']);a.b(0x22);a.long(sound_hooks['poll']);a.b(0x08,0xc2,0x30,0x48,0xda,0x5a,0x22);a.long(build_preview.FINALIZE);a.b(0x7a,0xfa,0x68,0x28,0x6b)
inject(0x1f8f00,a.resolve())
patch(0x11e,bytes.fromhex('2206C202'),bytes.fromhex('22008F1F'))
inject(0x1f8f40,make_budget(m))
inject(0x1ff740,make_retention(m))
inject(0x02ff00,bytes.fromhex('5C408F1F60'))
patch(0x12c6d,bytes.fromhex('20BBAE'),bytes.fromhex('2000FF'))

patch(0x12c06,bytes.fromhex('22C3AD02'),bytes.fromhex('2200F81F'))
terrain,terrain_hooks=make_terrain_clear(m)
inject(0x1f9800,terrain)
inject(0x1f9c00,make_road_progression(m))
inject(0x1f9e00,make_wheat_code(m))
inject(0x1f9e20,make_wheat_lookup(m))
# Wheat targeting accepts every cell of a manually positioned2x2 field.
patch(0x9d8c,bytes.fromhex('E0FF'),bytes.fromhex('F0FF'))
patch(0x9d97,bytes.fromhex('E0FF'),bytes.fromhex('F0FF'))
patch(0x9d9f,bytes.fromhex('22BCBD03'),bytes.fromhex('22209E1F'))
# Wheat converts the field actually found by native selection, including
# manually positioned fields away from a native 4x4 plot origin.
patch(0x9de3,bytes.fromhex('2277BE03'),bytes.fromhex('22009E1F'))
inject(0x1fa800,make_ai_code(m))
inject(0x1ff520,make_defense_code(m))
inject(0x1fc700,make_cell_reason(m))
inject(0x1fb200,make_main_code(m))
inject(0x1fc000,make_camera_code(m))
inject(0x1fc200,make_focus_code(m))
roads,entry=make_roads(m)
inject(0x1fcc00,make_road_access(m))
inject(0x1fb1b0,bytes.fromhex('F4589E5CBDB503'))
inject(0x1fb1a0,bytes.fromhex('F4589E5C7EC003'))
occupancy,occupancy_hooks=make_occupancy(m,food_hooks,settlement_hooks)
for addr,data in occupancy.items(): inject(addr,data)
decorations,decoration_hooks=make_decorations(m)
for addr,data in decorations.items(): inject(addr,data)
save,hooks=make_save(m,occupancy_hooks,decoration_hooks)
inject(0x1fd000,roads)
inject(0x1fd800,save)
for addr,fn in ((0x1fe000,make_available),(0x1fe200,make_structure_builder),(0x1fe800,make_demolition),(0x1fec00,make_hud),(0x1ff400,make_activate),(0x1ff480,make_marker)):
    inject(addr,fn(m))
inject(0x1fb1f8,bytes.fromhex('F4589E5C9F9D03'))
# Native menu Build closes normally, then activates the planner instead of $94B0.
patch(0x8244,base[0x8244:0x8250],bytes.fromhex('20B68C2070922200F41F1860'))
# Pad both native label rows so the previous command leaves no trailing glyphs.
label=b'Build'+b' '*10+b'\r'+b' '*14+b'\0'
for offset,pointer in ((0xfad0,0xf350),(0xfaf0,0xf36c)):
    patch(offset,base[offset:offset+len(label)],label)
    patch(pointer,base[pointer:pointer+2],offset.to_bytes(2,'little'))
# Draw the native terrain after restoring exact planner edits.
inject(0x1fb1f0,bytes.fromhex('F4589E5C29AE03'))
# Patrol state is transient: each native town entry begins with a fresh guard.
entry_wrapper=bytes([0x22,sound_hooks['cancel']&255,(sound_hooks['cancel']>>8)&255,sound_hooks['cancel']>>16])+bytes.fromhex('08C22048A900008F10A97F6828')+bytes([0x22,entry&255,(entry>>8)&255,0x1f])+bytes.fromhex('2200C21F22F0B11F22E0B11F6B')
inject(0x1fc100,entry_wrapper)
patch(0x180b9,bytes.fromhex('2029AE204D9D'),bytes.fromhex('2200C11FEAEA'))
for offset,original,kind in ((0x2c,0x038000,'newgame'),(0x8ab1,0x03a656,'save'),(0x1279f,0x03a83a,'continue')):
    wrapper=m.Asm(0x9000+('newgame','save','continue').index(kind)*0x10)
    wrapper.b(0x22);wrapper.long(sound_hooks['cancel']);wrapper.b(0x22);wrapper.long(hooks[kind]);wrapper.b(0x6b)
    addr=0x210000|wrapper.pc
    inject(addr,wrapper.resolve())
    patch(offset,bytes([0x22,original&255,(original>>8)&255,original>>16]),bytes([0x22,addr&255,(addr>>8)&255,addr>>16]))
# Native 8 KiB payload is retained; a separately checked planner layer uses 2 KiB.
patch(0x7fd8,bytes([3]),bytes([5]))
patch(0xb22a,bytes.fromhex('22C6B401'),bytes.fromhex('2200C01F'))
patch(0x80ad,bytes.fromhex('22C6B401'),bytes.fromhex('2200C01F'))
# The native recurring HUD text program redraws SP after planner main returns.
# Keep population/newline, then end the string before the removed SP row.
# Ten literal spaces advanced past its shorter formatted width and erased
# the first BUILD MODE glyph on the following row.
patch(0xf477,bytes.fromhex('20090382022F09038402'),b'\0'*10)
# Four native corner parts, reduced from a 64px picker to a 16px cell frame.
inject(0x01ffc0,bytes.fromhex('04010000CE01010008CE81010800CE41010808CEC1'))
patch(0x12c51,bytes.fromhex('AD184225F485A0'),bytes.fromhex('2200901FEAEAEA'))
patch(0xb253,bytes.fromhex('22EB9B01'),bytes.fromhex('2200B11F'))
# Preserve every return flag/register of the original interaction call.
free=bytes.fromhex('2200800108C22048A901008F8C9F7F2200B21F68286B')
modal=bytes.fromhex('2280C11F22B792016B')
inject(0x1fb000,free)
inject(0x1fb040,modal)
# Native SIM pause reads $4219 directly, so input masking alone cannot own START.
# Preserve P and full A; skip only when free SIM planner owns the controller.
pause=bytes.fromhex('08C22048AF8C9F7FC90100D00BAF809F7F290100D0028020682822FCBE026B')
# Assemble branches symbolically to keep all stack paths balanced.
a=m.Asm(0xb080)
a.b(0x08,0xc2,0x20,0x48,*m.lda_long(m.V_FREE),0xc9); a.w(1)
a.branch(0xd0,'vanilla')
a.b(*m.lda_long(m.V_ACTIVE),0x29); a.w(1); a.branch(0xf0,'vanilla')
a.b(0x68,0x28,0x6b)
a.label('vanilla'); a.b(0x68,0x28,0x22,0xfc,0xbe,0x02,0x6b)
inject(0x1fb080,a.resolve())
face=m.Asm(0xb100)
face.b(0x22,0x00,0xa8,0x1f,0x22,0xeb,0x9b,0x01,0x08,0xc2,0x20,0x48,0xe2,0x20)
face.b(*m.lda_long(0x7f9f98),0xc9,1); face.branch(0xd0,'done')
face.b(*m.lda_long(0x7f9f96),*m.sta_long(0x7e0b06))
face.label('done'); face.b(0xc2,0x20,0x68,0x28,0x6b)
inject(0x1fb100,face.resolve())
# Scope synthetic controller input through the entire native Angel update:
# its movement helper runs before the arrow gate and windup state dispatch.
# $01:B21B saves/restores entry P and immediately replaces A. Save the original
# P/input on this call's stack, then retain the native returned A while removing
# those saved words. X/Y/DBR/D and the native return flags are unchanged.
angel_update=m.Asm(0xb140)
angel_update.b(0x08,0xc2,0x20,0xa5,0xa0,0x48,0x22,0x1b,0xb2,0x01)
angel_update.b(0xc2,0x20,0x48,0xa3,3,0x85,0xa0,0xa3,1,0x83,3,0x68,0x68,0x28,0x6b)
assert angel_update.here()<=0xb180
inject(0x1fb140,angel_update.resolve())
for offset in (0xfa,0x946a,0x9498,0x1b230):
    patch(offset,bytes.fromhex('221BB201'),bytes.fromhex('2240B11F'))
hide=m.Asm(0xc180)
m.save_scratch(hide)
hide.b(0xa9); hide.w(0); hide.b(*m.sta_long(m.V_PENDING),*m.sta_long(0x7fa960),*m.sta_long(m.V_FREE),0x22,0x80,0xf4,0x1f)
hide.b(0xa9); hide.w(0x4000); hide.b(*m.sta_long(0x7e1072))
hide.b(*m.lda_long(m.V_HUD));hide.branch(0xf0,'done');hide.b(0x22);hide.long(0x1fe9d0)
hide.label('done'); m.restore_scratch(hide); hide.b(0x6b)
inject(0x1fc180,hide.resolve())
# JSL -> PEA return in native bank -> JML RTS helper -> native RTL.
# $03:9E59 is an existing RTL, so no native data padding needs repurposing.
inject(0x1fb1c0,bytes.fromhex('F4589E5C5A9B03'))
inject(0x1fb1d0,bytes.fromhex('F4589E5CFB9C03'))
inject(0x1fb1e0,bytes.fromhex('F4589E5C4D9D03'))
patch(0x10c,bytes.fromhex('22FCBE02'),bytes.fromhex('2280B01F'))
patch(0xf0,bytes.fromhex('22008001'),bytes.fromhex('2200B01F'))
patch(0x9288,bytes.fromhex('22B79201'),bytes.fromhex('2240B01F'))
# Replace automatic construction with house admission at the native hourglass.
patch(0x182db,base[0x182db:0x182e3],bytes.fromhex('2200C41F205C8560'))
# No offscreen auto-building, nor guided development/road stamping each frame.
patch(0x1829b,bytes.fromhex('20B984'),bytes.fromhex('EAEAEA'))
patch(0x186f4,bytes.fromhex('BD'),bytes.fromhex('60'))
# Developed road metadata must not stamp native road templates on town re-entry.
patch(0x1ac8e,bytes.fromhex('AD'),bytes.fromhex('60'))
# Native census keeps empty planner houses out of the population total.
patch(0x1c113,bytes.fromhex('BD0200293000'),bytes.fromhex('2200C81F80D6'))
inject(0x1f9460,make_paint(m))
inject(0x1fdad0,make_hold(m))
inject(0x1fbe60,make_unlock(m))
inject(0x1fa1a0,make_text(m))
inject(0x1fa200,make_context(m))
inject(0x1f9930,make_tool_names(m))
inject(0x1fe0b0,make_action_text(m))
inject(0x1fe9d0,make_clear_hud(m))
vacant,refresh=make_vacant_visual(m)
for address,data in vacant.items():
    if address!=0x03a5cc: inject(address,data)
patch(0x1a5cc,bytes.fromhex("DA20439CFA"),bytes.fromhex("2200B91FEA"))
inject(0x1ffa00,make_footprint_fix(m)[0])
inject(0x1ffad0,make_ruin_normalizer(m))
patch(0x19ff6,bytes.fromhex("9D00209D01209D10209D1120"),bytes.fromhex("2200FA1F")+b"\xea"*8)
checksum,complement=m.fix_checksum(rom)
version=sys.argv[2] if len(sys.argv)>2 else 'v1_2'
out=ROOT/('candidate_'+version)
out.mkdir(exist_ok=True)
import json,build_preview
(out/'preview-symbols.json').write_text(json.dumps(build_preview.NMI_LABELS,indent=2))
(out/'settlement-symbols.json').write_text(json.dumps(settlement_hooks,indent=2))
(out/'sound-symbols.json').write_text(json.dumps(sound_hooks,indent=2))
(out/('simraiser_'+version+'.sfc')).write_bytes(rom)
(out/'patch_only').mkdir(exist_ok=True)
ips=m.make_ips(base,rom)
(out/('patch_only/simraiser_'+version+'.ips')).write_bytes(ips)
assert m.apply_ips(base,ips)==rom
print('Candidate built; emulator verification pending')
print(f'CRC32={zlib.crc32(rom)&0xffffffff:08X} SHA256={hashlib.sha256(rom).hexdigest()} checksum={checksum:04X}/{complement:04X}')
