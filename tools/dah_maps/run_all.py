from jobs import *
import json,os,time,sys
OUT='/home/claude/maps/out'; os.makedirs(OUT,exist_ok=True)
SS=2; S=4
fit=json.load(open('pausefit.json')); fit['2']=[-0.0122566,-0.0123864,47.97,16.20]
def save(path,data):
    p=os.path.join(OUT,path); os.makedirs(os.path.dirname(p),exist_ok=True); open(p,'wb').write(data)
def dil(mask,r):
    return blur(mask.astype(np.float32),r)>0.08
layers=[]; xfs={}
what=sys.argv[1:] or ['pause','dmm','owm']
import gen
LAVA={'ddan','HIDAN','spot17','spot18','spot16'}
def setunk(sc):
    gen.UNK[:]=np.array([0.95,0.35,0.08],np.float32) if sc in LAVA else np.array([0.30,0.50,0.70],np.float32)
from PIL import ImageDraw
def panel(im):
    W,H=im.size; p=Image.new('RGBA',(W*2,H*2),(0,0,0,0)); d=ImageDraw.Draw(p)
    d.rounded_rectangle([2,2,W*2-3,H*2-3],radius=16,fill=(14,12,9,165),outline=(205,172,105,235),width=5)
    d.rounded_rectangle([9,9,W*2-10,H*2-10],radius=11,outline=(60,45,25,200),width=2)
    p=p.resize((W,H),Image.LANCZOS); p.alpha_composite(im); return p
from icons import player_arrow,entry_arrow,chest,boss
t0=time.time()
if 'pause' in what:
  for mi in range(10):
    a,ax,b,c=fit[str(mi)]; xf=(ax,b,a,c); xfs[mi]=xf; setunk(DUNG[mi])
    rp=room_paths(DUNG[mi]); pal=D['sRoomPalette'][mi]
    for f,lo,hi in floors(mi):
        img=orig_floor(ARC,mi,f)
        groups={}
        for r in range(len(rp)):
            if pal[r]==0 or (img==pal[r]).sum()<3: continue
            groups.setdefault(pal[r],[]).append(r)
        for pv,rs in groups.items():
            m=img==pv
            clip=blur(up(dil(m,1.2),S*SS),1.5*SS); clip=np.clip(clip*1.5,0,1)
            fb=up(m,S*SS)
            R={r:raster([mesh(rp[r])],xf,96,85,S*SS,band=(lo,hi)) for r in rs}
            ucov=np.zeros_like(fb)
            for r in rs: ucov=np.maximum(ucov,R[r][2])
            need=fb*(blur(ucov,2*SS)<0.4)
            for k,r in enumerate(rs):
                col,zb,cov=R[r]
                if k==0 and need.sum()>0:
                    c2,z2,v2=raster([mesh(rp[q]) for q in rs],xf,96,85,S*SS,band=(lo-6000,hi))
                    add=(need>0)&(v2>0)&(cov==0)
                    col[add]=c2[add]*0.55; zb[add]=z2[add]; cov[add]=1
                    need2=need*(v2==0)
                else: need2=None
                if cov.sum()==0 and need2 is None: continue
                gl=zb[cov>0]; hn=(gl.min(),gl.max()) if len(gl) else None
                im=finish(col,zb,cov,SS,clip=clip,fallback=need2,heightnorm=hn)
                name=f'dah/pausemap/{DUNG[mi]}/f{f}_r{r}'
                save(name,lus_tex(im,5,96,85,0.5)); im.save(os.path.join(OUT,'_prev_'+name.replace('/','_')+'.png'))
                layers.append((mi,f,r,name))
        print('pause',mi,f,len(layers),'%.0fs'%(time.time()-t0),flush=True)
  json.dump({'layers':layers,'xfs':xfs},open(os.path.join(OUT,'pause_meta.json'),'w'))
if 'dmm' in what:
  names=dmm_names()
  for mi in range(10):
    setunk(DUNG[mi]); P=slot_pairs(mi); fl={f:(lo,hi) for f,lo,hi in floors(mi)}; rp=room_paths(DUNG[mi])
    for s,prs in P.items():
        nm=names[D['sDgnMinimapTexIndexOffset'][mi]+s]
        if not prs: continue
        r=prs[0][0]; lo=min(fl[f][0] for _,f in prs); hi=max(fl[f][1] for _,f in prs)
        col,zb,cov=raster([mesh(rp[r])],dmm_xf(mi,s),96,85,S*SS,band=(lo,hi))
        gl=zb[cov>0]; hn=(gl.min(),gl.max()) if len(gl) else None
        im=panel(finish(col,zb,cov,SS,heightnorm=hn))
        save('alt/textures/map_i_static/'+nm,lus_tex(im,5,96,85,0.5)); im.save(os.path.join(OUT,'_prev_mm_'+nm+'.png'))
    print('dmm',mi,'%.0fs'%(time.time()-t0),flush=True)
if 'owm' in what:
  names=owm_names(); bounds={}
  base={20:2,21:6,22:9,23:12}
  for i,nm in enumerate(names):
    bi=base.get(i,i); sc=OW[bi]; rp=room_paths(sc); setunk(sc)
    ms=[mesh(p) for p in rp]
    w,h=D['sOwMinimapWidth'][bi],D['sOwMinimapHeight'][bi]
    col,zb,cov=raster(ms,owm_xf(bi),w,h,S*SS)
    gl=zb[cov>0]; hn=(np.percentile(gl,2),np.percentile(gl,98)) if len(gl) else None
    van=vanilla_i4('textures/map_grand_static/'+nm,w,h,ia=True)
    clip=np.clip(blur(up(dil(van,1.5),S*SS),1.5*SS)*1.5,0,1)
    im=panel(finish(col,zb,cov,SS,clip=clip,heightnorm=hn))
    save('alt/textures/map_grand_static/'+nm,lus_tex(im,7,w,h,0.5)); im.save(os.path.join(OUT,'_prev_ow_'+nm+'.png'))
    if i<20:
        T=np.concatenate([m.Pa[m.ny>0.5] for m in ms if len(m.P)])
        bounds[i]=[float(np.percentile(T[:,:,0],1)),float(np.percentile(T[:,:,2],1)),float(np.percentile(T[:,:,0],99)),float(np.percentile(T[:,:,2],99))]
    print('owm',i,nm,'%.0fs'%(time.time()-t0),flush=True)
  json.dump(bounds,open(os.path.join(OUT,'ow_bounds.json'),'w'))
if 'icons' in what:
    save('alt/textures/parameter_static/gMapChestIconTex',lus_tex(chest(),2,8,8,2))
    save('alt/textures/parameter_static/gMapBossIconTex',lus_tex(boss(),8,8,8,1))
    save('dah/icons/player_arrow',lus_tex(player_arrow(),1,16,16,4))
    save('dah/icons/entry_arrow',lus_tex(entry_arrow(),1,16,16,4))
print('DONE',flush=True)
