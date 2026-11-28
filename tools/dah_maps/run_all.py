from jobs import *
import json, os, time, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
import gen, art, scene
from icons import player_arrow, entry_arrow, chest, boss
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.environ.get('DAH_OUT', '/home/claude/maps/out'); os.makedirs(OUT, exist_ok=True)
SS = 2; S = 4
fit = json.load(open('pausefit.json'))
def pxf(mi):
    a, ax, b, c = fit[str(mi)]; return (ax, b, a, c)
def save(path, data):
    p = os.path.join(OUT, path); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(data)
def preview(name, im):
    im.save(os.path.join(OUT, '_prev_' + name.replace('/', '_') + '.png'))
def panel(im):
    W, H = im.size; p = Image.new('RGBA', (W * 2, H * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(p)
    d.rounded_rectangle([2, 2, W * 2 - 3, H * 2 - 3], radius=16, fill=(14, 12, 9, 165), outline=(205, 172, 105, 235), width=5)
    d.rounded_rectangle([9, 9, W * 2 - 10, H * 2 - 10], radius=11, outline=(60, 45, 25, 200), width=2)
    p = p.resize((W, H), Image.LANCZOS); p.alpha_composite(im); return p
def uv(xf, x, z):
    return xf[0] * x + xf[1], xf[2] * z + xf[3]
def door_normal(xf, rot):
    th = rot * np.pi / 32768
    n = np.array([xf[0] * np.sin(th), xf[2] * np.cos(th)]); return n / np.linalg.norm(n)
def draw_doors(im, sc, xf, W, H, room, band):
    """Static door ticks for the corner minimap (the pause map draws live ones)."""
    big = im.resize((im.width * 2, im.height * 2), Image.LANCZOS); d = ImageDraw.Draw(big); k = big.width / W
    for dr in scene.doors(sc):
        x, y, z = dr['pos']
        if room not in dr['rooms'] or not (band[0] - 60 < y <= band[1] - 20): continue
        u, v = uv(xf, x, z); n = door_normal(xf, dr['rot']); t = np.array([-n[1], n[0]])
        c = np.array([u, v]) * k
        for wid, colr in ((13, (25, 14, 5, 255)), (7, (225, 40, 40, 255) if dr['kind'] == 2 else (240, 200, 110, 255))):
            e = t * (2.6 * k if wid == 13 else 2.1 * k)
            d.line([tuple(c - e), tuple(c + e)], fill=colr, width=wid)
    return big.resize(im.size, Image.LANCZOS)
what = sys.argv[1:] or ['pause', 'dmm', 'owm', 'icons', 'header']
only = [int(v) for v in os.environ.get('DAH_ONLY', '').split(',') if v]
t0 = time.time()
if 'pause' in what:
    layers = []
    for mi in range(10):
        if only and mi not in only: continue
        sc = DUNG[mi]; xf = pxf(mi); col = scene.collision(sc)
        rp = room_paths(sc); pal = D['sRoomPalette'][mi]
        for f, lo, hi in floors(mi):
            img = orig_floor(ARC, mi, f)
            groups = {}
            for r in range(len(rp)):
                if pal[r] == 0 or (img == pal[r]).sum() < 3: continue
                groups.setdefault(pal[r], []).append(r)
            for pv, rs in groups.items():
                om = img == pv
                clip = np.clip(blur(up(blur(om.astype(np.float32), 1.2) > 0.08, S * SS), 0.6 * SS) * 2 - 0.5, 0, 1)
                region = clip > 0.5
                R = {r: raster([mesh(rp[r])], xf, 96, 85, S, band=(lo, hi))[2] for r in rs}
                Rlow = {r: raster([mesh(rp[r])], xf, 96, 85, S, band=(lo - 6000, hi))[2] for r in rs}
                covered = np.zeros_like(R[rs[0]])
                for r in rs: covered = np.maximum(covered, R[r])
                for r in rs: R[r] = np.maximum(R[r], Rlow[r] * (ndi.binary_dilation(covered > 0, iterations=S) == 0))
                taken = np.zeros_like(region); before = len(layers)
                for r in rs:
                    own = up(R[r] > 0, SS) > 0
                    own = ndi.binary_dilation(own, iterations=2 * SS) & region & ~taken
                    if len(rs) == 1: own = region
                    im, sil = art.render(sc, [mesh(rp[q]) for q in rs] if len(rs) == 1 else [mesh(rp[r])], col, xf, 96, 85, S, SS,
                                         band=(lo, hi), region=own, rooms={r}, deep_fill=True)
                    if sil.sum() < 12 * SS * SS: continue
                    taken |= sil
                    name = f'dah/pausemap/{sc}/f{f}_r{r}'
                    save(name, lus_tex(im, 5, 96, 85, 0.5)); preview(name, im)
                    dim = art.unseen(sil, SS); save(name + '_u', lus_tex(dim, 5, 96, 85, 0.5)); preview(name + '_u', dim)
                    layers.append((mi, f, r, name))
                if len(layers) == before:
                    # no ground found for this area: keep the original map's shape in plain stone
                    r = rs[0]; sil = region; name = f'dah/pausemap/{sc}/f{f}_r{r}'
                    A = sil.astype(np.float32)
                    rgb = np.where(ndi.binary_erosion(sil, iterations=SS)[..., None], (0.42, 0.38, 0.32), (0.80, 0.72, 0.55))
                    im = art.to_image(rgb, A, SS); dim = art.unseen(sil, SS)
                    save(name, lus_tex(im, 5, 96, 85, 0.5)); preview(name, im)
                    save(name + '_u', lus_tex(dim, 5, 96, 85, 0.5)); layers.append((mi, f, r, name))
            print('pause', mi, f, len(layers), '%.0fs' % (time.time() - t0), flush=True)
    json.dump({'layers': layers}, open(os.path.join(OUT, 'pause_meta.json'), 'w'))
if 'dmm' in what:
    names = dmm_names()
    for mi in range(10):
        if only and mi not in only: continue
        sc = DUNG[mi]; col = scene.collision(sc)
        P = slot_pairs(mi); fl = {f: (lo, hi) for f, lo, hi in floors(mi)}; rp = room_paths(sc)
        for s, prs in P.items():
            nm = names[D['sDgnMinimapTexIndexOffset'][mi] + s]
            if not prs: continue
            r = prs[0][0]; band = (min(fl[f][0] for _, f in prs), max(fl[f][1] for _, f in prs)); xf = dmm_xf(mi, s)
            im, _ = art.render(sc, [mesh(rp[r])], col, xf, 96, 85, S, SS, band=band, rooms={r})
            im = panel(draw_doors(im, sc, xf, 96, 85, r, band))
            save('alt/textures/map_i_static/' + nm, lus_tex(im, 5, 96, 85, 0.5)); preview('mm_' + nm, im)
        print('dmm', mi, '%.0fs' % (time.time() - t0), flush=True)
if 'owm' in what:
    names = owm_names(); bounds = {}
    base = {20: 2, 21: 6, 22: 9, 23: 12}
    for i, nm in enumerate(names):
        bi = base.get(i, i); sc = OW[bi]; rp = room_paths(sc)
        ms = [mesh(p) for p in rp]
        w, h = D['sOwMinimapWidth'][bi], D['sOwMinimapHeight'][bi]
        van = vanilla_i4('textures/map_grand_static/' + nm, w, h, ia=True)
        clip = np.clip(blur(up(blur(van.astype(np.float32), 1.5) > 0.08, S * SS), 0.8 * SS) * 2 - 0.5, 0, 1)
        im, _ = art.render(sc, ms, scene.collision(sc), owm_xf(bi), w, h, S, SS, region=clip > 0.5, exposure=0.92)
        im = panel(im)
        save('alt/textures/map_grand_static/' + nm, lus_tex(im, 7, w, h, 0.5)); preview('ow_' + nm, im)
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
    layers = json.load(open(os.path.join(OUT, 'pause_meta.json')))['layers']
    bounds = json.load(open(os.path.join(OUT, 'ow_bounds.json')))
    L = ['// Generated by tools/dah_maps/run_all.py: illustrated pause-map layers and doors, from the game\'s own data.',
         '#pragma once', '', 'typedef struct {', '    u8 mapIndex;', '    u8 floor;', '    u8 room;', '    const char* tex;',
         '    const char* texUnseen;', '} DahPauseLayer;', '', f'#define DAH_PAUSE_LAYER_COUNT {len(layers)}',
         'static const DahPauseLayer sDahPauseLayers[DAH_PAUSE_LAYER_COUNT] = {']
    L += [f'    {{ {mi}, {f}, {r}, "__OTR__{n}", "__OTR__{n}_u" }},' for mi, f, r, n in layers]
    doors = []
    for mi in range(10):
        xf = pxf(mi)
        for d in scene.doors(DUNG[mi]):
            x, y, z = d['pos']; u, v = uv(xf, x, z); n = door_normal(xf, d['rot'])
            for f, lo, hi in floors(mi):
                if lo - 60 < y <= hi - 20 and 0 <= u <= 96 and 0 <= v <= 85:
                    shutter = d['shutter']
                    doors.append(f'    {{ {mi}, {f}, {d["rooms"][0]}, {d["rooms"][1]}, {d["kind"]}, {shutter}, {d["flag"]}, '
                                 f'{u:.2f}f, {v:.2f}f, {n[0]:.3f}f, {n[1]:.3f}f }},')
    L += ['};', '', '// kind: 0 plain, 1 small-key lock, 2 boss. shutter: DoorShutter type, 0 for ordinary doors.',
          '// (u, v): position in the 96x85 frame. (nx, ny): direction you walk through the door.', 'typedef struct {',
          '    u8 mapIndex;', '    u8 floor;', '    s8 frontRoom;', '    s8 backRoom;', '    u8 kind;', '    u8 shutter;',
          '    u8 flag;', '    f32 u, v, nx, ny;', '} DahDoor;', '', f'#define DAH_DOOR_COUNT {len(doors)}',
          'static const DahDoor sDahDoors[DAH_DOOR_COUNT] = {'] + doors
    L += ['};', '', '// u = [0]*x + [1], v = [2]*z + [3] in the 96x85 pause-map frame', 'static const f32 sDahPauseXf[10][4] = {']
    for mi in range(10):
        ax, b, a, c = pxf(mi); L.append(f'    {{ {ax:.7f}f, {b:.4f}f, {a:.7f}f, {c:.4f}f }},')
    L += ['};', '', '// Overworld scene bounds: min x, min z, max x, max z (scene order from Hyrule Field)',
          'static const f32 sDahOwBounds[20][4] = {']
    L += ['    { ' + ', '.join(f'{v:.1f}f' for v in bounds[str(i)]) + ' },' for i in range(20)] + ['};', '']
    open(os.path.join(REPO, 'soh/src/overlays/misc/ovl_kaleido_scope/dah_map_art.h'), 'w').write('\n'.join(L))
print('DONE', flush=True)
