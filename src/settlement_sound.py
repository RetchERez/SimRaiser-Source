"""Reuse vanilla's nonempty construction/growth cue after resident arrival.

Clean USA $03:8362 loads $009C and COP $00 at $03:8365. COP uses
$7E035A, which native NMI forwards to APU $2142. BRK is a separate queue.
Defer our cue if another native event already occupies the COP queue.
"""
PENDING=0x7fae02
SESSION=0x7fae00

def make_settlement_sound(m,settlement_hooks):
    blocks={};hooks={};L=m.lda_long;S=m.sta_long
    for kind,pc in (('request',0x9200),('poll',0x9280),('cancel',0x9380)):
        a=m.Asm(pc);m.save_scratch(a)
        if kind=='request':
            a.b(0xa9);a.w(0x9c);a.b(*S(PENDING))
        elif kind=='cancel':
            a.b(0x22);a.long(settlement_hooks['cancel'])
            a.b(0xa9);a.w(0);a.b(*S(PENDING),*S(m.V_DEFER),*S(m.V_DEFER_MAGIC))
        else:
            a.b(*L(SESSION),0xc9);a.w(0x5354);a.branch(0xd0,'clear')
            a.b(*L(PENDING));a.branch(0xf0,'done')
            a.b(*L(0x7e035a),0x29);a.w(255);a.branch(0xd0,'done')
            a.b(*L(PENDING),0x02,0x00)
            a.label('clear');a.b(0xa9);a.w(0);a.b(*S(PENDING))
            a.label('done')
        m.restore_scratch(a);a.b(0x6b)
        blocks[0x210000|pc]=a.resolve();hooks[kind]=0x210000|pc
    assert len(blocks[0x219200])<=0x80
    assert len(blocks[0x219280])<=0x100
    return blocks,hooks
