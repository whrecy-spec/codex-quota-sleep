"""Original Quota Sleep moon/pause mark, drawn at build time without dependencies."""
import math
import struct
import zlib

def png(n):
    def pixel(x,y):
        x=x*64/n;y=y*64/n
        if math.hypot(max(11-x,x-53,0),max(11-y,y-53,0))>10:return (0,0,0,0)
        if ((x-26)**2+(y-31)**2<=17**2 and (x-32)**2+(y-25)**2>=14**2):
            return (200,235,203,255)
        if 40<x<44 and 34<y<48 or 47<x<51 and 34<y<48:return (242,195,116,255)
        return (26,77,57,255)
    data=bytearray()
    for y in range(n):
        data.append(0)
        for x in range(n):
            samples=[pixel(x+(i+.5)/3,y+(j+.5)/3) for i in range(3) for j in range(3)]
            a=sum(v[3] for v in samples);data.extend([round(sum(v[k]*v[3] for v in samples)/a) if a else 0 for k in range(3)]+[round(a/9)])
    def chunk(k,d):return struct.pack('>I',len(d))+k+d+struct.pack('>I',zlib.crc32(k+d)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',n,n,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(data,9))+chunk(b'IEND',b'')
def icon():
    images=[(n,png(n)) for n in (16,32,48,64)]
    offset=6+16*len(images);entries=b''
    for n,d in images:
        entries+=struct.pack('<BBBBHHII',n,n,0,0,1,32,len(d),offset);offset+=len(d)
    return struct.pack('<HHH',0,1,len(images))+entries+b''.join(d for _,d in images)
