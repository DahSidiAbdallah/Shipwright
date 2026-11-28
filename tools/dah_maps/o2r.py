import zipfile,struct,re,numpy as np
POLY=0x42F0E1EBA9EA3693; M=(1<<64)-1
T=[]
for i in range(256):
    c=i<<56
    for _ in range(8): c=((c<<1)^POLY)&M if c&(1<<63) else (c<<1)&M
    T.append(c)
def crc64(s):
    c=M
    for b in s.encode(): c=T[((c>>56)^b)&255]^((c<<8)&M)
    return c
class Arc:
    def __init__(s,path):
        s.z=zipfile.ZipFile(path); s.names=s.z.namelist(); s.set=set(s.names)
        s.h={crc64(n):n for n in s.names}
        s.cache={}
    def read(s,n):
        if n not in s.cache: s.cache[n]=s.z.read(n)
        return s.cache[n]
def vtx(arc,name):
    d=arc.read(name); cnt=struct.unpack_from('<I',d,68)[0]
    return np.frombuffer(d,dtype=np.dtype([('x','<i2'),('y','<i2'),('z','<i2'),('f','<u2'),('s','<i2'),('t','<i2'),('r','u1'),('g','u1'),('b','u1'),('a','u1')]),count=cnt,offset=72)
def tex(arc,name,pal=None):
    d=arc.read(name); typ,w,h,sz=struct.unpack_from('<4I',d,64); p=d[80:80+sz]
    a=np.frombuffer(p,np.uint8)
    if typ==1: img=a[:w*h*4].reshape(h,w,4)
    elif typ==2:
        v=np.frombuffer(p[:w*h*2],'>u2').reshape(h,w)
        img=np.dstack([((v>>11)&31)*255//31,((v>>6)&31)*255//31,((v>>1)&31)*255//31,(v&1)*255]).astype(np.uint8)
    elif typ in (3,4):
        idx=(np.dstack([a>>4,a&15]).reshape(-1) if typ==3 else a)[:w*h].reshape(h,w)
        P=pal if pal is not None else np.dstack([np.arange(256)]*3+[np.full(256,255)])[0].astype(np.uint8)
        img=P[np.minimum(idx,len(P)-1)]
    elif typ in (5,6):
        g=(np.dstack([a>>4,a&15]).reshape(-1)*17 if typ==5 else a)[:w*h].reshape(h,w)
        img=np.dstack([g,g,g,g]).astype(np.uint8)
    elif typ in (7,8,9):
        if typ==7:
            n=np.dstack([a>>4,a&15]).reshape(-1)[:w*h]; i=(n>>1)*255//7; al=(n&1)*255
        elif typ==8: i=(a>>4)*17; al=(a&15)*17; i=i[:w*h]; al=al[:w*h]
        else: i=a[0::2][:w*h]; al=a[1::2][:w*h]
        img=np.dstack([i,i,i,al]).reshape(h,w,4).astype(np.uint8)
    else: img=np.full((max(h,1),max(w,1),4),128,np.uint8)
    return img,typ
def palette(arc,name):
    img,t=tex(arc,name); return img.reshape(-1,4)
