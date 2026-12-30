"""Planner interaction and read-only town feedback; no native story ownership."""
HOLD=0x7fa960
HOLD_KEY=0x7fa962
HOLD_TOWN=0x7fa964
HOLD_FRAMES=30

def make_paint(m):
 a=m.Asm(0x9460);L=m.lda_long;S=m.sta_long
 m.save_scratch(a)
 a.b(*L(m.V_ACTIVE),0xc9);a.w(1);a.branch(0xd0,'done')
 # X acknowledges only the visible unlock notice. It never places anything.
 a.b(0xa5,0x0a,0x29);a.w(m.BTN_X);a.branch(0xf0,'paint')
 # Mode/tool edges may just have cleared the action that hid this notice.
 a.b(0xa5,0x0a,0x29);a.w(m.BTN_L|m.BTN_R|m.BTN_SELECT|m.BTN_B);a.branch(0xd0,'paint')
 a.b(*L(m.V_TTL));a.branch(0xd0,'paint')
 a.b(*L(UNLOCK_TTL));a.branch(0xf0,'paint')
 a.b(0xa9);a.w(1);a.b(*S(UNLOCK_ACK))
 a.label('paint')
 a.b(*L(m.V_TOOL));a.branch(0xd0,'done')
 a.b(0xa5,8,0x29);a.w(m.BTN_A);a.branch(0xf0,'done')
 a.b(0xa5,0x0a,0x29);a.w(m.BTN_L|m.BTN_R|m.BTN_B|m.BTN_SELECT);a.branch(0xd0,'done')
 a.b(0xa5,0x0a,0x29);a.w(0x0f00);a.branch(0xf0,'done')
 a.b(0xa9);a.w(1);a.b(*S(m.V_PENDING))
 a.label('done');m.restore_scratch(a);a.b(0x6b)
 assert a.here()<=0x9800
 return a.resolve()

def make_hold(m):
 a=m.Asm(0xdad0);L=m.lda_long;S=m.sta_long
 def imm(v):a.b(0xa9);a.w(v)
 def far(v):a.b(0x22);a.long(v)
 def fail(op,label):
  x='skip'+str(len(a.buf));a.branch(op^0x20,x);a.jmp(label);a.label(x)
 m.save_scratch(a)
 a.b(*L(m.V_ACTIVE),0xc9);a.w(1);fail(0xd0,'cancel')
 a.b(*L(m.V_FREE),0xc9);a.w(1);fail(0xd0,'cancel')
 a.b(*L(m.V_TOOL),0xc9);a.w(2);fail(0xd0,'cancel')
 a.b(*L(m.V_LAST),0x29);a.w(m.BTN_A);fail(0xf0,'cancel')
 # Cursor identity includes town and native record. Re-scan so destruction
 # or an hourglass admission cannot turn a stale hold into another target.
 a.b(*L(m.V_CURY),0xeb,0x29);a.w(0xff00);a.b(0x85,0,*L(m.V_CURX),0x05,0,0x85,0)
 a.b(*L(0x7f7bf9))
 for _ in range(9):a.b(0x0a)
 a.b(0xaa,0x18,0x69);a.w(512);a.b(0x85,2)
 a.label('scan');a.b(*L(0x7f6be9,True),0x29);a.w(0x8f);a.b(0xc9);a.w(0x80);a.branch(0xd0,'next')
 a.b(*L(0x7f6be7,True),0xc5,0);a.branch(0xd0,'next')
 a.b(0xda,0x8a,0x4a,0x4a,0xaa,*L(0x7fa600,True),0x29);a.w(255);a.b(0xfa)
 # PLX sets N/Z from the record offset. Re-test A so vacancy, rather than
 # which record slot the home occupies, controls the demolition safeguard.
 a.b(0xc9);a.w(0);fail(0xd0,'cancel')
 a.jmp('occupied')
 a.label('next');a.b(0xe8,0xe8,0xe8,0xe8,0xe4,2);a.branch(0x90,'scan');a.jmp('cancel')
 a.label('occupied');a.b(*L(HOLD_TOWN),0xcf);a.long(0x7f7bf9);a.branch(0xd0,'new')
 a.b(*L(HOLD_KEY),0xc5,0);a.branch(0xd0,'new')
 a.b(*L(HOLD));a.branch(0xf0,'new');a.b(0xc9);a.w(0xffff);a.branch(0xf0,'suppress')
 a.b(0x1a);a.branch(0x80,'count')
 a.label('new')
 # A must begin with an explicit press; moving onto an occupied home
 # while holding A cannot begin an unexpected demolition.
 a.b(*L(m.V_PENDING),0xc9);a.w(3);a.branch(0xd0,'cancel')
 a.b(*L(0x7f7bf9),*S(HOLD_TOWN),0xa5,0,*S(HOLD_KEY));imm(1)
 a.label('count');a.b(*S(HOLD),0xc9);a.w(HOLD_FRAMES);a.branch(0xb0,'confirmed')
 imm(13);a.b(*S(m.V_FEEDBACK));imm(60);a.b(*S(m.V_TTL))
 a.label('suppress');imm(0);a.b(*S(m.V_PENDING));a.jmp('done')
 a.label('confirmed');imm(0xffff);a.b(*S(HOLD));imm(3);a.b(*S(m.V_PENDING));a.jmp('done')
 a.label('cancel');imm(0);a.b(*S(HOLD))
 a.label('done');m.restore_scratch(a);a.b(0x6b)
 assert a.here()<=0xe000
 return a.resolve()

UNLOCK_MAGIC=0x7fa966
UNLOCK_TOWN=0x7fa968
UNLOCK_MASK=0x7fa96a
UNLOCK_TTL=0x7fa96c
UNLOCK_TOOL=0x7fa96e
UNLOCK_PENDING=0x7fa976
UNLOCK_ACK=0x7fa978

def make_context(m):
 """Explain a refused action only while the current preview is blocked."""
 a=m.Asm(0xa200);L=m.lda_long;S=m.sta_long
 m.save_scratch(a)
 a.b(*L(m.V_TTL));a.branch(0xf0,'done')
 a.b(*L(m.V_FEEDBACK),0xc9);a.w(13);a.branch(0xf0,'hold')
 a.b(0xc9);a.w(2);a.branch(0x90,'clear')
 for value in (4,12):a.b(0xc9);a.w(value);a.branch(0xf0,'clear')
 a.b(*L(0x704c08));a.branch(0xd0,'clear')
 # If the cursor moves between blocked locations, show its current reason.
 a.b(*L(0x704c86));a.branch(0xf0,'clear');a.b(*S(m.V_FEEDBACK));a.branch(0x80,'done')
 a.label('hold');a.b(*L(HOLD));a.branch(0xf0,'clear')
 a.b(0xc9);a.w(HOLD_FRAMES);a.branch(0x90,'done')
 a.label('clear');a.b(0xa9);a.w(0);a.b(*S(m.V_FEEDBACK),*S(m.V_TTL))
 a.label('done');m.restore_scratch(a);a.b(0x6b)
 assert a.here()<=0xa500
 return a.resolve()
def make_text(m):
 a=m.Asm(0xa1a0)
 for c in 'UNLOCKED: ':a.w(0x2000|ord(c))
 return a.resolve()

def make_tool_names(m):
 from structures import TOOLS
 a=m.Asm(0x9930)
 for name in TOOLS:
  for c in name.ljust(16):a.w(0x2000|ord(c))
 assert a.here()<=0x9b00
 return a.resolve()

def make_unlock(m):
 a=m.Asm(0xbe60);L=m.lda_long;S=m.sta_long
 def imm(v):a.b(0xa9);a.w(v)
 m.save_scratch(a)
 imm(0);a.b(0x85,0,0xa2);a.w(0)
 a.label('mask');a.b(0x8a,0x22);a.long(0x1fe000);a.branch(0x90,'locked')
 a.b(0xda,0x8a,0x0a,0xaa,0xbf);p=len(a.buf);a.w(0);a.fix.append(('abs16',p,'bits'));a.b(0x1f,0x05,0,0x85,0,0xfa)
 a.label('locked');a.b(0xe8,0xe0);a.w(11);a.branch(0x90,'mask')
 a.b(*L(UNLOCK_MAGIC),0xc9);a.w(0x554e);a.branch(0xd0,'baseline')
 a.b(*L(UNLOCK_TOWN),0xcf);a.long(0x7f7bf9);a.branch(0xd0,'baseline')
 a.b(*L(UNLOCK_MASK),0x49);a.w(0xffff);a.b(0x25,0,0x85,2,0xa5,0,*S(UNLOCK_MASK))
 a.b(*L(UNLOCK_PENDING),0x05,2,*S(UNLOCK_PENDING),*L(UNLOCK_TTL));a.branch(0xd0,'tick')
 a.b(*L(UNLOCK_PENDING));a.branch(0xf0,'tick');a.b(0x85,2)
 a.b(0xa2);a.w(0)
 a.label('find');a.b(0xa5,2,0x4a,0x85,2);a.branch(0xb0,'new');a.b(0xe8);a.branch(0x80,'find')
 a.label('new');a.b(0x8a,*S(UNLOCK_TOOL),0x0a,0xaa,0xbf);p=len(a.buf);a.w(0);a.fix.append(('abs16',p,'bits'));a.b(0x1f,0x49);a.w(0xffff);a.b(0x2f);a.long(UNLOCK_PENDING);a.b(*S(UNLOCK_PENDING));imm(1);a.b(*S(UNLOCK_TTL));a.branch(0x80,'draw')
 a.label('baseline');imm(0x554e);a.b(*S(UNLOCK_MAGIC),*L(0x7f7bf9),*S(UNLOCK_TOWN),0xa5,0,*S(UNLOCK_MASK));imm(0);a.b(*S(UNLOCK_TTL),*S(UNLOCK_PENDING),*S(UNLOCK_ACK))
 a.label('tick');a.b(*L(UNLOCK_TTL));a.branch(0xf0,'done')
 a.b(*L(UNLOCK_ACK));a.branch(0xf0,'draw');imm(0);a.b(*S(UNLOCK_ACK),*S(UNLOCK_TTL));a.branch(0x80,'done')
 a.label('draw');a.b(0xa2);a.w(0)
 a.label('prefix');a.b(*L(0x1fa1a0,True),*S(0x7fb680,True),0xe8,0xe8,0xe0);a.w(20);a.branch(0x90,'prefix')
 a.b(*L(UNLOCK_TOOL))
 for _ in range(5):a.b(0x0a)
 a.b(0xaa,0xa0);a.w(0)
 a.label('name');a.b(*L(0x1f9930,True),0x99);a.w(0xb694);a.b(0xe8,0xe8,0xc8,0xc8,0xc0);a.w(32);a.branch(0x90,'name')
 imm(0x2000)
 for addr,c in zip(range(0x7fb6b4,0x7fb6c0,2),' X OK '):imm(0x2000|ord(c));a.b(*S(addr))
 a.label('done');m.restore_scratch(a);a.b(0x6b)
 a.label('bits')
 for n in range(11):a.w(1<<n)
 assert a.here()<=0xc000,hex(a.here())
 return a.resolve()

def make_action_text(m):
 a=m.Asm(0xe0b0)
 for text in ('A PLACE B BACK','A PAINT B BACK','A CLEAR B BACK'):
  for c in text.ljust(32):a.w(0x2000|ord(c))
 return a.resolve()


def make_clear_hud(m):
 a=m.Asm(0xe9d0);L=m.lda_long;S=m.sta_long
 m.save_scratch(a);a.b(0xa9);a.w(0);a.b(*S(m.V_HUD))
 a.b(0xa2);a.w(0);a.b(0xa9);a.w(0x2000)
 a.label('top');a.b(*S(0x7fb0c0,True),0xe8,0xe8,0xe0);a.w(512);a.branch(0x90,'top')
 a.b(0xa2);a.w(0)
 a.label('bottom');a.b(*S(0x7fb680,True),0xe8,0xe8,0xe0);a.w(64);a.branch(0x90,'bottom')
 a.b(0xe2,0x20,0xa9,1,*S(0x7e00f1),0xc2,0x20)
 m.restore_scratch(a);a.b(0x6b)
 assert a.here()<=0xec00
 return a.resolve()
