from jobs import *
import json, os, time, sys, struct
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
import gen, art, scene, paint, owmap
from icons import player_arrow, entry_arrow, chest, boss
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.environ.get('DAH_OUT', '/home/claude/maps/out'); os.makedirs(OUT, exist_ok=True)
Z = paint.Z
fit = json.load(open('pausefit.json'))
def pxf(mi):
    a, ax, b, c = fit[str(mi)]; return (ax, b, a, c)
def save(path, data):
    p = os.path.join(OUT, path); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(data)
def preview(name, im):
    im.save(os.path.join(OUT, '_prev_' + name.replace('/', '_') + '.png'))
def tex(name, im, w=96, h=85, fmt=5):
    save(name, lus_tex(im, fmt, w, h, 0.5)); preview(name, im)
def panel(im):
    W, H = im.size; p = Image.new('RGBA', (W * 2, H * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(p)
    d.rounded_rectangle([2, 2, W * 2 - 3, H * 2 - 3], radius=16, fill=(14, 12, 9, 165), outline=(205, 172, 105, 235), width=5)
    d.rounded_rectangle([9, 9, W * 2 - 10, H * 2 - 10], radius=11, outline=(60, 45, 25, 200), width=2)
    p = p.resize((W, H), Image.LANCZOS); p.alpha_composite(im); return p
def uv(xf, x, z):
    return xf[0] * x + xf[1], xf[2] * z + xf[3]
def bar_dir(xf, rot):
    """Direction along the door (at right angles to the way you walk through it), in map pixels."""
    th = rot * np.pi / 32768
    n = np.array([xf[0] * np.sin(th), xf[2] * np.cos(th)]); n /= np.linalg.norm(n)
    return np.array([-n[1], n[0]])
def vanilla_minimap(name):
    """The original corner-minimap texture: (walkable area, wall lines). Upper floors are partly hollow, as in the game."""
    d = ARC.read('textures/map_i_static/' + name)[-96 * 85 // 2:]; a = np.frombuffer(d, np.uint8)
    img = np.dstack([a >> 4, a & 15]).reshape(85, 96)
    line = img == 15
    if line.sum() < 4: return line, line
    ys, xs = np.nonzero(line)
    inside = np.zeros_like(line); inside[ys.min() + 1:ys.max(), xs.min() + 1:xs.max()] = True     # inside the box
    lab, n = ndi.label(inside & ~line)
    floor = np.zeros_like(line)
    for i in range(1, n + 1):
        c = lab == i
        if c.sum() >= 2 and np.isin(img[c], (4, 5)).mean() > 0.8: floor |= c
    line &= inside
    return floor | (line & ndi.binary_dilation(floor, structure=np.ones((3, 3)))), line
def wall_lines(line, floor):
    """The original lines that border no floor (hollow parts of a room), as a thin light line."""
    only = line & ~floor
    big = np.kron(only.astype(np.float32), np.ones((Z, Z), np.float32))
    m = ndi.gaussian_filter(big, 0.3 * Z) > 0.35
    m &= ~paint.upshape(floor)
    rgba = np.dstack([np.full(m.shape + (3,), (225, 198, 138), np.uint8), m.astype(np.uint8) * 235])
    return Image.fromarray(rgba, 'RGBA').resize((384, 340), Image.LANCZOS)
def door_floor(mi, y):
    for f, lo, hi in floors(mi):
        if y + 10 > lo and y + 10 <= hi: return f
    return None
what = sys.argv[1:] or ['pause', 'dmm', 'owm', 'icons', 'header']
t0 = time.time()
if 'pause' in what:
    layers, lines, spots = [], [], []
    for mi in range(10):
        sc = DUNG[mi]; G = pxf(mi); col = scene.collision(sc)
        rp = room_paths(sc); pal = D['sRoomPalette'][mi]
        for f, lo, hi in floors(mi):
            img = orig_floor(ARC, mi, f)
            if not (img > 0).any(): continue
            areas = {}
            for pv in range(1, 15):
                om = img == pv
                if om.sum() < 3: continue
                listed = [r for r in D['sPaletteRoom'][mi][f][:D['sMaxPaletteCount'][mi]] if r != 255 and r < len(rp) and pal[r] == pv]
                rs = listed or [r for r in range(len(rp)) if pal[r] == pv]
                shape = paint.upshape(om)
                if rs:
                    ms = [mesh(rp[r]) for r in rs]
                    xf, band = paint.room_fit(ms, om, G, (lo, hi))
                    im = paint.room_art(sc, ms, col, xf, band, shape, set(rs))
                else:
                    xf = G
                    im = Image.fromarray(np.dstack([np.full(shape.shape + (3,), (107, 94, 76), np.uint8), shape.astype(np.uint8) * 255]), 'RGBA').resize((384, 340))
                    print('NOROOM', mi, f, pv)
                name = f'dah/pausemap2/{sc}/f{f}_p{pv}'
                tex(name, im)
                layers.append((mi, f, pv, name, [float(v) for v in xf])); areas[pv] = (om, xf, rs)
            allrooms = np.logical_or.reduce([a[0] for a in areas.values()])
            name = f'dah/pausemap2/{sc}/f{f}_outline'
            tex(name, paint.outline([paint.upshape(a[0]) for a in areas.values()])); lines.append((mi, f, name))
            # where each doorway sits on the original drawing, and how wide the passage is there
            for d in scene.doors(sc):
                x, y, z = d['pos']
                if door_floor(mi, y) != f: continue
                fr, br = d['rooms']
                A, B = (pal[r] if 0 <= r < len(pal) else 0 for r in (fr, br))
                known = [p for p in (A, B) if p in areas]
                if not known: continue
                est = np.mean([uv(areas[p][1], x, z) for p in known], axis=0)
                u, v = float(est[0]), float(est[1])
                if A != B and A in areas and B in areas:
                    j = ndi.binary_dilation(areas[A][0], iterations=2) & ndi.binary_dilation(areas[B][0], iterations=2) & allrooms
                    lab, n = ndi.label(j, structure=np.ones((3, 3)))
                    if n:
                        cs = ndi.center_of_mass(j, lab, range(1, n + 1))
                        cy, cx = min(cs, key=lambda c: (c[1] + .5 - est[0]) ** 2 + (c[0] + .5 - est[1]) ** 2)
                        if (cx + .5 - est[0]) ** 2 + (cy + .5 - est[1]) ** 2 < 100: u, v = cx + .5, cy + .5
                t = bar_dir(areas[known[0]][1], d['rot'])
                t = np.round(t) if np.abs(t).max() > 0.92 else t
                t = t / np.linalg.norm(t)
                u, v, width = paint.passage(allrooms, u, v, t)
                iu, iv = int(u), int(v)
                if not allrooms[max(iv - 2, 0):iv + 3, max(iu - 2, 0):iu + 3].any(): continue
                spots.append((mi, f, fr, br, u, v, float(t[0]), float(t[1]), width))
            print('pause', mi, f, len(layers), '%.0fs' % (time.time() - t0), flush=True)
    json.dump({'layers': layers, 'lines': lines, 'spots': spots}, open(os.path.join(OUT, 'pause_meta.json'), 'w'))
if 'dmm' in what:
    names = dmm_names(); mspots = []
    for mi in range(10):
        sc = DUNG[mi]; col = scene.collision(sc)
        P = slot_pairs(mi); fl = {f: (lo, hi) for f, lo, hi in floors(mi)}; rp = room_paths(sc)
        for s, prs in P.items():
            nm = names[D['sDgnMinimapTexIndexOffset'][mi] + s]
            if not prs: continue
            om, line = vanilla_minimap(nm)
            if (om | line).sum() < 4: continue          # blank entries stay as the original
            rs = sorted({r for r, _ in prs}); r = prs[0][0]
            # a room is drawn on the floors where the original pause map draws it, not on every level it reaches
            pal_mi = D['sRoomPalette'][mi]
            shown = [(r_, f_) for r_, f_ in prs if r_ in list(D['sPaletteRoom'][mi][f_][:D['sMaxPaletteCount'][mi]])]
            if mi == 3 and nm.endswith('Room9MinimapTex') and shown and len(shown) < len(prs):   # Forest Temple's long hall: B1 only
                print('   corner map', mi, nm, 'floors', sorted({f_ for _, f_ in prs}), '->', sorted({f_ for _, f_ in shown}))
                prs = shown
            band = (min(fl[f][0] for _, f in prs), max(fl[f][1] for _, f in prs)); G = dmm_xf(mi, s)
            ms = [mesh(rp[r])]; shape = paint.upshape(om)
            full = wall_lines(line, om)
            if om.sum() >= 4:
                xf, used = paint.room_fit(ms, om | line, G, band)
                full.alpha_composite(paint.outline([shape])); full.alpha_composite(paint.room_art(sc, ms, col, xf, used, shape, {r}))
            tex('alt/textures/map_i_static/' + nm, panel(full))
            for d in scene.doors(sc):
                x, y, z = d['pos']
                if not set(rs) & set(d['rooms']) or not (band[0] - 60 < y <= band[1] - 20): continue
                u, v = uv(G, x, z); t = bar_dir(G, d['rot']); t = np.round(t) if np.abs(t).max() > 0.7 else t
                su, sv, width = paint.passage(om | line, float(u), float(v), t / np.linalg.norm(t), default=6.0, cap=12.0)
                if (su - u) ** 2 + (sv - v) ** 2 > 64: su, sv = float(u), float(v)
                mspots.append((mi, s, float(u), float(v), su, sv, width))
        print('dmm', mi, '%.0fs' % (time.time() - t0), flush=True)
    json.dump(mspots, open(os.path.join(OUT, 'mini_meta.json'), 'w'))
if 'owm' in what:
    names = owm_names(); bounds = {}
    base = {20: 2, 21: 6, 22: 9, 23: 12}
    for i, nm in enumerate(names):
        bi = base.get(i, i); sc = OW[bi]
        ms = [mesh(p) for p in room_paths(sc)]
        w, h = D['sOwMinimapWidth'][bi], D['sOwMinimapHeight'][bi]
        img = owmap.original(ARC.read('textures/map_grand_static/' + nm), w, h)
        cd = scene.collision(sc)
        if i not in owmap.BLANK:
            if i == 21: cd = dict(cd, water=[])          # drained: show the lake bed, water only where drawn
            col, mask, water = art.render(sc, ms, cd, owm_xf(bi), w, h, owmap.OUTS, 2, exposure=0.92, raw=True)
        def stock(kind, shape, cd=cd, ms=ms, sc=sc):
            return owmap.stock(kind, shape, paint.base_tile(ms, cd['floor'], shape))
        extra = {'castle': owmap.ganon_castle(ms, owm_xf(bi), w, h)} if i == 19 else {}
        if i == 0:      # Hyrule Field: the real ranch in its ring, and the real drawbridge over the castle moat
            from dl import walk, Mesh
            rm = [mesh(p) for p in room_paths('spot20')]; art.load_hd(rm)
            bm = Mesh(); walk(ARC, 'objects/object_spot00_objects/gHyruleFieldCastleDrawbridgeDL', bm, False)
            bm.Pa = np.array(bm.P, np.float32); bm.UVa = np.array(bm.UV, np.float32)
            bm.Ca = np.array(bm.C, np.float32) / 255; art.load_hd([bm])
            extra = {'ranch': owmap.lon_lon_ranch(rm),
                     'bridge': owmap.drawbridge(bm) + ((0.0, 880.0), owm_xf(bi))}
            extra['height'] = art.poly_height(cd['floor'], owm_xf(bi), w, h, owmap.S)
        im = owmap.blank(i, img) if i in owmap.BLANK else owmap.draw(i, img, col, mask, water, stock, **extra)
        tex('alt/textures/map_grand_static/' + nm, panel(im), w, h, 7)
        if i < 20:
            T = np.concatenate([m.Pa[m.ny > 0.5] for m in ms if len(m.P)])
            bounds[i] = [float(np.percentile(T[:, :, 0], 1)), float(np.percentile(T[:, :, 2], 1)),
                         float(np.percentile(T[:, :, 0], 99)), float(np.percentile(T[:, :, 2], 99))]
        print('owm', i, nm, '%.0fs' % (time.time() - t0), flush=True)
    json.dump(bounds, open(os.path.join(OUT, 'ow_bounds.json'), 'w'))
if 'icons' in what:
    save('alt/textures/parameter_static/gMapChestIconTex', lus_tex(chest(), 2, 8, 8, 2))
    save('alt/textures/parameter_static/gMapBossIconTex', lus_tex(boss(), 8, 8, 8, 1))
    save('dah/icons/player_arrow', lus_tex(player_arrow(), 1, 16, 16, 4))
    save('dah/icons/entry_arrow', lus_tex(entry_arrow(), 1, 16, 16, 4))
if 'header' in what:
    M = json.load(open(os.path.join(OUT, 'pause_meta.json')))
    mspots = json.load(open(os.path.join(OUT, 'mini_meta.json')))
    bounds = json.load(open(os.path.join(OUT, 'ow_bounds.json')))
    def f(v): return f'{v:.7f}f'
    def table(decl, rows): return [decl + ' = {'] + ['    { ' + ', '.join(r) + ' },' for r in rows] + ['};', '']
    L = ['// Generated by tools/dah_maps/run_all.py from the game\'s own map and scene data. Do not edit by hand.',
         '#pragma once', '',
         '// One coloured area of a floor map. `palette` is the original game\'s room colour slot, so the game\'s own',
         '// visited-room rules decide when it shows. xf: u = [0]*x + [1], v = [2]*z + [3] in the 96x85 map.',
         'typedef struct {', '    u8 mapIndex;', '    u8 floor;', '    u8 palette;', '    const char* tex;',
         '    f32 xf[4];', '} DahPauseLayer;', '',
         'typedef struct {', '    u8 mapIndex;', '    u8 floor;', '    const char* tex;', '} DahPauseOutline;', '',
         '// Where a doorway sits on the floor map: centre, direction along the door, passage width.',
         'typedef struct {', '    u8 mapIndex;', '    u8 floor;', '    s8 frontRoom;', '    s8 backRoom;',
         '    f32 u, v, tx, ty, width;', '} DahDoorSpot;', '',
         '// Same for the corner minimap: (rawU, rawV) is the compass position, (u, v) the spot on the drawing.',
         'typedef struct {', '    u8 mapIndex;', '    u8 slot;', '    f32 rawU, rawV, u, v, width;', '} DahMiniSpot;', '',
         '// Normal-quest doors, only used while the live door list belongs to another scene (boss rooms).',
         'typedef struct {', '    u8 mapIndex;', '    s8 frontRoom;', '    s8 backRoom;', '    s16 id;',
         '    s16 x, y, z, rotY;', '    u16 params;', '} DahStaticDoor;', '']
    def count(name, rows): L.append(f'#define {name} {len(rows)}')
    rows = [[str(m), str(fl), str(p), f'"__OTR__{n}"', '{ ' + ', '.join(f(v) for v in x) + ' }'] for m, fl, p, n, x in M['layers']]
    count('DAH_PAUSE_LAYER_COUNT', rows); L += table('static const DahPauseLayer sDahPauseLayers[DAH_PAUSE_LAYER_COUNT]', rows)
    rows = [[str(m), str(fl), f'"__OTR__{n}"'] for m, fl, n in M['lines']]
    count('DAH_PAUSE_OUTLINE_COUNT', rows); L += table('static const DahPauseOutline sDahPauseOutlines[DAH_PAUSE_OUTLINE_COUNT]', rows)
    rows = [[str(s[0]), str(s[1]), str(s[2]), str(s[3])] + [f'{v:.3f}f' for v in s[4:]] for s in M['spots']]
    count('DAH_DOOR_SPOT_COUNT', rows); L += table('static const DahDoorSpot sDahDoorSpots[DAH_DOOR_SPOT_COUNT]', rows)
    rows = [[str(s[0]), str(s[1])] + [f'{v:.3f}f' for v in s[2:]] for s in mspots]
    count('DAH_MINI_SPOT_COUNT', rows); L += table('static const DahMiniSpot sDahMiniSpots[DAH_MINI_SPOT_COUNT]', rows)
    rows = []
    for mi in range(10):
        for d in scene.doors(DUNG[mi]):
            rows.append([str(mi), str(d['rooms'][0]), str(d['rooms'][1]), str(d['id'])] +
                        [str(v) for v in d['pos']] + [str(d['rot']), str(d['params'])])
    count('DAH_STATIC_DOOR_COUNT', rows); L += table('static const DahStaticDoor sDahStaticDoors[DAH_STATIC_DOOR_COUNT]', rows)
    L += ['// Overworld scene bounds: min x, min z, max x, max z (scene order from Hyrule Field)']
    L += table('static const f32 sDahOwBounds[20][4]', [[f'{v:.1f}f' for v in bounds[str(i)]] for i in range(20)])
    open(os.path.join(REPO, 'soh/src/overlays/misc/ovl_kaleido_scope/dah_map_art.h'), 'w').write('\n'.join(L))
print('DONE', flush=True)
