"""Visible native person caravan over connected player roads.

No construction or admission writes live here. The hourglass caller offers a
vacant native house; arrival calls the supplied commit RTL, which alone owns
resource/capacity validation, occupancy and census. One caravan is in flight.
Native class-0 animation, CHR, OAM, movement and six-person allocation remain
authoritative. Native VM directions move exactly one 16px map cell.
"""

BASE = 0x705800
SESSION = 0x7FAE00
SCRIPT = 0x7FAE10
QUEUE = 0x705C00
PARENTS = 0x706400
PATH = 0x706800
TAG = 0x5354

FIELDS = dict(zip((
    'magic', 'phase', 'town', 'house', 'xy', 'flags', 'slot', 'occ',
    'root', 'target', 'current', 'remain', 'length', 'lastframe', 'next',
    'capacity', 'node', 'dir', 'ctile', 'ntile', 'head', 'tail', 'recon',
    'result', 'scriptindex', 'arrivals', 'reason',
), range(BASE, BASE + 54, 2)))


def make_settlement(m, commit_address=None):
    """Return (injected blocks, hooks).

    enqueue: X=absolute native house pointer ($6BE7+town*$200+slot*4),
      C=accepted. A/X/Y and all other flags/DP scratch are preserved.
    tick: once per game frame, before or after the native world-actor pass.
    cancel: call before native Save, Continue/new game, and scene departure.
    commit_address: RTL receives the same X; C set only if it admitted the
      house. It must recheck food/credits/capacity and may preserve registers.

    SRAM $705800-$707FFF is transient only, never an admission authority.
    WRAM $7FAE00 is a session guard. $7FAE10-$7FAE15 is a streamed native
    direction/wait script. Full paths remain in private SRAM, so native
    screen captures ($7FB800-$7FC7FF) cannot overwrite the walking program.
    Parent pointers and queue use private SRAM, independent of road-access BFS.
    """
    if commit_address is None:
        commit_address = getattr(m, 'SETTLEMENT_COMMIT', None)
    if commit_address is None:
        raise ValueError('make_settlement requires an arrival commit RTL address')
    a = m.Asm(0x8000)
    L, S = m.lda_long, m.sta_long
    serial = 0

    def imm(v): a.b(0xA9); a.w(v)
    def load(k): a.b(*L(FIELDS[k] if isinstance(k, str) else k))
    def store(k): a.b(*S(FIELDS[k] if isinstance(k, str) else k))
    def cmp(v): a.b(0xC9); a.w(v)
    def far(v): a.b(0x22); a.long(v)
    def branch(op, label):
        nonlocal serial
        serial += 1
        skip = 'far_skip_' + str(serial)
        a.branch(op ^ 0x20, skip); a.jmp(label); a.label(skip)
    def bstore(addr): a.b(0xE2, 0x20, *S(addr, True), 0xC2, 0x20)
    def xload(k): load(k); a.b(0xAA)
    def reason(n): imm(n); store('reason')
    def finish(carry=None):
        m.restore_scratch(a)
        if carry is not None: a.b(0x38 if carry else 0x18)
        a.b(0x6B)

    hooks = {'enqueue': 0x208000}
    m.save_scratch(a)
    # Preserve offered pointer while initializing private session state.
    a.b(0x8A, 0x48)
    load(SESSION); cmp(TAG); a.branch(0xF0, 'session_ready')
    imm(0); a.b(0xA2); a.w(0)
    a.label('clear_state'); a.b(*S(BASE, True), 0xE8, 0xE8, 0xE0); a.w(0x100)
    a.branch(0x90, 'clear_state')
    imm(TAG); store('magic'); store(SESSION)
    a.label('session_ready'); a.b(0x68, 0xAA)
    load('phase'); branch(0xD0, 'enqueue_no')
    a.b(0x8A); store('house')
    load(0x7E0018); a.b(0x29); a.w(255); branch(0xD0, 'enqueue_no')
    load(0x7F7BF9); cmp(6); branch(0xB0, 'enqueue_no'); store('town')
    a.b(0x1A); store('node')
    load(0x7E0019); a.b(0x29); a.w(255); a.b(0xCF); a.long(FIELDS['node']); branch(0xD0, 'enqueue_no')
    load(m.V_FREE); cmp(1); branch(0xD0, 'enqueue_no')
    for address in (0x7F9215, 0x7F9750):
        load(address); branch(0xD0, 'enqueue_no')
    # Never accept an arbitrary pointer into the native world arrays.
    load('town'); a.b(0x0A, 0xAA, 0xBF); a.long(0x03DC74); store('node')
    load('house'); a.b(0x38, 0xEF); a.long(FIELDS['node']); cmp(512); branch(0xB0, 'enqueue_no')
    a.b(0x29); a.w(3); branch(0xD0, 'enqueue_no')
    xload('house'); a.b(*L(0x7F0000, True)); store('xy')
    a.b(*L(0x7F0002, True), 0x29); a.w(0xBF); store('flags')
    a.b(0x29); a.w(0x8F); cmp(0x80); branch(0xD0, 'enqueue_no')
    load('house'); a.b(0x38, 0xE9); a.w(0x6BE7); a.b(0x4A, 0x4A); store('occ')
    a.jsr('valid_house'); branch(0x90, 'enqueue_no')
    load('xy'); a.b(0x29); a.w(255); cmp(32); branch(0xB0, 'enqueue_no'); a.b(0x85, 0)
    load('xy'); a.b(0xEB, 0x29); a.w(255); cmp(32); branch(0xB0, 'enqueue_no')
    for _ in range(5): a.b(0x0A)
    a.b(0x18, 0x65, 0); store('target')
    # The hourglass caller has just rebuilt the native temple component at
    # $7FA980. Reject disconnected homes in constant time before the more
    # expensive target-path search. The first accepted home stops that scan,
    # so at most one target BFS runs per construction cycle.
    a.jsr('reachable_house'); branch(0x90, 'enqueue_no')
    # A full native person pool must not cause one BFS per otherwise eligible
    # home. This is only a cheap availability probe; B778 still owns allocation.
    a.b(0xA2); a.w(0x0A00); a.b(0xA0); a.w(6)
    a.label('pool_probe'); a.b(*L(0x7E0010, True)); a.branch(0x30, 'pool_available')
    a.b(0x8A, 0x18, 0x69); a.w(0x26); a.b(0xAA, 0x88); a.branch(0xD0, 'pool_probe'); a.jmp('enqueue_no')
    a.label('pool_available')
    load('town'); a.b(0x0A, 0xAA, 0xBF); a.long(0x03D2E2)
    a.b(0x0A, 0x0A, 0x18, 0x69); a.w(2); a.b(0x85, 0, 0xBF); a.long(0x03D2EE)
    a.b(0x0A, 0x0A, 0x18, 0x69); a.w(2)
    for _ in range(5): a.b(0x0A)
    a.b(0x18, 0x65, 0); store('root'); store('current')
    a.jsr('build_path'); branch(0x90, 'enqueue_no')
    # Native allocator takes staging words and searches the six human slots.
    for address in (0x7F7C9D, 0x7F7C9F, 0x7F7CA1, 0x7F7CA3): load(address); a.b(0x48)
    load('root'); a.b(0x29); a.w(31)
    for _ in range(4): a.b(0x0A)
    a.b(0x18, 0x69); a.w(8); store(0x7F7C9D)
    load('root'); a.b(0x4A, 0x29); a.w(0xFFF0); a.b(0x18, 0x69); a.w(8); store(0x7F7C9F)
    imm(0); store(0x7F7CA1); store(0x7F7CA3); store('result')
    far(0x01B778); a.branch(0xB0, 'pool_failed')
    a.b(0x8A); store('slot'); imm(1); store('result')
    a.label('pool_failed')
    for address in (0x7F7CA3, 0x7F7CA1, 0x7F7C9F, 0x7F7C9D): a.b(0x68); store(address)
    load('result'); a.branch(0xF0, 'enqueue_no')
    imm(1); store('phase'); reason(0)
    load(0x7E0088); a.b(0x49); a.w(0xFFFF); store('lastframe')
    finish(True)
    a.label('enqueue_no'); finish(False)

    hooks['tick'] = 0x200000 | a.here()
    m.save_scratch(a)
    load(SESSION); cmp(TAG); branch(0xD0, 'tick_done')
    load('phase'); branch(0xF0, 'tick_done')
    load(0x7E0088); a.b(0xCF); a.long(FIELDS['lastframe']); branch(0xF0, 'tick_done'); store('lastframe')
    load(0x7E0018); a.b(0x29); a.w(255); branch(0xD0, 'scene_cancel')
    load(0x7F7BF9); a.b(0xCF); a.long(FIELDS['town']); branch(0xD0, 'scene_cancel')
    load('town'); a.b(0x1A); store('node')
    load(0x7E0019); a.b(0x29); a.w(255); a.b(0xCF); a.long(FIELDS['node']); branch(0xD0, 'scene_cancel')
    a.jsr('valid_house'); branch(0x90, 'house_cancel')
    xload('slot'); a.b(*L(0x7E0010, True), 0x29); a.w(0xC000); branch(0xD0, 'actor_cancel')
    a.b(*L(0x7E000E, True)); branch(0xD0, 'actor_cancel')
    load('phase'); cmp(1); a.branch(0xD0, 'walking')
    a.b(*L(0x7E0012, True), 0x29); a.w(0x7FFF); branch(0xF0, 'tick_done')
    cmp(1); branch(0xD0, 'actor_cancel')
    # First native state-0 update already selected genuine person graphics.
    imm(TAG); a.b(*S(0x7E0014, True)); imm(SCRIPT & 65535); a.b(*S(0x7E0016, True))
    imm(2); store('phase')
    a.label('walking')
    a.b(*L(0x7E0014, True)); cmp(TAG); branch(0xD0, 'actor_cancel')
    a.b(*L(0x7E0012, True), 0x29); a.w(0x7FFF); cmp(4); branch(0xB0, 'actor_cancel')
    load('remain'); branch(0xF0, 'at_door'); a.b(0x3A, 0x0A, 0xAA, *L(PATH, True)); store('next')
    a.b(0xAA, *L(PARENTS, True), 0x29); a.w(255); store('dir')
    load('current'); store('node'); a.jsr('valid_edge'); branch(0x90, 'route_cancel')
    # Native VM must reach the next exact cell anchor; no teleporting progress.
    load('next'); a.b(0x29); a.w(31)
    for _ in range(4): a.b(0x0A)
    a.b(0x18, 0x69); a.w(8); store('node')
    xload('slot'); a.b(*L(0x7E000A, True), 0xCF); a.long(FIELDS['node']); branch(0xD0, 'tick_done')
    load('next'); a.b(0x4A, 0x29); a.w(0xFFF0); a.b(0x18, 0x69); a.w(8); store('node')
    a.b(*L(0x7E000C, True), 0xCF); a.long(FIELDS['node']); branch(0xD0, 'tick_done')
    load('next'); store('current'); load('remain'); a.b(0x3A); store('remain'); a.branch(0xF0, 'at_door')
    a.jsr('write_segment'); xload('slot')
    imm(1); a.b(*S(0x7E0012, True)); imm(SCRIPT & 65535); a.b(*S(0x7E0016, True)); a.jmp('tick_done')
    a.label('at_door')
    load(m.V_FREE); cmp(1); branch(0xD0, 'tick_done')
    for address in (0x7F9215, 0x7F9750): load(address); branch(0xD0, 'tick_done')
    a.jsr('valid_house'); branch(0x90, 'house_cancel')
    # An edge already walked may have been removed behind this person, or
    # while a picker held the arrival. Recheck the complete original route
    # at the transaction boundary; never fill a now-disconnected house.
    a.jsr('valid_route'); branch(0x90, 'route_cancel')
    xload('house'); far(commit_address); a.branch(0x90, 'commit_rejected')
    load('arrivals'); a.b(0x1A); store('arrivals'); reason(0); a.jsr('cancel_impl'); a.jmp('tick_done')
    a.label('commit_rejected'); reason(6); a.jsr('cancel_impl'); a.jmp('tick_done')
    for label, code in (('route_cancel', 1), ('house_cancel', 2), ('scene_cancel', 3), ('actor_cancel', 4)):
        a.label(label); reason(code); a.jsr('cancel_impl'); a.jmp('tick_done')
    a.label('tick_done'); finish()

    hooks['cancel'] = 0x200000 | a.here()
    m.save_scratch(a); a.jsr('cancel_impl'); imm(0); store(SESSION); finish()
    a.label('cancel_impl')
    load(SESSION); cmp(TAG); a.branch(0xD0, 'clear_phase')
    load('phase'); a.branch(0xF0, 'clear_phase')
    load('slot'); cmp(0x0A00); a.branch(0x90, 'clear_phase'); cmp(0x0AE4); a.branch(0xB0, 'clear_phase'); a.b(0xAA)
    a.b(*L(0x7E000E, True)); a.branch(0xD0, 'clear_phase')
    load('phase'); cmp(1); a.branch(0xF0, 'release_person')
    a.b(*L(0x7E0014, True)); cmp(TAG); a.branch(0xD0, 'clear_phase')
    a.label('release_person'); imm(0x8000); a.b(*S(0x7E0010, True))
    a.label('clear_phase'); imm(0); store('phase'); a.b(0x60)

    a.label('valid_house')
    xload('house'); a.b(*L(0x7F0000, True), 0xCF); a.long(FIELDS['xy']); a.branch(0xD0, 'house_no')
    a.b(*L(0x7F0002, True), 0x29); a.w(0xBF); a.b(0xCF); a.long(FIELDS['flags']); a.branch(0xD0, 'house_no')
    a.b(*L(0x7F0003, True), 0x29); a.w(15); cmp(2); a.branch(0xB0, 'house_no')
    xload('occ'); a.b(*L(0x7FA600, True), 0x29); a.w(255); a.branch(0xF0, 'house_no')
    a.b(0x38, 0x60)
    a.label('house_no'); a.b(0x18, 0x60)

    a.label('valid_route')
    load('root'); store('node'); load('length'); store('recon')
    a.label('route_check_loop')
    load('recon'); a.branch(0xF0, 'route_check_yes')
    a.b(0x3A, 0x0A, 0xAA, *L(PATH, True)); store('next')
    a.b(0xAA, *L(PARENTS, True), 0x29); a.w(255); store('dir')
    a.jsr('valid_edge'); a.branch(0x90, 'route_check_no')
    load('next'); store('node'); load('recon'); a.b(0x3A); store('recon'); a.jmp('route_check_loop')
    a.label('route_check_yes'); a.b(0x38, 0x60)
    a.label('route_check_no'); a.b(0x18, 0x60)

    a.label('reachable_house')
    for n, delta, mask, bound in ((1, -32, 0x3E0, 0), (2, 1, 31, 31), (3, 32, 0x3E0, 0x3E0), (4, -1, 31, 0)):
        skip = 'reachable_skip_' + str(n)
        load('target'); a.b(0x29); a.w(mask); cmp(bound); a.branch(0xF0, skip)
        load('target'); a.b(0x18, 0x69); a.w(delta & 65535); store('next')
        a.b(0xAA, *L(0x7FA980, True), 0x29); a.w(255); a.branch(0xF0, skip)
        load('next'); a.jsr('tile'); cmp(0xD0); a.branch(0x90, skip); cmp(0xDB); branch(0x90, 'reachable_yes')
        a.label(skip)
    a.b(0x18, 0x60)
    a.label('reachable_yes'); a.b(0x38, 0x60)

    # Linear 32x32 cell index -> native quadrant-paged semantic byte.
    a.label('tile')
    a.b(0x48, 0x29); a.w(15); a.b(0x85, 0, 0x68, 0x48, 0x29); a.w(0x1E0)
    a.b(0x4A, 0x05, 0, 0x85, 0, 0x68, 0x48, 0x29); a.w(0x10)
    for _ in range(4): a.b(0x0A)
    a.b(0x05, 0, 0x85, 0, 0x68, 0x29); a.w(0x200); a.b(0x05, 0, 0x85, 0)
    load('town')
    for _ in range(10): a.b(0x0A)
    a.b(0x18, 0x65, 0, 0xAA, *L(0x7F2000, True), 0x29); a.w(255); a.b(0x60)

    # Edges must obey both bridge endpoints. Houses are terminal, and their
    # preceding cell must be an actual road (a temple alone is insufficient).
    a.label('valid_edge')
    load('node'); a.jsr('tile'); store('ctile'); a.jsr('walkable'); a.branch(0x90, 'edge_no')
    load('next'); a.b(0xCF); a.long(FIELDS['target']); a.branch(0xD0, 'edge_terrain')
    load('ctile'); cmp(0xD0); a.branch(0x90, 'edge_no'); cmp(0xDB); a.branch(0xB0, 'edge_no'); a.b(0x38, 0x60)
    a.label('edge_terrain'); load('next'); a.jsr('tile'); a.jsr('walkable'); a.b(0x60)
    a.label('edge_no'); a.b(0x18, 0x60)
    a.label('walkable')
    cmp(0xD0); a.branch(0x90, 'temple_tile'); cmp(0xDB); a.branch(0x90, 'walk_yes')
    cmp(0xE1); a.branch(0xD0, 'horizontal_bridge'); load('dir'); a.b(0x29); a.w(1); a.branch(0xD0, 'walk_yes'); a.branch(0x80, 'walk_no')
    a.label('horizontal_bridge'); cmp(0xE2); a.branch(0xD0, 'walk_no'); load('dir'); a.b(0x29); a.w(1); a.branch(0xF0, 'walk_yes'); a.branch(0x80, 'walk_no')
    a.label('temple_tile')
    for value in (0xC2, 0xC3, 0xCA, 0xCB): cmp(value); a.branch(0xF0, 'walk_yes')
    a.label('walk_no'); a.b(0x18, 0x60)
    a.label('walk_yes'); a.b(0x38, 0x60)

    a.label('build_path')
    imm(0); a.b(0xA2); a.w(0)
    a.label('clear_parents'); a.b(*S(PARENTS, True), 0xE8, 0xE8, 0xE0); a.w(1024); a.branch(0x90, 'clear_parents')
    load('root'); a.b(0xAA); imm(255); bstore(PARENTS)
    load('root'); store(QUEUE); imm(0); store('head'); imm(2); store('tail')
    a.label('bfs_pop')
    load('head'); a.b(0xCF); a.long(FIELDS['tail']); branch(0xB0, 'path_no')
    a.b(0xAA, *L(QUEUE, True)); store('node')
    load('head'); a.b(0x1A, 0x1A); store('head')
    load('node'); a.b(0xCF); a.long(FIELDS['target']); branch(0xF0, 'reconstruct')
    for direction, delta, mask, bound in ((1, -32, 0x3E0, 0), (2, 1, 31, 31), (3, 32, 0x3E0, 0x3E0), (4, -1, 31, 0)):
        skip = 'neighbor_skip_' + str(direction)
        load('node'); a.b(0x29); a.w(mask); cmp(bound); branch(0xF0, skip)
        load('node'); a.b(0x18, 0x69); a.w(delta & 65535); store('next')
        a.b(0xAA, *L(PARENTS, True), 0x29); a.w(255); branch(0xD0, skip)
        imm(direction); store('dir'); a.jsr('valid_edge'); branch(0x90, skip)
        xload('next'); load('dir'); bstore(PARENTS)
        xload('tail'); load('next'); a.b(*S(QUEUE, True))
        load('tail'); a.b(0x1A, 0x1A); store('tail')
        a.label(skip)
    a.jmp('bfs_pop')
    a.label('reconstruct'); imm(0); store('length'); load('target'); store('node')
    a.label('backtrack')
    load('node'); a.b(0xCF); a.long(FIELDS['root']); branch(0xF0, 'write_script')
    load('length'); cmp(1023); branch(0xB0, 'path_no'); a.b(0x0A, 0xAA); load('node'); a.b(*S(PATH, True))
    load('length'); a.b(0x1A); store('length')
    xload('node'); a.b(*L(PARENTS, True), 0x29); a.w(255); store('dir')
    for direction, delta in ((1, 32), (2, -1), (3, -32), (4, 1)):
        nxt = 'back_not_' + str(direction)
        cmp(direction); a.branch(0xD0, nxt)
        load('node'); a.b(0x18, 0x69); a.w(delta & 65535); store('node'); a.jmp('backtrack')
        a.label(nxt)
    a.jmp('path_no')
    a.label('write_script')
    load('length'); branch(0xF0, 'path_no'); store('remain'); a.jsr('write_segment')
    a.b(0x38, 0x60)
    a.label('path_no'); a.b(0x18, 0x60)
    a.label('write_segment')
    load('remain'); a.b(0x3A, 0x0A, 0xAA, *L(PATH, True), 0xAA, *L(PARENTS, True), 0x29); a.w(255)
    a.b(0x09); a.w(0x0900); store(SCRIPT)
    imm(0xFFFF); store(SCRIPT + 2); imm(0x007F); store(SCRIPT + 4); a.b(0x60)

    code = a.resolve()
    assert a.here() <= 0xD000, f'Settlement bank20 reservation overflow: {a.here():04X}'
    hooks.update(state=FIELDS.copy(), script=SCRIPT, session=SESSION,
                 native_pool=(0x0A00, 0x0ABE), commit=commit_address)
    return {0x208000: code}, hooks
