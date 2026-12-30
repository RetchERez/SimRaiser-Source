"""Vacancy shading on native house draw lists; no map, CHR or CGRAM changes.

The native lower two BG1 words use existing gray palette 5 while vacant.
Native families already using palette 5 use palette 1 for distinction.
Upper roof words, tile ids, priorities, flips and native construction steps stay
native. The admission API redraws the retained current frame without ticking.
"""
DRAW=0x1fb900
REFRESH=0x1fba00
COPY=0x1fb1a8
REDRAW=0x1fbbf0
HOOK=0x03a5cc
EXPECTED=bytes.fromhex('da 20 43 9c fa')
LIVE=0x7fa600

def make_vacant_visual(m):
    """Return address->bytes patches and the admission-refresh API address.

    JSL REFRESH after writing LIVE=0, with X=absolute native record offset
    ($6BE7+town*$200+slot*4). It preserves all caller registers, DB, DP scratch
    and the native draw globals. The normal rotating BG1 DMA exposes the repaint
    within four town frames; neither API writes PPU ports.
    """
    L=m.lda_long;S=m.sta_long
    def imm(a,v):a.b(0xa9);a.w(v)
    def far(a,v):a.b(0x22);a.long(v)
    a=m.Asm(DRAW&65535)
    # The five-byte hook owns the displaced PHX/JSR/PLX pair.
    a.b(0xda);far(a,COPY);m.save_scratch(a)
    # Only finished house artwork; construction and damage retain native art.
    a.b(*L(0x7f7cb5),0xc9);a.w(0x40);a.branch(0x90,'house_range');a.jmp('done');a.label('house_range')
    a.b(0x29);a.w(7);a.b(0xc9);a.w(2);a.branch(0xf0,'finished')
    a.b(0xc9);a.w(3);a.branch(0xd0,'done')
    a.label('finished');a.b(*L(0x7f7bf9))
    for _ in range(7):a.b(0x0a)
    a.b(0x85,0,*L(0x7f7be7),0x29);a.w(255);a.b(0x18,0x65,0,0x85,0,0xaa)
    a.b(*L(LIVE,True),0x29);a.w(255);a.branch(0xf0,'done')
    a.b(0x8a,0x0a,0x0a,0x18,0x69);a.w(0x6be7);a.b(0xaa,*L(0x7f0002,True),0x29);a.w(0x8f)
    a.b(0xc9);a.w(0x80);a.branch(0xd0,'done')
    for n,offset in enumerate((0x40,0x42)):
        a.b(0xb9);a.w(offset);a.b(0x85,2,0x29);a.w(0x1c00);a.b(0xc9);a.w(0x1400)
        a.branch(0xd0,'gray'+str(n));imm(a,0x0400);a.branch(0x80,'shade'+str(n))
        a.label('gray'+str(n));imm(a,0x1400)
        a.label('shade'+str(n));a.b(0x85,4,0xa5,2,0x29);a.w(0xe3ff);a.b(0x05,4,0x99);a.w(offset)
    a.label('done');m.restore_scratch(a);a.b(0xfa,0x6b)
    draw=a.resolve();assert a.here()<=0xba00,hex(a.here())
    a=m.Asm(REFRESH&65535);m.save_scratch(a);a.b(0x8b,0xe2,0x20,0xa9,0x7f,0x48,0xab,0xc2,0x20)
    # Preserve every global written by the native retained-frame renderer.
    globals_=(0x7be7,0x7cab,0x7cad,0x7caf,0x7cb1,0x7cb5,0x7c23)
    for addr in globals_:a.b(0xad);a.w(addr);a.b(0x48)
    a.b(0x8a,0x85,0,*L(0x7f0000,True),0x29);a.w(255);a.b(0x8d);a.w(0x7cab)
    a.b(*L(0x7f0001,True),0x29);a.w(255);a.b(0x8d);a.w(0x7cad)
    a.b(*L(0x7f7bfb),0xaa,*L(0x03dc74,True),0x85,2,0xa5,0,0x38,0xe5,2,0x4a,0x4a)
    a.b(0x85,4,0xe2,0x20,0x8d);a.w(0x7be7);a.b(0xc2,0x20,0xa5,4,0x0a,0x0a,0x0a,0x18,0x69);a.w(0x77e7);a.b(0xaa)
    # +6 is valid after the construction program has drawn its first entry.
    a.b(*L(0x7f0006,True),0xc9);a.w(0xd000);a.branch(0x90,'restore')
    far(a,REDRAW)
    a.label('restore')
    for addr in reversed(globals_):a.b(0x68,0x8d);a.w(addr)
    a.b(0xab);m.restore_scratch(a);a.b(0x6b)
    refresh=a.resolve();assert a.here()<=0xbbf0,hex(a.here())
    # Native RTS enters $03:9E59 (RTL), returning to the JSL caller.
    def trampoline(target):return bytes((0xf4,0x58,0x9e,0x5c,target&255,target>>8&255,target>>16&255))
    return {DRAW:draw,REFRESH:refresh,COPY:trampoline(0x039c43),REDRAW:trampoline(0x03a5db),HOOK:bytes((0x22,DRAW&255,DRAW>>8&255,DRAW>>16&255,0xea))},REFRESH

