"""Peaceful towns can refill homes after their last monster source is sealed."""
ENTRY=0x219a00

def make_growth_access(m):
    """A=family size. Return C=credits suffice OR all four lairs sealed.

    Preserve original A/X/Y/DBR/DP and every other P bit. Capacity, story,
    road and vacancy checks remain with their existing callers. No writes.
    """
    a=m.Asm(ENTRY&65535);L=m.lda_long
    m.save_scratch(a);a.b(0xd8,0xa3,21,0x85,0,*L(0x7f7bf9),0xc9);a.w(6);a.branch(0xb0,'no')
    a.b(0x0a,0xaa,*L(0x7f9efa,True),0xc5,0);a.branch(0xb0,'yes')
    a.b(0x8a,0x0a,0x0a,0xaa,0xa0);a.w(4)
    a.label('lair');a.b(*L(0x7f95c8,True),0x29);a.w(0x8000);a.branch(0xf0,'no');a.b(0xe8,0xe8,0x88);a.branch(0xd0,'lair')
    a.label('yes');m.restore_scratch(a);a.b(0x38,0x6b)
    a.label('no');m.restore_scratch(a);a.b(0x18,0x6b)
    assert a.here()<=0x9c00
    return a.resolve()
