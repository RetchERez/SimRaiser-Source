"""Bounded town guard; native movement, collision and arrows remain authoritative."""
# Pixels use Manhattan distance. Timers count active SIM AI updates, not wall time.
# Sight limits acquisition; an acquired monster can be followed inside LEASH.
AWARENESS=96
LEASH=144
HOUSE_ALERT=64
REACTION=18
PURSUIT=240
RECOVER=180
SHOT_INTERVAL=64
OFFENSE_INTERVAL=96
DECISION_INTERVAL=24
PATROL_RADIUS=48
MAGIC=0x7fa910
TOWN=0x7fa912
HOME_X=0x7fa914
HOME_Y=0x7fa916
DECISION=0x7fa918
TARGET=0x7fa91a
SHOT=0x7fa91c
DELAY=0x7fa91e
CHASE=0x7fa920
REST=0x7fa922
WAY=0x7fa924
DWELL=0x7fa926
SAFETY=0x7fa928
OFFSHOT=0x7fa92a

def make_ai_code(m):
    a=m.Asm(0xa800); L=m.lda_long; S=m.sta_long
    def imm(v): a.b(0xa9); a.w(v)
    def load(v): a.b(*L(v))
    def store(v): a.b(*S(v))
    def cmp(v): a.b(0xc9); a.w(v)
    def add(bits): a.b(0xa5,0x0e,0x09); a.w(bits); a.b(0x85,0x0e)
    def absolute(label):
        a.branch(0x10,label); a.b(0x49); a.w(0xffff); a.b(0x1a); a.label(label)
    serial=0
    def jump_if(op,label):
        nonlocal serial
        serial+=1; skip='skip_'+str(serial)
        a.branch(op^0x20,skip); a.jmp(label); a.label(skip)
    def distance(x,y,base_x,base_y,prefix):
        load(x); a.b(0x38,*m.sbc_long(base_x)); absolute(prefix+'x'); a.b(0x85,0x0a)
        load(y); a.b(0x38,*m.sbc_long(base_y)); absolute(prefix+'y'); a.b(0x18,0x65,0x0a)
    m.save_scratch(a)
    imm(0); store(0x7f9f98)
    # Native town dialogue still advances world actors and contact damage.
    # Keep guarding there; the full native update wrapper restores user input.
    load(0x7e0018); a.b(0x29); a.w(255); jump_if(0xd0,'done')
    load(0x7e0019); a.b(0x29); a.w(255); cmp(1); jump_if(0x90,'done')
    cmp(7); jump_if(0xb0,'done')
    load(0x7f9215); jump_if(0xd0,'done')
    load(0x7f9750); jump_if(0xd0,'done')
    imm(0); a.b(0x85,0x0e,0x85,0xa0)
    load(MAGIC); cmp(0x4149); a.branch(0xd0,'reset')
    load(TOWN); a.b(0xcf); a.long(0x7f7bf9); a.branch(0xf0,'ready')
    a.label('reset'); imm(0); a.b(0xa2); a.w(0)
    a.label('reset_loop'); a.b(*S(MAGIC,True),0xe8,0xe8,0xe0); a.w(28); a.branch(0x90,'reset_loop')
    imm(0x4149); store(MAGIC); load(0x7f7bf9); store(TOWN)
    imm(0xffff); store(TARGET)
    a.label('ready')
    for timer,label in ((SHOT,'shot_ready'),(OFFSHOT,'offshot_ready')):
        load(timer); a.branch(0xf0,label); a.b(0x3a); store(timer); a.label(label)
    # USA health recovers only from the native construction-cycle queue. Rest
    # alone does not heal. Stop committing at quarter HP until half HP returns.
    a.jsr('health'); a.jsr('avoid'); a.b(0xa5,0x0e); a.branch(0xf0,'no_danger')
    # Escaping must not suppress an aligned defensive shot, including at low HP.
    a.b(0x22); a.long(0x1ff520); a.jmp('write')
    a.label('no_danger')
    load(DECISION); a.branch(0xf0,'decide'); a.b(0x3a); store(DECISION); a.jmp('act')
    a.label('decide'); imm(DECISION_INTERVAL-1); store(DECISION); a.jsr('home')
    imm(0xffff); a.b(0x85,4); imm(0x7fff); a.b(0x85,2)
    load(REST); jump_if(0xd0,'selected')
    # Commit to a live target for this short pursuit: rescoring moving enemies
    # must not repeatedly restart reaction or evade the pursuit budget.
    load(TARGET); cmp(0xffff); jump_if(0xd0,'act')
    a.b(0xa2); a.w(0x0a00)
    a.label('scan')
    a.b(*L(0x7e000e,True),0x29); a.w(255); cmp(0x12); jump_if(0x90,'next')
    cmp(0x16); jump_if(0xb0,'next')
    a.b(*L(0x7e0010,True),0x29); a.w(0xc000); jump_if(0xd0,'next')
    a.b(*L(0x7e000a,True),0x38,*m.sbc_long(HOME_X)); absolute('enemy_home_x'); a.b(0x85,6)
    a.b(*L(0x7e000c,True),0x38,*m.sbc_long(HOME_Y)); absolute('enemy_home_y'); a.b(0x18,0x65,6); cmp(LEASH+1); jump_if(0xb0,'next')
    a.b(*L(0x7e000a,True),0x38,*m.sbc_long(0x7e0aee)); absolute('enemy_sight_x'); a.b(0x85,6)
    a.b(*L(0x7e000c,True),0x38,*m.sbc_long(0x7e0af0)); absolute('enemy_sight_y'); a.b(0x18,0x65,6); cmp(AWARENESS+1); jump_if(0xb0,'next')
    a.b(0x85,6); a.jsr('threat_score'); a.b(0xc5,2); a.branch(0xb0,'next'); a.b(0x85,2,0x86,4)
    a.label('next'); a.b(0x8a,0x18,0x69); a.w(0x26); a.b(0xaa); cmp(0x1062); jump_if(0x90,'scan')
    a.label('selected'); load(TARGET); a.b(0xc5,4); a.branch(0xf0,'act')
    a.b(0xa5,4); store(TARGET); imm(REACTION); store(DELAY); imm(0); store(CHASE)
    a.label('act')
    distance(0x7e0aee,0x7e0af0,HOME_X,HOME_Y,'angel_home_'); cmp(LEASH+1); a.branch(0x90,'inside')
    imm(RECOVER); store(REST); imm(0xffff); store(TARGET)
    a.label('inside'); load(REST); jump_if(0xd0,'patrol')
    load(TARGET); cmp(0xffff); jump_if(0xf0,'patrol'); a.b(0xaa)
    a.b(*L(0x7e000e,True),0x29); a.w(255); cmp(0x12); jump_if(0x90,'lost')
    cmp(0x16); jump_if(0xb0,'lost')
    a.b(*L(0x7e0010,True),0x29); a.w(0xc000); jump_if(0xd0,'lost')
    a.b(*L(0x7e000a,True),0x38,*m.sbc_long(HOME_X)); absolute('chase_home_x'); a.b(0x85,6)
    a.b(*L(0x7e000c,True),0x38,*m.sbc_long(HOME_Y)); absolute('chase_home_y'); a.b(0x18,0x65,6); cmp(LEASH+1); a.branch(0x90,'chase_inside')
    imm(RECOVER); store(REST); a.jmp('lost')
    a.label('chase_inside')
    load(DELAY); a.branch(0xf0,'reacted'); a.b(0x3a); store(DELAY); jump_if(0xd0,'done')
    a.label('reacted'); load(CHASE); a.b(0x1a); store(CHASE); cmp(PURSUIT); a.branch(0x90,'aim')
    imm(RECOVER); store(REST); a.jmp('lost')
    a.label('aim')
    a.b(*L(0x7e000a,True),0x38,*m.sbc_long(0x7e0aee),0x85,6); absolute('abs_x'); a.b(0x85,0x0a)
    a.b(*L(0x7e000c,True),0x38,*m.sbc_long(0x7e0af0),0x85,8); absolute('abs_y'); a.b(0x85,0x0c)
    imm(1); store(0x7f9f98)
    a.b(0xa5,0x0a,0xc5,0x0c); a.branch(0x90,'vertical')
    a.jsr('horizontal'); a.jmp('write')
    a.label('vertical'); a.jsr('vertical_aim'); a.jmp('write')
    a.label('lost'); imm(0xffff); store(TARGET); imm(0); store(DECISION)
    a.label('patrol')
    load(HOME_X); a.b(0x85,6); load(HOME_Y); a.b(0x85,8)
    load(REST); a.branch(0xf0,'waypoint')
    distance(0x7e0aee,0x7e0af0,HOME_X,HOME_Y,'recover_'); cmp(24); a.branch(0xb0,'move_point')
    load(REST); a.b(0x3a); store(REST); a.jmp('done')
    a.label('waypoint'); load(WAY); a.b(0x29); a.w(3); a.b(0x0a,0xaa,0xbf); a.long(0) # long addressing is independent of native DBR
    waypoint_operand=len(a.buf)-3
    a.b(0x18,0x65,6,0x85,6,0xbf); a.long(0)
    waypoint_y_operand=len(a.buf)-3
    a.b(0x18,0x65,8,0x85,8)
    # Clamp patrol points to the native world instead of wrapping at the edges.
    for dp,label in ((6,'px'),(8,'py')):
        a.b(0xa5,dp); a.branch(0x10,label+'nonnegative'); imm(16)
        a.label(label+'nonnegative'); cmp(16); a.branch(0xb0,label+'min'); imm(16)
        a.label(label+'min'); cmp(496); a.branch(0x90,label+'max'); imm(495)
        a.label(label+'max'); a.b(0x85,dp)
    a.label('move_point')
    a.b(0xa5,6,0x38,*m.sbc_long(0x7e0aee),0x85,6); absolute('patrol_x'); a.b(0x85,0x0a)
    a.b(0xa5,8,0x38,*m.sbc_long(0x7e0af0),0x85,8); absolute('patrol_y'); a.b(0x85,0x0c,0x18,0x65,0x0a); cmp(8); a.branch(0xb0,'walk')
    load(DWELL); a.b(0x1a); store(DWELL); cmp(30); jump_if(0x90,'done')
    imm(0); store(DWELL); load(WAY); a.b(0x1a,0x29); a.w(3); store(WAY); a.jmp('done')
    a.label('walk'); imm(0); store(DWELL)
    a.b(0xa5,0x0a); cmp(4); a.branch(0x90,'walk_y'); a.b(0xa5,6); a.branch(0x30,'walk_left'); add(0x0100); a.branch(0x80,'walk_y')
    a.label('walk_left'); add(0x0200)
    a.label('walk_y'); a.b(0xa5,0x0c); cmp(4); a.branch(0x90,'write'); a.b(0xa5,8); a.branch(0x30,'walk_up'); add(0x0400); a.branch(0x80,'write')
    a.label('walk_up'); add(0x0800)
    a.label('write'); a.b(0xa5,0x0e,0x85,0xa0)
    a.label('done'); m.restore_scratch(a); a.b(0x6b)

    a.label('health')
    load(0x7e0287); a.b(0x29); a.w(255); a.b(0x4a,0x85,0)
    load(SAFETY); a.branch(0xf0,'health_check')
    load(0x7e0286); a.b(0x29); a.w(255); a.b(0xc5,0); a.branch(0x90,'health_wait')
    imm(0); store(SAFETY); a.b(0x60)
    a.label('health_check'); a.b(0xa5,0,0x4a,0x85,0)
    load(0x7e0286); a.b(0x29); a.w(255); a.b(0xc5,0); a.branch(0x90,'health_wait'); a.branch(0xf0,'health_wait'); a.b(0x60)
    a.label('health_wait'); imm(1); store(SAFETY)
    imm(0xffff); store(TARGET); imm(RECOVER); store(REST); a.b(0x60)

    # Local collision avoidance preempts reaction dwell and return/rest. Scan
    # only nearby live monsters; a distant threat cannot pull the guard away.
    a.label('avoid'); imm(32); a.b(0x85,2); load(SAFETY); a.branch(0xf0,'avoid_begin')
    imm(65); a.b(0x85,2)
    a.label('avoid_begin'); imm(0); a.b(0x85,0x0c,0xa2); a.w(0x0b30)
    a.label('avoid_scan')
    a.b(*L(0x7e000e,True),0x29); a.w(255); cmp(0x12); a.branch(0x90,'avoid_next'); cmp(0x16); a.branch(0xb0,'avoid_next')
    a.b(*L(0x7e0010,True),0x29); a.w(0xc002); a.branch(0xd0,'avoid_next')
    a.b(*L(0x7e000a,True),0x38,*m.sbc_long(0x7e0aee),0x85,0); absolute('avoid_dx'); a.b(0x85,0x0a)
    a.b(*L(0x7e000c,True),0x38,*m.sbc_long(0x7e0af0),0x85,4); absolute('avoid_dy'); a.b(0x18,0x65,0x0a,0xc5,2); a.branch(0xb0,'avoid_next')
    a.b(0x85,2,0xa5,0,0x85,6,0xa5,4,0x85,8); imm(1); a.b(0x85,0x0c)
    a.label('avoid_next'); a.b(0x8a,0x18,0x69); a.w(0x26); a.b(0xaa); cmp(0x1062); jump_if(0x90,'avoid_scan')
    a.b(0xa5,0x0c); a.branch(0xf0,'avoid_done')
    a.b(0xa5,6); a.branch(0xf0,'avoid_y'); a.branch(0x30,'avoid_right'); add(0x0200); a.branch(0x80,'avoid_y')
    a.label('avoid_right'); add(0x0100)
    a.label('avoid_y'); a.b(0xa5,8); a.branch(0xf0,'avoid_overlap'); a.branch(0x30,'avoid_down'); add(0x0800); a.branch(0x80,'avoid_done')
    a.label('avoid_down'); add(0x0400); a.branch(0x80,'avoid_done')
    a.label('avoid_overlap'); a.b(0xa5,0x0e); a.branch(0xd0,'avoid_done'); add(0x0a00)
    a.label('avoid_done')
    # A retreat into the world boundary would pin the guard until contact.
    # Keep an existing perpendicular escape, or turn toward the world's center.
    for pos,other,out_low,out_high,axis,perp,positive,negative,prefix in (
        (0x7e0aee,0x7e0af0,0x0200,0x0100,0x0300,0x0c00,0x0400,0x0800,'avoid_x'),
        (0x7e0af0,0x7e0aee,0x0800,0x0400,0x0c00,0x0300,0x0100,0x0200,'avoid_y')):
        load(pos); cmp(16); a.branch(0x90,prefix+'_low'); cmp(481); a.branch(0x90,prefix+'_done')
        a.b(0xa5,0x0e,0x89); a.w(out_high); a.branch(0xf0,prefix+'_done'); a.branch(0x80,prefix+'_turn')
        a.label(prefix+'_low'); a.b(0xa5,0x0e,0x89); a.w(out_low); a.branch(0xf0,prefix+'_done')
        a.label(prefix+'_turn'); a.b(0xa5,0x0e,0x29); a.w(0xffff^axis); a.b(0x85,0x0e,0x89); a.w(perp); a.branch(0xd0,prefix+'_done')
        load(other); cmp(248); a.branch(0x90,prefix+'_positive'); add(negative); a.branch(0x80,prefix+'_done')
        a.label(prefix+'_positive'); add(positive)
        a.label(prefix+'_done')
    a.b(0x60)

    # Occupied-house bounding box centers the patrol; the temple is the fallback.
    a.label('home'); load(0x7f7bfb); a.b(0xaa,*L(0x03d2e2,True),0x0a,0x0a,0x0a,0x0a,0x0a,0x0a,0x18,0x69); a.w(32); store(HOME_X)
    a.b(*L(0x03d2ee,True),0x0a,0x0a,0x0a,0x0a,0x0a,0x0a,0x18,0x69); a.w(32); store(HOME_Y)
    imm(32); a.b(0x85,0,0x85,4); imm(0); a.b(0x85,2,0x85,6,0x85,8)
    load(0x7f7bfb); a.b(0xaa,*L(0x03dc74,True),0xaa)
    a.label('home_scan'); a.jsr('occupied'); a.branch(0xf0,'home_next')
    a.b(0xe6,8,*L(0x7f0000,True),0x29); a.w(255)
    a.b(0xc5,0); a.branch(0xb0,'xmin'); a.b(0x85,0)
    a.label('xmin'); a.b(0xc5,2); a.branch(0x90,'xmax'); a.b(0x85,2)
    a.label('xmax'); a.b(*L(0x7f0001,True),0x29); a.w(255)
    a.b(0xc5,4); a.branch(0xb0,'ymin'); a.b(0x85,4)
    a.label('ymin'); a.b(0xc5,6); a.branch(0x90,'ymax'); a.b(0x85,6)
    a.label('ymax')
    a.label('home_next'); a.b(0xe8,0xe8,0xe8,0xe8,0x8a,0x29); a.w(0x1ff); cmp(0x1e7); a.branch(0xd0,'home_scan')
    # Structure bases end in $1E7 and each town owns exactly $200 bytes.
    a.b(0xa5,8); a.branch(0xf0,'home_done')
    for lo,hi,addr in ((0,2,HOME_X),(4,6,HOME_Y)):
        a.b(0xa5,lo,0x18,0x65,hi,0x0a,0x0a,0x0a,0x18,0x69); a.w(8); store(addr)
    a.label('home_done'); a.b(0x60)
    # X is a native structure address. Return A=1 only for occupied houses.
    a.label('occupied'); a.b(*L(0x7f0002,True),0x29); a.w(0x8f); cmp(0x80); a.branch(0xd0,'not_house')
    a.b(0xda,0x8a,0x38,0xe9); a.w(0x6be7); a.b(0x4a,0x4a,0xaa,*L(0x7fa600,True),0x29); a.w(255); a.b(0xfa); cmp(0); a.branch(0xd0,'not_house')
    imm(1); a.b(0x60)
    a.label('not_house'); imm(0); a.b(0x60)
    # Within awareness, prefer a monster within 64px of an occupied house.
    a.label('threat_score'); a.b(0xda,*L(0x7e000a,True),0x85,8,*L(0x7e000c,True),0x85,0x0a)
    load(0x7f7bfb); a.b(0xaa,*L(0x03dc74,True),0xaa)
    a.label('house_scan'); a.jsr('occupied'); a.branch(0xf0,'house_next')
    a.b(*L(0x7f0000,True),0x29); a.w(255); a.b(0x0a,0x0a,0x0a,0x0a,0x18,0x69); a.w(8); a.b(0x38,0xe5,8); absolute('house_dx'); a.b(0x85,0x0c)
    a.b(*L(0x7f0001,True),0x29); a.w(255); a.b(0x0a,0x0a,0x0a,0x0a,0x18,0x69); a.w(8); a.b(0x38,0xe5,0x0a); absolute('house_dy'); a.b(0x18,0x65,0x0c); cmp(HOUSE_ALERT+1); a.branch(0x90,'urgent')
    a.label('house_next'); a.b(0xe8,0xe8,0xe8,0xe8,0x8a,0x29); a.w(0x1ff); cmp(0x1e7); a.branch(0xd0,'house_scan')
    a.b(0xa5,6,0x18,0x69); a.w(128); a.b(0xfa,0x60)
    a.label('urgent'); a.b(0xa5,6,0xfa,0x60)

    a.label('horizontal')
    a.b(0xa5,0x06); a.branch(0x30,'face_left'); imm(1); a.branch(0x80,'face_horizontal')
    a.label('face_left'); imm(3)
    a.label('face_horizontal'); store(0x7f9f96)
    a.b(0xa5,0x0c,0xc9); a.w(5); a.branch(0x90,'horizontal_range')
    a.b(0xa5,0x08); a.branch(0x30,'align_up'); add(0x0400); a.branch(0x80,'horizontal_range')
    a.label('align_up'); add(0x0800)
    a.label('horizontal_range'); a.b(0xa5,0x0a,0xc9); a.w(65); a.branch(0xb0,'approach_x')
    a.b(0xc9); a.w(48); a.branch(0x90,'retreat_x'); a.branch(0x80,'horizontal_fire')
    a.label('approach_x'); a.b(0xa5,0x06); a.branch(0x30,'move_left'); add(0x0100); a.branch(0x80,'horizontal_fire')
    a.label('move_left'); add(0x0200); a.branch(0x80,'horizontal_fire')
    a.label('retreat_x'); a.b(0xa5,0x06); a.branch(0x30,'retreat_right'); add(0x0200); a.branch(0x80,'horizontal_fire')
    a.label('retreat_right'); add(0x0100)
    a.label('horizontal_fire'); a.b(0xa5,0x0c,0xc9); a.w(9); a.branch(0xb0,'horizontal_done')
    a.b(0xa5,0x0a,0xc9); a.w(129); a.branch(0xb0,'horizontal_done'); a.jsr('try_fire')
    a.label('horizontal_done'); a.b(0x60)

    a.label('vertical_aim')
    a.b(0xa5,0x08); a.branch(0x30,'face_up'); imm(2); a.branch(0x80,'face_vertical')
    a.label('face_up'); imm(0)
    a.label('face_vertical'); store(0x7f9f96)
    a.b(0xa5,0x0a,0xc9); a.w(5); a.branch(0x90,'vertical_range')
    a.b(0xa5,0x06); a.branch(0x30,'align_left'); add(0x0100); a.branch(0x80,'vertical_range')
    a.label('align_left'); add(0x0200)
    a.label('vertical_range'); a.b(0xa5,0x0c,0xc9); a.w(65); a.branch(0xb0,'approach_y')
    a.b(0xc9); a.w(48); a.branch(0x90,'retreat_y'); a.branch(0x80,'vertical_fire')
    a.label('approach_y'); a.b(0xa5,0x08); a.branch(0x30,'move_up'); add(0x0400); a.branch(0x80,'vertical_fire')
    a.label('move_up'); add(0x0800); a.branch(0x80,'vertical_fire')
    a.label('retreat_y'); a.b(0xa5,0x08); a.branch(0x30,'retreat_down'); add(0x0800); a.branch(0x80,'vertical_fire')
    a.label('retreat_down'); add(0x0400)
    a.label('vertical_fire'); a.b(0xa5,0x0a,0xc9); a.w(9); a.branch(0xb0,'vertical_done')
    a.b(0xa5,0x0c,0xc9); a.w(129); a.branch(0xb0,'vertical_done'); a.jsr('try_fire')
    a.label('vertical_done'); a.b(0x60)
    # Space ordinary pursuit shots farther apart while retaining the shorter
    # shared defensive interval. Every accepted shot starts both timers.
    a.label('try_fire'); load(OFFSHOT); a.branch(0xd0,'try_fire_done')
    a.b(0x22); a.long(0x1ff5c0); a.label('try_fire_done'); a.b(0x60)
    a.label('way_x')
    for value in (PATROL_RADIUS,0,-PATROL_RADIUS,0): a.w(value & 0xffff)
    a.label('way_y')
    for value in (0,PATROL_RADIUS,0,-PATROL_RADIUS): a.w(value & 0xffff)
    a.buf[waypoint_operand:waypoint_operand+3]=(0x1f0000|a.labels['way_x']).to_bytes(3,'little')
    a.buf[waypoint_y_operand:waypoint_y_operand+3]=(0x1f0000|a.labels['way_y']).to_bytes(3,'little')
    result=a.resolve()
    assert len(result)<=0x800, f'Angel code overlaps wrapper: {len(result)}'
    return result

def make_defense_code(m):
    """Counterfire with the nearest danger vector left by avoid; share cooldown.

    Called inside the AI's saved context. A/X, facing/valid, SHOT/OFFSHOT and the
    intended synthetic controller word DP0E change. Native HP/damage stay native.
    """
    a=m.Asm(0xf520);L=m.lda_long;S=m.sta_long
    def imm(v):a.b(0xa9);a.w(v)
    def absolute(label):
        a.branch(0x10,label);a.b(0x49);a.w(0xffff);a.b(0x1a);a.label(label)
    a.b(0xa5,6);absolute('dx');a.b(0x85,0x0a,0xa5,8);absolute('dy');a.b(0xc5,0x0a);a.branch(0xb0,'vertical')
    a.b(0xc9);a.w(9);a.branch(0xb0,'align_horizontal')
    a.b(0xa5,6);a.branch(0x30,'left');imm(1);a.branch(0x80,'aimed')
    a.label('left');imm(3);a.branch(0x80,'aimed')
    a.label('vertical');a.b(0xa5,0x0a,0xc9);a.w(9);a.branch(0xb0,'align_vertical')
    a.b(0xa5,8);a.branch(0x30,'up');imm(2);a.branch(0x80,'aimed')
    a.label('up');imm(0)
    a.label('aimed');a.b(*S(0x7f9f96));imm(1);a.b(*S(0x7f9f98),0x22);a.long(0x1ff5c0)
    a.label('done');a.b(0x6b)
    # A diagonal retreat can remain unaligned forever at low HP. Keep fleeing
    # along the dominant axis while closing the cross-axis gap to a shot lane.
    # Avoid's DP02 is the nearest threat's Manhattan distance. Below24px keep
    # the full emergency escape; also preserve perpendicular boundary turns.
    a.label('align_horizontal');a.b(0xa5,2,0xc9);a.w(24);a.branch(0x90,'done')
    a.b(0xa5,0x0e,0x89);a.w(0x0300);a.branch(0xf0,'done')
    a.b(0x29);a.w(0xf3ff);a.b(0x85,0x0e,0xa2);a.w(0x0400);a.b(0xa5,8);a.branch(0x80,'align_sign')
    a.label('align_vertical');a.b(0xa5,2,0xc9);a.w(24);a.branch(0x90,'done')
    a.b(0xa5,0x0e,0x89);a.w(0x0c00);a.branch(0xf0,'done')
    a.b(0x29);a.w(0xfcff);a.b(0x85,0x0e,0xa2);a.w(0x0100);a.b(0xa5,6)
    a.label('align_sign');a.branch(0x10,'align_positive');a.b(0x8a,0x0a);a.branch(0x80,'align_write')
    a.label('align_positive');a.b(0x8a)
    a.label('align_write');a.b(0x05,0x0e,0x85,0x0e,0x6b)
    assert a.here()<=0xf5c0
    while a.here()<0xf5c0:a.b(0xff)
    # A rejected native arrow attempt must not consume the AI's long cooldown.
    a.b(*L(SHOT));a.branch(0xd0,'no_fire')
    a.b(*L(0x7e0286),0x29);a.w(255);a.branch(0xf0,'no_fire')
    a.b(*L(0x7e0b1c),0x29);a.w(255);a.branch(0xd0,'no_fire')
    imm(SHOT_INTERVAL);a.b(*S(SHOT));imm(OFFENSE_INTERVAL);a.b(*S(OFFSHOT),0xa5,0x0e,0x09);a.w(0x4000);a.b(0x85,0x0e)
    a.label('no_fire');a.b(0x6b)
    assert a.here()<=0xf600
    return a.resolve()

def make_camera_code(m):
    a=m.Asm(0xc000)
    m.save_scratch(a)
    # Modal scenes freeze. A live native picker owns its own coordinates;
    # even that path must not invoke the original Angel-follow camera.
    a.b(*m.lda_long(0x7f9215)); a.branch(0xd0,'picker')
    a.b(*m.lda_long(m.V_FREE),0xc9); a.w(1); a.branch(0xd0,'frozen')
    for v,dp in ((m.V_CURX,0),(m.V_CURY,2)):
        a.b(*m.lda_long(v),0x0a,0x0a,0x0a,0x0a,0x85,dp)
    a.branch(0x80,'position')
    a.label('picker')
    for v,dp in ((0x7e0de6,0),(0x7e0de8,2)): a.b(*m.lda_long(v),0x85,dp)
    a.label('position')
    for source,dp,mid,limit,label in ((0,0x22,128,256,'x'),(2,0x24,112,287,'y')):
        a.b(0xa5,source,0x38,0xe9); a.w(mid)
        a.branch(0x10,label+'_min'); a.b(0xa9); a.w(0)
        a.label(label+'_min'); a.b(0xc9); a.w(limit+1); a.branch(0x90,label+'_max'); a.b(0xa9); a.w(limit)
        a.label(label+'_max'); a.b(0x85,dp)
    a.label('frozen'); m.restore_scratch(a); a.b(0x6b)

    return a.resolve()

def make_focus_code(m):
    """Center a new town visit on its temple, independent of the Angel."""
    a=m.Asm(0xc200);m.save_scratch(a)
    L=m.lda_long;S=m.sta_long
    a.b(*L(0x7e0019),0x29);a.w(255);a.b(0xc9);a.w(1);a.branch(0xb0,'focus_min');a.jmp('done');a.label('focus_min');a.b(0xc9);a.w(7);a.branch(0x90,'focus_town');a.jmp('done');a.label('focus_town')
    a.b(0x3a,0x0a,0xaa)
    for source,cursor,camera,mid,limit,label in ((0x03d2e2,m.V_CURX,0x7e0022,128,256,'x'),(0x03d2ee,m.V_CURY,0x7e0024,112,287,'y')):
        a.b(*L(source,True),0x0a,0x0a,0x18,0x69);a.w(2);a.b(*S(cursor),0x0a,0x0a,0x0a,0x0a,0x38,0xe9);a.w(mid)
        a.branch(0x10,label+'_positive');a.b(0xa9);a.w(0)
        a.label(label+'_positive');a.b(0xc9);a.w(limit+1);a.branch(0x90,label+'_bounded');a.b(0xa9);a.w(limit)
        a.label(label+'_bounded');a.b(*S(camera))
    a.b(0xa9);a.w(0)
    for addr in (m.V_ACTIVE,m.V_TOOL,m.V_PENDING,m.V_FEEDBACK,m.V_TTL,m.V_HUD,m.V_LAST,0x7fa97c,0x704c0c):a.b(*S(addr))
    a.b(0xa9);a.w(0x5349);a.b(*S(m.V_INIT))
    a.label('done');m.restore_scratch(a);a.b(0x6b)
    assert a.here()<=0xc400
    return a.resolve()
