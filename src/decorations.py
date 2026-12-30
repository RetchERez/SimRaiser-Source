"""Native scenery, packed SRAM working layer and Progress Log snapshot.

SRAM uses a working copy at $70:4000 and committed copy at $70:3000.
No additional native WRAM is borrowed. Old 16 KiB saves migrate as empty.
"""
LIVE=0x704000
SAVED=0x703000
MAGIC=0x7fa95a
SUM=0x7fa95c

def make_decorations(m):
    result={}; L=m.lda_long; S=m.sta_long
    def imm(a,v):a.b(0xa9);a.w(v)
    def far(a,v):a.b(0x22);a.long(v)
    a=m.Asm(0xa000)
    m.save_scratch(a);a.b(*L(MAGIC),0xc9);a.w(0x4443);a.branch(0xf0,'done');a.jsr('load')
    a.label('done');m.restore_scratch(a);a.b(0x6b)
    a.label('load');a.b(*L(0x703ff0),0xc9);a.w(0x4443);a.branch(0xd0,'zero')
    imm(a,0);a.b(*S(SUM),0xa2);a.w(0)
    a.label('sum');a.b(*L(SAVED,True),0x18,0x6f);a.long(SUM);a.b(*S(SUM),0xe8,0xe8,0xe0);a.w(0xc00);a.branch(0x90,'sum')
    a.b(*L(SUM),0xcf);a.long(0x703ff2);a.branch(0xd0,'zero')
    a.b(0xa2);a.w(0)
    a.label('copy');a.b(*L(SAVED,True),*S(LIVE,True),0xe8,0xe8,0xe0);a.w(0xc00);a.branch(0x90,'copy');a.branch(0x80,'mark')
    a.label('zero');imm(a,0);a.b(0xa2);a.w(0)
    a.label('zeros');a.b(*S(LIVE,True),0xe8,0xe8,0xe0);a.w(0xc00);a.branch(0x90,'zeros')
    a.label('mark');imm(a,0x4443);a.b(*S(MAGIC),0x60)
    # Native boot also calls the new-game initializer before offering Continue.
    # Reset only the working layer; never erase the committed Progress Log.
    a.label('new');m.save_scratch(a);a.jsr('zero');m.restore_scratch(a);a.b(0x6b)
    a.label('continue');m.save_scratch(a);a.jsr('load');m.restore_scratch(a);a.b(0x6b)
    a.label('save');m.save_scratch(a);far(a,0x1fa000);imm(a,0);a.b(*S(SUM),0xa2);a.w(0)
    a.label('save_loop');a.b(*L(LIVE,True),*S(SAVED,True),0x18,0x6f);a.long(SUM);a.b(*S(SUM),0xe8,0xe8,0xe0);a.w(0xc00);a.branch(0x90,'save_loop')
    a.b(*L(SUM),*S(0x703ff2));imm(a,0x4443);a.b(*S(0x703ff0));m.restore_scratch(a);a.b(0x6b)
    result[0x1fa000]=a.resolve()
    hooks={name:a.labels[name]|0x1f0000 for name in ('new','continue','save')}
    # X=quadrant-paged town cell. Read a nibble, preserving all except A.
    a=m.Asm(0xa400);m.save_scratch(a);a.b(0x8a,0x29);a.w(1);a.b(0x85,0,0x8a,0x4a,0xaa,*L(LIVE,True),0x29);a.w(255)
    a.b(0xa4,0);a.branch(0xf0,'low');a.b(0x4a,0x4a,0x4a,0x4a)
    a.label('low');a.b(0x29);a.w(15);a.b(0x83,21);m.restore_scratch(a);a.b(0x6b)
    result[0x1fa400]=a.resolve()
    a=m.Asm(0xf600);m.save_scratch(a)
    far(a,0x1fa000)
    a.b(*L(m.V_CURX),0x85,0,*L(m.V_CURY),0x85,2,*L(0x7f7bf9))
    for _ in range(10):a.b(0x0a)
    a.b(0x85,4)
    a.b(0xa5,2,0x29);a.w(15);a.b(0x0a,0x0a,0x0a,0x0a,0x85,6)
    a.b(0xa5,0,0x29);a.w(15);a.b(0x18,0x65,6,0x85,6)
    a.b(0xa5,0,0x29);a.w(16);a.b(0x0a,0x0a,0x0a,0x0a,0x18,0x65,6,0x85,6)
    a.b(0xa5,2,0x29);a.w(16);a.b(0x0a,0x0a,0x0a,0x0a,0x0a,0x18,0x65,6,0x18,0x65,4,0x85,6,0xaa)
    for n,addr in enumerate((0x7f2000,0x7fd000)):
        a.b(*L(addr,True),0x29);a.w(255)
        if n==0:far(a,0x1ffad0)
        a.b(0xc9);a.w(8);a.branch(0xf0,'grass'+str(n));a.jmp('blocked');a.label('grass'+str(n))
    a.b(*L(m.V_TOOL),0x38,0xe9);a.w(8);a.b(0x85,8,0xa5,6,0x29);a.w(1);a.b(0x85,0x0a)
    a.b(0xa5,6,0x4a,0xaa,0xa5,0x0a);a.branch(0xf0,'low')
    a.b(0xa5,8,0x0a,0x0a,0x0a,0x0a,0x85,8);imm(a,0x0f);a.branch(0x80,'write')
    a.label('low');imm(a,0xf0)
    a.label('write');a.b(0x3f);a.long(LIVE);a.b(0x05,8,0xe2,0x20,*S(LIVE,True),0xc2,0x20)
    a.b(*L(m.V_TOOL),0xc9);a.w(9);a.branch(0xf0,'tree');imm(a,0x61);a.branch(0x80,'tile')
    a.label('tree');imm(a,1)
    a.label('tile');a.b(*S(0x7f7cb5),0xa6,6,0xe2,0x20,*S(0x7f2000,True),*L(0x7f3800,True),0x29,0xfe,*S(0x7f3800,True),0xc2,0x20)
    a.b(0xa5,0,*S(0x7f7caf),0xa5,2,*S(0x7f7cb1));far(a,0x1fb1c0);imm(a,3);far(a,0x1fd800);imm(a,1);a.branch(0x80,'feedback')
    a.label('blocked');imm(a,3)
    a.label('feedback');a.b(*S(m.V_FEEDBACK));imm(a,120);a.b(*S(m.V_TTL));m.restore_scratch(a);a.b(0x6b)
    result[0x1ff600]=a.resolve()
    return result,hooks
