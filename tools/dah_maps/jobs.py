from gen import *
def dmm_names():
    s=open('/home/claude/shipwright/soh/src/code/z_map_exp.c').read()
    b=s[s.index('minimapTableDangeon[]'):]; b=b[:b.index('};')]; return re.findall(r'(g\w+Tex)',b)
def owm_names():
    s=open('/home/claude/shipwright/soh/src/code/z_map_exp.c').read()
    b=s[s.index('minimapTableOW[]'):]; b=b[:b.index('};')]; return re.findall(r'(g\w+Tex)',b)
def slot_pairs(mi):
    nreal=len(room_paths(DUNG[mi])); cnt=D['sDgnMinimapCount'][mi]
    fr,ff,to=D['sSwitchFromRoom'][mi],D['sSwitchFromFloor'][mi],D['sSwitchToRoom'][mi]; n=D['sSwitchEntryCount'][mi]
    pairs={s:[] for s in range(cnt)}
    fl=[f for f,_,_ in floors(mi)]
    for r in range(nreal):
        for f in fl:
            s=r
            for i in range(n):
                if s==fr[i] and f==ff[i]: s=to[i]
            if s in pairs: pairs[s].append((r,f))
    return pairs
def dmm_xf(mi,slot):
    sx,sy=D['sDgnCompassInfo'][mi][:2]; ox=D['sRoomCompassOffsetX'][mi][slot]; oy=D['sRoomCompassOffsetY'][mi][slot]
    return (1/(10*sx), 160+ox/10-204, 1/(10*sy), 120-oy/10-140)
def owm_xf(i):
    sx,sy,ox,oy=D['sOwCompassInfo'][i]
    return (1/(10*sx), 160+ox/10-D['sOwMinimapPosX'][i], 1/(10*sy), 120-oy/10-D['sOwMinimapPosY'][i])
