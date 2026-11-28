"""Fits HD room artwork (art.py) into the ORIGINAL game's map shapes, and places doorways on them.
base_tile() is only used to repair holes and near-black blobs."""
import numpy as np
from scipy import ndimage as ndi
from PIL import Image
import gen, art
S, SS = 4, 2
Z = S * SS                      # working pixels per original map pixel
def upshape(m):
    """Original pixel mask -> smooth high-res mask (rounds the stair steps)."""
    big = np.kron(m.astype(np.float32), np.ones((Z, Z), np.float32))
    return ndi.gaussian_filter(big, 0.38 * Z) > 0.5
def room_fit(meshes, om, G, band):
    """Stretches the room's own geometry so it fills the original map's shape."""
    for b in (band, None if band is None else (band[0] - 6000, band[1])):
        g = gen.raster(meshes, G, 96, 85, S, band=b)[2] > 0
        if g.sum() > 20: break
    if g.sum() <= 20: return G, b
    def box(m):
        ys, xs = np.nonzero(m); return xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    gx0, gx1, gy0, gy1 = box(g); vx0, vx1, vy0, vy1 = box(om)
    kx = (vx1 - vx0) / ((gx1 - gx0) / S); ky = (vy1 - vy0) / ((gy1 - gy0) / S)
    if not (.5 < kx < 2 and .5 < ky < 2): return G, b
    return (G[0] * kx, vx0 + (G[1] - gx0 / S) * kx, G[2] * ky, vy0 + (G[3] - gy0 / S) * ky), b
def room_art(sc, meshes, col_data, xf, band, shape, rooms):
    im, _ = art.render(sc, meshes, col_data, xf, 96, 85, S, SS, band=band, rooms=rooms, shape=shape, repair=True)
    return readable(im.resize((96 * S, 85 * S), Image.LANCZOS), meshes, col_data, band)
def readable(im, meshes, col_data, band, want=0.2):
    """Rooms that are almost black in the game are lifted just enough to be read on a map."""
    a = np.asarray(im, np.float32) / 255; k = a[..., 3] > 0.9
    if not k.any(): return im
    rgb = a[..., :3]; med = float(np.median(rgb.mean(2)[k]))
    if med >= 0.12: return im
    rgb = np.clip(rgb * min(want / max(med, 1e-3), 2.2), 0, 1)
    short = want - float(np.median(rgb.mean(2)[k]))
    if short > 0.02:                     # (nearly) nothing there to brighten: lay dim floor texture under it
        floor = art.in_band(col_data['floor'], band)
        stone = base_tile(meshes, floor, a.shape[:2])
        rgb = np.clip(rgb + stone * (short / max(float(stone.mean()), 1e-3)), 0, 1)
    return Image.fromarray((np.dstack([rgb, a[..., 3]]) * 255).astype(np.uint8), 'RGBA')
def geometry_mask(meshes, xf, band):
    for b in (band, None if band is None else (band[0] - 6000, band[1])):
        tris = []
        for m in meshes:
            if not len(m.P): continue
            t = m.Pa[m.ny > 0.7]
            tris.append(art.in_band(t, b))
        if tris:
            T = np.concatenate(tris)
            g = art.poly_height(T, xf, 96, 85, 2) > -1e8
            if g.sum() > 24: return g, b
    return None, band
def fit_room(meshes, om, G, band):
    """Small stretch/shift of the room's geometry so it fills the original map's shape."""
    g, used = geometry_mask(meshes, G, band)
    if g is None: return G, used
    target = np.kron(om, np.ones((2, 2), bool))
    def box(m):
        ys, xs = np.nonzero(m); return xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    def iou(p):
        kx, ky, dx, dy = p
        if not (0.6 < kx < 1.7 and 0.6 < ky < 1.7): return 1.0
        w = ndi.affine_transform(g.astype(np.float32), [1 / ky, 1 / kx], offset=[-dy / ky, -dx / kx], order=1)
        w = w > 0.5
        return 1 - (w & target).sum() / max((w | target).sum(), 1)
    gx0, gx1, gy0, gy1 = box(g); tx0, tx1, ty0, ty1 = box(target)
    kx = (tx1 - tx0) / (gx1 - gx0); ky = (ty1 - ty0) / (gy1 - gy0)
    starts = [[1, 1, 0, 0], [kx, ky, tx0 - kx * gx0, ty0 - ky * gy0]]
    starts = [s for s in starts if 0.6 < s[0] < 1.7 and 0.6 < s[1] < 1.7] or [[1, 1, 0, 0]]
    best = min(starts, key=iou)
    r = minimize(iou, best, method='Nelder-Mead', options=dict(xatol=1e-3, fatol=1e-4, maxiter=250,
                 initial_simplex=[best] + [list(np.add(best, d)) for d in np.diag([.06, .06, 3, 3])]))
    kx, ky, dx, dy = r.x if r.fun < iou(best) else best
    ax, b, a, c = G
    return (ax * kx, b * kx + dx / 2, a * ky, c * ky + dy / 2), used
def base_tile(meshes, floor_tris, shape):
    """Seamless fill from the texture that covers most of this room's floor."""
    area = {}; tint = {}
    lo = floor_tris[:, :, 1].min() - 60 if len(floor_tris) else -1e9
    hi = floor_tris[:, :, 1].max() + 60 if len(floor_tris) else 1e9
    for m in meshes:
        if not len(m.P): continue
        cy = m.Pa[:, :, 1].mean(1)
        for i in np.nonzero((m.ny > 0.8) & (cy >= lo) & (cy <= hi))[0]:
            k = m.TEX[i]
            if not k or not k[0]: continue
            p = m.Pa[i]; a = abs(np.cross(p[1] - p[0], p[2] - p[0])[1])
            area[k] = area.get(k, 0) + a; tint[k] = tint.get(k, 0) + a * m.Ca[i, :, :3].mean(0)
    for k in sorted(area, key=area.get, reverse=True):
        t = gen.mip(k, 0)[0].astype(np.float32) / 255
        if (t[..., 3] > 0.9).mean() < 0.9 or t[..., :3].mean() < 0.06: continue
        px = 7 * Z
        tile = np.asarray(Image.fromarray((t[..., :3] * 255).astype(np.uint8)).resize((px, px), Image.LANCZOS), np.float32) / 255
        reps = (shape[0] // px + 1, shape[1] // px + 1, 1)
        full = np.tile(tile, reps)[:shape[0], :shape[1]]
        vc = tint[k] / area[k]
        full = full * np.clip(0.75 + 0.5 * vc, 0.6, 1.25)
        mean = full.reshape(-1, 3).mean(0)
        return mean + (full - mean) * 0.6          # calmer, so the real floor details stand out
    return np.ones(shape + (3,), np.float32) * (0.42, 0.37, 0.30)
def outline(areas):
    """Black wall lines like the original: around the floor, and just inside every room (unvisited rooms show these)."""
    union = np.logical_or.reduce(areas)
    line = ndi.binary_dilation(union, iterations=3) & ~union
    for m in areas: line |= m & ~ndi.binary_erosion(m, iterations=4)
    return Image.fromarray(np.dstack([np.zeros(line.shape + (3,), np.uint8), line.astype(np.uint8) * 255]), 'RGBA').resize((96 * S, 85 * S), Image.LANCZOS)
def passage(shape_orig, u, v, t, default=3.0, cap=5.0):
    """Width of the original shape across a doorway at (u, v), measured along direction t (map pixels)."""
    best = None
    n = np.array([t[1], -t[0]])
    for off in np.arange(-2.5, 2.6, 0.5):
        p = np.array([u, v]) + n * off
        def inside(q):
            x, y = int(np.floor(q[0])), int(np.floor(q[1]))
            return 0 <= x < shape_orig.shape[1] and 0 <= y < shape_orig.shape[0] and shape_orig[y, x]
        starts = [p + t * s for s in (0, 1, -1, 2, -2) if inside(p + t * s)]
        if not starts: continue
        q = starts[0]; a = b = 0.0
        while a < 12 and inside(q + t * (a + .25)): a += .25
        while b < 12 and inside(q - t * (b + .25)): b += .25
        w = a + b
        mid = q + t * (a - b) / 2
        if w <= 9 and (best is None or (w, abs(off)) < (best[0], best[1])): best = (w, abs(off), mid)
    if best is None: return u, v, default
    w = best[0] if best[0] <= cap else 0.7 * cap          # a wide room edge is not a wide door
    return float(best[2][0]), float(best[2][1]), float(max(w, 2.0))
