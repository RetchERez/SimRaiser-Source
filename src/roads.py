"""Native road connections, town-entry restoration, and Progress Log extension."""
# N/E/S/W bits1/2/4/8, verified against the native decoded VRAM artwork.
TILES=(0xd0,0xd1,0xd0,0xd5,0xd1,0xd1,0xd2,0xd9,
       0xd0,0xd4,0xd0,0xd8,0xd3,0xd7,0xd6,0xda)
LIVE=0x7fa000
MAGIC=0x7f9f9a
CHECKSUM=0x7fa950 # Native NMI uses direct-page00 during cold Continue.

def make_roads(m):
    a=m.Asm(0xd000); L=m.lda_long; S=m.sta_long
    def imm(v): a.b(0xa9); a.w(v)
    def far(v): a.b(0x22); a.long(v)
    def jump_if(op,label):
        skip='skip_long_'+str(len(a.buf)); a.branch(op^0x20,skip); a.jmp(label); a.label(skip)
    def town():
        a.b(*L(0x7f7bf9))
        for _ in range(10): a.b(0x0a)
        a.b(0x85,4)
    # Retile the edited cell and its four neighbors; no cursor-global mutation.
    m.save_scratch(a); a.b(0x8b,0xe2,0x20,0xa9,0x7f,0x48,0xab,0xc2,0x20)
    a.b(*L(m.V_CURX),0x85,0,*L(m.V_CURY),0x85,2); town()
    a.jsr('render')
    for dp,op,undo in ((2,0xc6,0xe6),(0,0xe6,0xc6),(2,0xe6,0xc6),(0,0xc6,0xe6)):
        a.b(op,dp); a.jsr('render'); a.b(undo,dp)
    a.b(0xab); m.restore_scratch(a); a.b(0x6b)
    a.label('index')
    a.b(0xa5,2,0x29); a.w(15); a.b(0x0a,0x0a,0x0a,0x0a,0x85,6)
    a.b(0xa5,0,0x29); a.w(15); a.b(0x18,0x65,6,0x85,6)
    a.b(0xa5,0,0x29); a.w(16); a.b(0x0a,0x0a,0x0a,0x0a,0x18,0x65,6,0x85,6)
    a.b(0xa5,2,0x29); a.w(16); a.b(0x0a,0x0a,0x0a,0x0a,0x0a,0x18,0x65,6,0x18,0x65,4,0x85,6,0xaa,0x60)
    a.label('isroad')
    for dp in (0,2):
        a.b(0xa5,dp,0xc9); a.w(32); a.branch(0xb0,'no_road')
    a.jsr('index'); a.b(*L(0x7f2000,True),0x29); a.w(255)
    a.b(0xc9); a.w(0xd0); a.branch(0x90,'no_road'); a.b(0xc9); a.w(0xdb)
    a.branch(0xb0,'no_road'); a.b(0x38,0x60)
    a.label('no_road'); a.b(0x18,0x60)
    a.label('connection'); a.jsr('isroad'); a.branch(0xb0,'connected')
    # Render street junctions only for streets and bridge ends. Buildings
    # receive logical access from adjacent roads in the separate pathfinder;
    # they must not add visual spurs into walls or across the temple lawn.
    # Bridges connect roads only along their actual span; never retile the bridge.
    a.b(0xc9); a.w(0xe1); a.branch(0xd0,'bridge_horizontal')
    a.b(0xa5,0x0a,0x29); a.w(5); a.branch(0xd0,'connected'); a.branch(0x80,'no_road')
    a.label('bridge_horizontal'); a.b(0xc9); a.w(0xe2); a.branch(0xd0,'no_road')
    a.b(0xa5,0x0a,0x29); a.w(10); a.branch(0xf0,'no_road')
    a.label('connected'); a.b(0x38,0x60)
    a.label('tile'); a.jsr('isroad'); a.branch(0x90,'tile_done')
    a.b(0xa5,6,0x48); imm(0); a.b(0x85,8)
    for n,(dp,op,undo,bit) in enumerate(((2,0xc6,0xe6,1),(0,0xe6,0xc6,2),(2,0xe6,0xc6,4),(0,0xc6,0xe6,8))):
        imm(bit); a.b(0x85,0x0a,op,dp); a.jsr('connection'); a.b(undo,dp); a.branch(0x90,'neighbor'+str(n))
        a.b(0xa5,8,0x09); a.w(bit); a.b(0x85,8); a.label('neighbor'+str(n))
    a.b(0xa5,8,0xaa,0xbf); p=len(a.buf); a.w(0); a.fix.append(('abs16',p,'tiles')); a.b(0x1f,0x29); a.w(255)
    a.b(0x85,8,0x68,0xaa,0xa5,8,0xe2,0x20,*S(0x7f2000,True),0xc2,0x20,0x38)
    a.label('tile_done'); a.b(0x60)
    a.label('render'); a.jsr('tile'); a.branch(0x90,'render_done')
    a.b(*S(0x7f7cb5),0xa5,0,*S(0x7f7caf),0xa5,2,*S(0x7f7cb1)); far(0x1fb1c0)
    a.label('render_done'); a.b(0x60)

    # Called before native terrain/structure drawing at every town entry.
    a.label('entry'); m.save_scratch(a)
    far(0x1fd900); far(0x1fa000); town()
    # Keep the native temple's starter road loop. Explicit saved clears,
    # replacement roads and decorations below still take precedence, so
    # entering a town never undoes the player's edits to that loop.
    # Apply the 2-bit per-cell edit layer, then recompute all road connections.
    imm(0); a.b(0x85,0,0x85,2)
    a.label('apply_cell'); a.jsr('index'); a.jsr('read_edit')
    a.b(0xc9); a.w(3); a.branch(0xd0,'not_decor'); a.jmp('saved_decor')
    a.label('not_decor')
    a.b(0xc9); a.w(2); a.branch(0xf0,'saved_clear')
    a.b(0xc9); a.w(1); jump_if(0xd0,'apply_next')
    a.b(0xa6,6,*L(0x7f2000,True),0x29); a.w(255)
    a.b(0xc9); a.w(8); a.branch(0xf0,'saved_road')
    a.b(0xc9); a.w(0xd0); a.branch(0x90,'saved_road_obstacle')
    a.b(0xc9); a.w(0xdb); a.branch(0x90,'saved_road')
    a.label('saved_road_obstacle'); far(0x1f9b00); jump_if(0x90,'apply_next')
    a.label('saved_road')
    a.b(0xa6,6,0xe2,0x20,0xa9,0xd0,*S(0x7f2000,True),*L(0x7f3800,True),0x09,1,*S(0x7f3800,True),0xc2,0x20)
    a.jmp('apply_next')
    a.label('saved_clear'); a.b(0xa6,6,*L(0x7f2000,True),0x29); a.w(255)
    a.b(0xc9); a.w(8); a.branch(0xf0,'apply_grass')
    a.b(0xc9); a.w(0xd0); a.branch(0x90,'saved_obstacle')
    a.b(0xc9); a.w(0xdb); a.branch(0x90,'apply_grass')
    a.label('saved_obstacle'); far(0x1f9b00); a.branch(0x90,'apply_next')
    a.label('apply_grass'); a.jsr('grass'); a.jmp('apply_next')
    a.label('saved_decor'); a.b(0xa6,6,*L(0x7fd000,True),0x29); a.w(255); a.b(0xc9); a.w(8); a.branch(0xd0,'apply_next')
    a.b(*L(0x7f2000,True),0x29); a.w(255); a.b(0xc9); a.w(8); a.branch(0xf0,'decor_grass')
    far(0x1f9b00); a.branch(0x90,'apply_next')
    a.label('decor_grass'); far(0x1fa400); a.b(0xc9); a.w(1); a.branch(0xf0,'decor_tree'); a.b(0xc9); a.w(2); a.branch(0xd0,'apply_next')
    imm(0x61); a.branch(0x80,'decor_tile')
    a.label('decor_tree'); imm(1)
    a.label('decor_tile'); a.b(0xa6,6,0xe2,0x20,*S(0x7f2000,True),*L(0x7f3800,True),0x29,0xfe,*S(0x7f3800,True),0xc2,0x20)
    a.label('apply_next'); a.jsr('next'); a.branch(0xb0,'applied'); a.jmp('apply_cell')
    a.label('applied')
    imm(0); a.b(0x85,0,0x85,2)
    a.label('tile_cell'); a.jsr('tile'); a.jsr('next'); a.branch(0x90,'tile_cell')
    m.restore_scratch(a); a.b(0x6b)
    a.label('grass'); a.b(0xe2,0x20,0xa9,8,*S(0x7f2000,True),*L(0x7f3800,True),0x29,0xfe,*S(0x7f3800,True),0xc2,0x20,0x60)
    a.label('next'); a.b(0xe6,0,0xa5,0,0xc9); a.w(32); a.branch(0x90,'more')
    imm(0); a.b(0x85,0,0xe6,2,0xa5,2,0xc9); a.w(32); a.b(0x60)
    a.label('more'); a.b(0x18,0x60)
    a.label('read_edit'); a.b(0xa5,6,0x4a,0x4a,0xaa,*L(LIVE,True),0x85,8,0xa5,6,0x29); a.w(3); a.b(0xaa)
    a.label('shift_edit'); a.b(0xe0); a.w(0); a.branch(0xf0,'edit_ready'); a.b(0x46,8,0x46,8,0xca); a.branch(0x80,'shift_edit')
    a.label('edit_ready'); a.b(0xa5,8,0x29); a.w(3); a.b(0x60)
    a.label('tiles'); a.b(*TILES)
    return a.resolve(),a.labels['entry']|0x1f0000

def make_save(m, occupancy_hooks, decoration_hooks):
    a=m.Asm(0xd800); L=m.lda_long; S=m.sta_long
    def imm(v): a.b(0xa9); a.w(v)
    def far(v): a.b(0x22); a.long(v)
    # Input A=1 road, A=2 cleared. Quadrant index makes town*256 byte slices.
    m.save_scratch(a); a.b(0xa3,21,0x85,0x0a); far(0x1fd900)
    a.b(*L(m.V_CURY),0x29); a.w(15); a.b(0x0a,0x0a,0x0a,0x0a,0x85,6)
    a.b(*L(m.V_CURX),0x29); a.w(15); a.b(0x18,0x65,6,0x85,6)
    a.b(*L(m.V_CURX),0x29); a.w(16); a.b(0x0a,0x0a,0x0a,0x0a,0x18,0x65,6,0x85,6)
    a.b(*L(m.V_CURY),0x29); a.w(16); a.b(0x0a,0x0a,0x0a,0x0a,0x0a,0x18,0x65,6,0x85,6)
    a.b(*L(0x7f7bf9))
    for _ in range(10): a.b(0x0a)
    a.b(0x18,0x65,6,0x85,6,0x29); a.w(3); a.b(0xaa); imm(3); a.b(0x85,8)
    a.label('shift'); a.b(0xe0); a.w(0); a.branch(0xf0,'shifted'); a.b(0x06,8,0x06,8,0x06,0x0a,0x06,0x0a,0xca); a.branch(0x80,'shift')
    a.label('shifted'); a.b(0xa5,8,0x49); a.w(0xffff); a.b(0x85,8,0xa5,6,0x4a,0x4a,0xaa)
    a.b(*L(LIVE,True),0x25,8,0x05,0x0a,0xe2,0x20,*S(LIVE,True),0xc2,0x20)
    m.restore_scratch(a); a.b(0x6b)
    assert a.here()<0xd900
    while a.here()<0xd900: a.b(0xff)
    a.label('ensure'); m.save_scratch(a); a.b(*L(MAGIC),0xc9); a.w(0x3152); a.branch(0xf0,'loaded')
    a.jsr('load')
    a.label('loaded'); m.restore_scratch(a); a.b(0x6b)
    a.label('load'); a.b(*L(0x7027f0),0xc9); a.w(0x5253); a.branch(0xd0,'zero')
    a.b(*L(0x7027f2),0xc9); a.w(0x3131); a.branch(0xd0,'zero')
    # Verify extension sum before restoring it; absent/invalid old saves mean empty.
    imm(0); a.b(*S(CHECKSUM),0xa2); a.w(0)
    a.label('sum'); a.b(*L(0x702000,True),0x18,0x6f); a.long(CHECKSUM); a.b(*S(CHECKSUM),0xe8,0xe8,0xe0); a.w(0x600); a.branch(0x90,'sum')
    a.b(*L(0x7027f4),0xcf); a.long(CHECKSUM); a.branch(0xd0,'zero')
    a.b(0xa2); a.w(0)
    a.label('load_loop'); a.b(*L(0x702000,True),*S(LIVE,True),0xe8,0xe8,0xe0); a.w(0x600); a.branch(0x90,'load_loop'); a.branch(0x80,'mark')
    a.label('zero'); imm(0); a.b(0xa2); a.w(0)
    a.label('zero_loop'); a.b(*S(LIVE,True),0xe8,0xe8,0xe0); a.w(0x600); a.branch(0x90,'zero_loop')
    a.label('mark'); imm(0x3152); a.b(*S(MAGIC),0x60)
    a.label('newgame'); far(0x038000); m.save_scratch(a); a.jsr('zero'); far(occupancy_hooks['zero']); far(decoration_hooks['new']); m.restore_scratch(a); a.b(0x6b)
    a.label('continue'); far(0x03a83a); m.save_scratch(a); a.jsr('load'); far(occupancy_hooks['load']); far(decoration_hooks['continue']); m.restore_scratch(a); a.b(0x6b)
    a.label('save'); far(0x03a656); m.save_scratch(a); far(0x1fd900)
    imm(0); a.b(*S(CHECKSUM),0xa2); a.w(0)
    a.label('save_loop'); a.b(*L(LIVE,True),*S(0x702000,True),0x18,0x6f); a.long(CHECKSUM); a.b(*S(CHECKSUM),0xe8,0xe8,0xe0); a.w(0x600); a.branch(0x90,'save_loop')
    a.b(*L(CHECKSUM),*S(0x7027f4)); imm(0x5253); a.b(*S(0x7027f0)); imm(0x3131); a.b(*S(0x7027f2))
    far(occupancy_hooks['save']); far(decoration_hooks['save']); m.restore_scratch(a); a.b(0x6b)
    return a.resolve(),{k:a.labels[k]|0x1f0000 for k in ('newgame','continue','save')}
