"""코드로 도트 그림을 그리는 도구. tools/ending_draw.py 가 쓴다(그림을 새로 그릴 때만 필요하고, 앱을 만들 때는 안 쓴다. scipy 필요)
Cv      도트 하나를 k x k 칸으로 잘게 나눈 그림판. 도형을 겹쳐 칠한 뒤 out() 이 도트마다 가장 많이 덮은 색을 고른다(경계 도트만 두 색을 섞는다)
        외곽선은 긋지 않고, 색은 어두운 것부터 밝은 것까지 4~7 단계 묶음(ramp)을 밝기 0~1 로 골라 쓴다 = 지피티 도트·원작 도트와 같은 결
walk    그림에서 인물만 오려 낸다(색 경계를 넘기 어려운 무작위 걷기)"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi, sparse
from scipy.sparse.linalg import spsolve
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); LUM = np.array((.3, .59, .11))
H = lambda s: tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
HS = lambda t: [H(v) for v in t.split()]                                          # '1c5148 2a6d50' → 색 묶음
class Cv:
    def __init__(s, w, h, k=6):
        s.w, s.h, s.k = w, h, k; s.i = np.zeros((h * k, w * k), np.int32); s.pal = [(0, 0, 0)]; s.ix = {(0, 0, 0): 0}; y, x = np.mgrid[0:h * k, 0:w * k]; s.X = (x + .5) / k; s.Y = (y + .5) / k
    def c(s, col):
        col = tuple(int(v) for v in col)
        if col not in s.ix: s.ix[col] = len(s.pal); s.pal.append(col)
        return s.ix[col]
    def fill(s, m, ramp, l=None):
        """참인 칸을 칠한다. ramp 가 색 하나면 그 색, 색 묶음이면 밝기 l(0~1)로 고른다"""
        if isinstance(ramp[0], (int, np.integer)): s.i[m] = s.c(ramp); return
        n = len(ramp); t = np.array([s.c(q) for q in ramp]); s.i[m] = t[np.clip((np.broadcast_to(l, m.shape)[m] * n).astype(int), 0, n - 1)]
    def poly(s, p): im = Image.new('1', (s.w * s.k, s.h * s.k)); ImageDraw.Draw(im).polygon([(x * s.k, y * s.k) for x, y in p], fill=1); return np.asarray(im).copy()
    def ell(s, cx, cy, rx, ry=None, ang=0): ry = ry or rx; u, v = s.X - cx, s.Y - cy; c, q = np.cos(ang), np.sin(ang); return ((u * c + v * q) / rx) ** 2 + ((-u * q + v * c) / ry) ** 2 <= 1
    def box(s, x0, y0, x1, y1): return (s.X >= x0) & (s.X < x1) & (s.Y >= y0) & (s.Y < y1)
    def line(s, p, w):
        """꺾은선(굵기 w 도트, 끝은 둥글다)"""
        m = np.zeros(s.X.shape, bool)
        for (x0, y0), (x1, y1) in zip(p[:-1], p[1:]): dx, dy = x1 - x0, y1 - y0; t = np.clip(((s.X - x0) * dx + (s.Y - y0) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1); m |= (s.X - x0 - t * dx) ** 2 + (s.Y - y0 - t * dy) ** 2 <= (w / 2) ** 2
        return m
    def noise(s, sc, seed): a = ndi.gaussian_filter(np.random.default_rng(seed).standard_normal((s.h + 8, s.w + 8)), sc)[4:-4, 4:-4]; a = (a - a.min()) / (a.max() - a.min() + 1e-9); return np.kron(a, np.ones((s.k, s.k)))
    def grainy(s, seed, wide=8): return np.kron(np.random.default_rng(seed).random((s.h, s.w // wide)).repeat(wide, 1), np.ones((s.k, s.k)))      # 가로로 긴 결(나무·물)
    def sky(s, cols, y0, y1, seed=1, rough=1.2): s.fill(np.ones(s.X.shape, bool), cols, np.clip((s.Y - y0 + (s.noise(2.2, seed) - .5) * rough * 2) / (y1 - y0), 0, .999))
    def cloud(s, x, y, w, cols, seed=0, flat=.34):
        """뭉게구름: 원 여럿을 합치고 아래는 평평하게. cols = (그늘, 중간, 흰색)"""
        r = np.random.default_rng(seed); n = max(3, int(w / 5)); m = np.zeros(s.X.shape, bool); hh = w * flat
        for i in range(n): f = (i + .5) / n; h = np.sin(np.pi * f) ** .8 * hh * r.uniform(.72, 1.05) + 1.2; m |= s.ell(x + (f - .5) * w * .86, y - h * .45, max(2.2, w / n * .95), h * .62 + .8)
        s.fill(m & (s.Y <= y), cols, np.clip(((y - s.Y) / (hh + 1) + (s.noise(1.4, seed + 5) - .5) * .5) * 1.15, 0, .999))
    def leaves(s, mask, ramp, clumps, seed=0, size=1.5, dens=1.0):
        """잎 덩어리: 어두운 바탕 위에 덩어리(cx, cy, r)마다 왼쪽 위가 밝도록 잎 뭉치를 단계별로 얹는다"""
        r = np.random.default_rng(seed); s.fill(mask, ramp[0]); L = np.full(s.X.shape, -9.); T = len(ramp); k = s.k; ys, xs = np.nonzero(mask[::k, ::k])
        for cx, cy, q in clumps: L = np.maximum(L, 1 - np.hypot((s.X - cx + q * .32) / 1.05, s.Y - cy + q * .42) / (q * 1.25))
        for t in range(1, T):
            th = -.10 + .92 * (t - 1) / (T - 1); n = int(len(ys) * dens * (.62 - .34 * t / T))
            for j in r.integers(0, len(ys), n):
                x, y = xs[j] + r.uniform(0, 1), ys[j] + r.uniform(0, 1); v = L[min(int(y * k), s.h * k - 1), min(int(x * k), s.w * k - 1)]
                if v + r.normal(0, .07) < th: continue
                q = size * r.uniform(.6, 1.15) * (1.05 - .35 * t / T); x0, x1, y0, y1 = [int(max(0, z)) for z in ((x - q * 2) * k, (x + q * 2) * k, (y - q * 2) * k, (y + q * 2) * k)]
                w = (slice(y0, y1), slice(x0, x1)); m = (((s.X[w] - x) / (q * 1.25)) ** 2 + ((s.Y[w] - y) / (q * .85)) ** 2 <= 1) & mask[w]; s.i[w][m] = s.c(ramp[t])
    def out(s):
        k = s.k; b = s.i.reshape(s.h, k, s.w, k).transpose(0, 2, 1, 3).reshape(s.h * s.w, k * k); P = np.array(s.pal, float); o = np.zeros((len(b), 3)); same = (b == b[:, :1]).all(1); o[same] = P[b[same, 0]]
        for j in np.nonzero(~same)[0]: u, n = np.unique(b[j], return_counts=True); z = np.argsort(-n)[:2]; o[j] = P[u[z[0]]] if n[z[0]] / (k * k) >= .64 else (P[u[z]] * n[z][:, None]).sum(0) / n[z].sum()
        return o.reshape(s.h, s.w, 3).round().astype(np.uint8)
def layer(s):
    """투명 바탕에 그린 그림판 → (색, 얹을 자리). 가장자리 도트에 바탕이 섞이지 않게 덮은 색 가운데 가장 많은 것만 쓴다"""
    k = s.k; a = s.out(); b = (s.i != 0).reshape(s.h, k, s.w, k).mean((1, 3)); f = b >= .5; q = s.i.reshape(s.h, k, s.w, k).transpose(0, 2, 1, 3).reshape(s.h * s.w, k * k); P = np.array(s.pal)
    for y, x in zip(*np.nonzero(f & (b < .999))): v = q[y * s.w + x]; u, n = np.unique(v[v != 0], return_counts=True); a[y, x] = P[u[n.argmax()]]
    return a, f
def put(dst, a, m, x=0, y=0): h, w = dst.shape[:2]; ys, xs = np.nonzero(m); Y, X = ys + y, xs + x; ok = (Y >= 0) & (Y < h) & (X >= 0) & (X < w); dst[Y[ok], X[ok]] = a[ys[ok], xs[ok]]; return dst
def flat(c, d): return put(d, *layer(c))
def ramp(a, m, cols, lo, hi): t = np.clip((a[m].astype(float) @ LUM - lo) / (hi - lo), 0, 1) * (len(cols) - 1); i = np.minimum(t.astype(int), len(cols) - 2); C = np.array(cols, float); a[m] = (C[i] + (C[i + 1] - C[i]) * (t - i)[:, None]).round(); return a      # 명암 차례를 지키며 색만 갈아입힌다
def near(a, bad, ok): i = ndi.distance_transform_edt(~ok, return_distances=False, return_indices=True); a[bad] = a[i[0][bad], i[1][bad]]; return a                                            # bad 자리를 가장 가까운 ok 자리의 색으로
def rim(a, m, test): bad = m & ~ndi.binary_erosion(m, iterations=2, border_value=1) & test(a.astype(int)); return near(a, bad, m & ~bad)                                                       # 오려 낸 가장자리에 남은 옛 배경 색을 없앤다
def heal(a, z, ok=None):
    """z 자리를 둘레 색으로 매끈하게 메운다. ok = 둘레로 삼아도 되는 화소(머리카락·눈썹은 뺀다)"""
    ok = (np.ones(z.shape, bool) if ok is None else ok) & ~z; ys, xs = np.nonzero(z)
    if not len(ys): return a
    i = ndi.distance_transform_edt(~ok, return_distances=False, return_indices=True); b = a[i[0], i[1]].astype(float); w = (slice(max(0, ys.min() - 1), ys.max() + 2), slice(max(0, xs.min() - 1), xs.max() + 2)); u, zz = b[w], z[w]
    for _ in range(60): p = np.pad(u, ((1, 1), (1, 1), (0, 0)), mode='edge'); u[zz] = ((p[2:, 1:-1] + p[:-2, 1:-1] + p[1:-1, 2:] + p[1:-1, :-2]) / 4)[zz]
    b[w] = u; a[z] = b[z].round(); return a
def fillsmall(m, k): l, _ = ndi.label(~m); s = np.bincount(l.ravel()); return m | ((s[l] <= k) & ~m)
def biggest(m, diag=False): l, _ = ndi.label(m, np.ones((3, 3)) if diag else None); return l == np.bincount(l.ravel())[1:].argmax() + 1
def word(t):
    """갈무리11 은 12 칸 크기로 써야 획이 온전하다(11 로 쓰면 '사'의 가지가 빠진다)"""
    f = ImageFont.truetype(root + '/android/assets/galmuri11.ttf', 12); im = Image.new('1', (len(t) * 14 + 8, 18)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((2, 2), t, font=f, fill=1); m = np.asarray(im); ys, xs = np.nonzero(m); return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def thick(t, size, cut=84):
    """현수막의 굵은 글자(획이 도트 두 칸): 글자마다 참/거짓 그림, 빈칸은 None"""
    f = ImageFont.truetype(root + '/android/assets/pretendard.ttf', size * 4); out = []
    try: f.set_variation_by_axes([800])
    except Exception: pass
    for ch in t:
        if ch == ' ': out.append(None); continue
        im = Image.new('L', (size * 8, size * 8), 0); ImageDraw.Draw(im).text((size * 2, size), ch, font=f, fill=255); a = np.asarray(im).astype(float); h, w = a.shape[0] // 4, a.shape[1] // 4; out.append(a[:h * 4, :w * 4].reshape(h, 4, w, 4).mean((1, 3)) > cut)
    ys = np.nonzero(np.any([o.any(1) for o in out if o is not None], 0))[0]; cols = lambda o: np.nonzero(o.any(0))[0]; return [None if o is None else o[ys.min():ys.max() + 1, cols(o).min():cols(o).max() + 1] for o in out]
def inside(shape, pts): im = Image.new('L', (shape[1] * 4, shape[0] * 4), 0); ImageDraw.Draw(im).polygon([(x * 4 + 2, y * 4 + 2) for x, y in pts], fill=255); return np.asarray(im.resize((shape[1], shape[0]), Image.BOX)) > 127
def grown(m, r): return ndi.binary_dilation(m, iterations=r) if r > 0 else ndi.binary_erosion(m, iterations=-r, border_value=1)
def walk(a, fg, bg, beta=60.):
    """씨앗(fg = 확실한 인물, bg = 확실한 배경)에서 걸어 나가 나머지 화소를 가른다 → 인물이면 참"""
    h, w = a.shape[:2]; f = a.astype(float) / 255; n = h * w; I = np.arange(n).reshape(h, w); E = []
    for p, q, d in ((I[:, :-1], I[:, 1:], f[:, :-1] - f[:, 1:]), (I[:-1], I[1:], f[:-1] - f[1:]), (I[:-1, :-1], I[1:, 1:], (f[:-1, :-1] - f[1:, 1:]) * 1.4), (I[:-1, 1:], I[1:, :-1], (f[:-1, 1:] - f[1:, :-1]) * 1.4)): E.append((p.ravel(), q.ravel(), (np.exp(-beta * (d ** 2).sum(-1)) + 1e-5).ravel()))
    P, Q, G = (np.concatenate(z) for z in zip(*E)); L = sparse.coo_matrix((np.r_[-G, -G], (np.r_[P, Q], np.r_[Q, P])), (n, n)).tocsr(); L = L + sparse.diags(-np.asarray(L.sum(1)).ravel()); s = (fg | bg).ravel(); u = ~s; x = fg.ravel().astype(float); x[u] = spsolve(L[u][:, u].tocsc(), -L[u][:, s] @ x[s]); return (x > .5).reshape(h, w)
def small(a, bg, px, ncol, seed_edge=1):
    """큰 그림 a(바탕 = bg)를 px 화소가 도트 하나가 되게 줄인다. 칸마다 가장 많은 색을 고른다 → (색, 자리)"""
    h, w = int(a.shape[0] / px), int(a.shape[1] / px); im = Image.fromarray(a).quantize(ncol, kmeans=2, dither=0); P = np.array(im.getpalette()[:ncol * 3]).reshape(-1, 3); I = np.asarray(im); o = np.zeros((h, w, 3), np.uint8); m = np.zeros((h, w), bool); e = seed_edge
    for j in range(h):
        for k in range(w):
            s = (slice(int(j * px) + e, int((j + 1) * px)), slice(int(k * px) + e, int((k + 1) * px))); b = ~bg[s]
            if b.mean() < .5: continue
            m[j, k] = True; u, c = np.unique(I[s][b], return_counts=True); z = np.argsort(-c)[:2]; o[j, k] = P[u[z[0]]] if c[z[0]] / c.sum() > .5 or len(z) < 2 else (P[u[z]] * c[z][:, None]).sum(0) / c[z].sum()
    return o, m
