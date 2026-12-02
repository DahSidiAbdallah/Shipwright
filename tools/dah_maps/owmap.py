"""Outdoor corner maps: the real terrain with its HD textures, fitted into the original game's map shapes.

1. render the scene from above (real ground, roofs, bridges, water, lava);
2. line it up with the original drawing (a small stretch / shift, then a gentle local bend);
3. cut it to the original outline; any spot with nothing to show gets the same kind of ground from that map;
4. add the original wall / building lines, thin, so the textures stay the main thing."""
import io, copy
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.optimize import minimize
from skimage.registration import optical_flow_tvl1
import art

S, OUTS = 8, 4                       # working and final pixels per original pixel
WATER = {0: {5}, 3: {5}, 4: {5}, 6: {5}, 7: {5}, 8: {5}, 9: {5}, 14: {5}, 21: {5}, 22: {5}}
LAVA = {16: {3}, 19: {5}}
# These paths and slopes are grey textures that the game colours at run time; give them back their earth colour.
EARTH = {0: (0.80, 0.66, 0.44), 1: (0.76, 0.62, 0.43), 4: (0.80, 0.68, 0.46), 15: (0.74, 0.57, 0.39), 14: (0.84, 0.71, 0.50),
         18: (0.78, 0.60, 0.40),
         17: (0.74, 0.62, 0.42), 19: (0.70, 0.55, 0.36), 23: (0.93, 0.76, 0.47)}


def original(raw, w, h):
    a = np.frombuffer(raw[-(w * h // 2):], np.uint8)
    return np.dstack([a >> 4, a & 15]).reshape(h, w)


def smooth(m, sigma, level=0.5):
    big = np.kron(m.astype(np.float32), np.ones((S, S), np.float32))
    return ndi.gaussian_filter(big, sigma * S) > level


def iou(a, b):
    return (a & b).sum() / max((a | b).sum(), 1)


def affine(m, p, order):
    """p = (kx, ky, dx, dy): scale about the origin then shift, in working pixels."""
    kx, ky, dx, dy = p
    return ndi.affine_transform(m, [1 / ky, 1 / kx], offset=[-dy / ky, -dx / kx], order=order, mode='nearest')


def align(mask, sil):
    """Where each pixel of the original shape should take its colour from. Returns (rows, cols)."""
    near = ndi.binary_dilation(sil, iterations=5 * S)
    small = lambda m: m[::4, ::4]
    def cost(p):
        kx, ky, dx, dy = p
        if not (0.9 < kx < 1.1 and 0.9 < ky < 1.1 and abs(dx) < 6 * S and abs(dy) < 6 * S): return 1.0
        w = affine(mask.astype(np.float32), p, 1) > 0.5
        return 1 - iou(small(w & near), small(sil))
    start = np.array([1.0, 1.0, 0.0, 0.0])
    r = minimize(cost, start, method='Nelder-Mead', options=dict(
        xatol=1e-3, fatol=1e-5, maxiter=400, initial_simplex=[start] + [start + d for d in np.diag([.03, .03, 12, 12])]))
    p = r.x if r.fun < cost(start) else start
    yy, xx = np.mgrid[0:sil.shape[0], 0:sil.shape[1]].astype(np.float64)
    rows, cols = (yy - p[3]) / p[1], (xx - p[2]) / p[0]
    # gentle local bend so the real outline meets the drawn one
    moved = (affine(mask.astype(np.float32), p, 1) > 0.5) & near
    def sdf(m):
        m = m[::2, ::2]
        d = ndi.distance_transform_edt(m) - ndi.distance_transform_edt(~m)
        return np.clip(d / (2.5 * S), -1, 1)
    v, u = optical_flow_tvl1(sdf(sil), sdf(moved), attachment=8)
    flow = []
    for f in (v, u):
        f = np.clip(ndi.gaussian_filter(f, 1.2 * S) * 2, -4 * S, 4 * S)
        flow.append(np.asarray(Image.fromarray(f.astype(np.float32)).resize((sil.shape[1], sil.shape[0]), Image.BILINEAR)))
    br = ndi.map_coordinates(rows, [yy + flow[0], xx + flow[1]], order=1, mode='nearest')
    bc = ndi.map_coordinates(cols, [yy + flow[0], xx + flow[1]], order=1, mode='nearest')
    take = lambda a, b: ndi.map_coordinates(mask.astype(np.float32), [a, b], order=1) > 0.5
    if iou(take(br, bc) & near, sil) > iou(take(rows, cols) & near, sil):
        return br, bc
    return rows, cols


def quilt(col, good, shape, seed):
    """Fill an area with ground taken from the good pixels of the same kind (square patches, softly blended)."""
    P = 5 * S
    full = ndi.uniform_filter(good.astype(np.float32), P)
    ys, xs = np.nonzero(full > 0.97)
    if not len(ys):
        _, (iy, ix) = ndi.distance_transform_edt(~good, return_indices=True)
        return col[iy, ix]
    rng = np.random.RandomState(seed)
    out = np.zeros(shape + (3,), np.float32); wsum = np.zeros(shape + (1,), np.float32)
    ramp = np.minimum(np.arange(1, P + 1), np.arange(P, 0, -1)).astype(np.float32)
    win = np.outer(ramp, ramp)[..., None]
    for y in range(-P // 2, shape[0], P // 2):
        for x in range(-P // 2, shape[1], P // 2):
            k = rng.randint(len(ys)); sy, sx = ys[k] - P // 2, xs[k] - P // 2
            patch = col[max(sy, 0):sy + P, max(sx, 0):sx + P]
            y0, x0 = max(y, 0), max(x, 0)
            y1, x1 = min(y + patch.shape[0], shape[0]), min(x + patch.shape[1], shape[1])
            if y1 <= y0 or x1 <= x0: continue
            sl = (slice(y0 - y, y1 - y), slice(x0 - x, x1 - x))
            out[y0:y1, x0:x1] += patch[sl] * win[sl]; wsum[y0:y1, x0:x1] += win[sl]
    return out / np.maximum(wsum, 1e-6)


# Hyrule Castle and Outside Ganon's Castle: the real scene as it is, cut to the original outline (no added lines)
REAL = (14, 19)


def ganon_castle(meshes, xf, w, h, tilt=0.75):
    """The castle's own model, seen from above and a little from the front so its towers read. Returns (rgb, alpha)."""
    pts = np.concatenate([m.Pa.reshape(-1, 3, 3) for m in meshes if len(m.P)])
    top = pts[pts[:, :, 1].max(1) > 3700]                        # the spire marks the castle's axis
    cx, cz = np.median(top[:, :, 0]), np.median(top[:, :, 2])
    ct, st = np.cos(tilt), np.sin(tilt)
    Z, big = S * 2, []
    for m in meshes:
        if not len(m.P): continue
        P = m.Pa.reshape(-1, 3, 3)
        sel = (np.hypot(P[:, :, 0] - cx, P[:, :, 2] - cz).max(1) < 900) & (P[:, :, 1].min(1) > 500)
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-6
        q = copy.copy(m)
        x, y, z = P[:, :, 0] - cx, P[:, :, 1] - 2000, P[:, :, 2] - cz
        q.Pa = np.stack([x, y * ct + z * st, z * ct - y * st], 2).astype(np.float32).reshape(m.Pa.shape)
        light = 0.75 + 0.55 * np.abs(n @ np.array([-0.55, 0.65, 0.52]))
        q.Ca = np.clip(m.Ca * light.reshape((-1,) + (1,) * (m.Ca.ndim - 1)), 0, 1).astype(np.float32)
        big.append((q, sel))
    local = (xf[0], w / 2, xf[2], h / 2)                        # same scale as the map, centred
    col, _, cov = art.raster_capped(big, local, w, h, Z, np.full((h * Z, w * Z), 1e9))
    lab, _ = ndi.label(cov > 0)                                  # drop loose bits that float apart from the castle
    parts = np.bincount(lab.ravel()); parts[0] = 0
    cov = np.where((parts > 0.03 * parts.sum())[lab], cov, 0)
    ys, xs = np.nonzero(cov > 0)
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    k = min(15.0 * S / (box[3] - box[1]), 14.0 * S / (box[2] - box[0]))      # fit inside the ring
    size = (int((box[2] - box[0]) * k), int((box[3] - box[1]) * k))
    shrink = lambda a: np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).crop(box).resize(
        size, Image.LANCZOS), np.float32) / 255
    a = shrink((cov > 0).astype(np.float32))
    return np.clip(shrink(col * (cov > 0)[..., None]) / np.maximum(a, 1e-3)[..., None] * 1.15, 0, 1), a


def _tilted(meshes, tilt):
    """Meshes seen from above and a little from the front, with simple face lighting."""
    ct, st = np.cos(tilt), np.sin(tilt); out = []
    for m in meshes:
        if not len(m.P): continue
        P = m.Pa.reshape(-1, 3, 3)
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-6
        q = copy.copy(m); x, y, z = P[:, :, 0], P[:, :, 1], P[:, :, 2]
        q.Pa = np.stack([x, y * ct + z * st, z * ct - y * st], 2).astype(np.float32).reshape(m.Pa.shape)
        light = 0.8 + 0.35 * np.abs(n @ np.array([-0.55, 0.65, 0.52]))
        q.Ca = np.clip(m.Ca * light.reshape((-1,) + (1,) * (m.Ca.ndim - 1)), 0, 1).astype(np.float32)
        out.append((q, np.ones(len(P), bool)))
    return out


def lon_lon_ranch(meshes, tilt=0.75):
    """The ranch scene itself (house, stable, tower, fenced track, walls). Returns (rgb, alpha) of a large picture."""
    big = _tilted(meshes, tilt)
    pts = np.concatenate([q.Pa.reshape(-1, 3) for q, _ in big])
    mn, mx = pts.min(0), pts.max(0)
    k = 1100 / max(mx[0] - mn[0], mx[2] - mn[2]); ox, oz = 50 - k * mn[0], 50 - k * mn[2]
    col, _, cov = art.raster_capped(big, (k, ox, k, oz), 1200, 1200, 1, np.full((1200, 1200), 1e9))
    # keep what is inside the ranch walls (the ground squares outside them are never walked)
    wall = [(135, 545), (320, 310), (620, 275), (620, 128), (780, 122), (780, 62), (940, 55), (945, 105), (912, 285),
            (1070, 500), (1090, 530), (1070, 750), (1030, 885), (825, 985), (455, 985), (230, 875), (130, 725)]
    inside = Image.new('L', (1200, 1200), 0); ImageDraw.Draw(inside).polygon(wall, fill=255)
    a = (cov > 0) & (np.asarray(inside) > 0)
    big_col = col.copy()
    # the race track is a grey texture the game colours when it runs: give it its earth colour
    lum = col.mean(2); sat = (col.max(2) - col.min(2)) / np.maximum(col.max(2), 1e-3)
    track = ndi.binary_opening((sat < 0.14) & (lum > 0.78), iterations=3)
    yy = np.arange(1200)[:, None]
    track &= (yy > 360) & (yy < 720)
    grey = np.clip(ndi.gaussian_filter(track.astype(np.float32), 1.0), 0, 1)[..., None]
    col = col * (1 - grey) + np.array([0.80, 0.64, 0.42], np.float32) * (0.55 + 0.45 * lum)[..., None] * grey
    # the paddock fence is far thinner than a map pixel: trace it along its real line
    f = [(310, 505), (420, 425), (820, 425), (928, 505), None, (310, 620), (420, 697), (820, 697), (928, 620)]
    im = Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    for part in (f[:4], f[5:]):
        p = part
        d.line(p, fill=(70, 46, 24), width=24, joint='curve'); d.line(p, fill=(236, 208, 150), width=11, joint='curve')
    ring = wall + wall[:1]                # the stone wall round the ranch, wide enough to survive the shrink
    d.line(ring, fill=(128, 98, 66), width=34, joint='curve'); d.line(ring, fill=(196, 166, 118), width=12, joint='curve')
    col = np.asarray(im, np.float32) / 255
    a = np.asarray(inside) > 0
    a = ndi.binary_dilation(a, iterations=14)
    ys, xs = np.nonzero(a); y0, x0 = ys.min(), xs.min(); H, W = ys.max() + 1 - y0, xs.max() + 1 - x0
    cut = np.s_[y0:y0 + H, x0:x0 + W]
    # the three buildings, cut out of the same picture so they can be shown larger than life
    plain = np.asarray(Image.fromarray((np.clip(big_col, 0, 1) * 255).astype(np.uint8)), np.float32) / 255
    houses = []
    for bx0, by0, bx1, by1 in ((618, 125, 788, 304), (820, 105, 910, 304), (228, 735, 312, 892)):
        p0, p1 = (bx0, by0), (bx1, by1)
        sl = np.s_[p0[1]:p1[1], p0[0]:p1[0]]
        houses.append((plain[sl], ((p0[1] + p1[1]) / 2 - y0) / H, ((p0[0] + p1[0]) / 2 - x0) / W,
                       (p1[0] - p0[0]) / W, (p1[1] - p0[1]) / H))
    return col[cut], a[cut].astype(np.float32), houses


def drawbridge(mesh):
    """The castle town drawbridge, from its own model, seen from straight above. Returns (rgb, alpha)."""
    P = mesh.Pa.reshape(-1, 3, 3); k = 0.6
    col, _, cov = art.raster_capped([(mesh, np.ones(len(P), bool))], (k, 108.0, k, 6.0), 216, 258, 1,
                                    np.full((258, 216), 1e9))
    ys, xs = np.nonzero(cov > 0); cut = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    col = col[cut]
    col = np.clip(col / max(float(col.mean()), 1e-3) * 0.50, 0, 1) * 0.5 + np.array([0.30, 0.20, 0.11], np.float32)
    col = col * np.array([1.08, 0.98, 0.85], np.float32)
    return np.clip(col, 0, 1), np.ones(col.shape[:2], np.float32)


def fit_picture(rgb, a, size):
    """Shrink a large picture to `size` (w, h) working pixels."""
    def sh(x):
        return np.asarray(Image.fromarray((np.clip(x, 0, 1) * 255).astype(np.uint8)).resize(size, Image.LANCZOS),
                          np.float32) / 255
    al = sh(a)
    return np.clip(sh(rgb * a[..., None]) / np.maximum(al, 1e-3)[..., None], 0, 1), al


def stamp(out, rgb, a, y, x, edge):
    """Put a picture centred on (y, x) with a dark edge `edge` pixels wide."""
    y0, x0 = int(round(y - a.shape[0] / 2)), int(round(x - a.shape[1] / 2))
    cut = np.s_[y0:y0 + a.shape[0], x0:x0 + a.shape[1]]
    fa = np.zeros(out.shape[:2], np.float32); fa[cut] = a
    fc = np.zeros(out.shape, np.float32); fc[cut] = rgb
    dark = np.clip(ndi.gaussian_filter(ndi.binary_dilation(fa > 0.5, iterations=edge).astype(np.float32), 0.8), 0, 1)
    out = out * (1 - 0.85 * dark[..., None]) + np.array([0.09, 0.06, 0.03], np.float32) * 0.85 * dark[..., None]
    return out * (1 - fa[..., None]) + fc * fa[..., None]


INK = np.array([0.16, 0.11, 0.06], np.float32)       # the colour of the original wall lines
PATH = np.array([0.76, 0.65, 0.44], np.float32)      # the field's dirt paths


def blend(out, colour, alpha):
    a = np.clip(alpha, 0, 1)[..., None]
    return out * (1 - a) + colour * a


def field_detail(out, sil, col, mask, water, img, height, pick):
    """Hyrule Field, checked against the real scene: whole river, the small bridge, the stairs to Kakariko,
    the ledges and fences the old drawing leaves out, and a light touch of hill shading."""
    H, W = sil.shape
    uu, vv = (np.arange(W)[None, :] + .5) / S, (np.arange(H)[:, None] + .5) / S      # map pixels
    onto = lambda a: pick(a.astype(np.float32), 1) > 0.5                              # scene picture -> drawing
    drawn = smooth((img == 15) & ndi.binary_erosion(img > 1, structure=np.ones((3, 3))), 0.30, 0.66)

    # hill shading (light from the north-west), very gentle
    known = height > -1e8
    _, (iy, ix) = ndi.distance_transform_edt(~known, return_indices=True)
    z = ndi.gaussian_filter(height[iy, ix], 1.4 * S)
    gy, gx = np.gradient(z)
    rise = (gx + gy) / max(float(np.percentile(np.hypot(gx, gy)[known], 92)), 1e-3)
    level = (z - np.median(z[known])) / max(float(np.percentile(z[known], 95) - np.percentile(z[known], 5)), 1)
    shade = np.clip(1 + 0.085 * np.clip(rise, -1, 1) + 0.07 * np.clip(level, -1, 1), 0.86, 1.13)
    shade = pick(shade.astype(np.float32), 1)
    land = sil & ~onto(water)
    out = np.where(land[..., None], np.clip(out * shade[..., None], 0, 1), out)

    # ledges and fences: the dark rock and wood strips in the real scene that the old drawing does not have
    r, g, b = col[..., 0], col[..., 1], col[..., 2]
    lum = col.mean(2)
    dark = (lum < 0.47) & (g < r * 1.07) & (b < r * 1.05) & (uu > 33) & ndi.binary_erosion(mask, iterations=S // 2) & ~water
    dark &= ~((np.abs(uu - 34) < 9) & (np.abs(vv - 32) < 9))                          # the ranch hole
    dark = onto(dark) & sil & ~ndi.binary_dilation(drawn, iterations=int(1.6 * S))
    lab, n = ndi.label(dark, structure=np.ones((3, 3)))
    for k, box in enumerate(ndi.find_objects(lab), 1):
        if np.hypot(box[0].stop - box[0].start, box[1].stop - box[1].start) < 3 * S: dark[box][lab[box] == k] = False
    ledge = np.clip(ndi.gaussian_filter(ndi.binary_dilation(dark).astype(np.float32), 1.0) * 1.4, 0, 1)
    out = blend(out, INK, ledge * 0.40)

    # the stairs up to Kakariko
    r, g, b = col[..., 0], col[..., 1], col[..., 2]
    stairs = mask & (uu > 64.3) & (uu < 70.5) & (vv > 4.5) & (vv < 9.2) & ~((g > b * 1.2) & (g > r * 0.97)) & ~water
    stairs = onto(ndi.binary_opening(stairs, iterations=1))
    sil = sil | stairs
    soft = np.clip(ndi.gaussian_filter(stairs.astype(np.float32), 1.0), 0, 1)
    yy, xx = np.mgrid[0:H, 0:W]
    steps = np.where(((xx - yy) % 9) < 3, 0.80, 1.0)[..., None]                       # across the climb
    out = blend(out, PATH * steps, soft * 0.95)

    # the river, unbroken: join the stretches the old outline pinches off, along the real course
    # points given on the 3x preview picture (x, y)
    pv = [(642, 146), (668, 130), (690, 108), (706, 119), (726, 137), (755, 171), (790, 192), (822, 201),
          (846, 211), (868, 228)]
    pts = [((x - 20) / 1.5, (y - 30) / 1.5) for x, y in pv]
    line = Image.new('L', (W, H), 0)
    ImageDraw.Draw(line).line(pts, fill=255, width=int(1.25 * S), joint='curve')
    new = np.asarray(line) > 127
    blue = (out[..., 2] > out[..., 0] * 1.3) & sil
    fill = quilt(out, ndi.binary_erosion(blue, iterations=2), sil.shape, 3)
    sil = sil | new
    out = blend(out, fill, np.clip(ndi.gaussian_filter((new & ~blue).astype(np.float32), 1.0) * 1.2, 0, 1))
    bank = ndi.binary_dilation(new | blue, iterations=3) & ~(new | blue) & sil & (uu > 38) & (vv < 30)
    out = blend(out, INK, ndi.gaussian_filter(bank.astype(np.float32), 1.0) * 0.28)

    # the small bridge over the north-east river, laid across the flow
    (x1, y1), (x2, y2) = pts[4], pts[5]
    bx, by = (x1 + x2) / 2, (y1 + y2) / 2
    ax_, ay_ = np.array([x2 - x1, y2 - y1]) / np.hypot(x2 - x1, y2 - y1)
    yy, xx = np.mgrid[0:H, 0:W]
    along = (xx - bx) * ax_ + (yy - by) * ay_; across = -(xx - bx) * ay_ + (yy - by) * ax_
    deck = (np.abs(along) < 0.8 * S) & (np.abs(across) < 1.5 * S)
    sil = sil | deck
    out = blend(out, INK, ndi.gaussian_filter(ndi.shift(deck.astype(np.float32), (3, 3), order=0), 1.5) * ~deck * 0.45)
    wood = np.array([0.70, 0.57, 0.38], np.float32) * np.where((np.floor(across / 4) % 2) == 0, 1.0, 0.86)[..., None]
    out = np.where(deck[..., None], wood, out)
    rails = deck & (np.abs(along) > 0.8 * S - 3)
    out = blend(out, INK, ndi.gaussian_filter(rails.astype(np.float32), 0.7) * 0.7)
    return sil, out


def draw(i, img, col, mask, water, stock, castle=None, ranch=None, bridge=None, height=None):
    """col / mask / water: the top-down render at S pixels per map pixel. stock: textures for missing kinds."""
    sil = smooth(img > 1, 0.42, 0.46)
    holes, n = ndi.label(ndi.binary_fill_holes(sil) & ~sil)       # pin-prick holes read as dirt
    for k in range(1, n + 1):
        if i == 0 and (holes == k).sum() < 7 * S * S: sil |= holes == k
    rows, cols = align(mask, sil)
    pick = lambda a, order: ndi.map_coordinates(a, [rows, cols], order=order, mode='nearest')
    c = np.dstack([pick(col[..., k], 1) for k in range(3)])
    raw_c = c                             # untinted colours, used to find the paths
    if i in EARTH:
        lum = c.mean(2); sat = (c.max(2) - c.min(2)) / np.maximum(c.max(2), 1e-3)
        low = 0.30 if i == 15 else 0.52
        grey = np.clip((0.30 - sat) / 0.12, 0, 1) * np.clip((lum - low) / 0.10, 0, 1)
        grey = grey[..., None]
        c = c * (1 - grey) + np.clip(c * np.array(EARTH[i], np.float32) * 1.05, 0, 1) * grey
    have = ndi.binary_erosion(pick(mask.astype(np.float32), 1) > 0.5, iterations=2)
    wet = pick(water.astype(np.float32), 1) > 0.5
    have &= c.mean(2) > 0.06                                   # black gaps in the scenery
    fill = (img > 1) & (img != 15)
    _, (iy, ix) = ndi.distance_transform_edt(~fill, return_indices=True)
    full = img[iy, ix]
    out = c.copy()
    for v in np.unique(full[img > 1]):
        region = smooth(full == v, 0.4, 0.45)
        liquid = 'water' if v in WATER.get(i, ()) else 'lava' if v in LAVA.get(i, ()) else None
        agree = have & ~(wet ^ (liquid == 'water'))
        if liquid == 'lava':
            agree = np.zeros_like(have)                        # lava surfaces are often not floor: always draw it
        elif i in LAVA:
            agree &= ~((c[..., 0] > 0.55) & (c[..., 2] < 0.25) & (c[..., 0] > c[..., 1] * 1.25))
        good = agree & ndi.binary_erosion(region & sil, iterations=S // 2)
        if good.sum() > 40 * S * S:
            ref = quilt(c, good, sil.shape, int(v) + i)
        else:
            ref = stock(liquid or int(v), sil.shape)
        # keep the real render where it shows the right kind of ground, blend into the filler elsewhere
        keep = np.clip(ndi.gaussian_filter((agree & region).astype(np.float32), 0.35 * S) * 1.6 - 0.3, 0, 1)
        keep *= agree
        part = c * keep[..., None] + ref * (1 - keep[..., None])
        soft = np.clip(ndi.gaussian_filter(region.astype(np.float32), 0.12 * S), 0, 1)[..., None]
        out = out * (1 - soft) + part * soft
    if i in (6, 18):                      # tiny black specks left by posts and gaps
        lum = out.mean(2)
        spots, n = ndi.label((ndi.grey_closing(lum, size=(S, S)) - lum > 0.16) & sil)
        small = np.isin(spots, [k for k, a in enumerate(np.bincount(spots.ravel())) if k and a < 0.8 * S * S])
        small = ndi.binary_dilation(small, iterations=2)
        _, (sy, sx) = ndi.distance_transform_edt(small, return_indices=True)
        out = np.where(small[..., None], ndi.gaussian_filter(out[sy, sx], (1.5, 1.5, 0)), out)
    if i == 8:                            # the fountain: calm the hard-edged patches in the water
        wm = (smooth(full == 5, 0.4, 0.45) & sil).astype(np.float32)
        calm = ndi.gaussian_filter(out * wm[..., None], (1.6 * S, 1.6 * S, 0)) / np.maximum(
            ndi.gaussian_filter(wm, 1.6 * S), 1e-3)[..., None]
        k = (ndi.gaussian_filter(wm, 0.25 * S) * wm * 0.7)[..., None]
        out = out * (1 - k) + calm * k
    # maps whose old drawing marks no water still show the game's real pools
    if i not in WATER:
        pool = np.clip(ndi.gaussian_filter((wet & sil).astype(np.float32), 0.12 * S), 0, 1)[..., None]
        out = out * (1 - pool) + c * pool
    if i == 0:      # Hyrule Field: one even meadow (the hill slopes smear when seen from above)
        r, g, b = out[..., 0], out[..., 1], out[..., 2]
        green = ndi.binary_opening((g > b * 1.12) & (g > r * 0.97) & ~wet & sil, iterations=1)
        south = green & (np.arange(sil.shape[0])[:, None] > 55 * S)
        # soft random patches of the real field, blended so there is no repeat and no seam
        P = 10 * S; H = P // 2
        score = ndi.uniform_filter(south.astype(np.float32), P)
        ys, xs = np.nonzero(score > 0.9)
        ok = (ys >= H) & (ys < sil.shape[0] - H) & (xs >= H) & (xs < sil.shape[1] - H); ys, xs = ys[ok], xs[ok]
        mean = out[south].mean(0)
        rng = np.random.default_rng(7)
        acc = np.zeros(out.shape, np.float32); w2 = np.zeros(sil.shape, np.float32)
        win = np.outer(np.hanning(P), np.hanning(P)).astype(np.float32) + 1e-4
        for y in range(-H, sil.shape[0], H):
            for x in range(-H, sil.shape[1], H):
                j = rng.integers(len(ys)); block = out[ys[j] - H:ys[j] + H, xs[j] - H:xs[j] + H] - mean
                y0, x0 = max(y, 0), max(x, 0); y1, x1 = min(y + P, sil.shape[0]), min(x + P, sil.shape[1])
                cut = np.s_[y0 - y:y1 - y, x0 - x:x1 - x]
                acc[y0:y1, x0:x1] += block[cut] * win[cut][..., None]; w2[y0:y1, x0:x1] += win[cut] ** 2
        grass = np.clip(mean + 0.8 * acc / np.sqrt(w2)[..., None], 0, out.max())
        print('meadow patches', len(ys))
        k = np.clip(ndi.gaussian_filter(green.astype(np.float32), 0.3 * S) * 1.5 - 0.2, 0, 1)[..., None]
        out = out * (1 - k) + grass * k
    # the drained lake bed comes out sea-green: make it mud, so it can't be mistaken for water
    if i == 21:
        bed = np.clip(ndi.gaussian_filter(np.kron((full == 7).astype(np.float32), np.ones((S, S))), 0.2 * S), 0, 1)[..., None]
        lum = out.mean(2, keepdims=True)
        out = out * (1 - bed) + np.clip(lum / 0.52 * np.array([0.60, 0.50, 0.34], np.float32), 0, 1) * bed
    # the original wall / building lines: thin and light, with a faint shadow
    # (the outer edge already has its rim, so only the lines inside the shape are added)
    inner = ndi.binary_erosion(img > 1, structure=np.ones((3, 3)))
    ring_px = None
    if ranch is not None:                 # the ring in the old drawing is the ranch wall: the ranch replaces it
        lab, n = ndi.label((img == 15) & inner, structure=np.ones((3, 3)))
        cy, cx = np.array(img.shape) * (0.45, 0.43)
        sizes = [(np.hypot(*(np.array(ndi.center_of_mass(lab == j)) - (cy, cx))), j) for j in range(1, n + 1)
                 if (lab == j).sum() > 20]
        j = min(sizes)[1]; ys, xs = np.nonzero(lab == j)
        ring_px = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
        print('ring', ring_px)
    line = smooth((img == 15) & inner, 0.30, 0.66) & sil
    soft = np.clip(ndi.gaussian_filter(line.astype(np.float32), 0.07 * S) * 1.3, 0, 1)[..., None]
    light = np.clip(ndi.gaussian_filter(ndi.shift(line.astype(np.float32), (2, 2), order=0), 0.08 * S), 0, 1)
    out = np.clip(out + (light * ~line * 0.16)[..., None], 0, 1)
    out = out * (1 - 0.46 * soft) + np.array([0.16, 0.11, 0.06], np.float32) * 0.46 * soft
    if i in REAL:
        out = raw_c
    if castle is not None:                # Ganon's castle, from its real model, in the middle of the original ring
        rgb, a = castle
        y0, x0 = 15 * S - a.shape[0] // 2, 28 * S - a.shape[1] // 2
        cut = np.s_[y0:y0 + a.shape[0], x0:x0 + a.shape[1]]
        full_a = np.zeros(sil.shape, np.float32); full_a[cut] = a
        full_c = np.zeros(sil.shape + (3,), np.float32); full_c[cut] = rgb
        halo = np.clip(ndi.gaussian_filter(ndi.binary_dilation(full_a > 0.5, iterations=4).astype(np.float32), 2), 0, 1)
        out = out * (1 - 0.7 * halo[..., None])
        out = out * (1 - full_a[..., None]) + full_c * full_a[..., None]
    if i == 0 and height is not None:
        sil, out = field_detail(out, sil, col, mask, water, img, height, pick)
    if bridge is not None:                # the drawbridge, larger than life so it reads, across a whole moat
        rgb, a, (wx, wz), xf = bridge
        ty, tx = (xf[2] * wz + xf[3]) * S, (xf[0] * wx + xf[1]) * S
        yy, xx = np.mgrid[0:sil.shape[0], 0:sil.shape[1]]
        by, bx = np.unravel_index(np.argmin((rows - ty) ** 2 + (cols - tx) ** 2 + (yy - ty) ** 2 * 1e-4), sil.shape)
        near = (np.abs(xx - bx) < 6.5 * S) & (np.abs(yy - by) < 3.5 * S)
        sy, sx = yy - (by - ty), xx - (bx - tx)
        real = ndi.map_coordinates(water.astype(np.float32), [sy, sx], order=1) > 0.5
        moat = ndi.binary_opening(near & real, iterations=6) & ~(sil & wet)
        wcol = np.dstack([ndi.map_coordinates(col[..., k], [sy, sx], order=1) for k in range(3)])
        seen = sil & wet & (out[..., 2] > out[..., 0] * 1.3)      # match the river colour already on the map
        if seen.any(): wcol = wcol * (np.median(out[seen], 0) / np.maximum(np.median(wcol[moat], 0), 1e-3))
        out = np.where(moat[..., None], np.clip(wcol, 0, 1), out)
        pw, ph = int(3.0 * S), int(4.2 * S)
        y0, x0 = int(by - ph / 2), int(bx - pw / 2)
        deck = np.zeros_like(sil); deck[y0:y0 + ph, x0:x0 + pw] = True
        sil = sil | moat | deck
        # a short stretch of the path that leads onto the bridge
        road = np.zeros(sil.shape, np.float32)
        road[y0 + ph:y0 + ph + int(2.6 * S), int(bx - 0.65 * S):int(bx + 0.65 * S)] = 1
        road *= np.clip(1 - (yy - (y0 + ph + 0.8 * S)) / (1.8 * S), 0, 1) * sil
        out = blend(out, PATH, ndi.gaussian_filter(road, 2.0) * 0.9)
        out = blend(out, INK, ndi.gaussian_filter(ndi.shift(deck.astype(np.float32), (3, 3), order=0), 2.0) * ~deck * 0.45)
        rgb, _ = fit_picture(rgb, a, (pw, ph))
        grain = rgb.mean(2, keepdims=True) - rgb.mean()
        wood = np.clip(np.array([0.66, 0.52, 0.34], np.float32) + grain * 0.45, 0, 1)
        for j in range(1, 6):
            y = int(j * ph / 6); wood[y - 1:y + 1] *= 0.82
        out[y0:y0 + ph, x0:x0 + pw] = wood
        rails = np.zeros(sil.shape, np.float32)
        rails[y0:y0 + ph, x0:x0 + 3] = 1; rails[y0:y0 + ph, x0 + pw - 3:x0 + pw] = 1
        out = blend(out, INK, ndi.gaussian_filter(rails, 0.8) * 0.65)
        print('bridge at', by / S, bx / S)
    if ring_px is not None:
        y0, x0 = ring_px[0] * S, ring_px[2] * S
        H, W = (ring_px[1] - ring_px[0]) * S, (ring_px[3] - ring_px[2]) * S
        _, _, houses = ranch
        # the paddock track, painted like the field paths
        pts = [(.42, .56), (.50, .49), (.72, .49), (.84, .57), (.84, .70), (.72, .79), (.50, .79), (.42, .70)]
        tr = Image.new('L', (sil.shape[1], sil.shape[0]), 0)
        p = [(x0 + u * W, y0 + v * H) for u, v in pts]
        ImageDraw.Draw(tr).line(p + p[:2], fill=255, width=int(0.75 * S), joint='curve')
        out = blend(out, PATH, ndi.gaussian_filter(np.asarray(tr, np.float32) / 255, 1.6) * 0.85)
        # stable, house, tower: (width, height, centre) as parts of the ring
        field = out[sil].mean(0)
        for pic, (w, h, u, v) in zip((houses[0][0], houses[1][0], houses[2][0]),
                                     ((.34, .27, .37, .27), (.22, .36, .70, .27), (.13, .26, .26, .66))):
            solid = pic.mean(2) > 0.04
            if pic.shape[1] < pic.shape[0]:      # house and tower: drop the grass around them
                grassy = (pic[..., 1] > pic[..., 2] * 1.15) & (pic[..., 1] > pic[..., 0] * 0.95)
                solid &= ~grassy
                solid = ndi.binary_fill_holes(ndi.binary_closing(solid, iterations=5))
            solid = ndi.binary_opening(solid, iterations=2).astype(np.float32)
            rgb, al = fit_picture(pic, solid, (int(w * W), int(h * H)))
            if rgb.shape[1] >= rgb.shape[0]:     # stable boards: brown them so they differ from the grass
                rgb = rgb * np.array([1.05, 0.86, 0.68], np.float32)
            lum = rgb.mean(2, keepdims=True)
            rgb = lum + (rgb - lum) * 0.8        # the same muted, olive light as the rest of the map
            rgb = np.clip((rgb - 0.5) * 0.85 + 0.49, 0, 1) * 0.86 + field * 0.14
            fa = np.zeros(sil.shape, np.float32); fc = np.zeros(out.shape, np.float32)
            ty, tx = int(y0 + v * H - al.shape[0] / 2), int(x0 + u * W - al.shape[1] / 2)
            cut = np.s_[ty:ty + al.shape[0], tx:tx + al.shape[1]]
            fa[cut] = al; fc[cut] = rgb
            hard = fa > 0.5
            shade = ndi.gaussian_filter(ndi.shift(hard.astype(np.float32), (4, 4), order=0), 2.0) * ~hard
            out = blend(out, INK, shade * 0.5)
            out = out * (1 - fa[..., None]) + fc * fa[..., None]
            edge = ndi.binary_dilation(hard, iterations=2) & ~ndi.binary_erosion(hard, iterations=1)
            out = blend(out, INK, ndi.gaussian_filter(edge.astype(np.float32), 0.8) * 0.5)
    # same rim and dark edge as before
    inside = ndi.binary_erosion(sil, iterations=2)
    rim = sil & ~inside
    out = np.where(rim[..., None], out * 0.35 + np.array([0.95, 0.86, 0.62]) * 0.65, out)
    ring = ndi.binary_dilation(sil, iterations=4) & ~sil
    out = np.where(ring[..., None], np.array([0.08, 0.05, 0.03]), out)
    return art.to_image(out, np.maximum(sil.astype(np.float32), ring * 0.95), S // OUTS)


# Lost Woods and Haunted Wasteland are blank squares in the original: the game keeps them a mystery
BLANK = {10: (0.20, 0.31, 0.09), 13: (0.88, 0.77, 0.49)}


def blank(i, img):
    sil = smooth(img > 1, 0.42, 0.46)
    box = np.zeros_like(sil)                    # the original square runs off the frame: keep it just inside
    m = int(4.5 * S); box[m:-m, m:-m] = True
    sil &= box
    grain = ndi.gaussian_filter(art.noise(sil.shape, 3.0 * S, i), 0.4 * S)
    grain = np.clip(grain / max(float(grain.std()), 1e-3), -2, 2)[..., None]
    out = np.clip(np.array(BLANK[i], np.float32) * (1 + 0.035 * grain), 0, 1)
    inside = ndi.binary_erosion(sil, iterations=2)
    out = np.where((sil & ~inside)[..., None], out * 0.35 + np.array([0.95, 0.86, 0.62]) * 0.65, out)
    ring = ndi.binary_dilation(sil, iterations=4) & ~sil
    out = np.where(ring[..., None], np.array([0.08, 0.05, 0.03]), out)
    return art.to_image(out, np.maximum(sil.astype(np.float32), ring * 0.95), S // OUTS)


def stock(kind, shape, ground):
    """Plain texture for a kind of ground the render has none of."""
    name, level = {'water': ('spot00_sceneTex_020818', 0.95), 'lava': ('spot17_room_1Tex_00CBD8', 1.0)}.get(kind, (None, 1))
    if name is None:
        return ground
    if kind == 'lava':                       # the same bright lava as on the dungeon maps
        t = np.clip(art.noise(shape, 2.2 * 2, 11) * 0.5 + 0.2, 0, 1)[..., None]
        base, hot = (np.array(v, np.float32) for v in art.HAZ['lava'])
        return base * (1 - t) + hot * t
    path = next(n for n in art.HDSET if n.endswith('/' + name + '.png'))
    px = 14 * S
    t = np.asarray(Image.open(io.BytesIO(art.HDZIP.read(path))).convert('RGB').resize((px, px), Image.LANCZOS),
                   np.float32) / 255
    t = np.tile(t, (shape[0] // px + 1, shape[1] // px + 1, 1))[:shape[0], :shape[1]] * level
    if kind == 'water':
        t = t * 0.35 + np.array([0.14, 0.40, 0.70], np.float32) * 0.65
    return t
