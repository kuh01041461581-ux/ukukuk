"""들어가서 걷는 안쪽 지도(위에서 비스듬히 본 화면, 1배 176x176 = 2배 352x352)를 찍는 도구. 좌표는 모두 2배 화소.
사람 키가 54화소쯤인 화면이라 도시 지도용(pixel_hd*)보다 다섯 배쯤 큰 그림이다."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_hd import H, mul, noise
W = 352
P = lambda s: [H(c) for c in s.split()]
def mix(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
def ramp(pal, t):
    """0(밝음)~1(어두움) → 색표에서 고른 색(계단식)"""
    return pal[int(max(0, min(len(pal) - 1, t * len(pal))))]
class Cv:
    def __init__(s, base=None, w=W, h=W):
        s.w, s.h = w, h; s.A = np.zeros((h, w, 3)) if base is None else np.asarray(base)[..., :3].astype(float).copy(); s.new = np.zeros((h, w), bool); s.keep = np.zeros((h, w), bool); s.sharp = False
    def px(s, x, y, c):
        x, y = int(np.floor(x)), int(np.floor(y))
        if c is not None and 0 <= x < s.w and 0 <= y < s.h: s.A[y, x] = c[:3]; s.new[y, x] = True; s.keep[y, x] = s.sharp
    def get(s, x, y): return tuple(s.A[min(s.h - 1, max(0, int(y))), min(s.w - 1, max(0, int(x)))])
    def dim(s, x, y, f, tint=None):
        """이미 있는 색을 어둡게/밝게(그림자·불빛)"""
        x, y = int(np.floor(x)), int(np.floor(y))
        if 0 <= x < s.w and 0 <= y < s.h: s.A[y, x] = np.clip(s.A[y, x] * f if tint is None else s.A[y, x] * (1 - f) + np.array(tint) * f, 0, 255); s.new[y, x] = True
    def rect(s, x0, y0, x1, y1, f):
        for y in range(int(y0), int(y1)):
            for x in range(int(x0), int(x1)): s.px(x, y, f(x, y) if callable(f) else f)
    def inside(s, pts):
        X, Y = np.meshgrid(np.arange(s.w) + .5, np.arange(s.h) + .5); r = np.zeros((s.h, s.w), bool); n = len(pts)
        for i in range(n):
            (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
            if y0 == y1: continue
            r ^= ((Y >= min(y0, y1)) & (Y < max(y0, y1))) & (X < x0 + (Y - y0) * (x1 - x0) / (y1 - y0))
        return r
    def fill(s, m, f):
        for y, x in np.argwhere(m): s.px(x, y, f(x, y) if callable(f) else f)
    def poly(s, pts, f): s.fill(s.inside(pts), f)
    def ell(s, cx, cy, rx, ry, f):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                u, v = (x + .5 - cx) / rx, (y + .5 - cy) / ry
                if u * u + v * v <= 1: s.px(x, y, f(u, v, x, y) if callable(f) else f)
    def shade(s, cx, cy, rx, ry, f=.72):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                d = ((x + .5 - cx) / rx) ** 2 + ((y + .5 - cy) / ry) ** 2
                if d <= 1 and (d < .7 or (x + y) & 1): s.dim(x, y, f)
    def line(s, pts, c, w=1):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = int(max(abs(x1 - x0), abs(y1 - y0), 1) * 2)
            for i in range(n + 1):
                x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
                for a in range(w):
                    for b in range(w): s.px(x + a - (w - 1) / 2, y + b - (w - 1) / 2, c)
    def glyphs(s, src, word, x, y, ink, gap=1, sh=None):
        """여러 줄 문자열로 된 글자들. (x,y)=왼쪽 위"""
        for ox, oy, col in (((1, 1, sh),) if sh else ()) + ((0, 0, ink),):
            X = x; s.sharp = True
            for ch in word:
                R = src[ch].strip('\n').split('\n')
                for v, r in enumerate(R):
                    for u, q in enumerate(r):
                        if q == '#': s.px(X + u + ox, y + v + oy, col(v, len(R)) if callable(col) else col)
                X += max(map(len, R)) + gap
            s.sharp = False
        return X - gap - x
def spline(pts, n=240, closed=False):
    from scipy.interpolate import splev, splprep
    x, y = np.array(pts + (pts[:1] if closed else []), float).T; t, _ = splprep([x, y], s=0, per=closed, k=min(3, len(pts) - 1)); return list(zip(*splev(np.linspace(0, 1, n), t)))
def border(A):
    """가장자리 16화소를 고운 디더로 검게(원작의 점무늬 테두리를 2배 해상도로)"""
    B = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.; h, w = A.shape[:2]; y, x = np.mgrid[:h, :w]; d = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)); t = np.clip((d - 2) / 15., 0, 1); r = A.copy(); r[t <= B[y % 4, x % 4] * .98] = 0; r[d < 3] = 0; return r
# ---- 공통 소품
WOOD = P('d8a068 b47c48 8c5830 643c20 40241a')
LEAFG = P('a8d83c 78bc24 509c1c 347c18 1c5814 0c3c10')
def ball(c, x, y, rx, ry, pal=LEAFG, sd=0, spots=None):
    """둥근 덤불(잎 뭉치): (x,y)=가운데"""
    def f(u, v, X, Y):
        k = .5 + (u * .45 + v * .8) * .52 + (noise(X // 2, Y // 2, sd) - .5) * .26 + (noise(X, Y, sd + 3) - .5) * .12
        if spots and noise(X // 2, Y // 2, sd + 9) > .86 and k < .74: return spots[0] if (X + Y) & 1 else spots[1]
        return ramp(pal, k)
    c.ell(x, y, rx, ry, f)
def planter(c, x, y, r=20, spots=None, sd=0, stone=P('d8d4dc b4b0bc 8c8898 646074 403c50')):
    """돌 화분에 둥근 나무: (x,y)=화분 바닥 가운데"""
    c.shade(x + 3, y - 1, r + 4, 7)
    for u in range(-r, r + 1):
        e = (1 - (u / r) ** 2) ** .5; b = y - 7 + 7 * e
        for v in range(12): c.px(x + u, b - v, ramp(stone, .16 + (u / r + 1) * .3 + (0 if v > 8 else .14)) if v != 8 else stone[4])
    ball(c, x, y - 21, r - 1, 13, sd=sd, spots=spots)
def rope(c, pts, post=17, col=('e84848', 'a01c28')):
    """금빛 기둥과 붉은 줄(안전선). pts=기둥 밑자리들"""
    R = [H(q) for q in col]; G = P('fff0a8 e8bc48 a87828')
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) or 1
        for i in range(n + 1):
            t = i / n; x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t; s = 4 * t * (1 - t) * 6; (int(x) + int(y)) % 2 or c.dim(x + 2, y + 1, .86); c.px(x, y - post + 3 + s, R[0]); c.px(x, y - post + 4 + s, R[1])
    for (x, y) in pts:
        c.shade(x + 1, y + 1, 5, 2.4)
        for u in range(-3, 4): c.px(x + u, y, G[1] if u < 1 else G[2]); (abs(u) < 3) and c.px(x + u, y - 1, G[0] if u < 0 else G[1])
        for v in range(1, post): c.px(x - 1, y - v, G[0]); c.px(x, y - v, G[1]); c.px(x + 1, y - v, G[2])
        c.ell(x + .5, y - post, 2.4, 2.4, lambda u, v, X, Y: G[0] if u + v < -.2 else G[1] if u + v < .8 else G[2])
# ---- 바깥 풍경(익산천·미륵산·서동공원) 소품. 풀빛은 원작 a0~a2 의 색표
GRN = P('b6e000 8cd000 5cb400 3c9a00 1c7c08 045c08 003c04')
STONE = P('f4f4f0 d0d0cc a8a8b0 80808c 5c5c6c 3c3c4c')
def smooth(seed, sc):
    """0~1 사이의 부드러운 얼룩"""
    from scipy import ndimage as ND
    r = ND.gaussian_filter(np.random.RandomState(seed).rand(W, W), sc, mode='wrap'); return (r - r.min()) / (r.max() - r.min())
def base(path):
    """원작 그림을 2배로 키우고, 가장자리 점무늬 테두리는 안쪽 그림으로 메운다(테두리는 나중에 다시 두른다)"""
    from PIL import Image
    import pixup as PU
    a = np.asarray(Image.open(path).convert('RGBA')).copy(); h, w = a.shape[:2]; y, x = np.mgrid[:h, :w]; ry, rx = np.clip(np.where(y < 8, 16 - y, np.where(y > h - 9, 2 * h - 18 - y, y)), 0, h - 1), np.clip(np.where(x < 8, 16 - x, np.where(x > w - 9, 2 * w - 18 - x, x)), 0, w - 1)
    m = (a[..., :3].sum(-1) == 0) & (np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)) < 8); ring = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)) < 6; a = np.where((m | ring)[..., None], a[ry, rx], a); a[..., 3] = 255
    return np.asarray(PU.up(Image.fromarray(a.astype(np.uint8), 'RGBA')))[..., :3].astype(float)
def grass(c, m, sd=1, t0=.42, amp=.5, flowers=0):
    """풀밭: 큰 얼룩 + 비스듬한 풀결"""
    A, B = smooth(sd, 7), smooth(sd + 50, 2)
    def f(x, y):
        k = t0 + (A[y, x] - .5) * amp + (B[y, x] - .5) * amp * .5 + (.07 if (x + y * 2 + int(A[y, x] * 40)) % 7 < 2 else 0)
        if flowers and noise(x // 2, y // 2, sd + 4) > 1 - flowers: return (H('fffce8'), H('ffe048'), H('f8a8d0'))[(x // 2 * 7 + y // 2 * 3) % 3]
        return ramp(GRN, k)
    c.fill(m, f)
def tuft(c, x, y, h=7, sd=0, pal=GRN):
    for i in range(5):
        a = (i - 2) * .32 + (noise(i, sd, 3) - .5) * .3
        for v in range(int(h * (.7 + .4 * noise(i, sd, 5)))): c.px(x + a * v, y - v, pal[4 - min(3, v * 4 // h)])
def silver(c, x, y, h=26, n=7, sd=0, dark=False):
    """억새: 가는 줄기와 은빛 이삭. (x,y)=밑동"""
    T = P('fffcec f0e4c4 d8c494 b09868') if not dark else P('f0dcb4 d8bc88 b4945c 8c6c40')
    for i in range(n):
        q = (i - (n - 1) / 2) / max(1, n / 2); L = h * (.72 + .4 * noise(i, sd, 5)); lean = q * 9 + 5 * (noise(i, sd, 7) - .3); G_ = P('8cc83c 5c9c24 3c7818 24500c')
        for v in range(int(L)):
            t = v / L; X = x + q * 5 + lean * t * t; c.px(X, y - v, G_[3 - min(3, int(t * 3.6))])
            if t < .55 and v % 5 == i % 5: [c.px(X + s * k, y - v + k // 2 - 2, G_[1 + (k > 2)]) for s in ((1,) if q > 0 else (-1,)) for k in range(1, 5)]
        X, Y = x + q * 5 + lean, y - L
        for v in range(int(h * .34)): w = 1.7 * np.sin((v + 1) / (h * .34 + 1) * np.pi) + .4; s = 1 if lean > 0 else -1; xx = X + s * v * .45 - s * 2; [c.px(xx + u, Y + v - 3 + abs(v - 2) * .1, T[0 if u * s < -.4 else 1 if v < h * .2 else 2]) for u in np.arange(-w, w + .5)]; c.px(xx - s * (w + .6), Y + v - 3, T[3]) if v % 2 else None
def cattail(c, x, y, h=24, n=6, sd=0):
    """부들·갈대: 넓은 잎과 갈색 이삭"""
    G_ = P('a8d848 70b428 489018 2c6c10 184808')
    for i in range(n):
        q = (i - (n - 1) / 2) / max(1, n / 2); L = h * (.7 + .45 * noise(i, sd, 5)); lean = q * 8 + 4 * (noise(i, sd, 7) - .5); hd = noise(i, sd, 9) > .55
        for v in range(int(L)):
            t = v / L; X = x + q * 5 + lean * t * t; k = G_[3 - min(3, int(t * 4))]; c.px(X, y - v, k); (t < .7) and c.px(X + 1, y - v, G_[4] if t < .25 else G_[3])
        if hd: X, Y = x + q * 5 + lean, y - L; [c.px(X + u, Y + v, P('b47840 8c5428 603414')[u + (v > 4)]) for v in range(7) for u in (0, 1)]; c.px(X, Y - 1, G_[1]); c.px(X, Y - 2, G_[1])
def boulder(c, x, y, rx, ry, sd=0, pal=STONE, moss=0.):
    """화강암 바위: 면이 꺾인 덩어리. (x,y)=바닥 가운데"""
    c.shade(x + rx * .16, y, rx * 1.12, ry * .34, .66); R = np.random.RandomState(sd + 7); n = 5 + int(rx / 9); F = [(R.uniform(-.8, .8), R.uniform(-.9, .55), R.uniform(-.16, .16)) for _ in range(n)]
    def f(u, v, X, Y):
        e = np.arctan2(v, u); d = (u * u + v * v) ** .5; lim = 1 - .10 * abs(np.sin(e * 2.5 + sd)) - .05 * abs(np.sin(e * 5.3 + sd * 2))
        if d > lim: return None
        D = sorted((((u - a) ** 2 + (v - b) ** 2, a, b, k) for a, b, k in F)); a, b, k = D[0][1:]; q = .34 + a * .24 + b * .36 + k + (noise(X, Y, sd) - .5) * .1
        if D[1][0] - D[0][0] < .035: q += .16
        if d > lim - .1 and v > .1: q += .2
        if moss and v < -.1 and noise(X // 3, Y // 2, sd + 2) < moss: return GRN[3] if (X + Y) & 1 else GRN[4]
        return ramp(pal, q)
    c.ell(x, y - ry * .86, rx, ry, f)
def post(c, x, y, h=16, w=2, pal=WOOD):
    c.shade(x + 2, y, w + 3, 2)
    for v in range(h):
        for u in range(-w, w + 1): c.px(x + u, y - v, pal[0] if v > h - 3 else pal[1 if u < 0 else 2 if u < w else 3])
def ropeway(c, pts, h=15):
    """나무 말뚝과 굵은 밧줄 울타리"""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) or 1
        for z in (h - 4, h - 10):
            for i in range(n + 1): t = i / n; x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t - z + 4 * t * (1 - t) * 3; c.px(x, y, H('f0dcac') if (int(x) + int(y)) % 3 else H('c8a468')); c.px(x, y + 1, H('946c3c'))
    for (x, y) in pts: post(c, x, y, h)
def logsteps(c, x0, x1, y0, y1, n, edge=True):
    """통나무 계단: 디딤 흙 + 앞 통나무"""
    E = P('e0c890 ccb078 b49660 947444')
    for i in range(n):
        a, b = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n
        c.rect(x0, a, x1, b, lambda x, y: WOOD[0] if y == int(b) - 5 else WOOD[1] if y == int(b) - 4 else WOOD[2] if y == int(b) - 3 else WOOD[3] if y == int(b) - 2 else WOOD[4] if y == int(b) - 1 else E[int(noise(x // 2, y, 4) * 1.7) + (1 if y < a + 2 else 0)])
        for x in (x0 + 3, x1 - 4): [c.px(x + u, b - 5 + v, WOOD[1 if u == 0 else 3]) for u in (0, 1) for v in range(4)]
    if edge:
        for y in range(int(y0), int(y1)): c.px(x0 - 1, y, WOOD[3]); c.px(x1, y, WOOD[4]); c.dim(x1 + 1, y, .8); c.dim(x1 + 2, y, .88)
def gravel(c, m, sd=3, pal=P('e8d8a8 dcc994 ccb67e b49c68')):
    """마사토 길"""
    A = smooth(sd, 6); c.fill(m, lambda x, y: ramp(pal, .3 + (A[y, x] - .5) * .5 + (noise(x, y, sd) - .5) * .28))
def stork(c, x, y, s=1, up=True):
    """황새: 흰 몸에 검은 날개깃, 붉은 다리. (x,y)=발. s=1 오른쪽 보기"""
    WH = P('ffffff f0f0f4 d0d4e0 a8b0c8'); BK = P('485060 242838')
    for u in (-1, 3): [c.px(x + s * u, y - v, H('e04838') if v % 6 else H('a02818')) for v in range(12)]; c.px(x + s * (u + 1), y, H('e04838'))
    c.ell(x + s * 1, y - 16, 8, 5, lambda u, v, X, Y: ramp(WH, .3 + v * .45)); c.ell(x - s * 5, y - 15, 6, 3.4, lambda u, v, X, Y: BK[0] if v < -.2 else BK[1])
    if up:
        for v in range(11): X = x + s * (7 + (v * .25 if v < 6 else 1.5 - (v - 6) * .3)); [c.px(X + u, y - 18 - v, WH[0 if u * s >= 0 else 2]) for u in (-1, 0, 1)]
        hx, hy = x + s * 8, y - 30
    else:
        for v in range(9): X, Y = x + s * (8 + v * .8), y - 17 + v * .9; [c.px(X, Y + u, WH[0 if u < 1 else 2]) for u in (-1, 0, 1)]
        hx, hy = x + s * 16, y - 8
    c.ell(hx + .5, hy, 3, 2.6, lambda u, v, X, Y: WH[0] if v < .3 else WH[2]); c.px(hx + s, hy - 1, H('181c28')); [c.px(hx + s * (3 + k), hy + (k // 3 if up else k // 2 + 1), H('30343c') if k % 2 else H('505868')) for k in range(8)]
def duck(c, x, y, s=1, drake=True):
    B = P('d8b890 b08c60 806038'); W_ = P('ffffff e0e8f0 b0c0d0'); c.shade(x, y + 1, 9, 2.4, .8)
    c.ell(x, y - 3, 7.5, 3.8, lambda u, v, X, Y: ramp(W_ if drake else B, .3 + v * .45)); c.ell(x - s * 2, y - 4, 4.6, 2.4, lambda u, v, X, Y: ramp(B, .4 + v * .3)); c.ell(x + s * 6, y - 8, 3, 2.8, lambda u, v, X, Y: (H('48b070') if v < -.1 else H('207048')) if drake else B[1]); drake and [c.px(x + s * u, y - 6, W_[0]) for u in (4, 5, 6, 7)]
    c.px(x + s * 7, y - 9, H('101820')); [c.px(x + s * (9 + k), y - 7, H('f0b030')) for k in range(3)]
    for k in range(5, 13): c.px(x - s * k, y + 1 + (k % 3 == 0), H('dcf4ff'))
def sign(c, x, y, src, word, adv_gap=2, bg=('2c64a4', '1c4478'), ink='ffffff', legs=12, pad=(5, 4), rim='f4f8ff', wood=False):
    """기둥 둘에 얹은 표지판. (x,y)=왼쪽 기둥 밑. 되돌림: 폭"""
    R = [src[ch].strip('\n').split('\n') for ch in word]; w = sum(max(map(len, r)) for r in R) + adv_gap * (len(R) - 1) + pad[0] * 2; h = max(map(len, R)) + pad[1] * 2; B = [H(q) for q in bg]
    for X in (x + 4, x + w - 6): c.shade(X + 2, y, 5, 2); [c.px(X + u, y - v, (WOOD if wood else STONE)[1 + u + (0 if wood else 1)]) for v in range(legs + 2) for u in (0, 1, 2)]
    y0 = y - legs - h; c.rect(x + 1, y0 + h, x + w + 1, y0 + h + 1, H('20242c'))
    c.rect(x, y0, x + w, y0 + h, lambda X, Y: H(rim) if X in (x, x + w - 1) or Y in (y0, y0 + h - 1) else B[0 if (not wood and Y < y0 + h // 2) or (wood and (Y - y0) % 5) else 1])
    c.glyphs(src, word, x + pad[0], y0 + pad[1], H(ink), adv_gap, sh=mul(B[1], .6)); return w
PINE = P('a4cc3c 68a42c 3c8024 205f20 104420 082c18')
def pine(c, x, y, h=60, sd=0, lean=6, w=20):
    """소나무: 붉은 줄기가 굽고 솔잎이 층층이. (x,y)=밑동"""
    T = P('e09c70 bc7048 905034 5c3022'); c.shade(x + 5, y, w * .8, 5, .66); X = lambda t: x + lean * t + 3.4 * np.sin(t * 5 + sd); top = h * .84
    for v in range(int(top)):
        t = v / h; hw = 3.4 * (1 - t * .72) + (2.4 if v < 3 else 0); [c.px(X(t) + u, y - v, ramp(T, .32 + u / hw * .34 + (.2 if (v + int(u)) % 5 == 0 else 0))) for u in np.arange(-hw, hw + .5)]
    L = [(-.62, .40, .56, .13), (.60, .52, .56, .13), (-.40, .64, .62, .14), (.36, .76, .60, .14), (-.04, .90, .62, .15)]
    for i, (dx, t, rx, ry) in enumerate(L):
        cx, cy = X(t) + dx * w * (.85 + .3 * noise(i, sd, 3)), y - h * t; c.line([(X(t - .08), y - h * (t - .08)), (cx, cy + 2)], T[2], 2); RX, RY = w * (rx + .3), h * (ry + .015)
        for q, (ox, oy) in enumerate(((0, 0), (-RX * .42, RY * .25), (RX * .42, RY * .3))):
            def f(u, v, a, b):
                d = u * u + v * v
                if d > .74 and noise(a, b, sd + i) > .52: return None
                return ramp(PINE, .40 + v * .46 + u * .10 + (noise(a, b // 2, sd + q) - .5) * .34 + (.12 if (a * 2 + b) % 5 == 0 else 0))
            c.ell(cx + ox, cy + oy, RX * (.72 if q else .8), RY * (.8 if q else 1), f)
def bamboo(c, x0, x1, y0, y1, sd=0):
    """대나무숲(구룡마을): 곧은 마디 줄기와 처진 잎"""
    B = P('d4e870 a4c848 6c9c2c 3c6c1c 1c4414'); R = np.random.RandomState(sd)
    c.rect(x0, y0, x1, y1, lambda x, y: B[4] if noise(x // 2, y // 5, sd) > .4 else H('0c2c10'))
    for i, x in enumerate(np.arange(x0 + 1, x1, 5.2)):
        t0 = y0 - 14 + R.uniform(0, 16); s = R.uniform(-.03, .03); ph = R.randint(0, 11)
        for y in range(int(t0), y1): X = x + (y1 - y) * s; k = (y + ph) % 13; [c.px(X + u, y, B[3] if k == 0 else B[0] if k == 1 else (B[0], B[1], B[2], B[3])[u]) for u in range(4)]
    for i in range(int((x1 - x0) * 1.9)):
        x, y = R.uniform(x0 - 5, x1 + 4), y0 - 18 + R.beta(1.1, 2.0) * (y1 - y0) * .95; s = R.choice((-1, 1)); L = R.randint(6, 11); q = R.choice((0, 1, 1, 2, 2, 3))
        for k in range(L): c.px(x + s * k, y + k * k * .07 + k * .35, B[q]); 1 < k < L - 2 and c.px(x + s * k, y + k * k * .07 + k * .35 + 1, B[min(4, q + 1)])
def cairn(c, x, y, h=30, sd=0):
    """돌탑"""
    c.shade(x + 3, y, h * .46, 4); v = 0; i = 0
    while v < h:
        t = v / h; w = h * .36 * (1 - t) + 3; r = 3 + noise(i, sd, 3) * 2
        n = max(1, int(w / 5))
        for k in range(n): cx = x + ((k + .5) / n - .5) * 2 * w * .86; c.ell(cx, y - v - r, w / n + 1.2, r + .6, lambda u, q, a, b: ramp(STONE, .28 + u * .22 + q * .36 + noise(k, i, sd) * .16) if u * u + q * q < .82 else STONE[4])
        v += r * 1.55; i += 1
def standstone(c, x, y, w, h, src, word, ink='a83020', sd=3):
    """글자를 새긴 자연석(세로쓰기). (x,y)=바닥 가운데"""
    c.ell(x, y - 2, w * .9, 6, lambda u, v, X, Y: ramp(STONE, .5 + u * .2 + v * .25 + (noise(X // 2, Y // 2, sd) - .5) * .3)); c.shade(x + 5, y + 1, w * .9, 5)
    for v in range(h):
        t = v / h; hw = w / 2 * (1 - .10 * t - (.9 * ((t - .84) / .16) ** 2 if t > .84 else 0)) + 1.2 * np.sin(v * .4 + sd); off = 1.5 * np.sin(t * 3)
        for u in np.arange(-hw, hw + .5): c.px(x + u + off, y - 3 - v, ramp(STONE, .16 + (u / hw + 1) * .26 + (.16 if u > hw - 2 else 0) + (noise(int(x + u) // 2, v // 2, sd) - .5) * .16))
    yy = y - 3 - h + int((h - len(word) * 11) / 2) + 2
    for ch in word: R = src[ch].strip('\n').split('\n'); c.glyphs(src, [ch], x - max(map(len, R)) // 2 + 1, yy, H(ink), 0, sh=STONE[0]); yy += len(R) + 1
TILE = P('b4bccc 8890a8 606880 444a62 2c3046')
def hanok(c, x, y, w=84, wall=20, roof=26, base_h=9, doors=3, name=None):
    """기와집 앞모습(암자·정자각). (x,y)=기단 앞면 왼쪽 아래"""
    RD, DR, PA = P('d86848 b04830 803020 4c1c18'), P('3c9c78 2c7860 1c5448'), P('fff4d8 ecdcb4 ccb888'); cx = x + w / 2; c.shade(cx + 6, y, w * .58, 7)
    c.rect(x - 4, y - base_h, x + w + 4, y, lambda X, Y: STONE[0] if Y == y - base_h else STONE[4] if (Y - y) % 5 == 0 or (X + (Y - y) // 5 * 7) % 13 == 0 else STONE[1 + (noise(X // 5, Y // 5, 3) > .5)])
    sx = int(cx) - 9
    for i in range(3): c.rect(sx - i, y - base_h + 3 + i * 3, sx + 18 + i, y - base_h + 6 + i * 3, lambda X, Y: STONE[0] if Y == y - base_h + 3 + i * 3 else STONE[2])
    b = y - base_h; t = b - wall
    c.rect(x + 4, t, x + w - 4, b, lambda X, Y: PA[2] if Y < t + 4 else PA[1])
    n = doors; pw = (w - 8) / n
    for i in range(n):
        a = x + 4 + i * pw
        def door(X, Y):
            u = X - a
            if u < 3 or u > pw - 3 or Y < t + 5: return None
            if Y > b - 5: return RD[2]
            return PA[0] if (int(u) % 4 and (Y - t) % 5) else WOOD[3]
        c.rect(a, t, a + pw, b, door)
    for i in range(n + 1): X0 = x + 3 + i * pw; c.rect(X0 - 1, t, X0 + 4, b, lambda X, Y: RD[0] if X < X0 else RD[1] if X < X0 + 2 else RD[2]); c.rect(X0 - 2, b - 3, X0 + 5, b, STONE[1])
    for X in range(int(x), int(x + w)): [c.px(X, t + v, DR[0] if v == 0 else RD[1] if (X // 3) % 2 and v == 1 else DR[1] if v < 3 else DR[2]) for v in range(4)]; c.dim(X, t + 4, .6); c.dim(X, t + 5, .75)
    W2 = w / 2 + 12; R2 = w / 2 * .74
    for v in range(roof + 1):                                                                       # 지붕 앞면(아래로 갈수록 넓고 처마 끝이 들린다)
        q = v / roof; hw = R2 + (W2 - R2) * q ** 1.5
        for X in range(int(cx - hw), int(cx + hw) + 1):
            u = (X - cx) / hw; up = 6.5 * abs(u) ** 5 * q; Y = t - roof + 3 + v - up; col = int(round((X - cx) / (1 + q * .22) / 4)); k = (X - cx) / (1 + q * .22) / 4 - col
            e = .42 + abs(k + .1) * .9 - q * .10 + (u + .2) * .12; c.px(X, Y, ramp(TILE, e if v % 5 else e + .12)); (v == roof) and [c.px(X, Y + j, (TILE[0] if abs(k) < .3 else TILE[3]) if j < 2 else TILE[4]) for j in (1, 2, 3)]
    for X in range(int(cx - R2) - 3, int(cx + R2) + 4): up = 4 * abs((X - cx) / R2) ** 4; [c.px(X, t - roof + 3 - up - j, (H('f0f0f4') if j == 2 else TILE[1] if j > 2 else TILE[2])) for j in range(6)]
    for s in (-1, 1): X = cx + s * (R2 + 1); c.rect(X - 2, t - roof - 10, X + 3, t - roof - 1, lambda a, b_: TILE[1] if a < X else TILE[3]); [c.line([(X + s * j * (W2 - R2) / 10, t - roof + 1 + j * roof / 11 - (3 if j > 8 else 0)), (X + s * (j + 1) * (W2 - R2) / 10, t - roof + 1 + (j + 1) * roof / 11 - (4 if j > 7 else 0))], TILE[1 if s < 0 else 2], 2) for j in range(10)]
def fortress(c, pts, h=17):
    """산성 성벽: 다듬은 돌을 쌓은 띠. pts=윗선"""
    for (x, y) in spline(pts, 900):
        for v in range(-4, h):
            k = (int(x) + (v // 5) * 6) % 12
            c.px(x, y + v, (STONE[0] if v == -4 else STONE[1] if noise(int(x) // 3, v, 2) > .3 else GRN[3]) if v < 0 else STONE[4] if v % 5 == 4 or k == 0 else ramp(STONE, .30 + v / h * .28 + (noise((int(x) + (v // 5) * 6) // 12, v // 5, 8) - .5) * .34))
        for v in range(4): c.dim(x + 1, y + h + v, .7 + v * .07)
def treemask(q):
    """원작 나무(잎·줄기)의 색"""
    r, g, b = q[..., 0], q[..., 1], q[..., 2]; return ((g < 160) & (r < 150) & (b < 60)) | ((r > g + 20) & (r < 160))
def heal(c, m, avoid, sd=1):
    """m 칸을 둘레의 풀빛으로 자연스럽게 메운다(avoid 색은 빌리지 않는다)"""
    from scipy import ndimage as ND
    ok = ~m & ~avoid; r = np.zeros_like(c.A); left = m.copy()
    for s in (5, 9, 16, 30):
        w = ND.gaussian_filter(ok.astype(float), s); v = np.stack([ND.gaussian_filter(c.A[..., k] * ok, s) for k in range(3)], -1) / np.maximum(w, 1e-6)[..., None]; g = left & (w > .06); r[g] = v[g]; left &= ~g
    T = smooth(sd, 3); U = smooth(sd + 9, 9)
    for y, x in np.argwhere(m & ~left): k = 1 + (T[y, x] - .5) * .34 + (U[y, x] - .5) * .5 + (.06 if (x + 2 * y) % 7 < 2 else 0); c.px(x, y, np.clip(r[y, x] * k, 0, 255))
def stamp(o, cx, cy, rx=23, ry=25, trunk=8):
    """원작 그림에서 나무 한 그루(둥근 잎 뭉치와 밑동)를 오려 둔다 → put(c, 도장, 밑동 x, 밑동 y)"""
    x0, x1, y0, y1 = cx - rx - 1, cx + rx + 2, cy - ry - 1, cy + ry + trunk + 2; q = o[y0:y1, x0:x1]; Y, X = np.mgrid[y0:y1, x0:x1]; e = ((X + .5 - cx) / rx) ** 2 + ((Y + .5 - cy) / ry) ** 2; r, g = q[..., 0], q[..., 1]
    return q.copy(), (treemask(q) & (e <= 1)) | (e <= .8) | ((np.abs(X - cx) < 7) & (Y > cy + ry - 5) & (r > g + 14))
def put(c, t, x, y, flip=False, f=1.):
    q, m = t; q, m = (q[:, ::-1], m[:, ::-1]) if flip else (q, m); h, w = m.shape; ys, xs = np.nonzero(m); dx, dy = int(x - (xs.min() + xs.max()) / 2), int(y - ys.max()); c.shade(x + 3, y, 16, 4)
    for v, u in zip(ys, xs): c.px(u + dx, v + dy, q[v, u] * f)
