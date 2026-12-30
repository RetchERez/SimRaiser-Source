"""Non-destructive native-art preview with independent OBJ tint and graphics.

Private transient cache is in unused 32-KiB SRAM space, never a native town
record. Only VBlank touches PPU registers. Native OBJ resources are backed up,
chosen from those unused by the current OAM list, and restored on modal exit.
"""
STATE=0x704c00
MAGIC=0x7fa97c # Session guard must not survive an abrupt emulator shutdown.
STAGE=STATE+2;KEY=STATE+4;SIZE=STATE+6;VALID=STATE+8
ORIGIN_X=STATE+0x80;ORIGIN_Y=STATE+0x82;ORIGIN_SIZE=STATE+0x84
REASON=STATE+0x86
CAPTURE=STATE+10;OWNED=STATE+12;BLOCK=STATE+14;PAL=STATE+16
DESC=STATE+0x20
RAW=0x704d00;IMAGE=0x704f00;BACKUP=0x705200;COLORS=0x705400
TINT=0x705620
OAM=0x705600;MASKS=0x219600
MAIN=0x1f8000;NMI=0x1ff800;DMA=0x1fbc00;DATA=0x1fa500

def art_table(base):
    def off(a):return (a>>16)*0x8000+(a&65535)-0x8000
    def word(a):return int.from_bytes(base[off(a):off(a)+2],'little')
    def draw(kind,variant):
        table=word(0x03d4e2+kind*2);program=word(0x030000+table+variant)
        for step in range(16):
            cmd=word(0x030000+program+step*4)
            if cmd==0xff:continue
            assert cmd<0xfd
            pointer=word(0x030000+program+step*4+2);p=off(0x030000+pointer)
            n=base[p];assert n in (1,4)
            cells=[0xff]*4
            for i in range(n):
                x,y,t=base[p+1+i*3:p+4+i*3];assert x<2 and y<2
                cells[y*2+x]=t
            return bytes(cells)
        raise AssertionError('No native draw command')
    houses=b''.join(draw(0,word(0x03dcc6+i*2)) for i in range(18))
    tools=b''.join(draw(kind,variant) for kind,variant in ((2,0),(2,4),(3,2),(4,0),(5,0),(1,0),(1,2)))
    reverse=bytes(int(f'{i:08b}'[::-1],2) for i in range(256))
    return houses+tools+reverse

def block_masks():
    # Conservative 16x16 coverage, including tile-wrap across cache rectangles.
    def block(tile):return ((tile&0xc0)>>4)|((tile&12)>>2)
    return b''.join(sum(1<<b for b in {block((((tile>>4)+dy)&15)*16+((tile+dx)&15)) for dx,dy in ((0,0),(1,0),(0,1),(1,1))}).to_bytes(2,'little') for tile in range(256))

def make_main(m):
    a=m.Asm(MAIN&65535);L=m.lda_long;S=m.sta_long
    def imm(v):a.b(0xa9);a.w(v)
    def load(v):a.b(*L(v))
    def store(v):a.b(*S(v))
    def far(v):a.b(0x22);a.long(v)
    def longbranch(op,label):
        skip='skip'+str(len(a.buf));a.branch(op^0x20,skip);a.jmp(label);a.label(skip)
    m.save_scratch(a);a.b(0x8b,0xe2,0x20,0xa9,0x7f,0x48,0xab,0xc2,0x20)
    load(m.V_ACTIVE);longbranch(0xf0,'done')
    load(MAGIC);a.b(0xc9);a.w(0x5052);a.branch(0xf0,'initialized')
    imm(0)
    for v in (STAGE,OWNED,CAPTURE):store(v)
    imm(0xffff);store(KEY);imm(0x5052);store(MAGIC)
    a.label('initialized')
    load(m.V_CURX);store(ORIGIN_X);load(m.V_CURY);store(ORIGIN_Y);imm(1);store(ORIGIN_SIZE)
    a.jsr('validate');store(VALID)
    # Source key includes town, native civilization, tool and road shape.
    load(0x7f7bf9);a.b(0x0a,0x0a,0x0a,0x0a,0x85,0)
    load(0x7f7bfb);a.b(0xaa,*L(0x7e022e,True),0x29);a.w(3)
    for _ in range(7):a.b(0x0a)
    a.b(0x05,0,0x85,0);store(STATE+0x18)
    load(m.V_TOOL);a.b(0x05,0);store(STATE+0x1a)
    load(m.V_TOOL);a.branch(0xd0,'key_not_road');a.jsr('road_tile');a.b(0x29);a.w(15)
    for _ in range(10):a.b(0x0a)
    a.b(0x0f);a.long(STATE+0x18);store(STATE+0x1a);a.branch(0x80,'key_ready')
    a.label('key_not_road');a.b(0xc9);a.w(2);a.branch(0xd0,'key_not_remove')
    load(ORIGIN_SIZE);store(SIZE);load(ORIGIN_Y)
    for _ in range(5):a.b(0x0a)
    a.b(0x0f);a.long(ORIGIN_X);a.b(0x09);a.w(0x8000);a.b(0x85,0x0e)
    a.jsr('cursor_cell');a.b(0x29);a.w(31)
    for _ in range(10):a.b(0x0a)
    a.b(0x05,0x0e);store(STATE+0x1a);a.branch(0x80,'key_ready')
    a.label('key_not_remove');a.b(0xc9);a.w(8);a.branch(0xd0,'key_ready');a.jsr('cursor_cell')
    a.b(0xc9);a.w(0x41);a.branch(0xf0,'key_vertical');a.b(0xc9);a.w(0xa9);a.branch(0xd0,'key_ready')
    a.label('key_vertical');load(STATE+0x1a);a.b(0x09);a.w(0x4000);store(STATE+0x1a)
    a.label('key_ready');load(STATE+0x1a);a.b(0xcf);a.long(KEY);a.branch(0xd0,'new_source')
    load(STAGE);a.b(0xc9);a.w(2);a.branch(0xd0,'not_captured');a.jsr('transform');imm(3);store(STAGE)
    a.label('not_captured');a.jmp('done')
    a.label('new_source');store(KEY);imm(0);store(STAGE);store(CAPTURE);store(STATE+0x7c)
    # Blank unused subtiles; all graphics are copied before becoming visible.
    a.b(0xa2);a.w(0);imm(0xffff)
    a.label('clear_desc');a.b(*S(DESC,True),0xe8,0xe8,0xe0);a.w(32);a.branch(0x90,'clear_desc')
    a.b(0xa2);a.w(0);imm(0)
    a.label('clear_raw');a.b(*S(RAW,True),0xe8,0xe8,0xe0);a.w(512);a.branch(0x90,'clear_raw')
    imm(1);store(SIZE);load(m.V_TOOL);a.b(0xc9);a.w(3);a.branch(0x90,'size_ready');a.b(0xc9);a.w(8);a.branch(0xb0,'size_ready');imm(2);store(SIZE)
    a.label('size_ready');load(m.V_TOOL);a.b(0xc9);a.w(2);longbranch(0xd0,'not_remove')
    load(ORIGIN_SIZE);store(SIZE)
    for cell,(dx,dy) in enumerate(((0,0),(1,0),(0,1),(1,1))):
        if cell:
            load(SIZE);a.b(0xc9);a.w(2);longbranch(0xd0,'remove_art_done')
        load(ORIGIN_X);a.b(0x18,0x69);a.w(dx);a.b(0x85,0);load(ORIGIN_Y);a.b(0x18,0x69);a.w(dy);a.b(0x85,2);a.jsr('tilemap_cell')
        for source,dest in ((0,0),(2,2),(64,8),(66,10)):
            a.b(*L(0x7f0000+source,True));store(DESC+(cell//2)*16+(cell%2)*4+dest)
    a.label('remove_art_done');a.jmp('prepared')
    a.label('not_remove');a.b(0xc9);a.w(1);a.branch(0xd0,'not_house')
    load(0x7f7bf9);a.b(0x85,0,0x0a,0x18,0x65,0,0x85,0)
    load(0x7f7bfb);a.b(0xaa,*L(0x7e022e,True),0x29);a.w(255);a.b(0x3a,0x29);a.w(3);a.b(0x18,0x65,0,0x0a,0x0a,0xaa)
    a.b(0xbf);a.long(DATA);a.b(0x29);a.w(255);a.jsr('structure_cell0');a.jmp('prepared')
    a.label('not_house');a.b(0xc9);a.w(3);a.branch(0x90,'terrain')
    a.b(0xc9);a.w(9);a.branch(0xb0,'terrain')
    a.b(0x38,0xe9);a.w(3);a.b(0x0a,0x0a,0x18,0x69);a.w(72);a.b(0x85,0)
    load(m.V_TOOL);a.b(0xc9);a.w(8);a.branch(0xd0,'tool_table')
    # Bridge drawing follows the river axis, exactly as the native allocator.
    a.jsr('cursor_cell');a.b(0xc9);a.w(0x41);a.branch(0xf0,'vertical_art');a.b(0xc9);a.w(0xa9);a.branch(0xd0,'tool_table')
    a.label('vertical_art');a.b(0xe6,0,0xe6,0,0xe6,0,0xe6,0)
    a.label('tool_table')
    for cell in range(4):
        a.b(0xa6,0,*L(DATA+cell,True),0x29);a.w(255);a.b(0xc9);a.w(255);a.branch(0xf0,'empty_cell'+str(cell))
        a.jsr('structure_cell'+str(cell));a.label('empty_cell'+str(cell))
    a.jmp('prepared')
    a.label('terrain');load(m.V_TOOL);a.b(0xc9);a.w(9);a.branch(0xd0,'not_tree');imm(1);a.branch(0x80,'terrain_id')
    a.label('not_tree');a.b(0xc9);a.w(10);a.branch(0xd0,'road_art');imm(0x61);a.branch(0x80,'terrain_id')
    a.label('road_art');a.jsr('road_tile')
    a.label('terrain_id');a.b(0x0a,0x0a,0x0a,0xaa)
    for source,dest in ((0,0),(2,2),(4,8),(6,10)):
        a.b(*L(0x7e2100+source,True));store(DESC+dest)
    a.label('prepared');imm(1);store(STAGE)
    a.label('done');a.b(0xab);m.restore_scratch(a);a.b(0x6b)

    for cell in range(4):
        a.label('structure_cell'+str(cell));a.b(0x0a,0x0a,0x0a,0xaa)
        offset=(cell//2)*16+(cell%2)*4
        for source,dest in ((0,0),(2,2),(4,8),(6,10)):
            a.b(*L(0x7e3100+source,True));store(DESC+offset+dest)
        a.b(0x60)
    # Index helper: DP00/02 cell, current town. Returns semantic A and X.
    a.label('tilemap_cell');a.b(0xa5,0,0x29);a.w(15);a.b(0x0a,0x0a,0x85,4,0xa5,2,0x29);a.w(15)
    for _ in range(7):a.b(0x0a)
    a.b(0x18,0x65,4,0x85,4,0xa5,0,0x29);a.w(16)
    for _ in range(7):a.b(0x0a)
    a.b(0x18,0x65,4,0x85,4,0xa5,2,0x29);a.w(16)
    for _ in range(8):a.b(0x0a)
    a.b(0x18,0x65,4,0xaa,0x60)
    a.label('cursor_cell');load(m.V_CURX);a.b(0x85,0);load(m.V_CURY);a.b(0x85,2)
    a.label('cell');a.b(0xa5,2,0x29);a.w(15);a.b(0x0a,0x0a,0x0a,0x0a,0x85,4)
    a.b(0xa5,0,0x29);a.w(15);a.b(0x18,0x65,4,0x85,4)
    a.b(0xa5,0,0x29);a.w(16);a.b(0x0a,0x0a,0x0a,0x0a,0x18,0x65,4,0x85,4)
    a.b(0xa5,2,0x29);a.w(16);a.b(0x0a,0x0a,0x0a,0x0a,0x0a,0x18,0x65,4,0x85,4)
    load(0x7f7bf9)
    for _ in range(10):a.b(0x0a)
    a.b(0x18,0x65,4,0xaa,*L(0x7f2000,True),0x29);a.w(255);far(0x1ffad0);a.b(0x60)
    a.label('validate');imm(3);store(REASON);load(m.V_TOOL);far(0x1fe000);longbranch(0x90,'locked')
    a.jsr('cursor_cell');a.b(0x85,6);load(m.V_TOOL);a.b(0xc9);a.w(2);a.branch(0xd0,'not_delete');a.jmp('delete_valid')
    a.label('not_delete');a.b(0xc9);a.w(8);a.branch(0xd0,'not_bridge');a.jmp('bridge_valid')
    a.label('not_bridge');a.b(0xc9);a.w(3);a.branch(0x90,'one_cell');a.b(0xc9);a.w(8);a.branch(0xb0,'one_cell')
    imm(10);store(REASON)
    for dp in (0,2):
        a.b(0xa5,dp,0xc9);a.w(31);longbranch(0xb0,'invalid')
    for n,(dx,dy) in enumerate(((0,0),(1,0),(1,1),(0,1))):
        if n==1:a.b(0xe6,0)
        if n==2:a.b(0xe6,2)
        if n==3:a.b(0xc6,0)
        a.jsr('cell');a.b(0xc9);a.w(8);longbranch(0xd0,'cell_blocked')
    a.jmp('capacity')
    a.label('one_cell');a.b(0xa5,6,0xc9);a.w(8);longbranch(0xd0,'cell_blocked')
    load(m.V_TOOL);a.b(0xc9);a.w(9);a.branch(0x90,'house_capacity')
    a.b(*L(0x7fd000,True),0x29);a.w(255);a.b(0xc9);a.w(8);longbranch(0xd0,'invalid');a.jmp('valid')
    a.label('house_capacity');a.b(0xc9);a.w(1);a.branch(0xf0,'capacity');a.jmp('valid')
    a.label('capacity');load(0x7f7bf9)
    for _ in range(9):a.b(0x0a)
    a.b(0xaa,0x18,0x69);a.w(512);a.b(0x85,8)
    a.label('slot_scan');a.b(*L(0x7f6be9,True),0x29);a.w(0x80);longbranch(0xf0,'valid')
    a.b(0xe8,0xe8,0xe8,0xe8,0xe4,8);a.branch(0x90,'slot_scan');imm(15);store(REASON);a.jmp('invalid')
    a.label('bridge_valid');imm(9);store(REASON);a.b(0xa5,6)
    for tile in (0xe1,0xe2):
        a.b(0xc9);a.w(tile);longbranch(0xf0,'existing_bridge')
    for tile,label in ((0x3a,'horizontal'),(0xa2,'horizontal'),(0x41,'vertical'),(0xa9,'vertical')):
        a.b(0xc9);a.w(tile);a.branch(0xf0,label)
    a.jmp('invalid')
    for label,dp,flag in (('horizontal',2,0x80),('vertical',0,0x100)):
        a.label(label);imm(16);store(REASON);a.b(0xa5,dp,0x29);a.w(3);a.b(0xc9);a.w(2);longbranch(0xd0,'invalid');imm(flag);a.b(0x85,8)
        if label=='horizontal':a.branch(0x80,'bridge_bits')
    a.label('bridge_bits');a.b(0xa5,2,0x4a,0x4a,0x0a,0x0a,0x0a,0x0a,0x85,4,0xa5,0,0x4a,0x4a,0x0a,0x18,0x65,4,0x85,4)
    imm(17);store(REASON);load(0x7f7bf9)
    for _ in range(7):a.b(0x0a)
    a.b(0x18,0x65,4,0xaa,*L(0x7f6800,True),0x25,8);longbranch(0xd0,'invalid');a.jmp('capacity')
    a.label('existing_bridge');imm(17);a.jmp('store_reason')
    a.label('delete_valid');a.b(0xa5,6);far(0x1fc700);store(REASON);a.b(0xa5,6,0xc9);a.w(0xd0);a.branch(0x90,'delete_obstacle');a.b(0xc9);a.w(0xdb);longbranch(0x90,'valid')
    a.label('delete_obstacle');a.b(0xa5,6);far(0x1f9b00);longbranch(0xb0,'valid')
    load(0x7f7bf9)
    for _ in range(9):a.b(0x0a)
    a.b(0xaa,0x18,0x69);a.w(512);a.b(0x85,8)
    a.label('delete_scan');a.b(*L(0x7f6be9,True),0x29);a.w(0x80);a.branch(0xf0,'delete_next')
    a.b(*L(0x7f6be9,True),0x29);a.w(15);a.b(0xc9);a.w(1);a.branch(0xf0,'delete_next');a.b(0xc9);a.w(6);a.branch(0xb0,'delete_next')
    a.b(0xc9);a.w(2);a.branch(0x90,'delete_small');imm(2);a.branch(0x80,'delete_size')
    a.label('delete_small');imm(1)
    a.label('delete_size');a.b(0x85,0x0a)
    for source,cur,label in ((0x7f6be7,m.V_CURX,'dx'),(0x7f6be8,m.V_CURY,'dy')):
        a.b(*L(source,True),0x29);a.w(255);a.b(0x85,4);load(cur);a.b(0x38,0xe5,4,0xc5,0x0a);a.branch(0xb0,'delete_next')
    a.b(*L(0x7f6be7,True),0x29);a.w(255);store(ORIGIN_X);a.b(*L(0x7f6be8,True),0x29);a.w(255);store(ORIGIN_Y);a.b(0xa5,0x0a);store(ORIGIN_SIZE);a.jmp('valid')
    a.label('delete_next');a.b(0xe8,0xe8,0xe8,0xe8,0xe4,8);a.branch(0x90,'delete_scan')
    a.branch(0x80,'invalid')
    a.label('cell_blocked');far(0x1fc700);a.branch(0x80,'store_reason')
    a.label('locked');imm(6)
    a.label('store_reason');store(REASON)
    a.label('invalid');imm(0);a.b(0x60)
    a.label('valid');imm(0);store(REASON);imm(1);a.b(0x60)

    a.label('road_tile');load(m.V_CURX);a.b(0x85,0);load(m.V_CURY);a.b(0x85,2);imm(0);a.b(0x85,6)
    for n,(dp,op,undo,bit) in enumerate(((2,0xc6,0xe6,1),(0,0xe6,0xc6,2),(2,0xe6,0xc6,4),(0,0xc6,0xe6,8))):
        a.b(op,dp);a.jsr('road_neighbor');a.b(undo,dp);a.branch(0x90,'no_neighbor'+str(n));a.b(0xa5,6,0x09);a.w(bit);a.b(0x85,6);a.label('no_neighbor'+str(n))
    a.b(0xa6,6,0xbf);pos=len(a.buf);a.w(0);a.fix.append(('abs16',pos,'road_tiles'));a.b(0x1f,0x29);a.w(255);a.b(0x60)
    a.label('road_neighbor')
    for dp in (0,2):a.b(0xa5,dp,0xc9);a.w(32);a.branch(0xb0,'neighbor_no')
    a.jsr('cell');a.b(0xc9);a.w(0xd0);a.branch(0x90,'neighbor_destination');a.b(0xc9);a.w(0xdb);a.branch(0x90,'neighbor_yes')
    a.label('neighbor_destination')
    for tile in (0xc2,0xc3,0xca,0xcb,0xe0):a.b(0xc9);a.w(tile);a.branch(0xf0,'neighbor_yes')
    # Bridge axis relative to this neighbor's changed coordinate.
    a.b(0xc9);a.w(0xe1);a.branch(0xd0,'neighbor_h');load(m.V_CURX);a.b(0xc5,0);a.branch(0xf0,'neighbor_yes');a.branch(0x80,'neighbor_no')
    a.label('neighbor_h');a.b(0xc9);a.w(0xe2);a.branch(0xd0,'neighbor_no');load(m.V_CURY);a.b(0xc5,2);a.branch(0xf0,'neighbor_yes')
    a.label('neighbor_no');a.b(0x18,0x60)
    a.label('neighbor_yes');a.b(0x38,0x60)
    from roads import TILES
    a.label('road_tiles');a.b(*TILES)

    a.label('full_scan');a.b(0x64,2,0x64,4,0xa2);a.w(0)
    a.label('scan_oam');a.b(0x8a,0xcf);a.long(0x7e0098);longbranch(0xb0,'scanned')
    a.b(*L(0x7e0383,True),0x29);a.w(255);a.b(0x85,6,0xda,0x4a,0x29);a.w(7);a.b(0x0a,0xaa,0xbf);pos=len(a.buf);a.w(0);a.fix.append(('abs16',pos,'bits'));a.b(0x1f,0x05,2,0x85,2,0xfa)
    a.b(0xa5,6,0x29);a.w(1);longbranch(0xf0,'scan_next');a.b(*L(0x7e0382,True),0x29);a.w(255);a.b(0x85,6,0xda)
    a.b(0xa5,6,0x0a,0xaa,*L(MASKS,True),0x05,4,0x85,4,0xfa)

    a.label('scan_next');a.b(0xe8,0xe8,0xe8,0xe8);a.jmp('scan_oam')
    # Keep a still-free pending allocation through its four backup rows.
    # Rechoosing the first free palette every frame can starve that backup
    # when a monster animation alternately uses another, preferred palette.
    a.label('scanned');far(0x1ff740);a.branch(0xb0,'allocation_return')
    a.label('choose_block');a.b(0xbf);pos=len(a.buf);a.w(0);a.fix.append(('abs16',pos,'candidates'));a.b(0x1f,0x85,6,0xda,0x0a,0xaa,0xbf);pos=len(a.buf);a.w(0);a.fix.append(('abs16',pos,'bits'));a.b(0x1f,0x25,4,0x85,8,0xfa,0xa5,8);a.branch(0xf0,'block_chosen');a.b(0xe8,0xe8,0xe0);a.w(32);a.branch(0x90,'choose_block');a.jmp('allocation_failed')
    a.label('block_chosen');a.b(0xa5,6,0x0a,0xaa,0xbf);pos=len(a.buf);a.w(0);a.fix.append(('abs16',pos,'bits'));a.b(0x1f);store(STATE+0x76);a.b(0xa5,6,0x29);a.w(3);a.b(0x0a,0x0a,0x85,8,0xa5,6,0x29);a.w(12)
    for _ in range(4):a.b(0x0a)
    a.b(0x05,8,0x09);a.w(0x100);store(STATE+0x72)
    a.b(0xa2);a.w(0)
    a.label('choose_palette');a.b(0xbf);pos=len(a.buf);a.w(0);a.fix.append(('abs16',pos,'palettes'));a.b(0x1f,0x85,6,0xda,0x0a,0xaa,0xbf);pos=len(a.buf);a.w(0);a.fix.append(('abs16',pos,'bits'));a.b(0x1f,0x25,2,0x85,8,0xfa,0xa5,8);a.branch(0xf0,'palette_chosen');a.b(0xe8,0xe8,0xe0);a.w(14);a.branch(0x90,'choose_palette');a.jmp('allocation_failed')
    a.label('palette_chosen');a.b(0xa5,6);store(STATE+0x74)
    imm(1);store(STATE+0x7a);a.label('allocation_return');a.b(0x60)
    a.label('allocation_failed');imm(0);store(STATE+0x7a);a.b(0x60)
    a.label('prepare_oam')
    # Position comes only from the planner cursor and its camera.
    for cur,cam,dp in ((ORIGIN_X,0x7e0022,0),(ORIGIN_Y,0x7e0024,2)):
        load(cur);a.b(0x0a,0x0a,0x0a,0x0a,0x38,0xef);a.long(cam);a.b(0x85,dp)
    # Compose four preview records followed by the original native OAM records.
    load(PAL);a.b(0x0a,0x09);a.w(0x31);a.b(0x85,4)
    imm(0xaa);a.b(0x85,6)
    for n,(dx,dy,tile) in enumerate(((0,0,0),(16,0,2),(0,16,32),(16,16,34))):
        a.b(0xa5,0,0x18,0x69);a.w(dx);a.b(0x85,8,0xe2,0x20,*S(OAM+n*4),0xc2,0x20)
        a.b(0xa5,8,0x29);a.w(256);a.branch(0xf0,'xlow'+str(n));a.b(0xa5,6,0x09);a.w(1<<(n*2));a.b(0x85,6);a.label('xlow'+str(n))
        if n:
            load(SIZE);a.b(0xc9);a.w(2);a.branch(0xf0,'show_part'+str(n));imm(0xf0);a.branch(0x80,'part_y'+str(n));a.label('show_part'+str(n))
        a.b(0xa5,2,0x18,0x69);a.w(dy)
        if n:a.label('part_y'+str(n))
        a.b(0xe2,0x20,*S(OAM+n*4+1),0xc2,0x20);load(BLOCK);a.b(0x18,0x69);a.w(tile);a.b(0xe2,0x20,*S(OAM+n*4+2),0xa5,4,*S(OAM+n*4+3),0xc2,0x20)
    a.b(0xe2,0x20,0xa5,6,*S(OAM+512),0xc2,0x20)
    load(VALID);a.branch(0xf0,'red_tint');a.b(0xa2);a.w(0);a.branch(0x80,'copy_tint')
    a.label('red_tint');a.b(0xa2);a.w(32)
    a.label('copy_tint');a.b(0xa0);a.w(0)
    a.label('copy_tint_word');a.b(0xbf);pos=len(a.buf);a.w(0);a.fix.append(('abs16',pos,'tints'));a.b(0x1f,0xda,0xbb,*S(TINT,True),0xfa,0xe8,0xe8,0xc8,0xc8,0xc0);a.w(32);a.branch(0x90,'copy_tint_word');a.b(0x60)
    a.label('tints')
    for red in (False,True):
        for i in range(16):
            v=0 if i==0 else min(31,3+i*2)
            r,g,b=(v,v//6,v//6) if red else (v//6,v,v//6)
            a.w(r|(g<<5)|(b<<10))
    a.label('bits')
    for i in range(16):a.w(1<<i)
    a.label('candidates')
    for i in (12,13,14,15,8,9,10,11,4,5,6,7,0,1,2,3):a.w(i)
    a.label('palettes')
    for i in (3,4,5,6,2,1,0):a.w(i)
    a.label('transform');imm(0);a.b(0x85,0)
    a.label('transform_tile');a.b(0xa5,0,0x0a,0xaa,*L(DESC,True),0x85,2,0xa5,0)
    for _ in range(5):a.b(0x0a)
    a.b(0x85,4);imm(0);a.b(0x85,6)
    a.label('transform_row');a.b(0xa5,6,0x85,8,0xa5,2,0x29);a.w(0x8000);a.branch(0xf0,'row_unflipped');imm(7);a.b(0x38,0xe5,6,0x85,8)
    a.label('row_unflipped');a.b(0xa5,8,0x0a,0x18,0x65,4,0x85,8)
    # Edge mask in destination orientation. A full bright border identifies fit.
    imm(0);a.b(0x85,0x0a,0xa5,0,0x29);a.w(3);a.branch(0xd0,'not_left');imm(0x80);a.b(0x85,0x0a)
    a.label('not_left');load(SIZE);a.b(0x0a,0x3a,0x85,0x0c,0xa5,0,0x29);a.w(3);a.b(0xc5,0x0c);a.branch(0xd0,'not_right');a.b(0xe6,0x0a)
    a.label('not_right');a.b(0xa5,0,0x4a,0x4a);a.branch(0xd0,'not_top');a.b(0xa5,6);a.branch(0xd0,'not_top');imm(255);a.b(0x85,0x0a)
    a.label('not_top');a.b(0xa5,0,0x4a,0x4a,0xc5,0x0c);a.branch(0xd0,'not_bottom');a.b(0xa5,6,0xc9);a.w(7);a.branch(0xd0,'not_bottom');imm(255);a.b(0x85,0x0a)
    a.label('not_bottom')
    for plane,offset in enumerate((0,1,16,17)):
        a.b(0xa6,8,*L(RAW+offset,True),0x29);a.w(255);a.b(0x85,0x0e,0xa5,2,0x29);a.w(0x4000);a.branch(0xf0,'plane_normal'+str(plane))
        a.b(0xa6,0x0e,*L(DATA+100,True),0x29);a.w(255);a.b(0x85,0x0e)
        a.label('plane_normal'+str(plane));a.b(0xa5,6,0x0a,0x18,0x65,4,0xaa,0xa5,0x0e,0x05,0x0a,0xe2,0x20,*S(IMAGE+offset,True),0xc2,0x20)
    a.b(0xe6,6,0xa5,6,0xc9);a.w(8);a.branch(0xb0,'rows_done');a.jmp('transform_row')
    a.label('rows_done');a.b(0xe6,0,0xa5,0,0xc9);a.w(16);a.branch(0xb0,'transform_done');a.jmp('transform_tile')
    a.label('transform_done');a.b(0x60)
    a.label('finalize');m.save_scratch(a)
    imm(0);store(STATE+0x7e)
    load(MAGIC);a.b(0xc9);a.w(0x5052);longbranch(0xd0,'finalize_done')
    load(0x7e0098);a.b(0xc9);a.w(497);longbranch(0xb0,'finalize_done')
    load(OWNED);a.branch(0xd0,'check_resources');a.jsr('full_scan')
    load(STATE+0x7a);longbranch(0xf0,'finalize_done')
    load(STATE+0x72);a.b(0xcf);a.long(BLOCK);a.branch(0xd0,'new_allocation')
    load(STATE+0x74);a.b(0xcf);a.long(PAL);a.branch(0xf0,'same_allocation')
    a.label('new_allocation');imm(0);store(STATE+0x7c)
    a.label('same_allocation');load(STATE+0x72);store(BLOCK);load(STATE+0x74);store(PAL)
    a.label('check_resources');load(PAL);a.b(0x0a,0x85,2);load(STATE+0x76);a.b(0x85,4,0xa2);a.w(0)
    a.label('check_oam');a.b(0x8a,0xcf);a.long(0x7e0098);a.branch(0xb0,'finalize_valid')
    a.b(*L(0x7e0383,True),0x29);a.w(14);a.b(0xc5,2);longbranch(0xf0,'finalize_done')
    a.b(*L(0x7e0383,True),0x29);a.w(1);a.branch(0xf0,'check_next')
    a.b(*L(0x7e0382,True),0x29);a.w(255);a.b(0xda,0x0a,0xaa,*L(MASKS,True),0x25,4,0x85,6,0xfa,0xa5,6);longbranch(0xd0,'finalize_done')
    a.label('check_next');a.b(0xe8,0xe8,0xe8,0xe8);a.branch(0x80,'check_oam')
    a.label('finalize_valid');a.jsr('prepare_oam');imm(1);store(STATE+0x7e)
    a.label('finalize_done');m.restore_scratch(a);a.b(0x6b)
    global FINALIZE
    FINALIZE=0x1f0000|a.labels['finalize']
    result=a.resolve();assert a.here()<=0x8f00,len(result)
    return result

def make_dma(m):
    """Shared VBlank DMA leaves. DB=0, DP=0, M/X=16 at entry/return."""
    a=m.Asm(DMA&65535);L=m.lda_long;S=m.sta_long
    def imm(v):a.b(0xa9);a.w(v)
    def call(label):a.jsr(label)
    # DP00 VRAM word address,02 SRAM low address,04 bytes,06 DMA mode/B-bus.
    a.label('transfer');a.b(0xe2,0x20,0xa9,0x80,0x8d,0x15,0x21,0xc2,0x20,0xa5,0,0x8d,0x16,0x21)
    a.b(0xa5,6,0x8d,0x00,0x43,0xa5,2,0x8d,0x02,0x43,0xa5,4,0x8d,0x05,0x43)
    a.b(0xe2,0x20,0xa9,0x70,0x8d,0x04,0x43,0xa5,6,0x29,0x80)
    a.branch(0xf0,'write_transfer');a.b(0xad,0x3a,0x21)
    a.label('write_transfer');a.b(0xa9,1,0x8d,0x0b,0x42,0xc2,0x20,0x60)
    # Entry as RTL wrapper; selected native OBJ block is a4x4 tile rectangle.
    a.label('block_dma');a.b(*L(BLOCK),0x0a,0x0a,0x0a,0x0a,0x18,0x69);a.w(0x2000);a.b(0x85,0,0xa5,0x0c,0x85,2,0xa5,6,0x8d,0,0x43)
    a.b(0xe2,0x20,0xa9,0x80,0x8d,0x15,0x21,0xa9,0x70,0x8d,4,0x43,0xc2,0x20)
    for row in range(4):
        a.b(0xa5,0,0x8d,0x16,0x21,0xa5,2,0x8d,2,0x43);imm(128);a.b(0x8d,5,0x43,0xe2,0x20,0xa5,6,0x29,0x80)
        a.branch(0xf0,'block_write'+str(row));a.b(0xad,0x3a,0x21);a.label('block_write'+str(row));a.b(0xa9,1,0x8d,0x0b,0x42,0xc2,0x20)
        if row<3:
            a.b(0xa5,0,0x18,0x69);a.w(256);a.b(0x85,0,0xa5,2,0x18,0x69);a.w(128);a.b(0x85,2)
    a.b(0x6b)
    a.label('block_one');a.b(0xa5,8)
    for _ in range(7):a.b(0x0a)
    a.b(0x18,0x65,0x0c,0x85,2,0xa5,8,0x0a,0x0a,0x0a,0x0a,0x18,0x6f);a.long(BLOCK)
    for _ in range(4):a.b(0x0a)
    a.b(0x18,0x69);a.w(0x2000);a.b(0x85,0);imm(128);a.b(0x85,4);call('transfer');a.b(0x6b)
    a.label('capture_one');a.b(0xa5,8,0x0a,0xaa,*L(DESC,True),0xc9);a.w(0xffff);a.branch(0xf0,'capture_blank')
    a.b(0x29);a.w(0x1ff)
    for _ in range(4):a.b(0x0a)
    a.b(0x85,0,0xa5,8)
    for _ in range(5):a.b(0x0a)
    a.b(0x18,0x69);a.w(RAW&65535);a.b(0x85,2)
    imm(32);a.b(0x85,4);imm(0x3981);a.b(0x85,6);call('transfer')
    a.label('capture_blank');a.b(0x6b)
    a.label('cgram_save');a.b(*L(PAL),0x0a,0x0a,0x0a,0x0a,0x18,0x69);a.w(128);a.b(0xe2,0x20,0x8d,0x21,0x21,0xc2,0x20)
    imm(0x3b80);a.b(0x8d,0,0x43);imm(COLORS&65535);a.b(0x8d,2,0x43);imm(32);a.b(0x8d,5,0x43)
    a.b(0xe2,0x20,0xa9,0x70,0x8d,4,0x43,0xa9,1,0x8d,0x0b,0x42,0xc2,0x20,0x6b)
    a.label('palette_restore');a.b(*L(PAL),0x0a,0x0a,0x0a,0x0a,0x18,0x69);a.w(128);a.b(0xe2,0x20,0x8d,0x21,0x21,0xc2,0x20)
    imm(COLORS&65535);a.b(0x8d,2,0x43)
    imm(0x2200);a.b(0x8d,0,0x43);imm(32);a.b(0x8d,5,0x43)
    a.b(0xe2,0x20,0xa9,0x70,0x8d,4,0x43,0xa9,1,0x8d,0x0b,0x42,0xc2,0x20,0x6b)
    a.label('tint_dma');a.b(*L(PAL),0x0a,0x0a,0x0a,0x0a,0x18,0x69);a.w(128);a.b(0xe2,0x20,0x8d,0x21,0x21,0xc2,0x20)
    imm(0x2200);a.b(0x8d,0,0x43);imm(TINT&65535);a.b(0x8d,2,0x43);imm(32);a.b(0x8d,5,0x43)
    a.b(0xe2,0x20,0xa9,0x70,0x8d,4,0x43,0xa9,1,0x8d,0x0b,0x42,0xc2,0x20,0x6b)
    a.label('compose_oam')
    # Slots124..127 are unused by native OAM. Rotate priority to124 while
    # preserving every native record and the order of native sprites0..123.
    imm(248);a.b(0x8d,2,0x21);imm(0x0400);a.b(0x8d,0,0x43);imm(OAM&65535);a.b(0x8d,2,0x43);imm(16);a.b(0x8d,5,0x43)
    a.b(0xe2,0x20,0xa9,0x70,0x8d,4,0x43,0xa9,1,0x8d,0x0b,0x42,0xc2,0x20)
    imm(0x10f);a.b(0x8d,2,0x21,0xe2,0x20,*L(0x7e059e),0x8d,4,0x21,*L(OAM+512),0x8d,4,0x21,0xc2,0x20)
    imm(0x80f8);a.b(0x8d,2,0x21,0x6b)
    result=a.resolve();assert a.here()<=0xc000,len(result)
    return result,{label:0x1f0000|a.labels[label] for label in ('block_dma','block_one','capture_one','cgram_save','palette_restore','compose_oam','tint_dma')}

def make_nmi(m,hooks):
    a=m.Asm(NMI&65535);L=m.lda_long;S=m.sta_long
    def imm(v):a.b(0xa9);a.w(v)
    def load(v):a.b(*L(v))
    def store(v):a.b(*S(v))
    def far(v):a.b(0x22);a.long(v)
    def longbranch(op,label):
        skip='skip'+str(len(a.buf));a.branch(op^0x20,skip);a.jmp(label);a.label(skip)
    # This displaces JSL02ADC3 immediately after the native OAM DMA.
    far(0x02adc3);a.label('after_native')
    m.nmi_stack_guard(a,lambda a:None)
    m.save_scratch(a)
    load(MAGIC);a.b(0xc9);a.w(0x5052);longbranch(0xd0,'done')
    load(0x7e0018);a.b(0x29);a.w(255);longbranch(0xd0,'hide')
    load(0x7e0019);a.b(0x29);a.w(255);a.b(0xc9);a.w(1);longbranch(0x90,'hide');a.b(0xc9);a.w(7);longbranch(0xb0,'hide')
    for addr,val in ((m.V_ACTIVE,1),(m.V_FREE,1),(0x7f9215,0),(0x7f9750,0)):
        load(addr);a.b(0xc9);a.w(val);longbranch(0xd0,'hide')
    load(STATE+0x7e);longbranch(0xf0,'hide')
    a.label('dispatch_stage');load(STAGE);a.b(0xc9);a.w(1);a.branch(0xd0,'not_capture')
    load(CAPTURE);a.b(0x85,8,0x18,0x69);a.w(4);a.b(0x85,0x0e)
    a.label('capture_loop');far(hooks['capture_one']);a.b(0xe6,8,0xa5,8,0xc5,0x0e);a.branch(0x90,'capture_loop')
    a.b(0xa5,8);store(CAPTURE);a.b(0xc9);a.w(16);longbranch(0x90,'done');imm(2);store(STAGE);a.jmp('done')
    a.label('not_capture');a.b(0xc9);a.w(3);longbranch(0x90,'done')
    load(OWNED);a.branch(0xd0,'owned_ready')
    # Backup one128-byte cache row per frame, then the selected palette.
    load(STATE+0x7c);a.b(0x85,8);imm(BACKUP&65535);a.b(0x85,0x0c);imm(0x3981);a.b(0x85,6);far(hooks['block_one'])
    load(STATE+0x7c);a.b(0x1a);store(STATE+0x7c);a.b(0xc9);a.w(4);longbranch(0x90,'done')
    far(hooks['cgram_save']);imm(1);store(OWNED);imm(0);store(STATE+0x7c);a.jmp('done')
    a.label('owned_ready');load(STAGE);a.b(0xc9);a.w(3);a.branch(0xd0,'uploaded')
    load(STATE+0x7c);a.b(0x85,8);imm(IMAGE&65535);a.b(0x85,0x0c);imm(0x1801);a.b(0x85,6);far(hooks['block_one'])
    load(STATE+0x7c);a.b(0x1a);store(STATE+0x7c);a.b(0xc9);a.w(4);longbranch(0x90,'done');imm(4);store(STAGE);imm(0);store(STATE+0x7c);a.jmp('done')
    a.label('uploaded');far(hooks['tint_dma'])
    far(hooks['compose_oam'])
    a.jmp('done')
    a.label('hide');load(OWNED);a.branch(0xf0,'done');a.jsr('restore')
    a.label('done');m.restore_scratch(a);a.b(0x6b)
    a.label('restore');imm(BACKUP&65535);a.b(0x85,0x0c);imm(0x1801);a.b(0x85,6);far(hooks['block_dma']);far(hooks['palette_restore']);imm(0);store(OWNED);store(STATE+0x7c);load(STAGE);a.b(0xc9);a.w(3);a.branch(0x90,'restore_done');imm(3);store(STAGE);a.label('restore_done');a.b(0x60)
    global NMI_LABELS
    NMI_LABELS={k:0x1f0000|v for k,v in a.labels.items()}
    result=a.resolve();assert a.here()<=0x10000,len(result)
    return result

def make_budget(m):
    """Defer a native BG1 refresh when the remaining VBlank also needs BG3.

    The native dirty flag remains pending; the native2048-byte transfer runs
    on the next frame with room. No tilemap data is discarded or synthesized.
    Entry is a JML trampoline from a native JSR, so return remains native RTS.
    """
    a=m.Asm(0x8f40);L=m.lda_long
    a.b(0x08,0xc2,0x20,0x48,0xa5,0,0x48)
    a.b(*L(0x7e02ae),0x29);a.w(255);a.branch(0xf0,'native')
    a.b(*L(0x7e00f1),0x29);a.w(255);a.branch(0xf0,'native')
    a.b(0xe2,0x20,0xaf);a.long(0x00213f);a.b(0xaf);a.long(0x002137)
    a.b(0xaf);a.long(0x00213d);a.b(0x85,0,0xaf);a.long(0x00213d);a.b(0x29,1,0x85,1,0xc2,0x20,0xa5,0,0xc9);a.w(235);a.branch(0x90,'native')
    a.b(0x68,0x85,0,0x68,0x28,0x5c);a.long(0x02ff04)
    a.label('native');a.b(0x68,0x85,0,0x68,0x28,0x5c);a.long(0x02aebb)
    result=a.resolve();assert a.here()<=0x9000
    return result


def make_retention(m):
    """Reuse a free pending block/palette; otherwise begin normal selection.

    Called within preview's saved context with DP02/04 native resource masks.
    C=1 means the current allocation is still free. C=0 returns X=0 for the
    original selection loops. Native resources and backup bytes are untouched.
    """
    a=m.Asm(0xf740);L=m.lda_long;S=m.sta_long
    a.b(*L(STATE+0x7a));a.branch(0xf0,'new')
    a.b(*L(STATE+0x76),0x24,4);a.branch(0xd0,'new')
    a.b(*L(PAL),0xc9);a.w(7);a.branch(0xb0,'new')
    a.b(0x0a,0xaa,0xbf);pos=len(a.buf);a.w(0);a.fix.append(('abs16',pos,'bits'));a.b(0x1f,0x24,2);a.branch(0xd0,'new')
    a.b(*L(BLOCK),*S(STATE+0x72),*L(PAL),*S(STATE+0x74),0x38,0x6b)
    a.label('new');a.b(0xa2);a.w(0);a.b(0x18,0x6b)
    a.label('bits')
    for bit in range(7):a.w(1<<bit)
    result=a.resolve();assert a.here()<=0xf800
    return result
