"""Decode native SNES road graphics from Mesen's actual VRAM/template dump."""
from pathlib import Path
from PIL import Image,ImageDraw
import argparse,json
p=argparse.ArgumentParser();p.add_argument('folder',type=Path);a=p.parse_args()
ram=(a.folder/'wram.bin').read_bytes();vr=(a.folder/'snesVideoRam.bin').read_bytes();cg=(a.folder/'snesCgRam.bin').read_bytes()
palette=[]
for n in range(256):
 c=int.from_bytes(cg[n*2:n*2+2],'little');palette.append(tuple(((c>>s)&31)*255//31 for s in (0,5,10)))
def tile(t,base=0):
 out=Image.new('RGB',(16,16))
 for sub in range(4):
  word=int.from_bytes(ram[0x2100+t*8+sub*2:0x2102+t*8+sub*2],'little');start=(base+(word&1023)*32)&65535;pal=(word>>10)&7
  for y in range(8):
   for x in range(8):
    xx=7-x if word&0x4000 else x;yy=7-y if word&0x8000 else y
    color=sum(((vr[(start+yy*2+off)&65535]>>(7-xx))&1)<<plane for plane,off in enumerate((0,1,16,17)))
    out.putpixel((sub%2*8+x,sub//2*8+y),palette[pal*16+color])
 return out
gallery=Image.new('RGB',(11*64,4*85),(32,32,32));draw=ImageDraw.Draw(gallery)
for row,base in enumerate((0,0x2000,0x4000,0x6000)):
 for j,t in enumerate(range(0xd0,0xdb)):
  gallery.paste(tile(t,base).resize((64,64),Image.Resampling.NEAREST),(j*64,row*85+18));draw.text((j*64,row*85),f'{base:X}:{t:X}',fill='white')
gallery.save(a.folder/'native-road-tiles.png')
ports={}
for t in range(0xd0,0xdb):
 im=tile(t)
 edges=([(x,0) for x in range(5,11)],[(15,y) for y in range(5,11)],[(x,15) for x in range(5,11)],[(0,y) for y in range(5,11)])
 ports[t]=sum(1<<i for i,edge in enumerate(edges) if sum(im.getpixel(p)[0]>im.getpixel(p)[1] for p in edge)>=3)
(a.folder/'native-road-ports.json').write_text(json.dumps(ports,indent=2))
