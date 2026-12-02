"""Map renderer: HD textures on a clean floor shape, with real water / hazard floors and doors."""
import os, io, zipfile
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
import gen
from gen import raster, blur
HDZIP = zipfile.ZipFile(os.environ.get('DAH_HD', '/mnt/user-data/uploads/_DahTest/_dah_work/hd.zip'))
HDSET = set(HDZIP.namelist())
# Put the HD (Reloaded) texture in the mip cache; the scale keeps UVs in original texel units.
def load_hd(meshes):
    for m in meshes:
        for key in getattr(m, 'TEX', []):
            if not key or not key[0] or (key, 0) in gen.MIP or key[0] + '.png' not in HDSET: continue
            hd = np.asarray(Image.open(io.BytesIO(HDZIP.read(key[0] + '.png'))).convert('RGBA'))
            ow = gen.get_tex(gen.ARC, key).shape[1]
            gen.MIP[(key, 0)] = (hd, ow / hd.shape[1])
def poly_height(tris, xf, W, H, S):
    """Top-most height of the given triangles per pixel (-1e9 where there is none)."""
    ax, b, a, c = xf; z = np.full((int(H * S), int(W * S)), -1e9, np.float32)
    for p in tris:
        X = (p[:, 0] * ax + b) * S; Y = (p[:, 2] * a + c) * S
        x0, x1 = max(int(X.min()) - 1, 0), min(int(X.max()) + 2, z.shape[1])
        y0, y1 = max(int(Y.min()) - 1, 0), min(int(Y.max()) + 2, z.shape[0])
        if x0 >= x1 or y0 >= y1: continue
        d = (Y[1] - Y[2]) * (X[0] - X[2]) + (X[2] - X[1]) * (Y[0] - Y[2])
        if abs(d) < 1e-9: continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
        l0 = ((Y[1] - Y[2]) * (gx - X[2]) + (X[2] - X[1]) * (gy - Y[2])) / d
        l1 = ((Y[2] - Y[0]) * (gx - X[2]) + (X[0] - X[2]) * (gy - Y[2])) / d
        l2 = 1 - l0 - l1; m = (l0 >= -.002) & (l1 >= -.002) & (l2 >= -.002)
        h = l0 * p[0, 1] + l1 * p[1, 1] + l2 * p[2, 1]
        s = z[y0:y1, x0:x1]; m &= h > s; s[m] = h[m]
    return z
def in_band(tris, band):
    if band is None or not len(tris): return tris
    cy = tris[:, :, 1].mean(1); return tris[(cy > band[0] - 30) & (cy <= band[1] + 30)]
def tidy(mask, S):
    """Remove slivers and specks, close pinholes."""
    m = ndi.binary_closing(mask, iterations=S // 2, border_value=0) | mask
    o = ndi.binary_opening(m, iterations=max(S // 3, 1))
    lab, n = ndi.label(o)
    if n:
        size = ndi.sum(o, lab, range(1, n + 1))
        o = np.isin(lab, 1 + np.nonzero(size >= max(6 * S * S, size.max() * .02))[0])
    holes = ndi.binary_fill_holes(o) & ~o
    lab, n = ndi.label(holes)
    if n:
        size = ndi.sum(holes, lab, range(1, n + 1))
        o |= np.isin(lab, 1 + np.nonzero(size < 3 * S * S)[0])
    return o
def noise(shape, r, seed):
    n = blur(np.random.RandomState(seed).rand(*shape).astype(np.float32), r)
    return (n - n.mean()) / (n.std() + 1e-6)
HAZ = {  # base, highlight
    'lava': ((0.93, 0.30, 0.03), (1.00, 0.78, 0.15)),
    'poison': ((0.36, 0.50, 0.08), (0.66, 0.38, 0.80)),
    'spikes': ((0.55, 0.08, 0.10), (0.90, 0.35, 0.30)),
}
HAZKIND = {'ddan': 'lava', 'HIDAN': 'lava', 'spot17': 'lava', 'spot18': 'lava', 'spot16': 'lava', 'ganon_tou': 'lava',
           'HAKAdanCH': 'poison'}
import os
SHADE = os.environ.get('DAH_SHADE', '0') == '1'
def render(sc, meshes, col_data, xf, W, H, S, SS, band=None, clip=None, region=None, rooms=None, hrange=None, deep_fill=False, exposure=1.08, shape=None, repair=False, raw=False):
    """meshes: room meshes to colour from. region: pixels this layer may use. Returns (image, silhouette)."""
    Z = S * SS
    load_hd(meshes)
    floor = in_band(col_data['floor'], band)
    zf = poly_height(floor, xf, W, H, Z)
    has = zf > -1e8
    # parts the original map shows on this floor whose ground is further down: use that ground, dimmed
    low = np.zeros_like(has)
    if deep_fill and band is not None and region is not None:
        zl = poly_height(in_band(col_data['floor'], (band[0] - 6000, band[1])), xf, W, H, Z)
        low = ~ndi.binary_dilation(has, iterations=Z) & (zl > -1e8) & region
        zf = np.where(low, zl, zf); has = has | low
    # ignore scenery that sits well above the walkable floor (canopies, torches, statues, ceilings)
    zlim = np.where(has, ndi.grey_dilation(zf, size=(Z, Z)), 1e9)
    shown = []
    for m in meshes:
        if not len(m.P): continue
        sel = m.ny > 0.45
        if band is not None:
            cy = m.Pa[:, :, 1].mean(1); sel &= (cy > band[0] - (6000 if low.any() else 120)) & (cy <= band[1] + 30)
        shown.append((m, sel))
    col, zb, cov = raster_capped(shown, xf, W, H, Z, zlim + 45)
    near = ndi.binary_dilation(cov > 0, iterations=Z)
    mask = has & near
    water = np.zeros_like(mask); depth = np.zeros(mask.shape, np.float32)
    ax, b, a, c = xf
    yy, xx = np.mgrid[0:mask.shape[0], 0:mask.shape[1]]
    wx = ((xx + .5) / Z - b) / ax; wz = ((yy + .5) / Z - c) / a
    for (x0, ys, z0, xl, zl, prop) in col_data['water']:
        room = (prop >> 13) & 0x3F
        if prop & 0x80000 or (rooms is not None and room != 0x3F and room not in rooms): continue
        if band is not None and not (band[0] - 30 < ys <= band[1] + 30): continue
        box = (wx >= x0) & (wx <= x0 + xl) & (wz >= z0) & (wz <= z0 + zl)
        # water shows where the ground (floor or scenery) is under its surface
        ground = np.where(has, zf, np.where(cov > 0, zb, -1e9))
        w = box & (ground > -1e8) & (ground < ys - 4)
        if sc == 'bdan' and room == 14:      # a flat, ankle-deep pool: the whole rectangle is water in game
            w = box
            ground = np.where(w, ys - 10, ground)
            zf = np.where(w, ys - 10, zf); has = has | w      # also no ledge lines across the water
        if band is None or rooms is None: pass
        water |= w; depth[w] = np.maximum(depth[w], ys - ground[w])
    mask |= water & near
    if region is not None: mask &= region
    mask = tidy(mask, Z)
    if shape is not None: mask = shape          # exactly the original game's room shape
    # repair: only holes (nothing to draw) and near-black blobs get the room's own floor texture
    bad = None
    if repair and (cov > 0).any():
        import paint
        dark = (col.mean(2) < 0.065) & (cov > 0)
        dark = ndi.binary_opening(dark, iterations=Z // 2)
        bad = (cov == 0) | dark
        good = ~bad & mask
        if good.sum() > 50:
            fill = paint.base_tile(meshes, floor, mask.shape)
            fill = np.clip(fill * (np.median(col[good], axis=0) / np.maximum(np.median(fill[mask], axis=0), 1e-3)), 0, 1)
            k = np.clip(ndi.gaussian_filter(bad.astype(np.float32), 0.5 * Z) * 1.8, 0, 1)[..., None]
            k = np.where(bad[..., None], 1.0, k)
            col = col * (1 - k) + fill * k
            cov = np.maximum(cov, (bad & mask).astype(cov.dtype))
            zb = np.where(bad & has, zf, zb)
    # fill gaps in the colour from the nearest textured pixel
    if (cov > 0).any():
        _, (iy, ix) = ndi.distance_transform_edt(cov == 0, return_indices=True)
        col = col[iy, ix]; zb = np.where(cov > 0, zb, zb[iy, ix])
    zz = np.where(has, zf, zb)
    # gentle height shading with crisp ledges, no contour lines
    if mask.any():
        lo, hi = hrange if hrange else (np.percentile(zz[mask], 2), np.percentile(zz[mask], 98))
        hn = np.clip((zz - lo) / max(hi - lo, 200), 0, 1)
        col = col * (0.80 + 0.38 * hn[..., None])
    lum = col.mean(2, keepdims=True); col = np.clip((lum + (col - lum) * 1.15) * exposure, 0, 1)
    smooth = ndi.median_filter(np.where(mask, zz, -1e4), size=3)
    drop = ((ndi.maximum_filter(smooth, 3) - smooth) > 40) & mask & ndi.binary_erosion(mask, iterations=2)
    col = col * np.where(ndi.binary_dilation(drop, iterations=max(SS // 2, 1)) & mask, 0.5, 1.0)[..., None]
    if SHADE and mask.any():
        # light from the top-left: slopes facing it are brighter, the ground below a raised edge sits in its shadow
        zmin = np.nanmin(np.where(mask, zz, np.nan))
        zs = ndi.gaussian_filter(np.where(mask, zz, zmin), 0.6 * SS)
        gy, gx = np.gradient(zs)
        steep = np.hypot(gx, gy)
        gentle = (steep < 30.0 * SS) & mask
        slope = np.clip(-(gx + gy) / (1.2 * SS * 6.0), -1, 1) * np.clip(steep / (0.25 * SS), 0, 1)
        col = col * np.where(gentle, 1.0 + 0.45 * slope, 1.0)[..., None]
        # long soft shadow cast down-right from every raised edge, deeper for bigger drops
        reach = int(5 * SS)
        shade = np.zeros(mask.shape, np.float32)
        for t in range(1, reach + 1):
            sh = np.roll(np.roll(zs, t, 0), t, 1)
            drop = np.clip((sh - zs - 40) / 160.0, 0, 1)
            shade = np.maximum(shade, drop * (1.0 - (t - 1) / reach) ** 1.3)
        shade = ndi.gaussian_filter(shade, 0.6 * SS) * mask
        col = col * (1.0 - 0.55 * shade[..., None])
        # dark line right at the foot of a drop, bright lip on the raised side
        edge = ((ndi.maximum_filter(zs, 3) - zs) > 40) & mask
        lip = ((zs - ndi.minimum_filter(zs, 3)) > 40) & mask
        col = col * np.where(edge, 0.72, 1.0)[..., None]
        col = np.clip(col + 0.16 * lip[..., None], 0, 1)
        # height tint: low ground cooler and darker, high ground warmer and lighter
        lo2, hi2 = (hrange if hrange else (np.percentile(zz[mask], 2), np.percentile(zz[mask], 98)))
        hn2 = np.clip((zs - lo2) / max(hi2 - lo2, 150), 0, 1)[..., None]
        col = np.clip(col * (0.86 + 0.20 * hn2) * (np.array([0.94, 0.98, 1.06]) * (1 - hn2) + np.array([1.05, 1.0, 0.93]) * hn2), 0, 1)
    col = np.where((low & ~water)[..., None], col * 0.6, col)
    if water.any():
        deep = np.clip(depth / 250, 0, 1)[..., None]
        wc = np.array([0.22, 0.58, 0.88]) * (1 - deep) + np.array([0.05, 0.22, 0.55]) * deep
        rip = np.clip(noise(mask.shape, 1.6 * SS, 7) - 1.1, 0, 1)[..., None]
        wc = np.clip(wc + rip * 0.18, 0, 1)
        col = np.where(water[..., None], col * (0.28 - 0.18 * deep) + wc * (0.72 + 0.18 * deep), col)
    haz = in_band(col_data['hazard'], band)
    if len(haz):
        zh = poly_height(haz, xf, W, H, Z)
        h = (zh > -1e8) & (zh >= zf - 12) & mask & ~water
        if h.any():
            base, hot = (np.array(v) for v in HAZ[HAZKIND.get(sc, 'spikes')])
            t = np.clip(noise(mask.shape, 2.2 * SS, 11) * 0.5 + 0.2, 0, 1)[..., None]
            col = np.where(h[..., None], base * (1 - t) + hot * t, col)
    if raw: return col, mask, water
    alpha = mask.astype(np.float32)
    if clip is not None: alpha *= clip
    inside = ndi.binary_erosion(alpha > .5, iterations=SS)
    rim = (alpha > .5) & ~inside
    col = np.where(rim[..., None], col * 0.35 + np.array([0.95, 0.86, 0.62]) * 0.65, col)
    ring = ndi.binary_dilation(alpha > .5, iterations=int(1.5 * SS)) & ~(alpha > .5)
    rgb = np.where(ring[..., None], np.array([0.08, 0.05, 0.03]), col)
    A = np.maximum(alpha, ring * 0.95)
    return to_image(rgb, A, SS), alpha > .5
def to_image(rgb, A, SS):
    pre = np.dstack([rgb * A[..., None], A])
    h, w = A.shape
    sm = pre.reshape(h // SS, SS, w // SS, SS, 4).mean((1, 3))
    sm[..., :3] /= np.maximum(sm[..., 3:], 1e-4)
    return Image.fromarray((np.clip(sm, 0, 1) * 255).astype(np.uint8), 'RGBA')
def unseen(sil, SS):
    """Not-visited look: flat dark blue with a thin lighter edge, like the original map."""
    inside = ndi.binary_erosion(sil, iterations=SS)
    rgb = np.where(inside[..., None], np.array([0.07, 0.09, 0.20]), np.array([0.27, 0.34, 0.56]))
    return to_image(rgb, sil.astype(np.float32), SS)
def raster_capped(shown, xf, W, H, Z, zmax):
    """gen.raster, but fragments above zmax are discarded."""
    ax, b, a, c = xf; Wp, Hp = int(W * Z), int(H * Z)
    col = np.zeros((Hp, Wp, 3), np.float32); zb = np.full((Hp, Wp), -1e9, np.float32); cov = np.zeros((Hp, Wp), np.float32)
    for m, sel in shown:
        idx = np.nonzero(sel)[0]; cy = m.Pa[idx, :, 1].mean(1); idx = idx[np.argsort(cy)]
        for i in idx:
            p = m.Pa[i]; X = (p[:, 0] * ax + b) * Z; Y = (p[:, 2] * a + c) * Z
            x0, x1 = max(int(X.min()), 0), min(int(np.ceil(X.max())) + 1, Wp)
            y0, y1 = max(int(Y.min()), 0), min(int(np.ceil(Y.max())) + 1, Hp)
            if x0 >= x1 or y0 >= y1: continue
            d = (Y[1] - Y[2]) * (X[0] - X[2]) + (X[2] - X[1]) * (Y[0] - Y[2])
            if abs(d) < 1e-9: continue
            gx, gy = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
            l0 = ((Y[1] - Y[2]) * (gx - X[2]) + (X[2] - X[1]) * (gy - Y[2])) / d
            l1 = ((Y[2] - Y[0]) * (gx - X[2]) + (X[0] - X[2]) * (gy - Y[2])) / d
            l2 = 1 - l0 - l1; msk = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
            if not msk.any(): continue
            h = l0 * p[0, 1] + l1 * p[1, 1] + l2 * p[2, 1]
            zs = zb[y0:y1, x0:x1]; msk &= (h >= zs - 1) & (h <= zmax[y0:y1, x0:x1])
            if not msk.any(): continue
            vc = l0[..., None] * m.Ca[i, 0] + l1[..., None] * m.Ca[i, 1] + l2[..., None] * m.Ca[i, 2]
            key = m.TEX[i]
            if key and key[0] is None:
                tc = np.ones(msk.shape + (4,), np.float32); tc[..., :3] = (0.45, 0.42, 0.38)
            elif key:
                UVt = m.UVa[i]
                ta = abs((UVt[1, 0] - UVt[0, 0]) * (UVt[2, 1] - UVt[0, 1]) - (UVt[2, 0] - UVt[0, 0]) * (UVt[1, 1] - UVt[0, 1])) / 2
                sc0 = gen.mip(key, 0)[1]
                lod = max(0, int(0.5 * np.log2(max(ta / max(abs(d) / 2, 1e-6), 1e-9)) - np.log2(sc0) + 0.5))
                t, sc = gen.mip(key, min(lod, 10)); th, tw = t.shape[:2]
                u = (l0 * UVt[0, 0] + l1 * UVt[1, 0] + l2 * UVt[2, 0]) / sc
                v = (l0 * UVt[0, 1] + l1 * UVt[1, 1] + l2 * UVt[2, 1]) / sc
                tc = t[np.mod(np.floor(v).astype(int), th), np.mod(np.floor(u).astype(int), tw)].astype(np.float32) / 255
            else:
                tc = np.ones(msk.shape + (4,), np.float32)
            msk &= tc[..., 3] > 0.35
            rgb = tc[..., :3] * np.clip(vc[..., :3] * 1.5, 0.35, 1.6)
            cs = col[y0:y1, x0:x1]; cs[msk] = np.clip(rgb[msk], 0, 1); zs[msk] = h[msk]; cov[y0:y1, x0:x1][msk] = 1
    return col, zb, cov
