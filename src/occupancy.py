"""Player-owned construction and hourglass-only house admission.
A byte per native structure record marks a newly placed empty house. Existing
native saves default to occupied; this does not reinterpret native flag bits.
"""
LIVE=0x7fa600
MAGIC=0x7fa900
CHECKSUM=0x7fa952 # Native NMI may overwrite direct-page00 while loading.
SAVED=0x702800
HEADER=0x702bf0 # Kept clear of road and decoration snapshots.

def make_occupancy(m, food_hooks, settlement_hooks):
    result={}
    def start(pc): return m.Asm(pc)
    def imm(a,v): a.b(0xa9); a.w(v)
    def far(a,v): a.b(0x22); a.long(v)
    L=m.lda_long; S=m.sta_long
    # Native census branch: X is an active house record. Count only occupied houses.
    a=start(0xc800); m.save_scratch(a); far(a,0x1fca00)
    a.b(0x8a,0x38,0xe9); a.w(0x6be7); a.b(0x4a,0x4a,0xa8,0xbb,*L(LIVE,True),0x29); a.w(255)
    a.branch(0xd0,'done'); a.b(0xa3,19,0xaa) # saved X below DP words and saved Y
    a.b(*L(0x7f0002,True),0x29); a.w(0x30); a.b(0xc9); a.w(0x20); a.branch(0xd0,'level2')
    imm(a,8); a.branch(0x80,'add')
    a.label('level2'); a.b(0xc9); a.w(0x10); a.branch(0xd0,'level1'); imm(a,6); a.branch(0x80,'add')
    a.label('level1'); imm(a,4)
    a.label('add'); a.b(0x18,0x6f); a.long(0x7f7c05); a.b(*S(0x7f7c05))
    a.label('done'); m.restore_scratch(a); a.b(0x6b); result[0x1fc800]=a.resolve()
    # Called only after the planner allocates a house, X=record offset from $6BE7.
    a=start(0xc900); m.save_scratch(a); far(a,0x1fca00)
    a.b(0x8a,0x4a,0x4a,0xaa,0xe2,0x20,0xa9,1,*S(LIVE,True),0xc2,0x20)
    m.restore_scratch(a); a.b(0x6b); result[0x1fc900]=a.resolve()
    # Separate checked SRAM extension; the existing road extension is unchanged.
    a=start(0xca00)
    m.save_scratch(a); a.b(*L(MAGIC),0xc9); a.w(0x484f); a.branch(0xf0,'ensured'); a.jsr('load')
    a.label('ensured'); m.restore_scratch(a); a.b(0x6b)
    a.label('load_api'); m.save_scratch(a); a.jsr('load'); m.restore_scratch(a); a.b(0x6b)
    a.label('zero_api'); m.save_scratch(a); a.jsr('zero'); m.restore_scratch(a); a.b(0x6b)
    a.label('save_api'); m.save_scratch(a); far(a,0x1fca00); imm(a,0); a.b(*S(CHECKSUM),0xa2); a.w(0)
    a.label('save_loop'); a.b(*L(LIVE,True),*S(SAVED,True),0x18,0x6f); a.long(CHECKSUM); a.b(*S(CHECKSUM),0xe8,0xe8,0xe0); a.w(0x300); a.branch(0x90,'save_loop')
    a.b(*L(CHECKSUM),*S(HEADER+4)); imm(a,0x484f); a.b(*S(HEADER)); imm(a,0x3131); a.b(*S(HEADER+2))
    m.restore_scratch(a); a.b(0x6b)
    # Prefer the separate occupancy block. Legacy 16 KiB snapshots are safe to
    # migrate only before decorations claimed the old overlapping address range.
    a.label('load'); a.b(*L(HEADER),0xc9); a.w(0x484f); a.branch(0xd0,'legacy')
    a.b(*L(HEADER+2),0xc9); a.w(0x3131); a.branch(0xf0,'new_header'); a.jmp('zero')
    a.label('new_header'); a.b(0xa2); a.w(SAVED&0xffff); a.branch(0x80,'source')
    a.label('legacy'); a.b(*L(0x703ff0),0xc9); a.w(0x4443); a.branch(0xd0,'legacy_header'); a.jmp('zero')
    a.label('legacy_header'); a.b(*L(0x7033f0),0xc9); a.w(0x484f); a.branch(0xd0,'zero')
    a.b(*L(0x7033f2),0xc9); a.w(0x3131); a.branch(0xd0,'zero')
    a.b(0xa2); a.w(0x3000)
    # X addresses the selected SRAM page. Avoid direct-page scratch here:
    # native cold-Continue NMIs can overwrite it while the checksum runs.
    a.label('source'); imm(a,0); a.b(*S(CHECKSUM))
    a.label('sum'); a.b(*L(0x700000,True),0x18,0x6f); a.long(CHECKSUM); a.b(*S(CHECKSUM),0xe8,0xe8,0x8a,0x29); a.w(0x3ff); a.b(0xc9); a.w(0x300); a.branch(0x90,'sum')
    a.b(*L(CHECKSUM),0xdf); a.long(0x7000f4); a.branch(0xd0,'zero')
    a.b(0x8a,0x38,0xe9); a.w(0x300); a.b(0xaa)
    a.label('load_loop'); a.b(0xda,*L(0x700000,True),0x48,0x8a,0x29); a.w(0x3ff); a.b(0xaa,0x68,*S(LIVE,True),0xfa,0xe8,0xe8,0x8a,0x29); a.w(0x3ff); a.b(0xc9); a.w(0x300); a.branch(0x90,'load_loop'); a.branch(0x80,'mark')
    a.label('zero'); imm(a,0); a.b(0xa2); a.w(0)
    a.label('zero_loop'); a.b(*S(LIVE,True),0xe8,0xe8,0xe0); a.w(0x300); a.branch(0x90,'zero_loop')
    a.label('mark'); imm(a,0x484f); a.b(*S(MAGIC),0x60)
    result[0x1fca00]=a.resolve()
    assert len(result[0x1fca00])<=0x200, 'Occupancy save code overlaps road access'
    hooks={name:a.labels[name+'_api']|0x1f0000 for name in ('load','zero','save')}
    # The native hourglass starts a trip; only a validated arrival fills a house.
    a=start(0xc400); m.save_scratch(a); far(a,0x1fca00)
    imm(a,0); a.b(*S(0x7f7c3d),*S(0x7f9562))
    # Compute temple reachability once. Enqueue rejects off-network homes using
    # this fresh component before doing a single target-path reconstruction.
    far(a,0x1fb1a0); far(a,0x1fcc00)
    a.b(*L(0x7f7bfb),0xaa,0xbf); a.long(0x03dc74); a.b(0x85,2,0xaa)
    imm(a,128); a.b(0x85,4)
    # Native development holds (disputes, missing child, wind) also stop admission.
    a.b(*L(0x7f7bfb),0xaa,*L(0x7f7cef,True)); a.branch(0xf0,'not_held'); a.jmp('done')
    a.label('not_held'); a.b(0xa6,2)
    a.label('scan'); a.b(*L(0x7f0002,True),0x29); a.w(0x8f); a.b(0xc9); a.w(0x80); a.branch(0xd0,'next')
    a.b(0x8a,0x38,0xe9); a.w(0x6be7); a.b(0x4a,0x4a,0xa8,0xda,0xbb,*L(LIVE,True),0x29); a.w(255); a.b(0xfa,0xc9); a.w(0)
    a.branch(0xf0,'next'); imm(a,1); a.b(*S(0x7f7c3d))
    a.b(*L(0x7f0002,True),0x29); a.w(0x30); a.b(0xc9); a.w(0x20); a.branch(0xd0,'civ2'); imm(a,8); a.branch(0x80,'capacity')
    a.label('civ2'); a.b(0xc9); a.w(0x10); a.branch(0xd0,'civ1'); imm(a,6); a.branch(0x80,'capacity')
    a.label('civ1'); imm(a,4)
    a.label('capacity'); a.b(0x85,6); far(a,food_hooks['eligible']); a.branch(0x90,'next')
    a.b(0xda,*L(0x7f7bfb),0xaa)
    # Credits gate contested towns. Sealed towns must not run out of residents.
    a.b(0xa5,6);far(a,0x219a00);a.branch(0x90,'no_admission');a.b(0xfa)
    far(a,settlement_hooks['enqueue']); a.branch(0xb0,'done'); a.jmp('next')
    a.label('no_admission'); a.b(0xfa)
    a.label('next'); a.b(0xe8,0xe8,0xe8,0xe8,0xc6,4); a.branch(0xf0,'done'); a.jmp('scan')
    a.label('done'); far(a,0x1fb1a0); m.restore_scratch(a); a.b(0x6b); result[0x1fc400]=a.resolve()
    # Read-only HUD explanation, using the same gates as hourglass admission.
    # Return a message index in A; preserve X/Y, flags and all DP scratch.
    a=start(0xc600); m.save_scratch(a); far(a,0x1fca00)
    imm(a,0); a.b(0x85,0x0a)
    a.b(*L(0x7f7bfb),0xaa,0xbf); a.long(0x03dc74); a.b(0xaa)
    imm(a,128); a.b(0x85,4)
    a.label('status_scan'); a.b(*L(0x7f0002,True),0x29); a.w(0x8f); a.b(0xc9); a.w(0x80); a.branch(0xd0,'status_next')
    a.b(0x8a,0x38,0xe9); a.w(0x6be7); a.b(0x4a,0x4a,0xa8,0xda,0xbb,*L(LIVE,True),0x29); a.w(255); a.b(0xfa,0xc9); a.w(0)
    a.branch(0xf0,'status_next')
    a.b(*L(0x7f0002,True),0x29); a.w(0x30); a.b(0xc9); a.w(0x20); a.branch(0xd0,'status_civ2'); imm(a,8); a.branch(0x80,'status_capacity')
    a.label('status_civ2'); a.b(0xc9); a.w(0x10); a.branch(0xd0,'status_civ1'); imm(a,6); a.branch(0x80,'status_capacity')
    a.label('status_civ1'); imm(a,4)
    a.label('status_capacity'); a.b(0x85,6,0xda,*L(0x7f7bfb),0xaa,*L(0x7f7cef,True)); a.branch(0xd0,'status_hold')
    a.b(0xa5,6); far(a,food_hooks['eligible']); a.branch(0x90,'status_food')
    a.b(0xa5,6);far(a,0x219a00);a.branch(0x90,'status_souls')
    imm(a,14); a.b(0xfa); a.jmp('status_return')
    a.label('status_hold'); imm(a,16); a.b(0xfa); a.jmp('status_return')
    a.label('status_food'); imm(a,13); a.branch(0x80,'status_blocked')
    a.label('status_souls'); imm(a,15)
    a.label('status_blocked'); a.b(0xfa,0x85,0x0a)
    a.label('status_next'); a.b(0xe8,0xe8,0xe8,0xe8,0xc6,4); a.branch(0xf0,'status_finished'); a.jmp('status_scan')
    a.label('status_finished'); a.b(0xa5,0x0a)
    a.label('status_return'); a.b(0x83,21); m.restore_scratch(a); a.b(0x6b)
    result[0x1fc600]=a.resolve()
    assert len(result[0x1fc600])<=0x100
    assert len(result[0x1fc400])<=0x200
    return result,hooks
