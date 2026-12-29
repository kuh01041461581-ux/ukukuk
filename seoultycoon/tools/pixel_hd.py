"""고해상도(192폭) 도트를 화소 단위로 직접 찍는 도구와 건물들. 실제 사진을 보고 비율을 잡아 새로 그린다(사진은 쓰지 않는다).
벽은 '벽을 따라 u 화소, 높이 v 화소' 좌표로 색을 정해 2:1 기울기에 딱 맞는 무늬가 나온다. 빛은 왼쪽 위."""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import strips as ST
def H(s): return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
def mul(c, f): return tuple(int(max(0, min(255, v * f))) for v in c)
def noise(x, y, s=0): return ((x * 73856093) ^ (y * 19349663) ^ (s * 83492791)) % 101 / 100
class P2:
    k = 1.0; ca = cb = na = nb = .5                                                                  # 배율: (ca,cb) 를 중심으로 그린 것을 k 배로 줄여 (na,nb) 에 놓는다
    def zoom(s, k=1.0, c=.5, n=None): s.k = k; s.ca = s.cb = c; s.na, s.nb = n or (c, c)
    def W(s, w): return int(round(94 * w * s.k))
    def T(s, a, b): return (s.na + (a - s.ca) * s.k, s.nb + (b - s.cb) * s.k)
    def __init__(s, k): s.Hc, s.yc = ST.canvas(k); s.A = np.zeros((s.Hc * 2, 192, 4), np.uint8); s.M = np.zeros((s.Hc * 2, 192), bool); s.sharp = False          # M: 글씨 화소(harmony.fit 이 흐리지 않는다)
    def G(s, a, b, z=0):
        if s.k != 1: a, b = s.T(a, b); z = z * s.k
        return int(round(96 + 94 * (a - b))), int(round(2 * s.yc - 48 + 48 * (a + b) - z))
    def px(s, x, y, c):
        if c is not None and 0 <= x < 192 and 0 <= y < s.A.shape[0]: s.A[y, x] = tuple(c[:3]) + (255,); s.M[y, x] = s.sharp
    def wl(s, a0, a1, b, z0, z1, f):
        """왼쪽 앞면(오른쪽으로 갈수록 내려간다)"""
        x0, y0 = s.G(a0, b); n = s.G(a1, b)[0] - x0; z0, z1 = s.Z(z0, z1)
        for u in range(n):
            for v in range(int(z0), int(z1)): s.px(x0 + u, y0 + u // 2 - v - 1, f(u, v - int(z0), n, int(z1) - int(z0)))
    def wr(s, a, b1, b0, z0, z1, f):
        """오른쪽 앞면(오른쪽으로 갈수록 올라간다). u=0 이 앞 모서리"""
        x0, y0 = s.G(a, b1); n = s.G(a, b0)[0] - x0; z0, z1 = s.Z(z0, z1)
        for u in range(n):
            for v in range(int(z0), int(z1)): s.px(x0 + u, y0 - u // 2 - v - 1, f(u, v - int(z0), n, int(z1) - int(z0)))
    def Z(s, z0, z1):
        if s.k == 1: return z0, z1
        z0 = int(round(z0 * s.k)); return z0, max(z0 + 1, int(round(z1 * s.k)))
    def top(s, a0, a1, b0, b1, z, f):
        if s.k != 1:
            (a0, b0), (a1, b1), z, k = s.T(a0, b0), s.T(a1, b1), int(round(z * s.k)), s.k; s.k = 1; s.top(a0, a1, b0, b1, z, f); s.k = k; return
        xs = [s.G(a, b, z) for a in (a0, a1) for b in (b0, b1)]
        for y in range(min(q[1] for q in xs) - 1, max(q[1] for q in xs) + 1):
            for x in range(min(q[0] for q in xs), max(q[0] for q in xs) + 1):
                p, q = (x + .5 - 96) / 94, (y + .5 + z - 2 * s.yc + 48) / 48; a, b = (p + q) / 2, (q - p) / 2
                e = .008 if z else 0                                                              # 지붕과 벽 사이 틈 막기
                if a0 <= a <= a1 + e and b0 <= b <= b1 + e: s.px(x, y, f(min(a, a1), min(b, b1), x, y))
    def quad(s, pts, f):
        from PIL import ImageDraw
        m = Image.new('1', (192, s.A.shape[0])); ImageDraw.Draw(m).polygon([s.G(*p) for p in pts], fill=1, outline=1)
        for y, x in zip(*np.nonzero(np.asarray(m))): s.px(int(x), int(y), f(int(x), int(y)))
    def out(s):
        import dotify as DT
        im = Image.fromarray(s.A, 'RGBA'); DT.LAST_HD = im; DT.LAST_M = s.M; return Image.fromarray(s.A[::2, ::2].copy(), 'RGBA')
def shadow(p, a0, a1, b0, b1, f=.72):
    p.top(a0, a1, b0, b1, 0, lambda a, b, x, y: mul(p.A[y, x, :3], f) if 0 <= y < p.A.shape[0] and p.A[y, x, 3] else None)
LEAF = [H(c) for c in ('b6e64a', '86d42a', '5cb81c', '3a9620', '1f7424', '12562a')]
def tree(p, a, b, r=9, trunk=7, seed=0):
    """잎덩이 여러 개가 겹친 나무(왼쪽 위가 밝다)"""
    x0, y0 = p.G(a, b)
    for dy in range(-3, 4):
        for dx in range(-r, r + 5):
            if ((dx - 3) / (r + 1)) ** 2 + (dy / 3.4) ** 2 <= 1:
                x, y = x0 + dx, y0 + dy
                if 0 <= x < 192 and 0 <= y < p.A.shape[0] and p.A[y, x, 3]: p.px(x, y, mul(p.A[y, x, :3], .7))
    for v in range(trunk + 3): p.px(x0 - 1, y0 - v, H('a8683a')); p.px(x0, y0 - v, H('7c4826')); p.px(x0 + 1, y0 - v, H('54301e'))
    cy = y0 - trunk - r; blobs = [(0, 0, .72), (-.48, .22, .5), (.48, .26, .5), (-.22, -.46, .5), (.3, -.4, .46), (0, .46, .5)]
    for y in range(cy - r - 1, cy + r + 2):
        for x in range(x0 - r - 1, x0 + r + 2):
            best = None
            for i, (bx, by, br) in enumerate(blobs):
                dx, dy = (x - x0) / r - bx, (y - cy) / r - by; d = (dx * dx + dy * dy) ** .5 / br
                if d <= 1: best = (dx + dy * 1.25) / br + ((x - x0) + (y - cy)) / r * .5
            if best is not None: p.px(x, y, LEAF[max(0, min(5, int((best + 1.75) * 1.62 + (.45 if (x + y) & 1 else 0))))])
def lawn(p, a0, a1, b0, b1, seed=0, pal=('8ccc3c', '7cbe30', '6cae28', '5c9c24')):
    P = [H(c) for c in pal]
    def f(a, b, x, y):
        t = noise(x // 2, y, seed) * .6 + (np.sin(a * 23 + seed) * np.cos(b * 19)) * .5 + 1.1
        return P[max(0, min(3, int(t + (.5 if (x // 2 + y) & 1 else 0))))]
    p.top(a0, a1, b0, b1, 0, f)

def text(p, s, cx, cy, size, c, sl=.5, bold=False, adv=None):
    """벽 기울기(sl: 왼쪽 면 .5, 오른쪽 면 -.5)를 따라 눕힌 글씨"""
    import bld_sign as BS
    if adv:                                                                                        # 글자마다 폭을 정해 붙인다(영문)
        for i, ch in enumerate(s):
            d = round((i - (len(s) - 1) / 2) * adv); text(p, ch, cx + d, cy + int(np.floor(d * sl)), size, c, sl, bold)
        return
    g = BS.glyphs(s, size); g = g[:, np.flatnonzero(g.any(0))[0]:np.flatnonzero(g.any(0))[-1] + 1]; h, w = g.shape
    p.sharp = True
    for y, x in zip(*np.nonzero(g)):
        for e in range(2 if bold else 1): X = cx + x - w // 2 + e; p.px(X, int(cy + y - h // 2 + np.floor((X - cx) * sl)), c)
    p.sharp = False
def car(p, a, b, c):
    """대각선으로 세운 작은 차"""
    x, y = p.G(a, b)
    for u in range(11):
        for v in range(4): p.px(x + u, y + u // 2 - v, mul(c, 1 if v > 1 else .8))
        for v in range(4): p.px(x + u + 4 - 0, y + u // 2 - 4 - v // 2, mul(c, 1.15)) if 1 < u < 9 else None
    for u in range(3, 9): p.px(x + u, y + u // 2 - 4, H('28405c')); p.px(x + u, y + u // 2 - 5, H('78b0d8'))
    for u in range(6):
        for v in range(4): p.px(x + 11 + u, y + 5 - u // 2 - v, mul(c, .62))
        if 0 < u < 5: p.px(x + 11 + u, y + 5 - u // 2 - 4, H('1c3048'))
    for u in (2, 8): p.px(x + u, y + u // 2 + 1, H('202028')); p.px(x + u + 1, y + u // 2 + 1, H('202028'))

# ------------------------------------------------------------------ 백제왕궁(b30): 왕궁리 오층석탑과 궁궐 터
ST_L = [H(c) for c in ('f2dcb4', 'e2c698', 'cfae80', 'b89468', '9c7852', '7c5c40')]; ST_R = [H(c) for c in ('c8a884', 'b08e6c', '98785c', '80624e', '684e42', '503a34')]
def stone(pal, base, seed, joints=()):
    """화강암 면: 체크 디더 + 이끼·얼룩 + 돌 이음매"""
    def f(u, v, n, h):
        i = base + (v < h * .3) * .5 + (noise(u // 3, v // 2, seed) - .5) * 1.3 + (.4 if (u + v) & 1 else 0)
        if any(abs(u - j * n) < .6 for j in joints): i += 1.6
        return pal[max(0, min(5, int(i)))]
    return f
def palace(K=.44):
    """왕궁리 오층석탑(실제 높이 8.5m)과 넓은 궁궐 터. K: 탑 크기"""
    p = P2(30); lawn(p, 0, 1, 0, 1, 3)
    path = [H(c) for c in ('ecdcb0', 'e0cc9c', 'd2bc8a')]; pv = lambda a, b, x, y: path[int(noise(x // 2, y, 5) * 2.9)]
    p.top(.45, .55, .62, 1, 0, pv); p.top(.05, .95, .74, .80, 0, pv); p.top(.74, .80, .06, .95, 0, pv)
    def fence(a0, a1, b0, b1, h, seed):                                                         # 복원된 궁궐 담장: 흙돌벽 + 기와
        if a1 - a0 > b1 - b0: p.wl(a0, a1, b1, 0, h, lambda u, v, n, hh: H('d8b488') if (u // 4 + v // 2) & 1 else H('c49c70'))
        else: p.wr(a1, b1, b0, 0, h, lambda u, v, n, hh: H('a88468') if (u // 4 + v // 2) & 1 else H('94705a'))
        p.top(a0 - .008, a1 + .008, b0 - .008, b1 + .012, h + 2, lambda a, b, x, y: H('6c6c84') if x % 4 < 2 else H('50506a'))
    fence(.02, .98, .02, .05, 6, 1); fence(.02, .05, .05, .98, 6, 2)
    def ruin(a0, a1, b0, b1, na, nb):                                                           # 건물 터: 낮은 돌 기단 위에 주춧돌
        p.top(a0, a1, b0, b1, 3, lambda a, b, x, y: H('ecdcb4') if min(a - a0, a1 - a, b - b0, b1 - b) < .012 else path[int(noise(x // 2, y, 8) * 1.9)] if noise(x // 3, y // 2, 3) > .3 else H('a4c858'))
        p.wl(a0, a1, b1, 0, 3, lambda u, v, n, h: ST_L[3] if u % 7 == 0 else ST_L[1]); p.wr(a1, b1, b0, 0, 3, lambda u, v, n, h: ST_R[3] if u % 7 == 0 else ST_R[1])
        for i in range(na):
            for j in range(nb):
                x, y = p.G(a0 + (a1 - a0) * (i + .5) / na, b0 + (b1 - b0) * (j + .5) / nb, 3)
                for dx in range(-2, 2): p.px(x + dx, y - 1, ST_L[0]); p.px(x + dx, y, ST_L[2] if dx < 1 else ST_R[2])
    ruin(.12, .66, .09, .22, 7, 2); ruin(.09, .21, .30, .66, 2, 5); ruin(.10, .40, .84, .94, 5, 2); ruin(.60, .72, .84, .94, 2, 2); ruin(.84, .94, .14, .40, 2, 4); ruin(.84, .94, .50, .70, 2, 3)
    for a, b, r in ((.84, .06, 7), (.92, .07, 6), (.05, .76, 6), (.25, .72, 6), (.72, .28, 6), (.88, .88, 7), (.95, .80, 6)): tree(p, a, b, r, 5)
    c = .455; s0 = .54 / 262                                                             # 사진에서 잰 값(폭·높이)을 화면 비율로
    p.top(.29, .67, .29, .67, 0, lambda a, b, x, y: path[int(noise(x // 2, y, 9) * 2.9)]); p.zoom(K, c, (.48, .48)); E = max(2, round(4 * K)); shadow(p, c, c + .50, c - .27, c + .30, .76)
    def box(w, z0, z1, i, sd, jl=(), tp=0):
        h = w * s0 / 2; p.top(c - h, c + h, c - h, c + h, z1, lambda a, b, x, y: ST_L[max(0, min(5, int(tp + noise(x // 2, y, sd) * 1.2 + (.4 if (x + y) & 1 else 0))))])
        p.wl(c - h, c + h, c + h, z0, z1, stone(ST_L, i, sd, jl)); p.wr(c + h, c + h, c - h, z0, z1, stone(ST_R, i, sd + 1, jl))
    z = 0
    box(276, 0, 3, 2, 11); box(248, 3, 18, 1.2, 12, (.33, .67)); box(262, 18, 21, .4, 13); z = 21                               # 단층 기단 + 갑석
    lv = [(172, 21, 262), (142, 8, 234), (128, 8, 206), (116, 7, 184), (104, 7, 162)]
    for n, (bw, bh, rw) in enumerate(lv):
        box(bw, z, z + bh, 1.1, 20 + n, (.0, .28, .5, .72, 1) if n == 0 else (.5,))
        h = bw * s0 / 2                                                                        # 지붕돌 아래 그늘
        for k in range(max(1, round((5 if n else 7) * p.k))):
            f = .5 + k * .07; zz = int(round((z + bh) * p.k)) - k - 1
            for u in range(p.W(2 * h)):
                x0, y0 = p.G(c - h, c + h); X, Y = x0 + u, y0 + u // 2 - zz - 1; p.px(X, Y, mul(p.A[Y, X, :3], f)); x0, y0 = p.G(c + h, c + h); X, Y = x0 + u, y0 - u // 2 - zz - 1; p.px(X, Y, mul(p.A[Y, X, :3], f))
        z += bh
        for k in range(3): box(bw + (rw - bw) * (.22 + .2 * k), z, z + 1, 3.4 - .5 * k, 30 + n * 4 + k); z += 1                     # 3단 받침
        h = rw * s0 / 2; m = (lv[n + 1][0] if n < 4 else 40) * s0 / 2 + .012; rise = 5 if n < 4 else 7
        lift = (lambda u, n_: 3 if min(u, n_ - 1 - u) < 3 else 2 if min(u, n_ - 1 - u) < 7 else 1 if min(u, n_ - 1 - u) < 13 else 0) if p.k > .8 else (lambda u, n_: 1 if min(u, n_ - 1 - u) < 4 else 0)          # 살짝 들린 처마 끝
        A, B = [(c - h, c - h, z + 3), (c + h, c - h, z + 3), (c + h, c + h, z + 3), (c - h, c + h, z + 3)], [(c - m, c - m, z + 2 + rise), (c + m, c - m, z + 2 + rise), (c + m, c + m, z + 2 + rise), (c - m, c + m, z + 2 + rise)]
        tile = lambda pal, b0, sd: (lambda x, y: pal[max(0, min(5, int(b0 + noise(x // 3, y // 2, sd) * 1.5 + (.45 if (x + y) & 1 else 0))))])
        p.quad([A[0], A[1], B[1], B[0]], tile(ST_L, 1.2, 50 + n)); p.quad([A[3], A[0], B[0], B[3]], tile(ST_L, .5, 60 + n))
        p.quad([A[2], A[3], B[3], B[2]], tile(ST_L, .2, 70 + n)); p.quad([A[1], A[2], B[2], B[1]], tile(ST_R, .2, 80 + n))
        for side, pal in (('l', ST_L), ('r', ST_R)):
            x0, y0 = p.G(c - h, c + h) if side == 'l' else p.G(c + h, c + h); W = p.W(2 * h)
            for u in range(W):
                yb = y0 + (u // 2 if side == 'l' else -(u // 2)) - int(round(z * p.k)) - lift(u, W)
                for k in range(E): p.px(x0 + u, yb - k, pal[3] if k == 0 else pal[0] if k == E - 1 else pal[1 if noise(u // 5, k, n) < .7 else 2])
        z += 2 + rise - 1
    box(44, z, z + 3, 1.5, 90); box(26, z + 3, z + 7, 1.8, 91)                                     # 노반
    p.zoom()
    for t in range(8):                                                                          # 둘레 말뚝과 줄(앞쪽 두 면)
        for (a, b) in ((.30 + .052 * t, .665), (.665, .30 + .052 * t)):
            if b > .6 and .45 < a < .55: continue
            x, y = p.G(a, b)
            for v in range(5): p.px(x, y - v, H('d8683c') if v < 4 else H('f0a070'))
    import pixel_hd2 as P
    for a, b, q in ((.50, .72, 'e84858'), (.53, .76, '4878d0'), (.76, .55, 'f0c040'), (.35, .77, 'e87898')): P.person(p, a, b, q)
    return p.out()

# ------------------------------------------------------------------ 하림(b44): 익산 하림 본사 사옥
def harim():
    import bld_sign as BS
    p = P2(44); pv = [H(c) for c in ('e6e4f4', 'd8d6ea', 'c8c6de')]
    p.top(0, 1, 0, 1, 0, lambda a, b, x, y: pv[0] if (int(a * 22) + int(b * 22)) & 1 else pv[1])
    p.top(0, 1, .93, 1, 0, lambda a, b, x, y: pv[2]); p.top(.95, 1, 0, 1, 0, lambda a, b, x, y: pv[2])
    lawn(p, .05, .52, .82, .92, 2); lawn(p, .60, .90, .85, .92, 4)
    shadow(p, .90, .98, .12, .74, .74)
    GL = [H(c) for c in ('a8dcf4', '5c9ccc', '30649c', '1c3c6c', '122848')]; WH = (H('ffffff'), H('dcdcf0'), H('b4b4d4'), H('8c8cb4'))
    # 뒤쪽 낮은 동: 가로 띠 유리
    def wing(dark):
        def f(u, v, n, h):
            r = v % 9
            if v >= h - 3: return mul(WH[0], .82 if dark else 1)
            if r == 0: return WH[2] if dark else WH[0]
            if r == 1: return WH[3] if dark else WH[1]
            g = 1 + (r < 4) + ((u // 6 + v // 9) % 3 == 0); c = GL[min(4, g + (1 if dark else 0))]
            if u % 6 == 5: c = mul(c, .72)
            if (u + v * 2) % 37 < 4 and not dark: c = GL[0]
            return c
        return f
    a0, a1, b0, b1 = .05, .46, .20, .70
    p.wl(a0, a1, b1, 0, 30, wing(False)); p.wr(a1, b1, b0, 0, 30, wing(True)); p.top(a0, a1, b0, b1, 30, lambda a, b, x, y: H('c4c4dc') if (x + y) & 1 else H('b8b8d4'))
    lawn_p = [H(c) for c in ('8ccc3c', '6cae28')]; p.top(a0 + .04, a0 + .16, b0 + .28, b1 - .05, 30, lambda a, b, x, y: lawn_p[(x // 2 + y) & 1])                                            # 옥상 정원
    p.top(.14, .44, .26, .54, 31, lambda a, b, x, y: H('8c8cb0')); p.wl(.16, .42, .50, 30, 38, lambda u, v, n, h: GL[2] if u % 5 else WH[1]); p.wr(.42, .50, .28, 30, 38, lambda u, v, n, h: GL[3])
    p.top(.12, .45, .24, .55, 41, lambda a, b, x, y: WH[0] if (x + y) & 1 else H('f0f0fc')); p.wl(.12, .45, .55, 39, 41, lambda u, v, n, h: WH[1]); p.wr(.45, .55, .24, 39, 41, lambda u, v, n, h: WH[2])
    # 본동: 흰 세로 루버(층마다 엇갈림) + 필로티
    a0, a1, b0, b1 = .46, .92, .12, .76; T = 62; z0 = 9
    p.wl(a0, a1, b1, 0, z0, lambda u, v, n, h: WH[0] if u % 14 < 2 else GL[4] if v > 6 else GL[3] if (u // 4) & 1 else GL[2]); p.wr(a1, b1, b0, 0, z0, lambda u, v, n, h: WH[2] if u % 14 < 2 else GL[4])
    def lou(dark):
        def f(u, v, n, h):
            if v >= h - 2 or v < 1: return WH[1] if dark else WH[0]
            fl, r = divmod(v, 13); s = (fl % 2) * 2
            if r == 0: return WH[3] if dark else WH[2]
            if dark:                                                                                   # 오른쪽 면은 루버가 겹쳐 보여 거의 희다
                m = (u + s) % 4; return (WH[1], WH[1], WH[2], GL[2])[m] if r > 1 else WH[2]
            m = (u + s) % 5
            if m == 0: return WH[0]
            if m == 1: return WH[1]
            return (GL[1] if (u // 5 + fl) % 4 == 0 else GL[2]) if r > 8 else (GL[2] if (u // 5 + fl * 2) % 5 == 0 else GL[3])
        return f
    p.wl(a0, a1, b1, z0, T, lou(False)); p.wr(a1, b1, b0, z0, T, lou(True))
    p.top(a0, a1, b0, b1, T, lambda a, b, x, y: WH[0] if min(a - a0, a1 - a, b - b0, b1 - b) < .018 else (H('b0b0cc') if (x + y) & 1 else H('a4a4c4')))
    for (x0, x1, y0, y1, h) in ((.56, .68, .24, .36, 7), (.72, .84, .24, .42, 6), (.58, .70, .48, .58, 5)):              # 옥상 설비
        p.wl(x0, x1, y1, T, T + h, lambda u, v, n, hh: WH[2] if v % 2 else WH[3]); p.wr(x1, y1, y0, T, T + h, lambda u, v, n, hh: H('7474a0') if v % 2 else H('64648c')); p.top(x0, x1, y0, y1, T + h, lambda a, b, x, y: WH[1])
    # 로고: 노란 테 + 빨간 타원 + 하림
    cx, cy = p.G((a0 + a1) / 2, b1, T - 14); g = BS.glyphs('하림', 13); hh, ww = g.shape
    for dx in range(-18, 19):
        for dy in range(-10, 11):
            r = (dx / 18.4) ** 2 + (dy / 10.2) ** 2
            if r <= 1: p.px(cx + dx, cy + dy + dx // 2, H('ffd400') if r > .80 else H('f0383c') if dy < -5 else H('dc1428'))
    for yy, xx in zip(*np.nonzero(g)): dx = xx - ww // 2; p.px(cx + dx, cy + yy - hh // 2 + dx // 2, (255, 255, 255))
    # 현관 캐노피
    p.wl(.62, .76, .84, 8, 10, lambda u, v, n, h: WH[0]); p.wr(.76, .84, .76, 8, 10, lambda u, v, n, h: WH[2]); p.top(.62, .76, .76, .84, 10, lambda a, b, x, y: WH[1]); p.wl(.63, .75, .77, 0, 8, lambda u, v, n, h: H('ffe48c') if u % 4 else WH[1])
    for i, a in enumerate((.08, .20, .32, .44)): tree(p, a, .87, 7, 5, i)
    tree(p, .97, .84, 7, 5); tree(p, .975, .10, 7, 5)
    return p.out()

# ------------------------------------------------------------------ 코스트코(b3): 창고형 매장 + 넓은 주차장
def costco():
    p = P2(3); AS = [H(c) for c in ('8c8c9c', '84849a', '7a7a90')]; RED, BLU = H('e31837'), H('005daa')
    p.top(0, 1, 0, 1, 0, lambda a, b, x, y: AS[int(noise(x // 2, y, 3) * 2.9)])
    p.top(0, 1, .965, 1, 0, lambda a, b, x, y: H('d4d4e4')); p.top(.965, 1, 0, 1, 0, lambda a, b, x, y: H('c4c4d8'))
    for i in range(12): p.top(.06 + .075 * i, .066 + .075 * i, .80, .945, 0, lambda a, b, x, y: H('f4f4fc'))
    shadow(p, .90, .955, .10, .66)
    WL, WR = [H(c) for c in ('f4f0e4', 'e8e2d2', 'd8d0be')], [H(c) for c in ('b8b0b4', 'aaa2a8', '9890a0')]
    def wall(pal, red):
        def f(u, v, n, h):
            if v >= h - 2: return pal[0]
            if h - 13 <= v < h - 6: return red if v > h - 12 else mul(red, .75)                    # 빨간 띠
            if h - 15 <= v < h - 13: return BLU if pal is WL else mul(BLU, .75)
            if v < 5: return mul(pal[2], .8) if v else mul(pal[2], .55)
            if u % 12 == 0: return pal[2]
            return pal[1] if (v % 4 == 0 or (u + v) % 7 == 0 and v < 12) else pal[0]
        return f
    a0, a1, b0, b1, T = .06, .90, .08, .66, 44
    p.wl(a0, a1, b1, 0, T, wall(WL, RED)); p.wr(a1, b1, b0, 0, T, wall(WR, mul(RED, .72)))
    p.top(a0, a1, b0, b1, T, lambda a, b, x, y: H('f8f4ea') if min(a - a0, a1 - a, b - b0, b1 - b) < .014 else (H('a4a4b8') if (x + y) & 1 else H('9a9ab0')))
    for i in range(13): p.top(.10 + .06 * i, .105 + .06 * i, .14, .28, T, lambda a, b, x, y: H('f0f0f8')); p.top(.10 + .06 * i, .105 + .06 * i, .44, .58, T, lambda a, b, x, y: H('f0f0f8'))
    # 옥상 주차
    def roofcar(a, b, c):
        o = p.yc; p.yc = o - T / 2; car(p, a, b, c); p.yc = o
    CC = [H(c) for c in ('f4f4fc', 'd83838', '3870c8', '484858', 'e8b838', '58a868')]
    for i, a in enumerate((.12, .24, .30, .48, .60, .78)): roofcar(a, .19, CC[i])
    # 뒤쪽 승강기 탑
    p.wl(.66, .84, .32, T, T + 14, lambda u, v, n, h: WL[0] if v < h - 4 else RED); p.wr(.84, .32, .16, T, T + 14, lambda u, v, n, h: WR[0] if v < h - 4 else mul(RED, .72)); p.top(.66, .84, .16, .32, T + 14, lambda a, b, x, y: WL[1])
    for i, a in enumerate((.12, .36, .54, .66)): roofcar(a, .49, CC[(i * 2 + 1) % 6])
    # 출하장 문(오른쪽 면)
    def dock(u, v, n, h): return H('5c5c74') if v % 3 == 0 else H('7c7c94')
    for i in range(4): p.wr(a1, .60 - .13 * i, .51 - .13 * i, 2, 15, dock)
    # 입구: 앞으로 나온 큰 간판 벽
    e0, e1, eb, eh = .22, .76, .74, 60
    shadow(p, e1, e1 + .04, b1, eb)
    def front(u, v, n, h):
        if v >= h - 2: return WL[0]
        if v < 17:
            if u < 4 or u >= n - 4 or 15 <= v: return WL[2]
            return H('3c4860') if (u // 6) % 2 else (H('ffe08c') if v > 9 else H('c89850') if u % 6 != 5 else H('3c4860'))
        if v < 19: return RED
        return H('ffffff') if v < h - 4 else RED
    p.wl(e0, e1, eb, 0, eh, front); p.wr(e1, eb, b1 - .06, 0, eh, lambda u, v, n, h: WR[0] if v < h - 4 else mul(RED, .72)); p.top(e0, e1, b1 - .06, eb, eh, lambda a, b, x, y: WL[1])
    cx, cy = p.G((e0 + e1) / 2, eb, 0)
    import bld_brand as BB
    g = np.repeat(BB.latin('COSTCO')[:, :-1], (1, 2, 2, 2, 2, 2, 1), 0)
    for yy, xx in zip(*np.nonzero(g)): dx = xx - g.shape[1] // 2; p.px(cx + dx, cy - 49 + yy + int(np.floor(dx / 2)), RED)
    for u in range(-20, 21):
        for v in range(3): p.px(cx + u, cy - 33 + v + u // 2, BLU)
    p.top(e0 + .02, e1 - .02, eb, eb + .05, 17, lambda a, b, x, y: H('c8142c')); p.wl(e0 + .02, e1 - .02, eb + .05, 14, 17, lambda u, v, n, h: RED if (u // 4) & 1 else H('ffffff'))
    for i, (a, k) in enumerate(((.075, 0), (.225, 1), (.30, 3), (.45, 2), (.60, 4), (.75, 0), (.825, 5))): car(p, a, .87, CC[k])
    for a in (.02, .30, .60): tree(p, a + .02, .975, 5, 4)
    tree(p, .955, .93, 6, 4); tree(p, .95, .06, 7, 5)
    return p.out()

# ------------------------------------------------------------------ 부영아파트(b38): 사랑으로 부영
def buyoung():
    p = P2(38); lawn(p, 0, 1, 0, 1, 8); pv = [H(c) for c in ('e4dcd4', 'd4ccc8')]
    pave = lambda a, b, x, y: pv[(int(a * 26) + int(b * 26)) & 1]
    p.top(.0, 1, .90, .98, 0, pave); p.top(.90, .98, 0, 1, 0, pave); p.top(.40, .54, .3, .92, 0, pave); p.top(.1, .9, .46, .56, 0, pave)
    PK, BL = H('f080a8'), H('4c98d8')
    def tower(a0, a1, b0, b1, T, acc, no, sign=None):
        shadow(p, a1, min(1, a1 + .10), b0 + .02, b1 + .03, .74)
        CL, CR = [H(c) for c in ('fffaf0', 'f0e6d8', 'd8c8bc')], [H(c) for c in ('c4b0b8', 'ae9aa8', '907c94')]
        def lf(u, v, n, h):
            e = min(u, n - 1 - u)
            if v < 7: return H('a89088') if v and u % 8 else H('80686c')
            if e < 5: return CL[0] if e else CL[1]                                                  # 모서리 흰 기둥
            if h - 9 <= v: return acc if v < h - 2 else CL[0]
            c, r = (u - 5) % 9, (v - 7) % 6
            if c == 8: return CL[2]
            if r == 0: return CL[2]
            if r == 1: return CL[0]
            if r == 2: return CL[1]                                                                 # 발코니 난간
            g = noise((u - 5) // 9, (v - 7) // 6, no)
            if c == 3: return H('8cb0c8')
            return H('ffe49c') if g > .86 else H('b8dcf0') if r == 5 and c < 3 else H('5c88b0') if g > .4 else H('486c98')
        def rt(u, v, n, h):
            if v < 7: return H('745c6c') if v else H('58445c')
            if h - 9 <= v: return mul(acc, .74) if v < h - 2 else CR[0]
            if abs(u - n // 2) < 3:                                                               # 계단실 창
                return (H('38507c') if (v - 7) % 6 > 2 else CR[1])
            if (v - 7) % 6 == 0: return CR[1]
            if u in (3, 4, n - 5, n - 4) and (v - 7) % 6 in (3, 4): return H('4c6490')
            return CR[0] if u > 1 else CL[2]
        p.wl(a0, a1, b1, 0, T, lf); p.wr(a1, b1, b0, 0, T, rt)
        p.top(a0, a1, b0, b1, T, lambda a, b, x, y: CL[0] if min(a - a0, a1 - a, b - b0, b1 - b) < .016 else (H('8cb494') if (x + y) & 1 else H('80a88c')))
        m, q = (a0 + a1) / 2, (b0 + b1) / 2; d = .05
        p.wl(m - d * 1.3, m + d * 1.3, q + d, T, T + 8, lambda u, v, n, h: CL[1] if v < 6 else acc); p.wr(m + d * 1.3, q + d, q - d, T, T + 8, lambda u, v, n, h: CR[0] if v < 6 else mul(acc, .74)); p.top(m - d * 1.3, m + d * 1.3, q - d, q + d, T + 8, lambda a, b, x, y: CL[0])
        x, y = p.G(m, q, T + 8)
        for v in range(8): p.px(x, y - v, H('d84848') if v % 4 < 2 else H('f8f8f8'))
        cx, cy = p.G(a1, (b0 + b1) / 2, T - 17)
        if sign:                                                                                   # 옆벽 상호와 원앙 표시
            for u in range(-9, 10):
                for v in range(-8, 32): p.px(cx + u, cy + v - u // 2, H('e4d4dc'))
            for i, ch in enumerate(sign): text(p, ch, cx, cy + 14 * i, 13, H('c81858'), -.5)
            for (dx, c1) in ((-4, PK), (4, BL)):
                for u in range(-3, 4):
                    for v in range(-2, 3):
                        if (u / 3.4) ** 2 + (v / 2.6) ** 2 <= 1: p.px(cx + dx + u, cy + 27 + v - (dx + u) // 2, c1)
                for v in range(3): p.px(cx + dx + (2 if dx < 0 else -2), cy + 23 + v - dx // 2, c1)
    tower(.10, .40, .10, .36, 88, PK, 1, '부영')
    tree(p, .47, .12, 7, 5); tree(p, .47, .24, 6, 5)
    tower(.56, .86, .10, .36, 78, BL, 2, '부영')
    tree(p, .07, .43, 6, 5); tree(p, .07, .52, 6, 5)
    tower(.10, .40, .60, .84, 68, BL, 3, '부영')
    # 놀이터
    p.top(.60, .84, .62, .84, 0, lambda a, b, x, y: H('f4b870') if (x + y) & 1 else H('ecac60'))
    x, y = p.G(.70, .72)
    for v in range(12):
        for q in (-6, 5): p.px(x + q, y - v, H('d84040'))
    for q in range(-7, 7):
        for v in range(abs(q) // 2, 5): p.px(x + q, y - 16 + v, H('3c88d8') if q < 0 else H('2c68a8'))
        p.px(x + q, y - 6, H('f0c030')); p.px(x + q, y - 5, H('c89820'))
    for i in range(12):
        for q in range(3): p.px(x + 6 + i, y - 5 + i // 2 + q - 0, H('f8d048') if q < 2 else H('c89820'))
    for a, b in ((.56, .62), (.87, .66), (.56, .86), (.87, .86), (.72, .87)): tree(p, a, b, 6, 4)
    car(p, .20, .95, H('f4f4fc')); car(p, .55, .95, H('3870c8')); car(p, .72, .95, H('d83838'))
    tree(p, .955, .955, 6, 4)
    return p.out()

# ------------------------------------------------------------------ 마룡이식당(b45): 익산 마스코트 마룡이 간판의 한식당
def mary(p, x0, y0, k=1.0):
    """마룡이 얼굴 간판(초록 용, 흰 볼, 뿔 두 개)"""
    G0, G1, G2, W0, OL = H('00a894'), H('30c8b0'), H('00807c'), H('ffffff'), H('005c60')
    def el(cx, cy, rx, ry, c, c2=None, c3=None):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                t = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if t <= 1: q = (x - cx) / rx + (y - cy) / ry; p.px(x0 + x, y0 + y, c2 if c2 and q < -.75 else c3 if c3 and q > .8 else c)
    for (hx, d) in ((-6, -1), (6, 1)):
        el(hx, -15, 2.4, 5, OL); el(hx, -15, 1.4, 4, G1); el(hx + d, -19, 2.6, 2.4, OL); el(hx + d, -19, 1.7, 1.5, H('58dcc4'))
        el(d * 14, -10, 3.4, 4.4, OL); el(d * 14, -10, 2.3, 3.3, G2)
    el(0, 0, 17, 13.5, OL); el(0, 0, 16, 12.5, G0, G1, G2)
    el(0, 5.5, 14.5, 7, W0, None, H('d4e4ec')); el(0, 0, 4, 3, W0)
    el(-6, -3, 1.9, 3.4, H('101018')); el(6, -3, 1.9, 3.4, H('101018')); p.px(x0 - 7, y0 - 5, W0); p.px(x0 + 5, y0 - 5, W0)
    p.px(x0 - 1, y0 - 0, H('607078')); p.px(x0 + 1, y0, H('607078'))
    el(-10, 5, 2.8, 2.2, H('f8b0c8')); el(10, 5, 2.8, 2.2, H('f8b0c8'))
    el(0, 7, 3.4, 2.6, H('b01848')); el(0, 8.4, 2, 1.2, H('f86898'))
def maryong():
    p = P2(45); pv = [H(c) for c in ('e8dcc8', 'dccdb4', 'cdbb9e')]
    p.top(0, 1, 0, 1, 0, lambda a, b, x, y: pv[2] if int(a * 47) % 6 == 0 or (int(b * 47) + 3 * (int(a * 47) // 6)) % 6 == 0 else pv[int(noise(int(a * 47) // 6, int(b * 47) // 6, 2) * 1.9)])
    lawn(p, 0, 1, .95, 1, 1); lawn(p, .95, 1, 0, 1, 2); lawn(p, 0, .06, 0, 1, 4); lawn(p, 0, 1, 0, .06, 5)
    shadow(p, .82, .93, .16, .74, .74)
    a0, a1, b0, b1, T = .12, .82, .14, .68, 32
    WL, WR = [H(c) for c in ('fff4dc', 'f4e4c4', 'e0c8a0')], [H(c) for c in ('d0b0a0', 'bc9c90', 'a08088')]; TM = [H(c) for c in ('b86c34', '8c4c28', '64341e')]
    def wall(L):
        pal = WL if L else WR
        def f(u, v, n, h):
            if v < 4: return (H('a8a0a8') if L else H('80788c')) if (u // 5 + v // 2) & 1 else (H('948c98') if L else H('6c6480'))
            c = u % 16
            if c < 2 or v >= h - 3: return TM[0 if c == 0 and L else 1 if L else 2]
            if 9 <= v < 24 and 3 <= c < 15:                                                        # 따뜻한 불빛의 살창
                if c in (3, 14) or v in (9, 23): return TM[1 if L else 2]
                if c in (6, 11) or v in (14, 19): return TM[1 if L else 2]
                return (H('ffe890') if v > 14 else H('ffcc60')) if L else (H('e8b860') if v > 14 else H('d0984c'))
            return pal[1] if (u + v) & 1 and v < 9 else pal[0]
        return f
    p.wl(a0, a1, b1, 0, T, wall(True)); p.wr(a1, b1, b0, 0, T, wall(False))
    p.wl(.40, .54, b1, 3, 23, lambda u, v, n, h: TM[2] if u in (0, n - 1, n // 2) or v == h - 1 else H('2c5c50') if v > 13 else H('b8743c'))        # 문 + 발
    for k in range(3): p.top(.38, .56, b1, b1 + .05 - .016 * k, k + 1, lambda a, b, x, y: H('d8d0d8'))
    # 청기와 우진각 지붕
    TL, TR = [H(c) for c in ('48c0a4', '2c9c88', '1c7870', '105858')], [H(c) for c in ('208070', '186860', '10504e', '0a3c40')]
    e = .05; A = [(a0 - e, b0 - e), (a1 + e, b0 - e), (a1 + e, b1 + e), (a0 - e, b1 + e)]; zc = T + 1; zr = T + 27; r0, r1, rb = a0 + .21, a1 - .21, (b0 + b1) / 2
    R0, R1 = (r0, rb, zr), (r1, rb, zr); C = [(a, b, zc) for a, b in A]
    p.quad([C[0], C[1], R1, R0], lambda x, y: TL[1]); p.quad([C[3], C[0], R0], lambda x, y: TL[1])
    p.quad([C[3], C[2], R1, R0], lambda x, y: TL[2]); p.quad([C[2], C[1], R1], lambda x, y: TR[1])
    def rows(P0, P1, Q0, Q1, pal, n):                                                              # 처마에서 용마루로 이어지는 기왓골
        for i in range(n * 3 + 1):
            t = i / (n * 3); xa, ya = p.G(*[P0[j] + (P1[j] - P0[j]) * t for j in range(3)]); xb, yb = p.G(*[Q0[j] + (Q1[j] - Q0[j]) * t for j in range(3)]); m = max(abs(xb - xa), abs(yb - ya), 1)
            for q in range(m + 1):
                f = q / m; k = i % 3; c = pal[0 if k == 0 else 1 if k == 1 else 2]
                if k != 2 and int(q) % 5 == 4: c = pal[2]
                sag = int(round(2.2 * np.sin(np.pi * f))); p.px(int(round(xa + (xb - xa) * f)), int(round(ya + (yb - ya) * f)) + sag, c)
    rows(C[3], C[2], R0, R1, TL, 22); rows(C[2], C[1], R1, R1, TR, 16)
    def ridge(P, Q, c1, c2, w=3):
        x0, y0 = p.G(*P); x1, y1 = p.G(*Q); m = max(abs(x1 - x0), abs(y1 - y0), 1)
        for q in range(m + 1):
            x, y = round(x0 + (x1 - x0) * q / m), round(y0 + (y1 - y0) * q / m)
            for v in range(w): p.px(x, y - v, c1 if v == w - 1 else c2)
    ridge(R0, C[3], H('b8f0dc'), TL[3]); ridge(R1, C[2], H('b8f0dc'), TL[3]); ridge(R1, C[1], H('80c8b8'), TR[3]); ridge(R0, R1, H('f0fff4'), TL[3], 5)
    for (P, Q, L) in ((C[3], C[2], 1), (C[2], C[1], 0)):                                               # 처마: 막새 + 단청 띠, 끝은 살짝 들림
        x0, y0 = p.G(*P); x1, y1 = p.G(*Q); n = x1 - x0
        for u in range(n + 1):
            x = x0 + u; d = min(u, n - u); y = round(y0 + (y1 - y0) * u / n) - (3 if d < 2 else 2 if d < 5 else 1 if d < 10 else 0)
            for v, c in enumerate(((TL[0] if u % 3 == 0 else TL[2]), TL[3], H('e86848') if u % 4 < 2 else H('f8d868'), TM[1])): p.px(x, y + v, c if L else mul(c, .72))
    # 간판: 흰 판 + 초록 글씨, 지붕 위 마룡이
    x0, y0 = p.G(.47, b1 + e, T + 6)
    for u in range(-32, 33):
        for v in range(-9, 10):
            ed = abs(u) > 30 or abs(v) > 7; p.px(x0 + u, y0 + v + u // 2, H('0c5c50') if ed else H('fffdf0'))
        for v in (10, 11): p.px(x0 + u, y0 + v + u // 2, H('0a3c40'))
    text(p, '마룡이식당', x0, y0, 12, H('00806c'), .5)
    mx, my = p.G((r0 + r1) / 2, rb, zr); mary(p, mx, my - 8)
    # 마당: 장독대, 평상, 화분, 나무
    for i, (a, b) in enumerate(((.88, .20), (.88, .28), (.88, .36), (.91, .24), (.91, .32))):
        x, y = p.G(a, b)
        for v in range(8):
            w = (3, 4, 4, 4, 4, 3, 3, 2)[v]
            for u in range(-w, w + 1): p.px(x + u, y - v, H('a05830') if u < -1 and v > 2 else H('783c24') if u < 2 else H('502820'))
        for u in range(-3, 4): p.px(x + u, y - 8, H('c07848'))
    for a in (.16, .66):
        p.top(a, a + .15, .80, .91, 5, lambda a_, b, x, y: H('d89850') if (x // 3) & 1 else H('c88844')); p.wl(a, a + .15, .91, 0, 5, lambda u, v, n, h: TM[1] if v > 2 or u % 9 < 2 else None); p.wr(a + .15, .91, .80, 0, 5, lambda u, v, n, h: TM[2] if v > 2 or u % 8 < 2 else None)
        x, y = p.G(a + .075, .855, 5)
        for dx, dy, c in ((-5, 0, 'ffffff'), (0, 2, 'f0503c'), (4, 0, 'ffffff'), (0, -2, 'f8d868')):
            for u in range(3): p.px(x + dx + u, y + dy, H(c)); p.px(x + dx + u, y + dy + 1, mul(H(c), .75))
    tree(p, .05, .93, 7, 5); tree(p, .96, .10, 7, 5); tree(p, .95, .95, 6, 4); tree(p, .96, .62, 6, 4)
    return p.out()
