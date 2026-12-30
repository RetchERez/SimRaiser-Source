"""Optional food policy. Pure 65816 APIs; no residents, souls or saves mutate.

These are SimRaiser policy ceilings informed by native growth-report targets,
not claims about maximum populations attainable in the original game.
"""

CAPACITY_ENTRY = 0x218000
ELIGIBLE_ENTRY = 0x218200
CEILINGS = (922, 890, 906, 754, 538, 650)
# Kasandora's Tablet requires population >700. Leave room for the largest
# native household (eight), including imported saves at exactly 700.
BASELINES = (698, 674, 708, 570, 410, 490)


def make_food_capacity(m):
    """Return blocks and capacity/eligible hooks in $21:8000-$21:87FF.

    Both APIs require native mode, M=0/X=0, D=0, current town in $7F7BF9.
    capacity(): A=effective total resident ceiling; P/X/Y/DB/DP preserved.
    eligible(A=family size): C=(population+size <= ceiling), rejecting overflow
    or invalid towns; original A and every other P bit/register preserved.
    Neither routine checks/debits souls or story holds. The caller owns those
    gates and pending-caravan reservations. Existing residents are never evicted.
    """
    L, S = m.lda_long, m.sta_long
    blocks = {}
    a = m.Asm(CAPACITY_ENTRY & 0xffff)
    m.save_scratch(a)

    def imm(value):
        a.b(0xa9)
        a.w(value)

    def table(name):
        a.b(0xbf)
        pos = len(a.buf)
        a.w(0)
        a.fix.append(('abs16', pos, name))
        a.b(0x21)

    a.b(*L(0x7f7bf9), 0xc9)
    a.w(6)
    a.branch(0x90, 'valid_town')
    imm(0)
    a.jmp('return')
    a.label('valid_town')
    a.b(0x0a, 0xaa)
    table('ceilings')
    a.b(0x85, 0)
    table('baselines')
    a.b(0x85, 2, 0xbf)
    a.long(0x03dc74)
    a.b(0xaa)
    imm(128)
    a.b(0x85, 6)
    a.label('scan')
    a.b(*L(0x7f0002, True), 0x29)
    a.w(255)
    a.b(0x85, 4, 0x89)
    a.w(0x80)
    a.branch(0xf0, 'next')
    a.b(0x29)
    a.w(15)
    a.b(0xc9)
    a.w(2)
    a.branch(0x90, 'next')
    a.b(0xc9)
    a.w(6)
    a.branch(0xb0, 'next')
    a.b(0xc9)
    a.w(4)
    a.branch(0xf0, 'large_food')
    a.b(0xc9)
    a.w(5)
    a.branch(0xf0, 'small_food')
    # Native classes 2/3 stop producing with flag $40. Class 4's flag $40
    # remains productive in the native census and must not be misclassified.
    a.b(0xa5, 4, 0x89)
    a.w(0x40)
    a.branch(0xd0, 'next')
    a.b(0x29)
    a.w(15)
    a.b(0xc9)
    a.w(3)
    a.branch(0xf0, 'large_food')
    a.b(0xa5, 4, 0x89)
    a.w(0x10)
    a.branch(0xf0, 'small_food')
    imm(48)
    a.branch(0x80, 'add')
    a.label('large_food')
    imm(72)
    a.branch(0x80, 'add')
    a.label('small_food')
    imm(32)
    a.label('add')
    a.b(0x18, 0x65, 2, 0xc5, 0)
    a.branch(0x90, 'below_cap')
    a.b(0xa5, 0)
    a.jmp('return')
    a.label('below_cap')
    a.b(0x85, 2)
    a.label('next')
    a.b(0xe8, 0xe8, 0xe8, 0xe8, 0xc6, 6)
    a.branch(0xf0, 'finished')
    a.jmp('scan')
    a.label('finished')
    a.b(0xa5, 2)
    a.label('return')
    a.b(0x83, 21)  # Replace saved A while retaining the caller's saved P.
    m.restore_scratch(a)
    a.b(0x6b)
    a.label('ceilings')
    for value in CEILINGS:
        a.w(value)
    a.label('baselines')
    for value in BASELINES:
        a.w(value)
    assert a.here() <= (ELIGIBLE_ENTRY & 0xffff)
    blocks[CAPACITY_ENTRY] = a.resolve()

    a = m.Asm(ELIGIBLE_ENTRY & 0xffff)
    m.save_scratch(a)
    a.b(0xa3, 21, 0x85, 0, 0x22)
    a.long(CAPACITY_ENTRY)
    a.b(0x85, 2, *L(0x7f7bf9), 0xc9)
    a.w(6)
    a.branch(0xb0, 'no')
    a.b(0x0a, 0xaa, *L(0x7e021c, True), 0x18, 0x65, 0)
    a.branch(0xb0, 'no')  # Reject a 16-bit population+family overflow.
    a.b(0xc5, 2)
    a.branch(0x90, 'yes')
    a.branch(0xf0, 'yes')
    a.label('no')
    m.restore_scratch(a)
    a.b(0x18, 0x6b)
    a.label('yes')
    m.restore_scratch(a)
    a.b(0x38, 0x6b)
    assert a.here() <= 0x8800
    blocks[ELIGIBLE_ENTRY] = a.resolve()
    return blocks, {'capacity': CAPACITY_ENTRY, 'eligible': ELIGIBLE_ENTRY}
