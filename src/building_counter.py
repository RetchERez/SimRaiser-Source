"""Compact right-aligned native-record counter; roads/decor use other layers."""
ENTRY=0x219800

def make_building_counter(m):
 a=m.Asm(ENTRY&65535);L=m.lda_long;S=m.sta_long
 def imm(v):a.b(0xa9);a.w(v)
 def put():a.b(*S(0x7fb100,True),0xe8,0xe8)
 m.save_scratch(a);a.b(0xd8) # Binary arithmetic, restore caller decimal flag.
 a.b(*L(0x7f7bf9),0xc9);a.w(6);a.branch(0x90,'town');imm(0);a.branch(0x80,'format')
 a.label('town')
 for _ in range(9):a.b(0x0a)
 a.b(0xaa,0x18,0x69);a.w(512);a.b(0x85,6,0xa0);a.w(0)
 a.label('scan');a.b(*L(0x7f6be9,True),0x29);a.w(0x80);a.branch(0xf0,'next');a.b(0xc8)
 a.label('next');a.b(0xe8,0xe8,0xe8,0xe8,0xe4,6);a.branch(0x90,'scan');a.b(0x98)
 a.label('format');a.b(0x85,0);imm(34);a.b(0x85,2,0xa5,0,0xc9);a.w(10);a.branch(0x90,'aligned')
 imm(32);a.b(0x85,2,0xa5,0,0xc9);a.w(100);a.branch(0x90,'aligned');imm(30);a.b(0x85,2)
 a.label('aligned');a.b(0xa6,2,0xa0);a.w(0)
 # Read bank-local text without depending on the native caller's DBR.
 a.label('label_copy')
 a.b(0xda,0xbb,0xbf);p=len(a.buf);a.w(0);a.fix.append(('abs16',p,'label_text'));a.b(0x21,0xfa);put()
 a.b(0xc8,0xc8,0xc0);a.w(20);a.branch(0x90,'label_copy')
 a.b(0xa5,0,0xc9);a.w(100);a.branch(0x90,'tens');a.b(0x38,0xe9);a.w(100);a.b(0x85,0);imm(0x2031);put()
 a.label('tens');a.b(0xa5,2,0xc9);a.w(34);a.branch(0xf0,'units');imm(0);a.b(0x85,4)
 a.label('divide_ten');a.b(0xa5,0,0xc9);a.w(10);a.branch(0x90,'write_tens');a.b(0x38,0xe9);a.w(10);a.b(0x85,0,0xe6,4);a.branch(0x80,'divide_ten')
 a.label('write_tens');a.b(0xa5,4,0x09);a.w(0x2030);put()
 a.label('units');a.b(0xa5,0,0x09);a.w(0x2030);put()
 for char in '/128':imm(0x2000|ord(char));put()
 m.restore_scratch(a);a.b(0x6b)
 a.label('label_text')
 for char in 'BUILDINGS ':a.w(0x2000|ord(char))
 assert a.here()<=0x9a00,hex(a.here())
 return a.resolve()
