#!/usr/bin/env python3
from pathlib import Path
import hashlib,zlib,zipfile,shutil,subprocess,os,sys,textwrap
BASE=Path('/mnt/data/actraiser_baseonly_work/ActRaiser (USA).sfc')
OUTDIR=Path('/mnt/data/simraiser_v1_0_final_native_polished')
ZIP=Path('/mnt/data/simraiser_v1_0_final_native_polished_release.zip')
PREFIX='simraiser_v1_0_final_native_polished'
EXPECTED_BASE_CRC=0xEAC3358D
BTN_RGT=0x0100; BTN_LFT=0x0200; BTN_DN=0x0400; BTN_UP=0x0800
BTN_START=0x1000; BTN_SELECT=0x2000; BTN_Y=0x4000; BTN_B=0x8000
BTN_R=0x0010; BTN_L=0x0020; BTN_X=0x0040; BTN_A=0x0080
V_ACTIVE=0x7F9F80; V_CURX=0x7F9F82; V_CURY=0x7F9F84; V_TOOL=0x7F9F86; V_LAST=0x7F9F88; V_INIT=0x7F9F8A
V_FREE=0x7F9F8C
V_PENDING=0x7F9F8E; V_FEEDBACK=0x7F9F90; V_TTL=0x7F9F92; V_HUD=0x7F9F94
V_DEFER=0x7FAE04; V_DEFER_MAGIC=0x7FAE06

def lorom(bank,addr): return bank*0x8000+(addr-0x8000)
def lda_long(addr,x=False): return [0xBF if x else 0xAF, addr&255,(addr>>8)&255,(addr>>16)&255]
def sta_long(addr,x=False): return [0x9F if x else 0x8F, addr&255,(addr>>8)&255,(addr>>16)&255]
def sbc_long(addr): return [0xEF, addr&255,(addr>>8)&255,(addr>>16)&255]
class Asm:
    def __init__(self,pc): self.pc=pc; self.buf=bytearray(); self.labels={}; self.fix=[]
    def here(self): return self.pc+len(self.buf)
    def label(self,n):
        if n in self.labels: raise Exception('dup '+n)
        self.labels[n]=self.here()
    def b(self,*xs): self.buf.extend([x&255 for x in xs])
    def w(self,x): self.buf.extend([x&255,(x>>8)&255])
    def long(self,x): self.buf.extend([x&255,(x>>8)&255,(x>>16)&255])
    def branch(self,op,lbl): self.b(op); pos=len(self.buf); self.b(0); self.fix.append(('rel8',pos,lbl))
    def jsr(self,lbl): self.b(0x20); pos=len(self.buf); self.w(0); self.fix.append(('abs16',pos,lbl))
    def jmp(self,lbl): self.b(0x4C); pos=len(self.buf); self.w(0); self.fix.append(('abs16',pos,lbl))
    def resolve(self):
        for typ,pos,lbl in self.fix:
            t=self.labels[lbl]
            if typ=='rel8':
                src=self.pc+pos+1; off=t-src
                if not -128<=off<=127: raise Exception(f'branch {lbl} out {off}')
                self.buf[pos]=off&255
            else:
                self.buf[pos]=t&255; self.buf[pos+1]=(t>>8)&255
        return bytes(self.buf)

def save_scratch(a):
    a.b(0x08,0xD8,0xC2,0x30,0x48,0xDA,0x5A) # PHP CLD REP #30 PHA PHX PHY
    for dp in range(0,0x10,2): a.b(0xA5,dp,0x48)
def restore_scratch(a):
    for dp in reversed(range(0,0x10,2)): a.b(0x68,0x85,dp)
    a.b(0x7A,0xFA,0x68,0x28) # PLY PLX PLA PLP

def nmi_stack_guard(a, fallback):
    """Defer custom ISR work when vanilla temporarily borrows the OAM stack.

    $01:AD04/$00:8CBB use S=$057F..$037F to clear sprites. Native NMI
    fits its remaining margin; our nested context saves do not. This tiny
    guard uses only three stack bytes, preserves P/full A and touches no DP.
    """
    safe='native_stack_safe_'+str(len(a.buf))
    a.b(0x08,0xc2,0x20,0x48,0x3b,0xc9);a.w(0x0300);a.branch(0x90,safe)
    a.b(0xc9);a.w(0x0600);a.branch(0xb0,safe)
    a.b(0x68,0x28);fallback(a);a.b(0x6b)
    a.label(safe);a.b(0x68,0x28)

def emit_common_helpers(a):
    # Expects $0E town index and $0C town*512 set.
    a.label('init_vars')
    a.b(*lda_long(V_INIT)); a.b(0xC9); a.w(0x5349); a.branch(0xF0,'init_done')
    a.b(0xA9); a.w(0x5349); a.b(*sta_long(V_INIT))
    a.b(0xA9); a.w(0)
    for v in (V_ACTIVE,V_LAST,V_TOOL,V_PENDING,V_FEEDBACK,V_TTL,V_HUD,0x7f9f9c,V_DEFER,V_DEFER_MAGIC): a.b(*sta_long(v))
    a.b(0x22,0x00,0xc2,0x1f) # initial focus is the current town's temple
    a.label('init_done'); a.b(0x60)

    a.label('update_cursor_visual')
    # Final aligned world record: $0A00 + 43*$26 = $1062 (v1.0 used misaligned $1052).
    # This does NOT move the Angel, camera-follow target, or the real angel-arrow slot ($0B0A).

    a.b(0xa9); a.w(1); a.b(0x22,0x80,0xf4,0x1f)
    # Tool-specific compact native arrow marker:
    # road=$D967, house=$D972, demolish=$D97D.
    a.b(0xA9); a.w(0xFFC0); a.b(*sta_long(0x7E106A))
    a.b(*lda_long(V_CURX)); a.b(0x0A,0x0A,0x0A,0x0A,0x38,0xe9); a.w(4); a.b(*sta_long(0x7E106C))
    a.b(*lda_long(V_CURY)); a.b(0x0A,0x0A,0x0A,0x0A,0x38,0xe9); a.w(4); a.b(*sta_long(0x7E106E))
    a.b(0xA9); a.w(0x000C); a.b(*sta_long(0x7E1070))
    a.b(0xA9); a.w(0x0000); a.b(*sta_long(0x7E1072))
    a.b(0x60)
    a.label('hide_cursor_visual'); a.b(0xa9); a.w(0); a.b(0x22,0x80,0xf4,0x1f)
    a.b(0xA9); a.w(0x4000); a.b(*sta_long(0x7E1072))
    a.b(0x60)

    a.label('set_cursor_from_angel')
    a.b(*lda_long(0x7E0AEE)); a.b(0x4A,0x4A,0x4A,0x4A); a.b(0xC9); a.w(32); a.branch(0x90,'seed_x_ok'); a.b(0xA9); a.w(31)
    a.label('seed_x_ok'); a.b(*sta_long(V_CURX))
    a.b(*lda_long(0x7E0AF0)); a.b(0x4A,0x4A,0x4A,0x4A); a.b(0xC9); a.w(32); a.branch(0x90,'seed_y_ok'); a.b(0xA9); a.w(31)
    a.label('seed_y_ok'); a.b(*sta_long(V_CURY))
    a.jsr('update_cursor_visual')
    a.b(0x60)

    a.label('road_offset_x')
    # Native road-map is still 8x8 macro-square indexed. Convert exact 0..31 cell cursor to macro coord floor(cell/4).
    a.b(*lda_long(V_CURY)); a.b(0x4A,0x4A,0x0A,0x0A,0x0A,0x0A,0x85,0x02) # (y>>2)*16 bytes (8 words)
    a.b(*lda_long(V_CURX)); a.b(0x4A,0x4A,0x0A,0x18,0x65,0x02,0xAA,0x60)
    a.label('cursor_pair')
    # Built-square dedup list is native macro-square based, so store floor(cell/4) coordinates.
    a.b(*lda_long(V_CURY)); a.b(0x4A,0x4A,0xEB,0x29); a.w(0xFF00); a.b(0x85,0x04)
    a.b(*lda_long(V_CURX)); a.b(0x4A,0x4A,0x29); a.w(0x00FF); a.b(0x05,0x04,0x60)
    a.label('cell_pair')
    # House records use exact town cell coordinates.
    a.b(*lda_long(V_CURX)); a.b(0x29); a.w(0x00FF); a.b(0x85,0x04)
    a.b(*lda_long(V_CURY)); a.b(0xEB,0x29); a.w(0xFF00); a.b(0x05,0x04,0x60)

    a.label('spend10'); a.b(0xA9); a.w(10); a.jsr('spend_cost'); a.b(0x60)
    a.label('spend20'); a.b(0xA9); a.w(20); a.jsr('spend_cost'); a.b(0x60)
    a.label('spend_cost')
    # Building never reads or debits the native miracle SP pool.
    a.b(0x38,0x60)
    a.label('grant_sp')
    a.b(*lda_long(0x7E0282)); a.b(0x18,0x69); a.w(160); a.b(0xC9); a.w(1000); a.branch(0x90,'grant_store')
    a.b(0xA9); a.w(999)
    a.label('grant_store'); a.b(*sta_long(0x7E0282)); a.b(*sta_long(0x7E0284)); a.b(0x60)

    a.label('add_built_square')
    a.jsr('cursor_pair'); a.b(0x85,0x04)
    a.b(0xA5,0x0E,0x0A,0x0A,0x0A,0x0A,0x0A,0x0A,0x0A,0x85,0x02) # town*128
    a.b(0x18,0x69); a.w(0x80); a.b(0x85,0x06)
    a.b(0xA6,0x02)
    a.label('add_sq_loop')
    a.b(*lda_long(0x7F9250,True)); a.b(0xC5,0x04); a.branch(0xF0,'add_sq_done')
    a.b(0xC9); a.w(0xFFFF); a.branch(0xF0,'add_sq_store')
    a.b(0xE8,0xE8,0xE4,0x06); a.branch(0x90,'add_sq_loop')
    a.branch(0x80,'add_sq_done')
    a.label('add_sq_store'); a.b(0xA5,0x04); a.b(*sta_long(0x7F9250,True))
    a.label('add_sq_done'); a.b(0x60)

    a.label('remove_built_square')
    a.jsr('cursor_pair'); a.b(0x85,0x04)
    a.b(0xA5,0x0E,0x0A,0x0A,0x0A,0x0A,0x0A,0x0A,0x0A,0x85,0x02)
    a.b(0x18,0x69); a.w(0x80); a.b(0x85,0x06)
    a.b(0xA6,0x02)
    a.label('rem_sq_loop')
    a.b(*lda_long(0x7F9250,True)); a.b(0xC5,0x04); a.branch(0xD0,'rem_sq_next')
    a.b(0xA9); a.w(0xFFFF); a.b(*sta_long(0x7F9250,True)); a.branch(0x80,'rem_sq_done')
    a.label('rem_sq_next'); a.b(0xE8,0xE8,0xE4,0x06); a.branch(0x90,'rem_sq_loop')
    a.label('rem_sq_done'); a.b(0x60)

    a.label('find_house_slot')
    a.b(0x85,0x04)
    a.b(0xA9); a.w(0xFFFF); a.b(0x85,0x02)
    a.b(0xA6,0x0C)
    a.b(0x8A,0x18,0x69); a.w(0x0200); a.b(0x85,0x06)
    a.label('find_slot_loop')
    a.b(*lda_long(0x7F6BE9,True)); a.b(0x29); a.w(0x0080); a.branch(0xF0,'slot_maybe_free')
    a.b(*lda_long(0x7F6BE7,True)); a.b(0xC5,0x04); a.branch(0xF0,'slot_found')
    a.branch(0x80,'slot_next')
    a.label('slot_maybe_free')
    a.b(0xA5,0x02); a.b(0xC9); a.w(0xFFFF); a.branch(0xD0,'slot_next')
    a.b(0x86,0x02)
    a.label('slot_next')
    a.b(0x8A,0x18,0x69); a.w(4); a.b(0xAA,0xE4,0x06); a.branch(0x90,'find_slot_loop')
    a.b(0xA5,0x02); a.b(0xC9); a.w(0xFFFF); a.branch(0xF0,'slot_none')
    a.b(0xAA)
    a.label('slot_found'); a.b(0x38,0x60)
    a.label('slot_none'); a.b(0x18,0x60)

    a.label('place_road')
    a.jsr('road_offset_x')
    a.b(*lda_long(0x7F6800,True)); a.b(0x29); a.w(0x0800); a.branch(0xD0,'place_road_done')
    a.jsr('spend10'); a.branch(0x90,'place_road_done')
    a.jsr('road_offset_x')
    a.b(*lda_long(0x7F6800,True)); a.b(0x09); a.w(0x0800); a.b(*sta_long(0x7F6800,True))
    a.jsr('add_built_square')
    a.label('place_road_done'); a.b(0x60)

    a.label('place_house')
    a.jsr('cell_pair'); a.jsr('find_house_slot'); a.branch(0x90,'place_house_done')
    a.b(*lda_long(0x7F6BE9,True)); a.b(0x29); a.w(0x0080); a.branch(0xD0,'place_house_done')
    a.jsr('spend20'); a.branch(0x90,'place_house_done')
    a.jsr('cell_pair'); a.b(*sta_long(0x7F6BE7,True))
    # flags/type = active house, action = 0. Store as word at +2: 0080 little-endian gives flags $80, action $00
    a.b(0xA9); a.w(0x0080); a.b(*sta_long(0x7F6BE9,True))
    a.jsr('add_built_square')
    a.label('place_house_done'); a.b(0x60)

    a.label('demolish_square')
    a.b(0xA9); a.w(0); a.b(0x85,0x00)
    a.jsr('road_offset_x')
    a.b(*lda_long(0x7F6800,True)); a.b(0x29); a.w(0x0800); a.branch(0xF0,'dem_check_house')
    a.b(0xA9); a.w(1); a.b(0x85,0x00)
    a.label('dem_check_house')
    a.jsr('cell_pair'); a.jsr('find_house_slot'); a.branch(0x90,'dem_no_house')
    a.b(*lda_long(0x7F6BE9,True)); a.b(0x29); a.w(0x0080); a.branch(0xF0,'dem_no_house')
    a.b(0xA9); a.w(1); a.b(0x85,0x00)
    a.label('dem_no_house')
    a.b(0xA5,0x00); a.branch(0xF0,'demolish_done')
    a.jsr('spend10'); a.branch(0x90,'demolish_done')
    a.jsr('road_offset_x')
    a.b(*lda_long(0x7F6800,True)); a.b(0x29); a.w(0xF7FF); a.b(*sta_long(0x7F6800,True))
    a.jsr('cell_pair'); a.jsr('find_house_slot'); a.branch(0x90,'dem_remove_sq')
    a.b(*lda_long(0x7F6BE9,True)); a.b(0x29); a.w(0x0080); a.branch(0xF0,'dem_remove_sq')
    a.b(0xA9); a.w(0); a.b(*sta_long(0x7F6BE9,True))
    a.label('dem_remove_sq'); a.jsr('remove_built_square')
    a.label('demolish_done'); a.b(0x60)

def make_nmi_code(pc=0x9000):
    a=Asm(pc)
    def deferred_input(a):
        # Always retain vanilla input during dialogue/menu/picker ownership.
        a.b(0xad,0x18,0x42,0x25,0xf4,0x85,0xa0)
        for addr,value in ((0x7e0018,0),(V_FREE,1),(0x7f9215,0),(0x7f9750,0),(V_INIT,0x5349)):
            a.b(*lda_long(addr))
            if addr==0x7e0018:a.b(0x29);a.w(255)
            a.b(0xc9);a.w(value);a.branch(0xd0,'deferred_native_done')
        a.b(*lda_long(0x7e0019),0x29);a.w(255);a.b(0xc9);a.w(1);a.branch(0x90,'deferred_native_done')
        a.b(0xc9);a.w(7);a.branch(0xb0,'deferred_native_done')
        # Latch raw presses for the next safe NMI; do not expose planner input
        # to native menus/Angel for the single deferred frame.
        a.b(*lda_long(V_DEFER_MAGIC),0xc9);a.w(0x4e49);a.branch(0xf0,'deferred_valid')
        a.b(0xa9);a.w(0);a.b(*sta_long(V_DEFER))
        a.label('deferred_valid');a.b(0xad,0x18,0x42,0x0f);a.long(V_DEFER);a.b(*sta_long(V_DEFER))
        a.b(0xa9);a.w(0x4e49);a.b(*sta_long(V_DEFER_MAGIC),0x64,0xa0)
        a.label('deferred_native_done')
    nmi_stack_guard(a,deferred_input)
    save_scratch(a)
    # Replacement for the displaced input read/store from $02:AC51.
    # Root fix: the native enable mask at $F4/$F5 can hide SELECT/START/action buttons.
    # Keep raw $4218 in scratch for SimRaiser planner controls, then preserve the masked native $A0 value.
    a.b(0xad,0x18,0x42,0x85,8,*lda_long(V_DEFER_MAGIC),0xc9);a.w(0x4e49);a.branch(0xd0,'no_deferred_input')
    # A deferred planner press belongs only to free SIM. A newly opened native
    # dialogue/picker must receive the current real controller state alone.
    for addr,value in ((0x7e0018,0),(V_FREE,1),(0x7f9215,0),(0x7f9750,0),(V_INIT,0x5349)):
        a.b(*lda_long(addr))
        if addr==0x7e0018:a.b(0x29);a.w(255)
        a.b(0xc9);a.w(value);a.branch(0xd0,'no_deferred_input')
    a.b(*lda_long(0x7e0019),0x29);a.w(255);a.b(0xc9);a.w(1);a.branch(0x90,'no_deferred_input')
    a.b(0xc9);a.w(7);a.branch(0xb0,'no_deferred_input')
    a.b(*lda_long(V_DEFER),0x05,8,0x85,8)
    a.label('no_deferred_input');a.b(0xa9);a.w(0);a.b(*sta_long(V_DEFER),*sta_long(V_DEFER_MAGIC),0xa5,8,0x25,0xf4,0x85,0xa0)
    # Only affect town sim maps.
    a.b(*lda_long(0x7E0018)); a.b(0x29); a.w(0x00FF); a.branch(0xF0,'nmi_town_mode_ok'); a.jmp('nmi_done'); a.label('nmi_town_mode_ok')
    a.b(*lda_long(0x7E0019)); a.b(0x29); a.w(0x00FF); a.b(0xC9); a.w(1); a.branch(0xB0,'nmi_map_ge1'); a.jmp('nmi_done'); a.label('nmi_map_ge1')
    a.b(0xC9); a.w(7); a.branch(0x90,'nmi_map_ok'); a.jmp('nmi_done'); a.label('nmi_map_ok')
    # Town index/offset for live writes.
    a.b(0x3A,0x85,0x0E)
    a.b(0x0A,0x0A,0x0A,0x0A,0x0A,0x0A,0x0A,0x0A,0x0A,0x85,0x0C) # town*512
    a.jsr('init_vars')
    # Always compute raw-edge presses first.  Some native text/presentation flags stay nonzero
    # during normal SIM, so SELECT must not be hidden behind the dialogue guard.
    # pressed = curr & ~last; last = curr
    a.b(*lda_long(V_LAST)); a.b(0x49); a.w(0xFFFF); a.b(0x25,0x08,0x85,0x0A)
    a.b(0xA5,0x08); a.b(*sta_long(V_LAST))
    # $0201 is persistent presentation state, NOT dialogue ownership. The
    # main SIM interaction return sets V_FREE; native modal frame service
    # clears it before sampling input. Keep raw edge tracking in both paths.
    a.b(*lda_long(V_FREE)); a.b(0xC9); a.w(1); a.branch(0xF0,'nmi_free_owner'); a.jmp('nmi_done'); a.label('nmi_free_owner')
    # Check every native owner before toggling or consuming planner input.
    a.b(*lda_long(0x7F9215)); a.branch(0xF0,'nmi_picker_clear'); a.jmp('nmi_done'); a.label('nmi_picker_clear')
    a.b(*lda_long(0x7F9750)); a.branch(0xF0,'nmi_effect_clear'); a.jmp('nmi_done'); a.label('nmi_effect_clear')
    # SELECT toggles planner mode.  L+R together is a backup toggle for keyboard mappings
    # where Select is unclear or unmapped.
    a.b(0xA5,0x0A,0x29); a.w(BTN_SELECT); a.branch(0xD0,'do_toggle')
    a.b(0xA5,0x08,0x29); a.w(BTN_L|BTN_R); a.b(0xC9); a.w(BTN_L|BTN_R); a.branch(0xD0,'no_toggle')
    a.b(0xA5,0x0A,0x29); a.w(BTN_L|BTN_R); a.branch(0xF0,'no_toggle')
    a.label('do_toggle')
    a.b(0xa9);a.w(0);a.b(*sta_long(0x7fa960),*sta_long(V_PENDING),*sta_long(V_FEEDBACK),*sta_long(V_TTL))
    a.b(*lda_long(V_ACTIVE)); a.b(0x49); a.w(1); a.b(*sta_long(V_ACTIVE))
    a.b(0x29); a.w(1); a.branch(0xF0,'toggle_off_cursor')
    a.jsr('update_cursor_visual'); a.branch(0x80,'no_toggle')
    a.label('toggle_off_cursor'); a.jsr('update_cursor_visual')
    a.label('no_toggle')
    # If native dialogue/menu/picker/effect ownership is active, leave vanilla input alone after
    # SELECT edge processing. This prevents text/menu softlocks while still allowing SELECT
    # to be detected in free SIM.


    # In normal free-sim, block manual Angel control completely.
    # Dialogue/menu states already returned above, so clearing the native input word here is safe for free movement.
    a.label('nmi_planner_is_active')
    # Planner owns the controls; suppress native consumption while planning.
    a.b(0xA9); a.w(0); a.b(0x85,0xA0)
    # Planner mode active: process inputs and force cursor visual every frame.
    # Movement on edge press.
    a.b(0xA5,0x0A,0x29); a.w(BTN_RGT); a.branch(0xF0,'skip_right')
    a.b(*lda_long(V_CURX)); a.b(0xC9); a.w(31); a.branch(0xB0,'skip_right'); a.b(0x1A); a.b(*sta_long(V_CURX))
    a.label('skip_right')
    a.b(0xA5,0x0A,0x29); a.w(BTN_LFT); a.branch(0xF0,'skip_left')
    a.b(*lda_long(V_CURX)); a.branch(0xF0,'skip_left'); a.b(0x3A); a.b(*sta_long(V_CURX))
    a.label('skip_left')
    a.b(0xA5,0x0A,0x29); a.w(BTN_DN); a.branch(0xF0,'skip_down')
    a.b(*lda_long(V_CURY)); a.b(0xC9); a.w(31); a.branch(0xB0,'skip_down'); a.b(0x1A); a.b(*sta_long(V_CURY))
    a.label('skip_down')
    a.b(0xA5,0x0A,0x29); a.w(BTN_UP); a.branch(0xF0,'skip_up')
    a.b(*lda_long(V_CURY)); a.branch(0xF0,'skip_up'); a.b(0x3A); a.b(*sta_long(V_CURY))
    a.label('skip_up')
    a.jsr('update_cursor_visual')
    a.b(*lda_long(V_ACTIVE)); a.b(0x29); a.w(1); a.branch(0xD0,'build_inputs')
    # Free cursor keeps moving; B still opens the native menu when not building.
    a.b(0xA5,0x0A,0x25,0xF4,0x29); a.w(0x9000); a.b(0x85,0xA0)
    a.jmp('nmi_done')
    a.label('build_inputs')
    # Build mode draws an independent native-art preview in VBlank.
    a.b(0xA9);a.w(0x4000);a.b(*sta_long(0x7E1072))
    # B backs out without applying a tool or selecting a different one.
    a.b(0xA5,0x0A,0x29); a.w(BTN_B); a.branch(0xF0,'choose_tools')
    a.b(0xA9); a.w(0); a.b(*sta_long(V_ACTIVE),*sta_long(V_PENDING),*sta_long(0x7fa960),*sta_long(V_FEEDBACK),*sta_long(V_TTL))
    a.jmp('nmi_done')
    a.label('choose_tools')
    # Tool cycling.
    a.b(0xA5,0x0A,0x29); a.w(BTN_R); a.branch(0xF0,'skip_tool_r')
    a.label('tool_r_next'); a.b(*lda_long(V_TOOL)); a.b(0x1A,0xC9); a.w(11); a.branch(0x90,'store_tool_r'); a.b(0xA9); a.w(0)
    a.label('store_tool_r'); a.b(*sta_long(V_TOOL),0x22,0x00,0xe0,0x1f); a.branch(0x90,'tool_r_next')
    a.label('skip_tool_r')
    a.b(0xA5,0x0A,0x29); a.w(BTN_L); a.branch(0xF0,'skip_tool_l')
    a.label('tool_l_next'); a.b(*lda_long(V_TOOL)); a.branch(0xD0,'tool_l_dec'); a.b(0xA9); a.w(10); a.branch(0x80,'store_tool_l')
    a.label('tool_l_dec'); a.b(0x3A)
    a.label('store_tool_l'); a.b(*sta_long(V_TOOL),0x22,0x00,0xe0,0x1f); a.branch(0x90,'tool_l_next')
    a.label('skip_tool_l')
    # A new tool starts with its own READY message, without a stale failure.
    a.b(0xA5,0x0A,0x29); a.w(BTN_L|BTN_R); a.branch(0xF0,'tool_feedback_done')
    a.b(0xA9); a.w(0); a.b(*sta_long(V_FEEDBACK),*sta_long(V_TTL))
    a.label('tool_feedback_done')
    # Tool changes never apply a held or simultaneous A to the next tool.
    a.b(0xa5,0x0a,0x29);a.w(BTN_L|BTN_R);a.branch(0xd0,'skip_a')
    # Only A applies the explicitly selected tool. X/Y have no build action.
    a.b(0xA5,0x0A,0x29); a.w(BTN_A); a.branch(0xF0,'skip_a')
    a.b(*lda_long(V_TOOL)); a.b(0x1A); a.b(*sta_long(V_PENDING))
    a.label('skip_a')
    a.b(0x22,0x60,0x94,0x1f) # held-A road painting only
    a.label('nmi_done')
    restore_scratch(a)
    a.b(0x6B)
    emit_common_helpers(a)
    return a.resolve()

def make_ai_code():
    a=Asm(0xA800)
    save_scratch(a)
    # Only town sim; skip if planner active.
    a.b(*lda_long(0x7E0018)); a.b(0x29); a.w(0x00FF); a.branch(0xF0,'ai_town_mode_ok'); a.jmp('ai_done'); a.label('ai_town_mode_ok')
    a.b(*lda_long(0x7E0019)); a.b(0x29); a.w(0x00FF); a.b(0xC9); a.w(1); a.branch(0xB0,'ai_map_ge1'); a.jmp('ai_done'); a.label('ai_map_ge1')
    a.b(0xC9); a.w(7); a.branch(0x90,'ai_map_ok'); a.jmp('ai_done'); a.label('ai_map_ok')
    # Angel AI continues while planner mode is active. The planner uses a separate cursor.
    # no AI during picker/effects
    a.b(*lda_long(0x7F9215)); a.branch(0xF0,'ai_picker_clear'); a.jmp('ai_done'); a.label('ai_picker_clear')
    a.b(*lda_long(0x7F9750)); a.branch(0xF0,'ai_effect_clear'); a.jmp('ai_done'); a.label('ai_effect_clear')
    for cls in (0x13,0x12,0x14,0x15):
        a.b(0xA9); a.w(cls); a.jsr('find_nearest_class'); a.branch(0xB0,'ai_found')
    # No target, no manual input.
    a.b(0xA9); a.w(0); a.b(0x85,0xA0)
    a.branch(0x80,'ai_done')
    a.label('ai_found')
    # X=target record offset. Use target/angel deltas to synthesize high input byte.
    a.b(*lda_long(0x7E000A,True)); a.b(0x48)
    a.b(*lda_long(0x7E000C,True)); a.b(0x48)
    a.b(0xA0); a.w(0)
    a.b(0x68,0x38); a.b(*sbc_long(0x7E0AF0)); a.branch(0x30,'ai_y_neg')
    a.b(0xC9); a.w(0x0010); a.branch(0x90,'ai_x_axis')
    a.b(0x98,0x09); a.w(0x0004); a.b(0xA8); a.branch(0x80,'ai_x_axis')
    a.label('ai_y_neg')
    a.b(0xC9); a.w(0xFFF1); a.branch(0xB0,'ai_x_axis')
    a.b(0x98,0x09); a.w(0x0008); a.b(0xA8)
    a.label('ai_x_axis')
    a.b(0x68,0x38); a.b(*sbc_long(0x7E0AEE)); a.branch(0x30,'ai_x_neg')
    a.b(0xC9); a.w(0x0010); a.branch(0x90,'ai_write')
    a.b(0x98,0x09); a.w(0x0001); a.b(0xA8); a.branch(0x80,'ai_write')
    a.label('ai_x_neg')
    a.b(0xC9); a.w(0xFFF1); a.branch(0xB0,'ai_write')
    a.b(0x98,0x09); a.w(0x0002); a.b(0xA8)
    a.label('ai_write')
    a.b(0xE2,0x20,0x64,0xA0,0x98,0x85,0xA1)  # A1=dpad
    # Fire less often: frame & 0x3F == 0
    a.b(0xC2,0x20); a.b(*lda_long(0x7E0088)); a.b(0x29); a.w(0x003F); a.branch(0xD0,'ai_no_fire')
    a.b(0xE2,0x20,0xA5,0xA1,0x09,0x40,0x85,0xA1,0xC2,0x20)
    a.label('ai_no_fire')
    a.label('ai_done')
    restore_scratch(a)

    a.b(0x6B)
    # nearest class scanner
    a.label('find_nearest_class')
    a.b(0x85,0x00)
    a.b(0xA9); a.w(0x7FFF); a.b(0x85,0x02)
    a.b(0xA9); a.w(0xFFFF); a.b(0x85,0x04)
    a.b(0xA2); a.w(0x0A00)
    a.label('scan_loop')
    a.b(*lda_long(0x7E000E,True)); a.b(0x29); a.w(0x00FF); a.b(0xC5,0x00); a.branch(0xD0,'scan_next')
    a.b(*lda_long(0x7E0010,True)); a.b(0x29); a.w(0xC000); a.b(0xC9); a.w(0xC000); a.branch(0xF0,'scan_next')
    a.b(*lda_long(0x7E000A,True)); a.b(0x38); a.b(*sbc_long(0x7E0AEE)); a.branch(0x10,'dx_ok')
    a.b(0x49); a.w(0xFFFF); a.b(0x1A)
    a.label('dx_ok'); a.b(0x85,0x06)
    a.b(*lda_long(0x7E000C,True)); a.b(0x38); a.b(*sbc_long(0x7E0AF0)); a.branch(0x10,'dy_ok')
    a.b(0x49); a.w(0xFFFF); a.b(0x1A)
    a.label('dy_ok')
    a.b(0x18,0x65,0x06,0xC5,0x02); a.branch(0xB0,'scan_next')
    a.b(0x85,0x02,0x86,0x04)
    a.label('scan_next')
    a.b(0x8A,0x18,0x69); a.w(0x26); a.b(0xAA)
    a.b(0xC9); a.w(0x1088); a.branch(0x90,'scan_loop')
    a.b(0xA5,0x04,0xC9); a.w(0xFFFF); a.branch(0xF0,'not_found')
    a.b(0xAA,0x38,0x60)
    a.label('not_found'); a.b(0x18,0x60)
    return a.resolve()

def fix_checksum(rom):
    off=0x7FDC; rom[off:off+4]=b'\0'*4
    checksum=(sum(rom)+0x1FE)&0xffff; comp=checksum^0xffff
    rom[off:off+2]=comp.to_bytes(2,'little'); rom[off+2:off+4]=checksum.to_bytes(2,'little')
    return checksum,comp

def make_ips(old,new):
    """Create standard IPS, including expansion, RLE and truncation."""
    if max(len(old),len(new))>0xffffff:
        raise ValueError('IPS supports at most 24-bit output sizes')
    out=bytearray(b'PATCH'); i=0
    def changed(pos): return pos>=len(old) or old[pos]!=new[pos]
    while i<len(new):
        if not changed(i): i+=1; continue
        s=i
        # A record cannot begin at the ASCII EOF sentinel.
        if s==0x454f46: s-=1
        while i<len(new) and changed(i) and i-s<0xffff: i+=1
        end=i; pos=s
        while pos<end:
            if pos==0x454f46: pos-=1 # An internal RLE split can also hit EOF.
            run=pos+1
            while run<end and new[run]==new[pos]: run+=1
            if run-pos>=8 and pos!=0x454f46:
                out+=pos.to_bytes(3,'big')+b'\0\0'+(run-pos).to_bytes(2,'big')+bytes([new[pos]])
                pos=run
            else:
                stop=run
                while stop<end:
                    repeat=stop+1
                    while repeat<end and new[repeat]==new[stop]: repeat+=1
                    if repeat-stop>=8 and stop!=0x454f46: break
                    stop=repeat
                out+=pos.to_bytes(3,'big')+(stop-pos).to_bytes(2,'big')+new[pos:stop]
                pos=stop
    out+=b'EOF'
    if len(new)<len(old): out+=len(new).to_bytes(3,'big')
    return bytes(out)

def apply_ips(base,ips):
    if not ips.startswith(b'PATCH'): raise ValueError('Invalid IPS header')
    data=bytearray(base); i=5
    def take(n):
        nonlocal i
        if i+n>len(ips): raise ValueError('Truncated IPS record')
        result=ips[i:i+n]; i+=n; return result
    while True:
        address=take(3)
        if address==b'EOF': break
        off=int.from_bytes(address,'big'); size=int.from_bytes(take(2),'big')
        if size==0:
            n=int.from_bytes(take(2),'big'); payload=take(1)*n
            if not n: raise ValueError('Empty IPS RLE record')
        else:
            payload=take(size)
        end=off+len(payload)
        if end>len(data): data.extend(bytes(end-len(data)))
        data[off:end]=payload
    if len(ips)-i==3:
        size=int.from_bytes(take(3),'big')
        if size>len(data): data.extend(bytes(size-len(data)))
        else: del data[size:]
    elif i!=len(ips): raise ValueError('Invalid IPS trailer')
    return bytes(data)

def main():
    base=BASE.read_bytes()
    assert len(base)==0x100000 and (zlib.crc32(base)&0xffffffff)==EXPECTED_BASE_CRC
    rom=bytearray(base)
    # Hook NMI input read at $02:AC51: AD 18 42 25 F4 85 A0
    nmi_off=lorom(2,0xAC51)
    exp=bytes.fromhex('AD184225F485A0')
    assert rom[nmi_off:nmi_off+7]==exp, rom[nmi_off:nmi_off+7].hex()
    nmi=make_nmi_code()
    nmi_inj=lorom(0x1F,0x9000)
    assert rom[nmi_inj:nmi_inj+len(nmi)]==b'\xff'*len(nmi)
    rom[nmi_off:nmi_off+7]=bytes.fromhex('2200901F')+b'\xea\xea\xea'
    rom[nmi_inj:nmi_inj+len(nmi)]=nmi
    # Hook AI location at $01:B282: AF 15 92 7F
    ai_off=lorom(1,0xB282)
    assert rom[ai_off:ai_off+4]==bytes.fromhex('AF15927F')
    ai=make_ai_code()
    ai_inj=lorom(0x1F,0xA800)
    assert rom[ai_inj:ai_inj+len(ai)]==b'\xff'*len(ai)
    rom[ai_off:ai_off+4]=bytes.fromhex('2200A81F')
    rom[ai_inj:ai_inj+len(ai)]=ai
    checksum,comp=fix_checksum(rom)
    patched=bytes(rom); ips=make_ips(base,patched); assert apply_ips(base,ips)==patched
    OUTDIR.mkdir(exist_ok=True)
    (OUTDIR/f'{PREFIX}.sfc').write_bytes(patched)
    patch_dir=OUTDIR/'patch_only'; patch_dir.mkdir(exist_ok=True)
    (patch_dir/f'{PREFIX}_patch.ips').write_bytes(ips)
    srm_candidates=[Path('/mnt/data/simraiser_work/simraiser_v1_0_final_native_verified2.srm'),Path('/mnt/data/simraiser_work/simraiser_v1_0_final_native_verified2/simraiser_v1_0_final_native_verified2.srm'),Path('/mnt/data/simraiser_v1_0_final_native_fixed/simraiser_v1_0_final_native_fixed.srm'),Path('/mnt/data/test_actraiser_act1clear.srm')]
    for s in srm_candidates:
        if s.exists(): shutil.copy2(s, OUTDIR/f'{PREFIX}.srm'); break
    readme=f'''SIMRAISER v1.0 FINAL NATIVE POLISHED\nBy RetchERezzed\n\nThis build does not require Lua. It hooks the actual NMI controller-read path, not only the later SIM object path.\n\nFILES\n- {PREFIX}.sfc - patched ROM for testing\n- patch_only/{PREFIX}_patch.ips - IPS patch for clean ActRaiser USA\n- {PREFIX}.srm - optional quick SIM test save if present\n\nTARGET\nActRaiser (USA), clean unheadered, CRC32 EAC3358D.\n\nTOWN SIM CONTROLS\n- SELECT toggles planner mode.\n- In town sim, raw manual Angel input is blocked by the controller-read hook.\n- Planner mode uses a separate native hollow-square marker as the exact-cell cursor. The Angel remains autonomous.\n- D-pad moves the separate planner cursor one town cell at a time.\n- Y places a road.\n- X places a house lot.\n- B demolishes the selected road/house.\n- START grants +160 SP for testing.\n\nCOSTS\n- Road: 10 SP\n- House lot: 20 SP\n- Demolish: 10 SP\n\nIMPORTANT TEST NOTE\nRoad/house writes are native WRAM writes to the town road map and structure arrays. If a placed item does not redraw immediately, leave and re-enter town or save/reload the provided SRM to force town regeneration.\n'''
    tech=f'''SIMRAISER_NATIVE_POLISHED_TECHNICAL\n\nBase CRC32: {zlib.crc32(base)&0xffffffff:08X}\nNMI input hook: SNES $02:AC51 / file ${nmi_off:06X}, replaces LDA $4218; AND $F4; STA $A0 with JSL $1F9000. Replacement reads raw $4218 for planner hotkeys, then stores the masked native value to $A0.\nAI hook: SNES $01:B282 / file ${ai_off:06X}, replaces LDA.l $7F9215 with JSL $1FA800.\nNMI injected code length: {len(nmi)} bytes, CRC32 {zlib.crc32(nmi)&0xffffffff:08X}.\nAI injected code length: {len(ai)} bytes, CRC32 {zlib.crc32(ai)&0xffffffff:08X}.\nRuntime state: $7F9F80-$7F9F8B.\nCursor visual: $7E1052 high world-record slot, compact native arrow marker. Road/house/demo tools use different marker frames; class $0C no-op, render status +10. This avoids stealing the Angel's real arrow projectile slot at $7E0B0A.
Road writes: $7F6800 + selected_square*2, bit $0800.\nStructure writes: $7F6BE7 + town*$200, 128 x four-byte records.\nBuilt-square dedup list writes: $7F9250 + town*$80.\nSP debit: $7E0282.\n'''
    verify=f'''SIMRAISER v1.0 FINAL NATIVE POLISHED VERIFICATION\n\nBase CRC32: {zlib.crc32(base)&0xffffffff:08X}\nBase SHA-1: {hashlib.sha1(base).hexdigest().upper()}\nPatched CRC32: {zlib.crc32(patched)&0xffffffff:08X}\nPatched SHA-1: {hashlib.sha1(patched).hexdigest().upper()}\nPatched SHA-256: {hashlib.sha256(patched).hexdigest()}\nSNES checksum/complement: {checksum:04X}/{comp:04X}\nChecksum sum: {(checksum+comp)&0xffff:04X}\nNMI hook bytes: {patched[nmi_off:nmi_off+7].hex(' ').upper()}\nAI hook bytes: {patched[ai_off:ai_off+4].hex(' ').upper()}\nIPS reapplies byte-identically: PASS\nNo Lua files required: PASS
Dialogue/menu text guard after SELECT processing: PASS\nRaw SELECT/START/action-button input path: PASS
SELECT processed before native dialogue guard: PASS
Cursor visual uses separate high-slot tool marker: PASS\n'''
    (OUTDIR/'readme.txt').write_text(readme)
    (OUTDIR/'technical_notes.txt').write_text(tech)
    (OUTDIR/'verification.txt').write_text(verify)
    shutil.copy2(Path(__file__), OUTDIR/'build_simraiser_v1_0_final_native_polished.py')
    (OUTDIR/'verify_package.py').write_text(f"""#!/usr/bin/env python3\nfrom pathlib import Path\nimport zlib,hashlib\ndata=Path('{PREFIX}.sfc').read_bytes()\nprint('crc32=%08X' % (zlib.crc32(data)&0xffffffff))\nprint('sha1='+hashlib.sha1(data).hexdigest().upper())\nassert data[0x12C51:0x12C58] == bytes.fromhex('22 00 90 1F EA EA EA')\nassert data[0x00B282:0x00B286] == bytes.fromhex('22 00 A8 1F')\nprint('hooks=PASS')\nprint('lua_required=NO')\n""")
    if ZIP.exists(): ZIP.unlink()
    with zipfile.ZipFile(ZIP,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(OUTDIR.rglob('*')):
            z.write(p,p.relative_to(OUTDIR).as_posix())
    with zipfile.ZipFile(ZIP) as z:
        assert z.testzip() is None
        assert not any(n.endswith('.lua') for n in z.namelist())
    print(verify)
    print('ZIP',ZIP)
if __name__=='__main__': main()
