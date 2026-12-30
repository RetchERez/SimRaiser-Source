"""Native Wheat use upgrades the actual selected manual field record."""
def make_wheat_code(m):
    # $01:9D9F's native lookup already validated X as the selected field.
    # Preserve the native $03:BE77 PHP/PHB frame, then enter its original
    # record conversion, animation/redraw and balanced PLB/PLP/RTL exit.
    # This removes only its second lookup at the rounded 4x4 plot origin.
    return bytes.fromhex('088BE220A97F48AB5CA3BE03')


def make_wheat_lookup(m):
    """Find the active native field containing the selected16px cell.
    Return native record pointer in X, C0success/C1invalid, and preserve caller
    widths/bank/other registers. Private scratch survives native modal NMI.
    """
    a=m.Asm(0x9e20); L=m.lda_long; S=m.sta_long
    m.save_scratch(a)
    for source,dest in ((0x7f9208,0x7fa954),(0x7f920a,0x7fa956)):
        a.b(*L(source),0x4a,0x4a,0x4a,0x4a,*S(dest))
    a.b(*L(0x7f7bf9))
    for _ in range(9): a.b(0x0a)
    a.b(0xaa,0xa0); a.w(128)
    a.label('scan'); a.b(*L(0x7f6be9,True),0x29); a.w(0x8f); a.b(0xc9); a.w(0x82); a.branch(0xd0,'next')
    for record,target in ((0x7f6be7,0x7fa954),(0x7f6be8,0x7fa956)):
        a.b(*L(record,True),0x29); a.w(255); a.b(*S(0x7fa958),*L(target),0x38,0xef); a.long(0x7fa958)
        a.b(0xc9); a.w(2); a.branch(0xb0,'next')
    # Native animation allocation requires the matching per-town record index.
    a.b(0x8a,0x4a,0x4a,0x29); a.w(127); a.b(0xe2,0x20,*S(0x7f7be7),0xc2,0x20)
    a.b(0x8a,0x18,0x69); a.w(0x6be7); a.b(0x83,19)
    m.restore_scratch(a); a.b(0x18,0x6b)
    a.label('next'); a.b(0xe8,0xe8,0xe8,0xe8,0x88); a.branch(0xd0,'scan')
    m.restore_scratch(a); a.b(0x38,0x6b)
    assert a.here()<0xa000
    return a.resolve()
