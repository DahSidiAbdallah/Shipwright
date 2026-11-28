import numpy as np,struct,zipfile,json,re,sys,os
from PIL import Image,ImageFilter
from dl import *
from mapdata import D
from pausefit import DUNG,orig_floor,floors,pause_names
ARC=Arc(os.environ.get('DAH_OOT','/mnt/user-data/uploads/_DahTest/oot.o2r'))
OW=['spot00','spot01','spot02','spot03','spot04','spot05','spot06','spot07','spot08','spot09','spot10','spot11','spot12','spot13','spot15','spot16','spot17','spot18','spot20','ganon_tou']
def room_paths(sc):
    out=[]
    for pre in ('nonmq','shared'):
        r=0
        while f'scenes/{pre}/{sc}_scene/{sc}_room_{r}' in ARC.set:
            out.append(f'scenes/{pre}/{sc}_scene/{sc}_room_{r}'); r+=1
        if out: return out
    return out
MESH={}
def mesh(path):
    if path not in MESH:
        m=room_mesh(ARC,path)
        if len(m.P):
            P=np.array(m.P,np.float32); n=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0])
            m.ny=n[:,1]/(np.linalg.norm(n,axis=1)+1e-6); m.Pa=P; m.UVa=np.array(m.UV,np.float32); m.Ca=np.array(m.C,np.float32)/255
        MESH[path]=m
    return MESH[path]
MIP={}
def mip(key,lod):
    k=(key,lod)
    if k in MIP: return MIP[k]
    if lod==0: r=(get_tex(ARC,key),1)
    else:
        t,sc=mip(key,lod-1); t=t.astype(np.float32)
        if t.shape[0]<2 or t.shape[1]<2: r=(t.astype(np.uint8),sc)
        else:
            h,w=t.shape[0]//2*2,t.shape[1]//2*2; t=t[:h,:w]
            a=t[...,3:4]/255+1e-4; pr=t[...,:3]*a
            P=(pr[0::2,0::2]+pr[1::2,0::2]+pr[0::2,1::2]+pr[1::2,1::2]); A=(a[0::2,0::2]+a[1::2,0::2]+a[0::2,1::2]+a[1::2,1::2])
            r=(np.dstack([P/A,A/4*255]).clip(0,255).astype(np.uint8),sc*2)
    MIP[k]=r; return r
CONTOUR=120.0
UNK=np.array([0.30,0.50,0.70],np.float32)
def raster(meshes,xf,W,H,S,band=None,walls=True):
    ax,b,a,c=xf; Wp,Hp=int(W*S),int(H*S)
    col=np.zeros((Hp,Wp,3),np.float32); zb=np.full((Hp,Wp),-1e9,np.float32); cov=np.zeros((Hp,Wp),np.float32)
    for m in meshes:
        if not len(m.P): continue
        P=m.Pa; cy=P[:,:,1].mean(1)
        sel=np.ones(len(P),bool)
        if band: sel&=(cy>band[0]-30)&(cy<=band[1]+30)
        sel&=m.ny>-0.25
        idx=np.nonzero(sel)[0]; idx=idx[np.argsort(cy[idx])]
        for i in idx:
            p=P[i]; X=(p[:,0]*ax+b)*S; Y=(p[:,2]*a+c)*S
            bx0=max(int(np.floor(X.min())),0); bx1=min(int(np.ceil(X.max()))+1,Wp)
            by0=max(int(np.floor(Y.min())),0); by1=min(int(np.ceil(Y.max()))+1,Hp)
            if bx0>=bx1 or by0>=by1: continue
            gx,gy=np.meshgrid(np.arange(bx0,bx1)+0.5,np.arange(by0,by1)+0.5)
            d=(Y[1]-Y[2])*(X[0]-X[2])+(X[2]-X[1])*(Y[0]-Y[2])
            if abs(d)<1e-9: continue
            l0=((Y[1]-Y[2])*(gx-X[2])+(X[2]-X[1])*(gy-Y[2]))/d
            l1=((Y[2]-Y[0])*(gx-X[2])+(X[0]-X[2])*(gy-Y[2]))/d
            l2=1-l0-l1; msk=(l0>=-1e-4)&(l1>=-1e-4)&(l2>=-1e-4)
            if not msk.any(): continue
            h=l0*p[0,1]+l1*p[1,1]+l2*p[2,1]
            zs=zb[by0:by1,bx0:bx1]; msk&=h>=zs-1
            if not msk.any(): continue
            vc=l0[...,None]*m.Ca[i,0]+l1[...,None]*m.Ca[i,1]+l2[...,None]*m.Ca[i,2]
            key=m.TEX[i]
            if key and key[0] is None:
                tc=np.ones(msk.shape+(4,),np.float32); tc[...,:3]=UNK
            elif key:
                UVt=m.UVa[i]; ta=abs((UVt[1,0]-UVt[0,0])*(UVt[2,1]-UVt[0,1])-(UVt[2,0]-UVt[0,0])*(UVt[1,1]-UVt[0,1]))/2
                lod=max(0,int(0.5*np.log2(max(ta/max(abs(d)/2,1e-6),1e-9))+0.5))
                t,sc=mip(key,lod); th,tw=t.shape[:2]
                u=(l0*UVt[0,0]+l1*UVt[1,0]+l2*UVt[2,0])/sc; v=(l0*UVt[0,1]+l1*UVt[1,1]+l2*UVt[2,1])/sc
                tc=t[np.mod(np.floor(v).astype(int),th),np.mod(np.floor(u).astype(int),tw)].astype(np.float32)/255
            else: tc=np.ones(msk.shape+(4,),np.float32)
            msk&=tc[...,3]>0.35
            rgb=tc[...,:3]*np.clip(vc[...,:3]*1.5,0,1.6)
            if m.ny[i]<0.25: rgb=rgb*0.45
            cs=col[by0:by1,bx0:bx1]; cs[msk]=np.clip(rgb[msk],0,1); zs[msk]=h[msk]; cov[by0:by1,bx0:bx1][msk]=1
    return col,zb,cov
def blur(a,r):
    if r<=0: return a
    return np.asarray(Image.fromarray((np.clip(a,0,1)*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)),np.float32)/255
def up(mask,f): return np.kron(mask.astype(np.float32),np.ones((f,f),np.float32))
rng=np.random.RandomState(3)
def finish(col,zb,cov,SS,clip=None,fallback=None,heightnorm=None):
    # height shading: higher = brighter, drops = dark edges, faint contour lines every CONTOUR units
    if heightnorm is not None and cov.any():
        lo,hi=heightnorm; hn=np.clip((zb-lo)/max(hi-lo,1),0,1); col=col*(0.62+0.55*hn[...,None])
        z=np.where(cov>0,zb,lo-500).astype(np.float32)
        gy=np.zeros_like(z); gx=np.zeros_like(z)
        gy[1:]=z[1:]-z[:-1]; gx[:,1:]=z[:,1:]-z[:,:-1]
        drop=np.clip((np.maximum(np.abs(gx),np.abs(gy))-25)/60,0,1)*(cov>0)
        drop=np.clip(blur(drop,0.8*SS)*2.5,0,1)
        col=col*(1-0.65*drop[...,None])
        band_=np.floor(z/CONTOUR); edge=np.zeros_like(z)
        edge[1:]+=band_[1:]!=band_[:-1]; edge[:,1:]+=band_[:,1:]!=band_[:,:-1]
        edge=np.clip(blur(np.clip(edge,0,1)*(cov>0),0.6*SS)*2,0,1)*(1-drop)
        col=col*(1-0.22*edge[...,None])
    # soft edge darkening (wall shadow)
    inner=blur(cov,1.2*SS); col=col*(0.55+0.45*np.clip(inner*1.6-0.3,0,1))[...,None]
    alpha=cov.copy()
    if fallback is not None:
        need=fallback*(1-blur(cov,2*SS)>0.6)
        if need.any():
            n=blur(rng.rand(*cov.shape),1.0)
            fill=np.dstack([0.55+0.2*n,0.47+0.18*n,0.36+0.15*n])
            col=np.where(need[...,None]>0,fill,col); alpha=np.maximum(alpha,need)
    if clip is not None: alpha=alpha*clip
    # outline
    dil=blur(alpha,1.4*SS); ring=np.clip(dil*2.2,0,1)*(1-alpha)
    out_rgb=col*alpha[...,None]+np.array([0.10,0.07,0.04])*ring[...,None]
    out_a=np.clip(alpha+ring*0.95,0,1)
    # drop shadow
    sh=np.roll(np.roll(blur(out_a,1.5*SS),2*SS,0),2*SS,1)*0.45
    A=out_a+sh*(1-out_a)
    rgb=out_rgb/np.maximum(A,1e-4)[...,None]
    img=np.dstack([np.clip(rgb,0,1),np.clip(A,0,1)])
    im=Image.fromarray((img*255).astype(np.uint8),'RGBA')
    return im.resize((im.width//SS,im.height//SS),Image.LANCZOS)
TMPL=bytes.fromhex('000000005845544f01000000efbeaddeefbeadde0000000001000000000000000000000000000000000000000000000000000000000000000000000000000000')
def lus_tex(im,n64type,ow,oh,bpp_orig):
    W,H=im.size; raw=im.tobytes()
    hbs=(W*4)/(ow*bpp_orig); vps=H/oh
    return TMPL+struct.pack('<IIIIffI',n64type,W,H,1,hbs,vps,len(raw))+raw
def vanilla_i4(name,w,h,ia=False):
    d=ARC.read(name)[-(w*h//2):]; a=np.frombuffer(d,np.uint8); n=np.dstack([a>>4,a&15]).reshape(h,w)
    return ((n&1) if ia else n)>0
