"""Correct native 2x2 structure marks at 16-cell quadrant boundaries.

Hook only the four stores in $03:9FE4. Retain its original coordinate scratch,
$03:9710 call, A-high result, and original PLX/RTS tail. The helper preserves
all CPU and direct-page state, so native callers see exactly the same return.
"""
ENTRY = 0x1FFA00
HOOK = 0x039FF6
EXPECTED = bytes.fromhex('9D 00 20 9D 01 20 9D 10 20 9D 11 20')


def make_footprint_fix(m, entry=ENTRY):
    """Return helper bytes and exact hook bytes; entry may be relocated."""
    a=m.Asm(entry & 0xffff);L=m.lda_long;S=m.sta_long
    m.save_scratch(a)
    # Original caller M=1/X=0. The full save promoted A while preserving B.
    a.b(0xa3,21,0x29);a.w(255);a.b(0x85,6)
    for addr,dp in ((0x7f7c4b,0),(0x7f7c4d,2)):
        a.b(*L(addr),0x29);a.w(31);a.b(0x85,dp)
    # Native doubled town index matches $03:9710's town*1024 contribution.
    a.b(*L(0x7f7bfb))
    for _ in range(9):a.b(0x0a)
    a.b(0x85,4)
    for n in range(4):
        if n==1:a.b(0xe6,0)
        if n==2:a.b(0xe6,2)
        if n==3:a.b(0xc6,0)
        a.jsr('write_cell')
    m.restore_scratch(a);a.b(0x6b)
    a.label('write_cell')
    a.b(0xa5,2,0x29);a.w(15);a.b(0x0a,0x0a,0x0a,0x0a,0x85,8)
    a.b(0xa5,0,0x29);a.w(15);a.b(0x18,0x65,8,0x85,8)
    a.b(0xa5,0,0x29);a.w(16)
    for _ in range(4):a.b(0x0a)
    a.b(0x18,0x65,8,0x85,8,0xa5,2,0x29);a.w(16)
    for _ in range(5):a.b(0x0a)
    a.b(0x18,0x65,8,0x18,0x65,4,0xaa,0xe2,0x20,0xa5,6,*S(0x7f2000,True),0xc2,0x20,0x60)
    data=a.resolve()
    assert len(data)<=0x200
    hook=bytes((0x22,entry&255,(entry>>8)&255,entry>>16))+b'\xea'*8
    return data,hook


NORMALIZER_ENTRY = 0x1FFAD0


def make_ruin_normalizer(m, entry=NORMALIZER_ENTRY):
    """Read-only compatibility predicate for old destroyed 2x2 footprints.

    A=semantic byte in a 16-bit accumulator, X=town/quadrant semantic index.
    Return A=8 only for E3..E7 with native rubble artwork, immutable grass,
    and no active structure record covering this current-town cell. Preserve
    X/Y/P/DP/DB, all RAM, and original A when any condition fails.
    """
    a=m.Asm(entry & 0xffff);L=m.lda_long
    def imm(v):a.b(0xa9);a.w(v)
    def reject(op):
        label='keep_'+str(len(a.buf));a.branch(op^0x20,label);a.jmp('done');a.label(label)
    # Common grass/road calls return quickly without touching registers.
    a.b(0x08,0xc9);a.w(0xe3);a.branch(0xb0,'quick_high');a.b(0x28,0x6b)
    a.label('quick_high');a.b(0xc9);a.w(0xe8);a.branch(0x90,'full');a.b(0x28,0x6b)
    a.label('full');a.b(0x28)
    m.save_scratch(a)
    a.b(0x8a,0x85,4,0xa3,21,0x29);a.w(255)
    a.b(0xc9);a.w(0xe3);reject(0x90)
    a.b(0xc9);a.w(0xe8);reject(0xb0)
    a.b(*L(0x7fd000,True),0x29);a.w(255);a.b(0xc9);a.w(8);reject(0xd0)
    a.b(*L(0x7f7bf9),0xc9);a.w(6);reject(0xb0)
    for _ in range(10):a.b(0x0a)
    a.b(0x85,6,0xa5,4,0x29);a.w(0xfc00);a.b(0xc5,6);reject(0xd0)
    # Invert the paged cell index to actual current-town coordinates.
    a.b(0xa5,4,0x29);a.w(15);a.b(0x85,0,0xa5,4,0x29);a.w(0x100)
    for _ in range(4):a.b(0x4a)
    a.b(0x05,0,0x85,0,0xa5,4,0x29);a.w(0xf0)
    for _ in range(4):a.b(0x4a)
    a.b(0x85,2,0xa5,4,0x29);a.w(0x200)
    for _ in range(5):a.b(0x4a)
    a.b(0x05,2,0x85,2)
    # Derive the current BG1 buffer offset independently of semantic paging.
    a.b(0xa5,0,0x29);a.w(15);a.b(0x0a,0x0a,0x85,6,0xa5,2,0x29);a.w(15)
    for _ in range(7):a.b(0x0a)
    a.b(0x18,0x65,6,0x85,6,0xa5,0,0x29);a.w(16)
    for _ in range(7):a.b(0x0a)
    a.b(0x18,0x65,6,0x85,6,0xa5,2,0x29);a.w(16)
    for _ in range(8):a.b(0x0a)
    a.b(0x18,0x65,6,0xaa)
    # Atlas46 is the native DC63/DC70 destruction picture. Ignore only
    # traversal/priority bits, retaining character, palette, and flip identity.
    for bg,atlas in ((0,0),(2,2),(64,4),(66,6)):
        a.b(*L(0x7f0000+bg,True),0x29);a.w(0xddff);a.b(0x85,8,*L(0x7e3330+atlas),0x29);a.w(0xddff);a.b(0xc5,8);reject(0xd0)
    # Scan current town's 128 records using their true footprint coordinates.
    a.b(*L(0x7f7bf9))
    for _ in range(9):a.b(0x0a)
    a.b(0x18,0x69);a.w(0x6be7);a.b(0xaa,0x18,0x69);a.w(512);a.b(0x85,6)
    a.label('scan');a.b(*L(0x7f0002,True),0x29);a.w(0x80);a.branch(0xf0,'next')
    a.b(*L(0x7f0002,True),0x29);a.w(15);a.b(0xc9);a.w(2);a.branch(0x90,'small')
    a.b(0xc9);a.w(6);a.branch(0xb0,'small');imm(2);a.branch(0x80,'size')
    a.label('small');imm(1)
    a.label('size');a.b(0x85,8)
    for addr,dp in ((0x7f0000,0),(0x7f0001,2)):
        a.b(*L(addr,True),0x29);a.w(255);a.b(0x85,0x0a,0xa5,dp,0x38,0xe5,0x0a,0xc5,8);a.branch(0xb0,'next')
    a.jmp('done')
    a.label('next');a.b(0xe8,0xe8,0xe8,0xe8,0xe4,6);a.branch(0x90,'scan')
    imm(8);a.b(0x83,21)
    a.label('done');m.restore_scratch(a);a.b(0x6b)
    data=a.resolve();assert len(data)<=0x530
    return data

