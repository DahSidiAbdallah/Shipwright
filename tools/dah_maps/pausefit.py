import numpy as np,struct
from dl import *
from mapdata import D
DUNG=['ydan','ddan','bdan','Bmori1','HIDAN','MIZUsin','jyasinzou','HAKAdan','HAKAdanCH','ice_doukutu']
TEXN=None
def pause_names():
    import re
    s=open('/home/claude/shipwright/soh/src/overlays/misc/ovl_kaleido_scope/z_kaleido_scope_PAL.c').read()
    blk=s[s.index('sDungeonMapTexs[]'):]; blk=blk[:blk.index('};')]
    return re.findall(r'(g\w+PauseScreenMap\w+Tex)',blk)
def orig_floor(A,mi,f):
    names=pause_names(); i=D['sDgnMinimapTexIndexBase'][mi]+D['sFloorTexIndexOffset'][mi][f]
    out=[]
    for n in names[i:i+2]:
        d=A.read('textures/map_48x85_static/'+n)[-2040:]
        a=np.frombuffer(d,np.uint8); out.append(np.dstack([a>>4,a&15]).reshape(85,48))
    return np.hstack(out)
def floors(mi):
    fc=D['sFloorCoordY'][mi]; res=[]
    for f in range(8):
        if D['sFloorID'][mi][f]==0: continue
        hi=fc[f-1] if f>0 else 99999
        if hi>=9999: hi=99999
        res.append((f,fc[f],hi))
    return res
def rooms(A,mi):
    sc=DUNG[mi]; out={}
    r=0
    while f'scenes/nonmq/{sc}_scene/{sc}_room_{r}' in A.set:
        out[r]=room_mesh(A,f'scenes/nonmq/{sc}_scene/{sc}_room_{r}'); r+=1
    return out
def floortris(m,lo,hi):
    P=np.array(m.P,np.float32)
    if len(P)==0: return P
    n=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); ny=n[:,1]/(np.linalg.norm(n,axis=1)+1e-6)
    cy=P[:,:,1].mean(1); sel=(ny>0.5)&(cy>lo)&(cy<=hi)
    return P[sel]
def fit(A,mi,R):
    pal=D['sRoomPalette'][mi]; rows=[];rhs=[]
    cnt={}
    for r in R:
        if r<len(pal): cnt[pal[r]]=cnt.get(pal[r],0)+1
    for f,lo,hi in floors(mi):
        img=orig_floor(A,mi,f)
        for r,m in R.items():
            if r>=len(pal) or cnt[pal[r]]>1: continue
            T=floortris(m,lo,hi)
            if len(T)<4: continue
            ys,xs=np.nonzero(img==pal[r])
            if len(xs)<6: continue
            X=T[:,:,0];Z=T[:,:,2]
            # area-weighted centroid
            ar=np.abs(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])[:,1])/2
            cx=(X.mean(1)*ar).sum()/ar.sum(); cz=(Z.mean(1)*ar).sum()/ar.sum()
            for wv,(g,p) in [(1,(cx,xs.mean()+0.5)),]:
                rows.append([g,1,0]); rhs.append(p)
            rows.append([cz,0,1]); rhs.append(ys.mean()+0.5)
            # extents
            rows.append([X.max()-X.min(),0,0]); rhs.append(xs.max()-xs.min()+1)
            rows.append([Z.max()-Z.min(),0,0]); rhs.append(ys.max()-ys.min()+1)
    sol,res,_,_=np.linalg.lstsq(np.array(rows),np.array(rhs),rcond=None)
    pred=np.array(rows)@sol
    return sol,np.abs(pred-np.array(rhs)).mean(),len(rows)
for k in ('sFloorTexIndexOffset',):
    D[k]=[(row+[0]*8)[:8] for row in D[k]]
from PIL import Image,ImageDraw
def sil(Tris,a,ax,b,c,S=2):
    im=Image.new('L',(96*S,85*S),0); d=ImageDraw.Draw(im)
    for t in Tris:
        pts=[((x*ax+b)*S,(z*a+c)*S) for x,_,z in t]
        d.polygon(pts,fill=1)
    return np.asarray(im,bool)
def refine(A,mi,R,sol):
    from scipy.optimize import minimize
    S=2; data=[]
    for f,lo,hi in floors(mi):
        img=orig_floor(A,mi,f); mask=np.kron(img>0,np.ones((S,S),bool))
        T=np.concatenate([floortris(m,lo,hi) for m in R.values() if len(m.P)] or [np.zeros((0,3,3))])
        if len(T)==0 or mask.sum()==0: continue
        data.append((T,mask))
    def loss(p):
        a,ax,b,c=p; tot=0
        for T,mask in data:
            s=sil(T,a,ax,b,c,S); inter=(s&mask).sum(); uni=(s|mask).sum()
            tot+=1-inter/max(uni,1)
        return tot/len(data)
    a0=sol[0]
    best=None
    for sx in (1,-1):
        p0=[a0,a0*sx,sol[1] if sx==1 else 96-sol[1],sol[2]]
        r=minimize(loss,p0,method='Nelder-Mead',options=dict(xatol=1e-4,fatol=1e-4,maxiter=300,initial_simplex=None))
        if best is None or r.fun<best.fun: best=r
    return best.x,best.fun
