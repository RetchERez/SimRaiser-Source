"""Commit a validated settler arrival without changing native census rules."""
from occupancy import LIVE

ARRIVAL_ENTRY=0x218800

def make_arrival(m, food_hooks, sound_hooks):
    """X=absolute native house record; C=admitted. Preserve all other state.

    The walker owns route/identity/coordinate validation. This transaction owns
    the current town, house vacancy, native story hold, capacity and soul gates.
    No resources or occupancy change on a refused or cancelled trip.
    """
    a=m.Asm(ARRIVAL_ENTRY&65535); L=m.lda_long; S=m.sta_long
    m.save_scratch(a)
    def imm(v):a.b(0xa9);a.w(v)
    def far(v):a.b(0x22);a.long(v)
    def reject_if(op):
        label='ok_'+str(len(a.buf))
        a.branch(op^0x20,label);a.jmp('no');a.label(label)
    a.b(0x86,0) # Requested absolute record.
    a.b(*L(0x7e0018),0x29);a.w(255);reject_if(0xd0)
    a.b(*L(m.V_FREE),0xc9);a.w(1);reject_if(0xd0)
    for addr in (0x7f9215,0x7f9750):a.b(*L(addr));reject_if(0xd0)
    a.b(*L(0x7f7bf9),0xc9);a.w(6);reject_if(0xb0)
    a.b(0x1a,0x85,2,*L(0x7e0019),0x29);a.w(255);a.b(0xc5,2);reject_if(0xd0)
    a.b(*L(0x7f7bf9))
    a.b(0x0a,0x85,4,0xaa,*L(0x7f7cef,True));reject_if(0xd0)
    a.b(0xbf);a.long(0x03dc74);a.b(0x85,2,0xa5,0,0x38,0xe5,2);reject_if(0x90)
    a.b(0xc9);a.w(0x200);reject_if(0xb0)
    a.b(0x29);a.w(3);reject_if(0xd0)
    a.b(0xa6,0,*L(0x7f0002,True),0x29);a.w(0x8f);a.b(0xc9);a.w(0x80);reject_if(0xd0)
    a.b(0x8a,0x38,0xe9);a.w(0x6be7);a.b(0x4a,0x4a,0x85,0x0a,0xaa,*L(LIVE,True),0x29);a.w(255);a.b(0xc9);a.w(1);reject_if(0xd0)
    a.b(0xa6,0,*L(0x7f0002,True),0x29);a.w(0x30);a.b(0xc9);a.w(0x20);a.branch(0xd0,'tier2');imm(8);a.branch(0x80,'family')
    a.label('tier2');a.b(0xc9);a.w(0x10);a.branch(0xd0,'tier1');imm(6);a.branch(0x80,'family')
    a.label('tier1');imm(4)
    a.label('family');a.b(0x85,6);far(food_hooks['eligible']);reject_if(0x90)
    a.b(0xa5,6);far(0x219a00);reject_if(0x90)
    # A peaceful family may exceed the remaining credits. Never underflow.
    a.b(0xa6,4,*L(0x7f9efa,True),0xc5,6);a.branch(0xb0,'paid_family');imm(0);a.branch(0x80,'spent')
    a.label('paid_family');a.b(0x38,0xe5,6)
    a.label('spent');a.b(*S(0x7f9efa,True),0xa6,0x0a,0xe2,0x20,0xa9,0,*S(LIVE,True),0xc2,0x20,0xa6,0)
    # Arrival runs after the global actor pass, whose DBR can be $01.
    # Native census/road routines address the town through DBR=$7F.
    a.b(0x8b,0xe2,0x20,0xa9,0x7f,0x48,0xab,0xc2,0x20)
    far(0x1fba00);far(0x1fb1a0)
    far(sound_hooks['request']);far(0x1fcc00);a.b(0xab)
    m.restore_scratch(a);a.b(0x38,0x6b)
    a.label('no');m.restore_scratch(a);a.b(0x18,0x6b)
    assert a.here()<0x9000
    return {ARRIVAL_ENTRY:a.resolve()}
