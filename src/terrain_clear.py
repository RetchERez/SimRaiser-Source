"""Free exact-cell clearing of native removable terrain overlays.

The immutable base map ($7F:D000) distinguishes removable obstacles from
permanent landscape. $03:AB7E restores that base plus the $E800 overlay on
town entry; this routine persists only the selected cell in the edit layer.
Never clear a macro's $0200 bit here: that would remove its other obstacles.
"""

ENTRY = 0x1F9800
PREDICATE = 0x1F9B00
CLEARABLE_TILES = (0x01, 0x09, 0x61, 0x62, 0x63, 0x69, 0x6A, 0x6B)


def make_terrain_clear(m):
    """Return (bytes, hooks). Both hooks preserve A/X/Y/DP/DBR, except C.

    clear: reads planner cursor; C=handled,
    C=0 means protected/non-removable terrain and leaves feedback unchanged.
    predicate: A=semantic tile, X=quadrant-paged index including town*1024;
    C=1 iff a listed removable overlay has immutable grass underneath.
    Callers must be in native mode, M=0/X=0; main establishes its own DBR.
    """
    a=m.Asm(ENTRY&0xFFFF); L=m.lda_long; S=m.sta_long
    def imm(v): a.b(0xA9); a.w(v)
    def far(v): a.b(0x22); a.long(v)
    def feedback(v):
        imm(v); a.b(*S(m.V_FEEDBACK)); imm(120); a.b(*S(m.V_TTL))
    m.save_scratch(a)
    a.b(0x8B,0xE2,0x20,0xA9,0x7F,0x48,0xAB,0xC2,0x20)
    a.b(*L(m.V_CURX),0x85,0,*L(m.V_CURY),0x85,2)
    for dp in (0,2):
        a.b(0xA5,dp,0xC9); a.w(32); a.branch(0x90,'bound'+str(dp)); a.jmp('unhandled'); a.label('bound'+str(dp))
    a.b(*L(0x7F7BF9),0xC9); a.w(6); a.branch(0x90,'town'); a.jmp('unhandled')
    a.label('town')
    for _ in range(10): a.b(0x0A)
    a.b(0x85,4)
    a.b(0xA5,2,0x29); a.w(15); a.b(0x0A,0x0A,0x0A,0x0A,0x85,6)
    a.b(0xA5,0,0x29); a.w(15); a.b(0x18,0x65,6,0x85,6)
    a.b(0xA5,0,0x29); a.w(16); a.b(0x0A,0x0A,0x0A,0x0A,0x18,0x65,6,0x85,6)
    a.b(0xA5,2,0x29); a.w(16); a.b(0x0A,0x0A,0x0A,0x0A,0x0A,0x18,0x65,6,0x18,0x65,4,0x85,6,0xAA)
    a.b(*L(0x7F2000,True),0x29); a.w(255); far(PREDICATE)
    a.branch(0xB0,'allowed'); a.jmp('unhandled')
    a.label('allowed')
    a.b(0xA6,6,0xE2,0x20,0xA9,8,*S(0x7F2000,True),*L(0x7F3800,True),0x29,0xFE,*S(0x7F3800,True),0xC2,0x20)
    a.b(0xA5,0,*S(0x7F7CAF),0xA5,2,*S(0x7F7CB1)); imm(8); a.b(*S(0x7F7CB5)); far(0x1FB1C0)
    # Native exact tile copier writes the CPU-side BG1 buffer; normal frame
    # uploader observes that buffer. Keep the planner's exact-cell save state.
    imm(2); far(0x1FD800); feedback(4)
    a.label('handled'); a.b(0xAB); m.restore_scratch(a); a.b(0x38,0x6B)
    a.label('unhandled'); a.b(0xAB); m.restore_scratch(a); a.b(0x18,0x6B)
    assert a.here() <= (PREDICATE&0xFFFF)
    while a.here() < (PREDICATE&0xFFFF): a.b(0xFF)
    a.label('predicate'); a.b(0x48,0x29); a.w(255)
    for tile in CLEARABLE_TILES:
        a.b(0xC9); a.w(tile); a.branch(0xF0,'underlay')
    a.branch(0x80,'no')
    a.label('underlay'); a.b(*L(0x7FD000,True),0x29); a.w(255); a.b(0xC9); a.w(8); a.branch(0xD0,'no')
    a.b(0x68,0x38,0x6B)
    a.label('no'); a.b(0x68,0x18,0x6B)
    assert a.here() <= 0x9C00
    return a.resolve(), {'clear':ENTRY, 'predicate':PREDICATE}
