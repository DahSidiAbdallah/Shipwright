import struct,numpy as np
from o2r import *
G_LIGHTING=0x00020000
class Mesh:
    def __init__(s): s.P=[];s.UV=[];s.C=[];s.TEX=[];s.XLU=[]
def walk(arc,name,mesh,xlu,st=None,depth=0):
    if st is None:
        st=dict(vbuf=np.zeros((64,9),np.float32),timg=None,tmem={},tiles={i:dict(tmem=0,shs=0,sht=0,uls=0,ult=0,cms=0,cmt=0) for i in range(8)},
                pal=None,scale=(1.0,1.0),geo=0,texcache={},prim=(1,1,1))
    d=arc.read(name); off=64+8
    while off+8<=len(d):
        w0,w1=struct.unpack_from('<II',d,off); off+=8; op=w0>>24
        ext=None
        if op in (0x20,0x31,0x32,0x33,0x34,0x35,0x36,0x2f,0x30):
            a,b=struct.unpack_from('<II',d,off); off+=8; ext=(a<<32)|b
        if op==0xDF: break
        elif op==0x32:  # VTX hash
            n=(w0>>12)&0xFF; v0=((w0>>1)&0x7F)-n
            vn=arc.h.get(ext)
            if vn is None: continue
            V=vtx(arc,vn); i0=w1//16; V=V[i0:i0+n]
            lit=bool(st['geo']&G_LIGHTING)
            for k,v in enumerate(V):
                col=(255,255,255) if lit else (v['r'],v['g'],v['b'])
                st['vbuf'][v0+k]=(v['x'],v['y'],v['z'],v['s'],v['t'],col[0],col[1],col[2],v['a'] if not lit else 255)
        elif op in (0x05,0x06,0x07):
            tris=[((w0>>16)&0xFF,(w0>>8)&0xFF,w0&0xFF)]
            if op!=0x05: tris.append(((w1>>16)&0xFF,(w1>>8)&0xFF,w1&0xFF))
            t0=st['tiles'][0]; tx=st['tmem'].get(t0['tmem'])
            texkey=None
            if tx: texkey=(tx[0],tx[1],t0['shs'],t0['sht'],t0['uls'],t0['ult'],t0['cms'],t0['cmt'])
            for tr in tris:
                vs=st['vbuf'][[i//2 for i in tr]]
                mesh.P.append(vs[:,:3].copy())
                sx,sy=st['scale']
                u=vs[:,3]*sx/32.0; v=vs[:,4]*sy/32.0
                f=lambda sh: (1/(1<<sh)) if sh<=10 else float(1<<(16-sh))
                u=u*f(t0['shs'])-t0['uls']/4; v=v*f(t0['sht'])-t0['ult']/4
                mesh.UV.append(np.stack([u,v],1)); cc=vs[:,5:9].copy()
                if texkey is None: cc[:,:3]*=np.array(st['prim'],np.float32)
                mesh.C.append(cc); mesh.TEX.append(texkey); mesh.XLU.append(xlu)
        elif op==0x31:
            dn=arc.h.get(ext)
            if dn and depth<12: walk(arc,dn,mesh,xlu,st,depth+1)
            if ((w0>>16)&0xFF)==1: break   # branch (no push)
        elif op==0x20: st['timg']=arc.h.get(ext)
        elif op==0xF5:
            t=(w1>>24)&7; tl=st['tiles'][t]
            tl['tmem']=w0&0x1FF; tl['cmt']=(w1>>18)&3; tl['sht']=(w1>>10)&15; tl['cms']=(w1>>8)&3; tl['shs']=w1&15
        elif op==0xF2:
            t=(w1>>24)&7; st['tiles'][t]['uls']=(w0>>12)&0xFFF; st['tiles'][t]['ult']=w0&0xFFF
        elif op in (0xF3,0xF4):
            t=(w1>>24)&7; st['tmem'][st['tiles'][t]['tmem']]=(st['timg'],st['pal'])
        elif op==0xF0: st['pal']=st['timg']
        elif op==0xFA: st['prim']=(((w1>>24)&255)/255,((w1>>16)&255)/255,((w1>>8)&255)/255)
        elif op==0xD7: st['scale']=(((w1>>16)&0xFFFF)/65536.0,(w1&0xFFFF)/65536.0)
        elif op==0xD9: st['geo']=(st['geo']&(w0&0xFFFFFF))|w1
    return mesh
def room_mesh(arc,room):
    d=arc.read(room); import re
    names=[]
    for mm in re.finditer(rb'scenes/',d):
        st=mm.start(); L=struct.unpack_from('<I',d,st-4)[0]
        if 0<L<200:
            n=d[st:st+L].decode('latin1')
            if 'DL_' in n: names.append(n)
    # Room mesh lists opa then xlu per entry; guess xlu by DL render mode later -> treat all as opa first
    m=Mesh()
    for n in dict.fromkeys(names):
        if n in arc.set: walk(arc,n,m,False)
    return m
TEXC={}
def get_tex(arc,key,hd=None):
    if key in TEXC: return TEXC[key]
    name,pal=key[0],key[1]
    try:
        P=palette(arc,pal) if pal and pal in arc.set else None
        img,typ=tex(arc,name,P)
        if hd is not None and name in hd: img=hd[name]
    except Exception as e:
        img=np.full((8,8,4),160,np.uint8)
    TEXC[key]=img; return img
