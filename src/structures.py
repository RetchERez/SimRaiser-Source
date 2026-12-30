"""Planner inventory follows the ROM's regional development/technology tables."""
TOOLS=('ROAD','HOUSE','DEMOLISH','FIELD','WHEAT FIELD','WINDMILL','WORKSHOP','LIVESTOCK PEN','BRIDGE','TREES','ROCKS')

def make_available(m):
    a=m.Asm(0xe000); L=m.lda_long
    # Input/return A=tool; C set means available. Preserve X/Y and DP scratch.
    a.b(0xda,0x5a,0x48,0xa5,2,0x48,0xa5,4,0x48,0xa5,6,0x48)
    a.b(0xa3,7,0x85,2,0xc9); a.w(3); a.branch(0x90,'yes')
    a.b(0xc9); a.w(9); a.branch(0xb0,'yes')
    a.b(0xc9); a.w(8); a.branch(0xd0,'food')
    a.b(*L(0x7f7bf9),0xaa,*L(0x7f919e,True),0x29); a.w(255); a.branch(0xd0,'yes'); a.branch(0x80,'no')
    a.label('food'); a.b(0xa5,2,0xc9); a.w(4); a.branch(0xd0,'crop_ready')
    a.b(*L(0x7f7bf9),0xaa,*L(0x7f9192,True),0x29); a.w(255); a.branch(0xf0,'no')
    a.label('crop_ready')
    # Map each tool to the native structure class, then search unlocked levels.
    a.b(0xa5,2,0x38,0xe9); a.w(3); a.b(0xaa,0xbf); p=len(a.buf); a.w(0); a.fix.append(('abs16',p,'classes')); a.b(0x1f,0x29); a.w(255); a.b(0x85,4)
    a.b(*L(0x7f7bf9),0x0a,0xaa,*L(0x7e022e,True),0x29); a.w(255); a.b(0xc9); a.w(4); a.branch(0x90,'civ_ok')
    a.b(0xa9); a.w(3)
    a.label('civ_ok'); a.b(0x85,6,0xbf); a.long(0x0394b1); a.b(0xaa)
    a.label('level'); a.b(0xa5,6); a.branch(0xf0,'no'); a.b(0xbf); a.long(0x030000); a.b(0xc5,4); a.branch(0xf0,'yes')
    a.b(0xe8,0xe8,0xe8,0xe8,0xc6,6); a.branch(0x80,'level')
    for label,carry in (('no',0x18),('yes',0x38)):
        a.label(label); a.b(0x68,0x85,6,0x68,0x85,4,0x68,0x85,2,0x68,0x7a,0xfa,carry,0x6b)
    a.label('classes'); a.b(2,2,3,4,5)
    return a.resolve()

def make_structure_builder(m):
    a=m.Asm(0xe200); L=m.lda_long; S=m.sta_long
    def imm(v): a.b(0xa9); a.w(v)
    def far(v): a.b(0x22); a.long(v)
    def feedback(v): imm(v); a.b(*S(m.V_FEEDBACK)); imm(120); a.b(*S(m.V_TTL))
    m.save_scratch(a); a.b(0x8b,0xe2,0x20,0xa9,0x7f,0x48,0xab,0xc2,0x20)
    a.b(*L(m.V_TOOL),0x85,0x0a); far(0x1fe000); a.branch(0xb0,'unlocked'); a.jmp('locked')
    a.label('unlocked'); a.b(*L(m.V_CURX),0x85,0,*S(0x7f7c9d),*L(m.V_CURY),0x85,2,*S(0x7f7c9f))
    a.b(*L(0x7f7bf9))
    for _ in range(10): a.b(0x0a)
    a.b(0x85,4,0xa5,0x0a,0xc9); a.w(8); a.branch(0xd0,'land'); a.jmp('bridge')
    a.label('land')
    imm(10);a.b(0x85,0x0c)
    for dp in (0,2):
        a.b(0xa5,dp,0xc9); a.w(31); a.branch(0x90,'edge'+str(dp)); a.jmp('blocked'); a.label('edge'+str(dp))
    # Every native food-production structure occupies 2x2 cells.
    for n,(dx,dy) in enumerate(((0,0),(1,0),(0,1),(1,1))):
        if dx: a.b(0xe6,0)
        if dy: a.b(0xe6,2)
        a.jsr('index'); a.b(*L(0x7f2000,True),0x29); a.w(255);far(0x1ffad0); a.b(0xc9); a.w(8)
        a.branch(0xf0,'grass'+str(n));far(0x1fc700);a.b(0x85,0x0c);a.jmp('blocked'); a.label('grass'+str(n))
        if dx: a.b(0xc6,0)
        if dy: a.b(0xc6,2)
    a.b(0xa5,0x0a,0x38,0xe9); a.w(3); a.b(0xaa,0xbf); p=len(a.buf); a.w(0); a.fix.append(('abs16',p,'types')); a.b(0x1f,0x29); a.w(255); a.b(*S(0x7f7ca1)); a.jmp('pay')
    a.label('bridge'); imm(9);a.b(0x85,0x0c);a.jsr('index'); a.b(*L(0x7f2000,True),0x29); a.w(255)
    for tile in (0xe1,0xe2):
        a.b(0xc9);a.w(tile);a.branch(0xf0,'existing_bridge')
    a.jmp('river_type')
    a.label('existing_bridge');imm(17);a.b(0x85,0x0c);a.jmp('blocked')
    a.label('river_type')
    for value,label in ((0x3a,'east_west'),(0xa2,'east_west'),(0x41,'north_south'),(0xa9,'north_south')):
        a.b(0xc9); a.w(value); a.branch(0xf0,label)
    a.jmp('blocked')
    a.label('east_west'); imm(16);a.b(0x85,0x0c);a.b(0xa5,2,0x29); a.w(3); a.b(0xc9); a.w(2); a.branch(0xf0,'bridge_h_ok'); a.jmp('blocked')
    a.label('bridge_h_ok'); imm(1); a.b(*S(0x7f7ca1)); a.branch(0x80,'bridge_gate')
    a.label('north_south'); imm(16);a.b(0x85,0x0c);a.b(0xa5,0,0x29); a.w(3); a.b(0xc9); a.w(2); a.branch(0xf0,'bridge_v_ok'); a.jmp('blocked')
    a.label('bridge_v_ok'); imm(0x11); a.b(*S(0x7f7ca1))
    # Native $03:9985/$99CA refuse an axis already bridged. The allocator
    # $03:9D9F only creates the record; its caller owns these persistent bits.
    a.label('bridge_gate'); imm(17);a.b(0x85,0x0c);a.jsr('bridge_index')
    a.b(*L(0x7f7ca1),0x29); a.w(0x10); a.branch(0xf0,'horizontal_flag')
    imm(0x100); a.branch(0x80,'crossing_flag')
    a.label('horizontal_flag'); imm(0x80)
    a.label('crossing_flag'); a.b(0x85,8,*L(0x7f6800,True),0x25,8)
    a.branch(0xf0,'pay'); a.jmp('blocked')
    # Native $03:9D9F returns carry set only after scanning all 128 records.
    a.label('pay'); far(0x1fb1f8); a.branch(0x90,'allocated'); feedback(15);a.jmp('done')
    a.label('allocated')
    a.b(0xa5,0x0a,0xc9); a.w(8); a.branch(0xd0,'land_allocated')
    a.jsr('bridge_index'); a.b(*L(0x7f6800,True),0x05,8,*S(0x7f6800,True))
    a.label('land_allocated')
    far(0x1fb1d0); far(0x1fb1e0); far(0x039e4d); far(0x1fd000); feedback(1); a.jmp('done')
    a.label('blocked');a.b(0xa5,0x0c,*S(m.V_FEEDBACK));imm(120);a.b(*S(m.V_TTL));a.jmp('done')

    a.label('locked'); feedback(6)
    a.label('done'); a.b(0xab); m.restore_scratch(a); a.b(0x6b)
    # Index helper uses DP00/02 coordinates and DP04 town*1024.
    a.label('index')
    a.b(0xa5,2,0x29); a.w(15); a.b(0x0a,0x0a,0x0a,0x0a,0x85,6)
    a.b(0xa5,0,0x29); a.w(15); a.b(0x18,0x65,6,0x85,6)
    a.b(0xa5,0,0x29); a.w(16); a.b(0x0a,0x0a,0x0a,0x0a,0x18,0x65,6,0x85,6)
    a.b(0xa5,2,0x29); a.w(16); a.b(0x0a,0x0a,0x0a,0x0a,0x0a,0x18,0x65,6,0x18,0x65,4,0xaa,0x60)
    a.label('bridge_index')
    a.b(*L(m.V_CURY),0x4a,0x4a,0x0a,0x0a,0x0a,0x0a,0x85,6)
    a.b(*L(m.V_CURX),0x4a,0x4a,0x0a,0x18,0x65,6,0x85,6,*L(0x7f7bf9))
    for _ in range(7): a.b(0x0a)
    a.b(0x18,0x65,6,0xaa,0x60)
    a.label('types'); a.b(2,0x12,3,4,5)

    return a.resolve()

def make_hud(m):
    """Two compact top rows; one contextual action or acknowledged unlock."""
    a=m.Asm(0xec00);L=m.lda_long;S=m.sta_long
    def imm(v):a.b(0xa9);a.w(v)
    def far(v):a.b(0x22);a.long(v)
    def copy(label,dest,bank=0x1f):
        a.b(0xa0);a.w(0)
        a.label(label+'_copy');a.b(0xbf);p=len(a.buf);a.w(0);a.fix.append(('abs16',p,label));a.b(bank,0x99);a.w(dest)
        a.b(0xe8,0xe8,0xc8,0xc8,0xc0);a.w(64);a.branch(0x90,label+'_copy')
    # Clear former extended rows when opening or loading an earlier state.
    a.b(*L(m.V_HUD),0xc9);a.w(2);a.branch(0xf0,'clean');far(0x1fe9d0)
    a.label('clean');imm(2);a.b(*S(m.V_HUD))
    a.b(*L(m.V_TOOL))
    for _ in range(6):a.b(0x0a)
    a.b(0xaa);copy('tools',0xb0c0)
    for n,c in enumerate('L/R'):imm(0x2000|ord(c));a.b(*S(0x7fb0c0+(29+n)*2))
    a.b(*L(m.V_TOOL),0xc9);a.w(2);a.branch(0xf0,'remove')
    a.b(0xc9);a.w(0);a.branch(0xf0,'road');imm(0);a.branch(0x80,'action')
    a.label('road');imm(64);a.branch(0x80,'action')
    a.label('remove');imm(128)
    a.label('action');a.b(0xaa);copy('actions',0xb100)
    far(0x219800)
    # The bottom is quiet unless an action needs explanation or a tool unlocks.
    a.b(0xa2);a.w(0);imm(0x2000)
    a.label('blank_bottom');a.b(*S(0x7fb680,True),0xe8,0xe8,0xe0);a.w(64);a.branch(0x90,'blank_bottom')
    a.b(*L(m.V_TTL));a.branch(0xf0,'unlock')
    a.b(*L(m.V_FEEDBACK),0xc9);a.w(2);a.branch(0x90,'unlock')
    a.b(0xc9);a.w(18);a.branch(0xb0,'unlock')
    for value in (4,12):a.b(0xc9);a.w(value);a.branch(0xf0,'unlock')
    for _ in range(6):a.b(0x0a)
    a.b(0xaa);copy('messages',0xb680,bank=0x21);a.branch(0x80,'finish')
    a.label('unlock');far(0x1fbe60)
    a.label('finish');a.b(0xe2,0x20,0xa9,1,*S(0x7e00f1),0xc2,0x20,0x6b)
    def lines(label,items):
        a.label(label)
        for text in items:
            assert len(text)<=32,text
            for c in text.ljust(32):a.w(0x2000|ord(c))
    lines('tools',['BUILD MODE: '+('CLEAR' if tool=='DEMOLISH' else tool) for tool in TOOLS])
    a.labels['actions']=0xe0b0
    a.labels['messages']=0xa000
    assert a.here()<=0xf400,hex(a.here())
    return a.resolve()

def make_feedback_text(m):
    a=m.Asm(0xa000)
    for text in ('','','CLEAR TREES / ROCKS','NEED CLEAR GROUND','','SPACE OCCUPIED','TOOL LOCKED','RIVER / BRIDGE PROTECTED','TEMPLE PROTECTED','NO BRIDGE CROSSING HERE','NEED CLEAR 2X2 AREA','USE BRIDGE FOR RIVER','','HOLD A TO REMOVE HOME','NOTHING TO CLEAR','TOWN BUILDING LIMIT REACHED','MOVE ALONG RIVER TO CROSS','BRIDGE ALREADY BUILT'):
        for c in text.ljust(32):a.w(0x2000|ord(c))
    return a.resolve()

def make_growth_text(m):
    a=m.Asm(0x9f00)
    for text in ('NEED FOOD: PLACE A FIELD','WAIT FOR NEXT HOURGLASS','WAITING FOR MORE SOULS','GROWTH PAUSED BY STORY EVENT'):
        for c in text.ljust(32): a.w(0x2000|ord(c))
    return a.resolve()

def make_cell_reason(m):
    """A=semantic tile,X=cell index; return existing HUD reason without edits."""
    a=m.Asm(0xc700);m.save_scratch(a);a.b(0xa3,21)
    a.b(0xc9);a.w(8);a.branch(0xd0,'usual')
    a.b(*m.lda_long(m.V_TOOL),0xc9);a.w(2);a.branch(0xd0,'usual')
    a.b(0xa9);a.w(14);a.branch(0x80,'done')
    a.label('usual');a.b(0xa3,21)
    for tile in (0xc2,0xc3,0xca,0xcb):
        a.b(0xc9);a.w(tile);a.branch(0xf0,'temple')
    for tile in (0x3a,0xa2,0x41,0xa9):
        a.b(0xc9);a.w(tile);a.branch(0xf0,'river')
    for tile in (0xe1,0xe2):
        a.b(0xc9);a.w(tile);a.branch(0xf0,'bridge')
    a.b(0x22);a.long(0x1f9b00);a.branch(0xb0,'obstacle')
    a.b(0xc9);a.w(0xc0);a.branch(0xb0,'occupied')
    a.b(0xa9);a.w(3);a.branch(0x80,'done')
    a.label('river');a.b(*m.lda_long(m.V_TOOL),0xc9);a.w(2);a.branch(0xd0,'bridge_hint');a.b(0xa9);a.w(7);a.branch(0x80,'done')
    a.label('bridge_hint');a.b(0xa9);a.w(11);a.branch(0x80,'done')
    a.label('bridge');a.b(*m.lda_long(m.V_TOOL),0xc9);a.w(2);a.branch(0xd0,'occupied');a.b(0xa9);a.w(7);a.branch(0x80,'done')
    for label,message in (('temple',8),('obstacle',2),('occupied',5)):
        a.label(label);a.b(0xa9);a.w(message);a.branch(0x80,'done')
    a.label('done');a.b(0x83,21);m.restore_scratch(a);a.b(0x6b)
    assert a.here()<=0xc800
    return a.resolve()

def make_demolition(m):
    a=m.Asm(0xe800); L=m.lda_long; S=m.sta_long
    def imm(v): a.b(0xa9); a.w(v)
    def far(v): a.b(0x22); a.long(v)
    def feedback(v): imm(v); a.b(*S(m.V_FEEDBACK)); imm(120); a.b(*S(m.V_TTL))
    m.save_scratch(a)
    a.b(*L(m.V_CURX),0x85,0,*L(m.V_CURY),0x85,2,*L(0x7f7bf9))
    for _ in range(9): a.b(0x0a)
    a.b(0xaa,0x18,0x69); a.w(0x200); a.b(0x85,0x0e)
    a.label('scan'); a.b(*L(0x7f6be9,True),0x29); a.w(0x80); a.branch(0xf0,'next')
    a.b(*L(0x7f6be7,True),0x29); a.w(255); a.b(0x85,4)
    a.b(*L(0x7f6be8,True),0x29); a.w(255); a.b(0x85,6)
    a.b(*L(0x7f6be9,True),0x29); a.w(15); a.b(0x85,8)
    a.branch(0xf0,'small'); a.b(0xc9); a.w(1); a.branch(0xf0,'small'); imm(2); a.branch(0x80,'size')
    a.label('small'); imm(1)
    a.label('size'); a.b(0x85,0x0a)
    for cur,anchor in ((0,4),(2,6)):
        a.b(0xa5,cur,0x38,0xe5,anchor,0xc5,0x0a); a.branch(0xb0,'next')
    a.b(0xa5,8,0xc9); a.w(1); a.branch(0xd0,'land'); a.jmp('protected')
    a.label('land'); a.b(0xc9); a.w(6); a.branch(0x90,'target'); a.jmp('protected')
    a.label('next'); a.b(0xe8,0xe8,0xe8,0xe8,0xe4,0x0e); a.branch(0xb0,'miss'); a.jmp('scan')
    a.label('miss'); m.restore_scratch(a); a.b(0x18,0x6b)
    a.label('target')
    # Preserve footprint across the native full-record pass.
    a.b(0xa5,4,0x48,0xa5,6,0x48,0xa5,0x0a,0x48)
    a.b(0xe2,0x20,0xa9,7,*S(0x7f6bea,True),0xc2,0x20); far(0x039e4d)
    a.b(0x68,0x85,0x0a,0x68,0x85,6,0x68,0x85,4)
    a.jsr('clear'); a.b(0xa5,0x0a,0xc9); a.w(2); a.branch(0xd0,'removed')
    a.b(0xe6,4); a.jsr('clear'); a.b(0xe6,6); a.jsr('clear'); a.b(0xc6,4); a.jsr('clear')
    a.label('removed'); feedback(4); a.branch(0x80,'handled')
    a.label('protected'); feedback(7)
    a.label('handled'); m.restore_scratch(a); a.b(0x38,0x6b)
    a.label('clear'); a.b(0xa5,4,*S(0x7f7caf),0xa5,6,*S(0x7f7cb1)); imm(8); a.b(*S(0x7f7cb5)); far(0x1fb1c0)
    # The native destruction pass frees the record, but planner clearing must
    # also survive regeneration of terrain on Continue. Persist each actual
    # footprint cell, preserving the player's selected cursor throughout.
    a.b(0xa5,6,0x29); a.w(15); a.b(0x0a,0x0a,0x0a,0x0a,0x85,0)
    a.b(0xa5,4,0x29); a.w(15); a.b(0x18,0x65,0,0x85,0)
    a.b(0xa5,4,0x29); a.w(16); a.b(0x0a,0x0a,0x0a,0x0a,0x18,0x65,0,0x85,0)
    a.b(0xa5,6,0x29); a.w(16); a.b(0x0a,0x0a,0x0a,0x0a,0x0a,0x18,0x65,0,0x85,0,*L(0x7f7bf9))
    for _ in range(10): a.b(0x0a)
    a.b(0x18,0x65,0,0xaa,0xe2,0x20,0xa9,8,*S(0x7f2000,True),*L(0x7f3800,True),0x29,0xfe,*S(0x7f3800,True),0xc2,0x20)
    a.b(*L(m.V_CURX),0x48,*L(m.V_CURY),0x48,0xa5,4,*S(m.V_CURX),0xa5,6,*S(m.V_CURY))
    imm(2); far(0x1fd800)
    a.b(0x68,*S(m.V_CURY),0x68,*S(m.V_CURX),0x60)
    return a.resolve()

def make_activate(m):
    a=m.Asm(0xf400); m.save_scratch(a)
    a.b(0xa9); a.w(1); a.b(*m.sta_long(m.V_ACTIVE))
    a.b(0xa9); a.w(0)
    for addr in (m.V_TOOL,m.V_PENDING,m.V_FEEDBACK,m.V_TTL): a.b(*m.sta_long(addr))

    m.restore_scratch(a); a.b(0x6b)
    return a.resolve()

def make_marker(m):
    a=m.Asm(0xf480); L=m.lda_long; S=m.sta_long
    m.save_scratch(a)
    a.b(0xa3,21); a.branch(0xf0,'restore')
    a.b(*L(0x7e0dea),0x29); a.w(255); a.b(0xc9); a.w(0x11); a.branch(0xd0,'done')
    a.b(*L(0x7f9f9c),0xc9); a.w(0x4d52); a.branch(0xf0,'hide')
    a.b(*L(0x7e0dec),*S(0x7f9f9e),0xa9); a.w(0x4d52); a.b(*S(0x7f9f9c))
    a.label('hide'); a.b(0xa9); a.w(0x4000); a.b(*S(0x7e0dec)); a.branch(0x80,'done')
    a.label('restore'); a.b(*L(0x7f9f9c),0xc9); a.w(0x4d52); a.branch(0xd0,'done')
    a.b(*L(0x7e0dea),0x29); a.w(255); a.b(0xc9); a.w(0x11); a.branch(0xd0,'clear')
    a.b(*L(0x7f9f9e),*S(0x7e0dec))
    a.label('clear'); a.b(0xa9); a.w(0); a.b(*S(0x7f9f9c))
    a.label('done'); m.restore_scratch(a); a.b(0x6b)
    return a.resolve()
