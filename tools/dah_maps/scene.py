"""Water, hazard floors, walkable floors and doors, read from the scene's own data."""
import struct, numpy as np
from gen import ARC
HDR = 64
def scene_path(sc):
    for pre in ('nonmq', 'shared'):
        p = f'scenes/{pre}/{sc}_scene/{sc}_scene'
        if p in ARC.set: return p
def collision(sc):
    base = scene_path(sc)
    names = sorted(n for n in ARC.set if n.startswith(base + 'CollisionHeader'))
    d = ARC.read(names[0]); o = HDR + 12
    def take(fmt):
        nonlocal o
        v = struct.unpack_from('<' + fmt, d, o); o += struct.calcsize('<' + fmt); return v
    n, = take('i'); V = np.frombuffer(d, '<i2', n * 3, o).reshape(n, 3).astype(np.float32); o += n * 6
    n, = take('I'); P = np.frombuffer(d, '<u2', n * 8, o).reshape(n, 8); o += n * 16
    n, = take('I'); S = np.frombuffer(d, '<u4', n * 2, o).reshape(n, 2); o += n * 8
    n, = take('I'); o += n * 8
    n, = take('i'); o += n * 6
    n, = take('i'); W = [take('hhhhhi') for _ in range(n)]
    if sc == 'bdan':      # Jabu-Jabu's entrance room has an ankle-deep water zone with no water to be seen in game
        W = [w for w in W if (w[5] >> 13) & 0x3F != 0]
    tri = V[np.stack([P[:, 1] & 0x1FFF, P[:, 2] & 0x1FFF, P[:, 3]], 1)]
    ny = P[:, 5].astype(np.int16) / 32767.0
    ftype = (S[P[:, 0], 1] >> 13) & 0x1F   # surfaceType.data[0] is stored second
    floor = ny > 0.5
    haz = floor & ((ftype == 2) | (ftype == 3))
    if sc in ('spot17', 'ganon_tou'): haz |= floor & (ftype == 9)   # burning lava floor outdoors
    return dict(floor=tri[floor], hazard=tri[haz], water=W)
DOORS = {0x0009: 'door', 0x002E: 'shutter'}
def doors(sc):
    d = ARC.read(scene_path(sc)); i = HDR
    while True:
        i = d.find(struct.pack('<I', 0x0E), i + 1)
        if i < 0: return []
        n, = struct.unpack_from('<I', d, i + 4)
        if not 0 < n <= 64 or i + 8 + 16 * n > len(d): continue
        E = [struct.unpack_from('<bBbBhhhhhH', d, i + 8 + 16 * k) for k in range(n)]
        if all(-1 <= e[0] < 32 and -1 <= e[2] < 32 and 0 < e[4] < 0x200 for e in E): break
    out = []
    for fr, _, br, _, aid, x, y, z, rot, par in E:
        if aid not in DOORS: continue
        kind = 0   # 0 plain, 1 small-key lock, 2 boss door
        if aid == 0x2E:
            t = (par >> 6) & 0xF; kind = 1 if t == 11 else 2 if t == 5 else 0
        elif (par >> 7) & 7 == 1: kind = 1
        out.append(dict(rooms=(fr, br), pos=(x, y, z), rot=rot, kind=kind, flag=par & 0x3F, id=aid, params=par,
                        shutter=(par >> 6) & 0xF if aid == 0x2E else 0))
    return out
