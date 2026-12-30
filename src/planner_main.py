"""Main-thread planner operations and native BG1/BG3 update paths."""
def make_main_code(m):
    a=m.Asm(0xb200)
    L=m.lda_long; S=m.sta_long
    def load(v): a.b(*L(v))
    def store(v): a.b(*S(v))
    def imm(v): a.b(0xa9); a.w(v)
    def feedback(v): imm(v); store(m.V_FEEDBACK); imm(120); store(m.V_TTL)
    def far(addr): a.b(0x22); a.long(addr)
    m.save_scratch(a)
    a.b(0x8b)
    # Native town helpers address their working state through DB=$7F.
    a.b(0xe2,0x20,0xa9,0x7f,0x48,0xab,0xc2,0x20)
    load(0x7e0019); a.b(0x29); a.w(255); a.b(0xc9); a.w(1)
    a.branch(0xb0,'map_min'); a.jmp('done')
    a.label('map_min'); a.b(0xc9); a.w(7); a.branch(0x90,'town'); a.jmp('done')
    a.label('town'); a.b(0x3a,0x85,0x0e)
    a.b(0x0a,0x0a,0x0a,0x0a,0x0a,0x0a,0x0a,0x0a,0x0a,0x85,0x0c)
    # Hide the native SP counter as well as the removed construction cost row.
    # Miracles retain the original SP accounting in their own native menus.
    imm(0x2000)
    for column in range(21,31): store(0x7fb080+column*2)
    a.b(0xe2,0x20,0xa9,1,*S(0x7e00f1),0xc2,0x20)
    load(m.V_ACTIVE); a.branch(0xd0,'active'); a.jsr('idle_hint'); a.jmp('done')
    a.label('active')
    load(m.V_TOOL); far(0x1fe000); a.branch(0xb0,'valid_tool'); imm(0); store(m.V_TOOL);store(m.V_PENDING)
    a.label('valid_tool'); far(0x1fdad0)
    # V_TTL is now a presence flag: feedback ends when its context resolves.
    load(m.V_PENDING); a.branch(0xf0,'hud')
    a.b(0x48); imm(0); store(m.V_PENDING); a.b(0x68,0xc9); a.w(255)
    a.branch(0xd0,'build'); a.jsr('grant_sp'); feedback(5); a.branch(0x80,'hud')
    a.label('build'); a.b(0x48); a.jsr('cell_index'); a.b(0x68,0xc9); a.w(1)
    a.branch(0xd0,'not_road'); a.jsr('build_road'); a.branch(0x80,'hud')
    a.label('not_road'); a.b(0xc9); a.w(2); a.branch(0xd0,'demo'); a.jsr('build_house'); a.branch(0x80,'hud')
    a.label('demo'); a.b(0xc9); a.w(3); a.branch(0xd0,'other_structure'); a.jsr('remove_cell'); a.branch(0x80,'hud')
    a.label('other_structure'); a.b(0xc9); a.w(10); a.branch(0x90,'native_structure'); far(0x1ff600); a.branch(0x80,'hud')
    a.label('native_structure'); far(0x1fe200)
    a.label('hud'); far(0x1f8000)
    load(m.V_TTL);a.branch(0xf0,'feedback_checked');far(0x1fa200)
    a.label('feedback_checked');a.jsr('draw_hud')
    a.label('done'); a.b(0xab); m.restore_scratch(a); a.b(0x6b)

    a.label('cell_index')
    load(m.V_CURY); a.b(0x29); a.w(15); a.b(0x0a,0x0a,0x0a,0x0a,0x85,0x02)
    load(m.V_CURX); a.b(0x29); a.w(15); a.b(0x18,0x65,0x02,0x85,0x02)
    load(m.V_CURX); a.b(0x29); a.w(16); a.b(0x0a,0x0a,0x0a,0x0a,0x18,0x65,0x02,0x85,0x02)
    load(m.V_CURY); a.b(0x29); a.w(16); a.b(0x0a,0x0a,0x0a,0x0a,0x0a,0x18,0x65,0x02,0x85,0x02)
    a.b(0xa5,0x0e)
    for _ in range(10): a.b(0x0a)
    a.b(0x18,0x65,0x02,0x85,0x06,0xaa)
    a.b(*L(0x7f2000,True),0x29); a.w(255);far(0x1ffad0); a.b(0x85,0x08,0x60)

    a.label('blocked')
    a.b(0xa6,0x06,0xa5,0x08);far(0x1fc700);store(m.V_FEEDBACK)
    imm(120);store(m.V_TTL);a.b(0x60)
    a.label('poor'); feedback(2); a.b(0x60)
    a.label('build_road')
    a.b(0xa5,0x08,0xc9); a.w(8); a.branch(0xf0,'road_grass'); a.jmp('blocked')
    a.label('road_grass'); a.jsr('spend10'); a.branch(0xb0,'road_paid'); a.jmp('poor')
    a.label('road_paid')
    # Persistent exact-cell road id + native walkability flag.
    a.b(0xa6,0x06,0xe2,0x20,0xa9,0xd0,*S(0x7f2000,True))
    a.b(*L(0x7f3800,True),0x09,1,*S(0x7f3800,True),0xc2,0x20)
    imm(1); far(0x1fd800); far(0x1fd000); feedback(1); a.b(0x60)

    a.label('build_house')
    a.b(0xa5,0x08,0xc9); a.w(8); a.branch(0xf0,'house_grass'); a.jmp('blocked')
    a.label('house_grass'); a.jsr('cell_pair'); a.jsr('find_house_slot'); a.branch(0xb0,'house_slot'); feedback(15); a.b(0x60)
    a.label('house_slot'); a.b(*L(0x7f6be9,True),0x29); a.w(0x80); a.branch(0xf0,'house_empty'); a.jmp('blocked')
    a.label('house_empty'); a.jsr('spend20'); a.branch(0xb0,'house_paid'); a.jmp('poor')
    a.label('house_paid'); a.jsr('cell_pair'); a.b(*S(0x7f6be7,True),0xda,0xa5,0x0e,0x0a,0xaa,*L(0x7e022e,True),0x29); a.w(255)
    a.b(0x3a,0x29); a.w(3); a.b(0x0a,0x0a,0x0a,0x0a,0x09); a.w(0x80); a.b(0xfa,*S(0x7f6be9,True))

    far(0x1fc900)
    # Native scanners mark E0 and install the normal staged house visual program.
    imm(0); far(0x1fd800)
    far(0x1fb1d0); far(0x1fb1e0); far(0x1fd000); feedback(12); a.b(0x60)

    a.label('remove_cell')
    far(0x1fe800); a.branch(0x90,'demo_road'); far(0x1fd000); a.b(0x60)
    a.jsr('cell_pair'); a.jsr('find_house_slot'); a.branch(0x90,'demo_road')
    a.b(*L(0x7f6be9,True),0x29); a.w(0x008f); a.b(0xc9); a.w(0x0080); a.branch(0xd0,'demo_road')
    a.jsr('spend10'); a.branch(0xb0,'demo_paid'); a.jmp('poor')
    a.label('demo_paid')
    # Schedule native destruction action 7, retaining flags until its cleanup runs.
    a.b(0xe2,0x20,0xa9,7,*S(0x7f6bea,True),0xc2,0x20)
    far(0x039e4d)
    # Native lightning leaves a burned-house picture after freeing the record.
    # Planner demolition clears that picture through the native terrain copier.
    imm(8); a.jsr('terrain_copy'); imm(2); far(0x1fd800); feedback(4); a.b(0x60)
    a.label('demo_road'); far(0x1f9800); a.branch(0x90,'terrain_miss'); a.b(0x60); a.label('terrain_miss'); a.jsr('cell_index'); a.b(0xa5,0x08,0xc9); a.w(0xd0); a.branch(0xb0,'demo_road_min'); a.jmp('blocked')
    a.label('demo_road_min'); a.b(0xc9); a.w(0xdb); a.branch(0x90,'demo_road_ok'); a.jmp('blocked')
    a.label('demo_road_ok'); a.jsr('spend10'); a.branch(0xb0,'demo_road_paid'); a.jmp('poor')
    a.label('demo_road_paid'); a.b(0xa6,0x06,0xe2,0x20,0xa9,8,*S(0x7f2000,True))
    a.b(*L(0x7f3800,True),0x29,0xfe,*S(0x7f3800,True),0xc2,0x20)
    imm(8); a.jsr('terrain_copy'); imm(2); far(0x1fd800); far(0x1fd000); feedback(4); a.b(0x60)

    a.label('terrain_copy')
    store(0x7f7cb5); load(m.V_CURX); store(0x7f7caf); load(m.V_CURY); store(0x7f7cb1)
    far(0x1fb1c0); a.b(0x60)

    a.label('idle_hint')
    # Ownership 3 is transient: the existing native-modal cleanup and Build
    # HUD both clear it. Use the otherwise quiet bottom-right message row.
    for n,(address,wanted) in enumerate(((m.V_FREE,1),(0x7f9215,0),(0x7f9750,0))):
        load(address);a.b(0xc9);a.w(wanted);a.branch(0xf0,'hint_owner'+str(n))
        a.jsr('clear_hud');a.b(0x60);a.label('hint_owner'+str(n))
    load(m.V_HUD);a.b(0xc9);a.w(3);a.branch(0xd0,'hint_new');a.b(0x60)
    a.label('hint_new');a.jsr('clear_hud');imm(3);store(m.V_HUD)
    for n,c in enumerate('SELECT = BUILD'):
        # ASCII '=' is a left-arrow tile in the native font. Its existing
        # two-horizontal-stroke glyph gives the shortcut a readable equals.
        imm(0x2000|(0xc6 if c=='=' else ord(c)));store(0x7fb680+(17+n)*2)
    a.b(0xe2,0x20,0xa9,1,*S(0x7e00f1),0xc2,0x20,0x60)

    a.label('clear_hud'); load(m.V_HUD);a.branch(0xf0,'clear_done');far(0x1fe9d0)
    a.label('clear_done');a.b(0x60)
    a.label('draw_hud'); far(0x1fec00); a.b(0x60)
    m.emit_common_helpers(a)
    result=a.resolve()
    assert a.here()<=0xbc00,'Planner overlaps preview DMA leaves'
    return result
