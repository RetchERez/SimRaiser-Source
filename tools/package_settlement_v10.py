"""Package a verified public IPS/README release without ROMs or user saves."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import zlib

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import build_simraiser_v1_1 as engine

def sha(data):return hashlib.sha256(data).hexdigest()

def independent_apply(base,patch):
    """Independent record parser: do not reuse the build emitter's decoder."""
    assert patch[:5]==b'PATCH';result=bytearray(base);position=5
    while patch[position:position+3]!=b'EOF':
        offset=int.from_bytes(patch[position:position+3],'big');position+=3
        count=int.from_bytes(patch[position:position+2],'big');position+=2
        if count:
            payload=patch[position:position+count];assert len(payload)==count;position+=count
        else:
            count=int.from_bytes(patch[position:position+2],'big');position+=2
            assert count and position<len(patch);payload=patch[position:position+1]*count;position+=1
        if len(result)<offset+count:result.extend(bytes(offset+count-len(result)))
        result[offset:offset+count]=payload
    position+=3
    if len(patch)-position==3:
        final=int.from_bytes(patch[position:],'big');result=result[:final]+bytes(max(0,final-len(result)))
    else:assert position==len(patch)
    return bytes(result)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,required=True)
    p.add_argument('--rom',type=Path,required=True)
    p.add_argument('--verification',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();base=a.base.read_bytes();rom=a.rom.read_bytes()
    verified=json.loads(a.verification.read_text())
    assert len(base)==0x100000 and zlib.crc32(base)&0xffffffff==0xeac3358d
    assert hashlib.sha1(base).hexdigest()=='e8365852cc20178d42c93cd188a7ae9af45369d7'
    assert len(rom)==0x200000 and rom[0x7fd7:0x7fd9]==b'\x0b\x05'
    assert verified['passed'] and verified['rom_sha256']==sha(rom)
    assert verified['checks'] and all(c['passed']for c in verified['checks'].values())
    required={'food_policy','story_progression','arrival_transactions','sound_queue','visible_settlement','lifecycle','six_native_towns','planner','saves','save_payload_oracle','action_controls','focused_regressions','natural_fillmore','native_act2_entry','search_budget','source_review','portable_rebuild','ips_unit_tests','preview_timing'}
    assert required<=verified['checks'].keys(),required-verified['checks'].keys()
    assert (sum(rom)&65535)==int.from_bytes(rom[0x7fde:0x7fe0],'little')
    patch=engine.make_ips(base,rom)
    assert independent_apply(base,patch)==rom
    readme=f'''SIMRAISER v1.0
By Retch

A native ActRaiser (USA) city-planning hack. No Lua is needed to play.
You build the town; an autonomous Angel fights and guards it.

INSTALL
Apply patch_only/simraiser_v1_0.ips to your own clean, unheadered
ActRaiser (USA) ROM (1,048,576 bytes):
CRC32: EAC3358D
SHA-1: E8365852CC20178D42C93CD188A7AE9AF45369D7
The patched ROM expands to 2,097,152 bytes and uses 32 KiB SRAM.
Keep the IPS in patch_only/. Do not put it beside a prepatched ROM with
the same filename: emulator automatic patching can apply it twice.
Use native Progress Log/Continue. Older emulator save states are not a
supported way to change ROM versions. Back up your existing game save.

TOWN CONTROLS
Select, or the native menu's Build command: enter/leave Build Mode.
L+R together: backup Build Mode toggle.
D-pad: move the separate cell cursor. L/R: choose an unlocked tool.
A: place the previewed item. Hold A to paint roads or clear terrain.
B: leave Build Mode. X: acknowledge a tool-unlock message.
To clear an occupied home, select DEMOLISH and briefly hold A.
Buildings and decoration have no SP cost. Miracles keep native SP rules.
Native dialogue, menus, miracles and action-stage controls remain active.

BUILDING AND PEOPLE
The camera stays with the planner, and does not follow the Angel.
Place roads, empty homes, native production buildings, bridges, trees
and rocks. Green/red previews show whether the selected item fits.
Roads connect to neighboring roads and structures. Water and the temple
are protected. Bridges require the native regional unlock and crossing.
Destroyed building sites can be rebuilt without a separate bulldoze step.

At the hourglass, available villagers walk from the temple along connected
roads to an empty home. The house fills and population rises on arrival.
The native growth/build sound plays after a successful arrival. Broken
routes, destroyed homes or cancelled trips do not consume growth credits.
The Angel still earns native growth credits by defeating monsters; an
empty home alone does not guarantee immediate settlement.

FOOD AND PROGRESSION
Food buildings are optional for ordinary growth, story events and Act II.
They extend the resident limit and are needed for full population and the
highest Master level. Productive native fields, wheat, windmills, workshops
and livestock pens contribute; bridges and destroyed/stopped fields do not.
Existing residents above a changed limit are retained.
Food-free/full resident limits, respectively:
Fillmore 698/922; Bloodpool 674/890; Kasandora 706/906;
Aitos 570/754; Marahna 410/538; Northwall 490/650.
These are SimRaiser limits, not original-game maximum-population claims.
Native discoveries, offerings, disputes, disasters and quest holds remain.
Connect roads into lair areas and grow your town to seal lairs. Native
rewards raise civilization; newly placed homes use the unlocked tier.
Existing homes retain their tier; clear/rebuild them to use a higher tier.
Food-related optional offerings still need their relevant native targets.

VERIFICATION
Tested in Mesen 2.1.1 using controller-driven runs and isolated diagnostics:
visible settlement and sound in all six towns; food-free Fillmore growth,
lair rewards, bridge discovery and Act II entry; native story/offerings;
road/bridge routes and cancellation; Save/Continue and older save payloads;
controls, previews, HUD, Angel behavior and action-stage entry/controls.
Some diagnostics set up prerequisites explicitly. This is not a claim of
a complete unassisted six-town campaign or a verified ending playthrough.
Extremely dense synthetic road/town layouts can briefly pause at growth
cycles (about one second in the largest stress fixture).

PATCHED ROM IDENTIFICATION
CRC32: {zlib.crc32(rom)&0xffffffff:08X}
SHA-256: {sha(rom)}
IPS SHA-256: {sha(patch)}

This archive contains only the patch and this README. No game ROM, game
save, emulator state, emulator or gameplay Lua script is included.
'''
    a.output.mkdir(parents=True,exist_ok=False)
    repository=a.output/'repository';(repository/'patch_only').mkdir(parents=True)
    (repository/'README.txt').write_bytes(readme.replace('\n','\r\n').encode('ascii'))
    (repository/'patch_only/simraiser_v1_0.ips').write_bytes(patch)
    archive=a.output/'simraiser_v1_0_release.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9)as z:
        for path in ('README.txt','patch_only/simraiser_v1_0.ips'):
            info=zipfile.ZipInfo(path,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,(repository/path).read_bytes())
    with zipfile.ZipFile(archive)as z:
        assert z.namelist()==['README.txt','patch_only/simraiser_v1_0.ips']
        assert independent_apply(base,z.read('patch_only/simraiser_v1_0.ips'))==rom
        assert z.testzip()is None
    report={'passed':True,'rom_sha256':sha(rom),'ips_sha256':sha(patch),'zip_sha256':sha(archive.read_bytes()),'files':['README.txt','patch_only/simraiser_v1_0.ips'],'archive':str(archive.resolve()),'repository':str(repository.resolve()),'verification_sha256':sha(a.verification.read_bytes())}
    (a.output/'package-verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
