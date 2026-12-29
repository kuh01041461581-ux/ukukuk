"""콘크리트 수로를 풀둑·갈대·모래톱이 있는 하천(만경강·익산천)으로 바꾼다. 원본 1배 그림의 색으로 물·벽·턱을 찾아 2배 그림에 새 질감을 찍는다."""
import os, sys
import numpy as np
from scipy import ndimage as ND
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from city_kit import *
from pixup import xbr2
def up_mask(m):
    a = np.zeros(m.shape + (4,), np.float32); a[..., :3] = m[..., None] * 255.; a[..., 3] = 255; return xbr2(a)[..., 0] > 127
def is_(a, cols): r = np.zeros(a.shape[:2], bool); [np.logical_or(r, (a[..., 0] == c[0]) & (a[..., 1] == c[1]) & (a[..., 2] == c[2]), out=r) for c in cols]; return r
MAIN = [(71, 152, 248), (15, 152, 247)]; EDGE = [(28, 100, 226), (63, 135, 248), (95, 152, 248), (24, 88, 216), (142, 174, 236)]
WL = [(104, 106, 168), (120, 127, 168), (136, 133, 168), (119, 122, 192), (138, 136, 184), (117, 116, 144)]; WR = [(56, 88, 116), (55, 94, 146), (49, 81, 87)]; LEDGE = [(152, 152, 168), (176, 142, 171), (152, 152, 184), (168, 152, 168)]
STREAM = (440, 0, 616, 94)                                         # 북부 익산천(폭이 좁은 물길) — 1배 좌표
def masks(o):
    m = is_(o, MAIN); lab, n = ND.label(m); sz = ND.sum(m, lab, range(1, n + 1)); big = np.isin(lab, [i + 1 for i in range(n) if sz[i] >= 90]); e = is_(o, EDGE)
    x0, y0, x1, y1 = STREAM; big[y0:y1, x0:x1] |= np.isin(lab, [i + 1 for i in range(n) if sz[i] >= 14])[y0:y1, x0:x1]; w = big.copy()
    for _ in range(4): w |= ND.binary_dilation(w) & e
    near = ND.binary_dilation(w, iterations=13); st = np.ones((3, 3), bool); L = is_(o, WL) & near; R = is_(o, WR) & near; D = is_(o, LEDGE) & ND.binary_dilation(w, iterations=6)
    def big_only(q, k): lab, n = ND.label(q, st); sz = ND.sum(q, lab, range(1, n + 1)); return np.isin(lab, [i + 1 for i in range(n) if sz[i] >= k])
    return ND.binary_closing(w, st), big_only(L, 40), big_only(R, 40), D
WAT = P('a8e4e0', '74c8dc', '4cacdc', '3890d0', '2c78c0'); GLINT = H('d8fcfc')
def water(A, w2, up):
    """물: 가장자리는 얕은 청록, 가운데는 깊은 파랑 + 잔물결. up: 위쪽이 벽인 곳(그늘)"""
    d = ND.distance_transform_edt(w2)
    for y, x in zip(*np.nonzero(w2)):
        t = d[y, x]; i = 1.0 if t < 3 else 1.6 + min(1.9, (t - 3) / 11); n = noise((x + (y // 5) * 7) // 9, y // 5, 3)
        k = y % 5
        if n > .60 and k == 2 and 1 < (x + (y // 5) * 7) % 9 < 8: i -= 1.3
        elif n > .60 and k == 3 and 2 < (x + (y // 5) * 7) % 9 < 9: i += .7
        elif n < .06 and k == 2 and (x + (y // 5) * 7) % 9 in (3, 4, 5): A[y, x, :3] = GLINT; continue
        i += ((x + y) & 1) * .4 - .2
        if up[y, x]: i += 1.1
        A[y, x, :3] = WAT[max(0, min(4, int(round(i))))]
def reeds(p, x, y, n=7, h=11, sd=0):
    """갈대·억새 한 포기: 초록 잎 + 은빛 이삭"""
    G_ = P('b8d860', '8cb83c', '5c8c28', '3c6820'); T = P('fcf4dc', 'e8d8b0', 'c8b080')
    for i in range(n):
        u = int((i - n / 2) * 1.7 + (noise(i, sd, 3) - .5) * 2); hh = int(h * (.65 + noise(i, sd, 7) * .5)); lean = (noise(i, sd, 11) - .35) * 5
        for v in range(hh):
            q = v / hh; X = x + int(round(u + lean * q * q)); p.px(X, y - v, G_[3 if v < 2 else 2 if q < .4 else 1 if q < .8 else 0])
        for v in range(4): X = x + int(round(u + lean)); p.px(X + (v > 2), y - hh - v, T[min(2, v // 2 + (i & 1))])
def heron(p, x, y):
    for (u, v) in ((0, 0), (0, 1), (2, 0), (2, 1)): p.px(x + u, y - v, H('48484c'))
    for (u, v) in ((-1, 2), (0, 2), (1, 2), (2, 2), (3, 2), (-1, 3), (0, 3), (1, 3), (2, 3), (3, 3), (4, 3), (0, 4), (-1, 4), (-1, 5), (-2, 6), (-1, 6), (-2, 7), (-1, 7), (-2, 8), (-1, 8)): p.px(x + u, y - v, H('ffffff') if v > 2 else H('ccd4e4'))
    p.px(x - 3, y - 7, H('f0a030')); p.px(x - 4, y - 7, H('f0a030'))
def sailboat(p, x, y):
    """웅포 황포돛배"""
    for u in range(-13, 14):
        up = int(abs(u / 13) ** 3 * 5); lo = int(4 * (max(0, 1 - (u / 13.5) ** 2)) ** .5)
        for v in range(-lo, up + 1): p.px(x + u, y - v, P('d8a468', 'a86c3c', '8c5430', '6c3e22')[0 if v == up else 1 if v > -1 else 2 if v > -3 else 3])
        if lo > 1: p.px(x + u, y + lo + 1, mul(p.get(x + u, y + lo + 1), .72))
    for m, hh, w in ((-4, 24, 11), (6, 18, 8)):
        for v in range(hh): p.px(x + m, y - v, H('6c4428'))
        for v in range(4, hh):
            b = int(2 + np.sin((v - 4) / (hh - 4) * 3.1) * 2.4)
            for u in range(1, w - (v > hh - 3) * 3 + b // 2): p.px(x + m + u, y - v, P('f8c870', 'e8a848', 'c88430', 'a46820')[3 if v % 6 == 0 else 0 if u < 3 else 1 if u < w - 3 else 2])
def pinwheel(p, x, y, c, h=9):
    """바람개비길의 바람개비"""
    for v in range(h): p.px(x, y - v, H('e8e8f0') if v & 1 else H('c0c0d0'))
    C = [H(q) for q in c]
    for (u, v, i) in ((-1, -1, 0), (-2, -2, 0), (-2, -1, 0), (1, -1, 1), (2, -2, 1), (1, -2, 1), (1, 1, 2), (2, 2, 2), (2, 1, 2), (-1, 1, 3), (-2, 2, 3), (-1, 2, 3)): p.px(x + u, y - h + v, C[i % len(C)])
    p.px(x, y - h, H('ffffff'))
WIN = (('f05850', 'f8c840', '58b0f0', '68c860'), ('f8a040', 'f07898', '60c8d8', 'f8e060'), ('b080e0', 'f05850', 'f8c840', '60b8f0'))
def river(p, o1, keep=None):
    """o1: 원본 1배 (h,w,3). keep: 건드리지 않을 곳(1배). 되돌림: 물 2배 지도"""
    w, L, R, D = masks(o1.astype(int))
    if keep is not None: w &= ~keep; L &= ~keep; R &= ~keep; D &= ~keep
    W2, L2, R2, D2 = [up_mask(m) for m in (w, L, R, D)]; A = p.A; W2 &= ~(L2 | R2)
    c = A[..., :3].astype(int); blue = (c[..., 2] > 195) & (c[..., 0] < 125) & (c[..., 2] - c[..., 0] > 95) & ~(L2 | R2)
    for _ in range(2): W2 |= ND.binary_dilation(W2) & blue
    wall = L2 | R2 | D2; up = np.zeros_like(W2)
    for k in range(1, 9): up[k:] |= wall[:-k]
    up &= W2; water(A, W2, up)
    GL, GR, SD = P('a8d048', '84b834', '649c2c', '48801f'), P('6c9c34', '50802c', '3c6824', '2c501c'), P('ecdcb0', 'd8c490', 'c0a874')
    ST_ = P('d8d4cc', 'b8b4b0', '94908f')
    dw = ND.distance_transform_edt(~W2)
    for m, G_, k in ((L2, GL, 0), (R2, GR, 1)):
        for y, x in zip(*np.nonzero(m)):
            t = noise(x // 2, y, 4) * 1.7 + noise(x // 7, y // 4, 8) * 1.3 + (.5 if (x + y) & 1 else 0) - .1; c = G_[max(0, min(3, int(t)))]
            if dw[y, x] < 7 and noise(x // 4, y // 3, 6) > .45: c = mul(ST_[0 if y % 3 == 0 else 1 if x % 4 else 2], 1 if k == 0 else .72)       # 물가의 돌
            if noise(x, y, 21) > .985: c = P('fcf8e0', 'f8d850', 'f8a8c0')[(x + y) % 3]                                                          # 들꽃
            A[y, x, :3] = c
    for y, x in zip(*np.nonzero(D2)): A[y, x, :3] = SD[int(noise(x // 2, y, 5) * 2.9)]
    q = A[..., :3].astype(int); old = (q[..., 0] > q[..., 1] + 5) & (q[..., 2] > q[..., 1] + 5) & (q[..., 0] > 100) & ~(W2 | wall) & ND.binary_dilation(W2, iterations=8) & ND.binary_dilation(wall, iterations=4)      # 덜 지워진 보라색 옛 축대
    for y, x in zip(*np.nonzero(old)): A[y, x, :3] = SD[int(noise(x // 2, y, 5) * 2.9)]
    x0, y0, x1, y1 = (2 * v for v in STREAM); q = A[y0:y1, x0:x1, :3].astype(int); s = (q[..., 2] > 180) & (q[..., 0] < 70) & (q[..., 1] < 150) & ~W2[y0:y1, x0:x1]; A[y0:y1, x0:x1, :3][s] = WAT[4]          # 물길 머리의 그늘
    bank = ND.binary_dilation(W2) & (D2 | L2 | R2); ys, xs = np.nonzero(bank); s = sorted(zip(ys, xs)); last = []
    for i, (y, x) in enumerate(s):                                  # 물가 갈대: 간격을 두고 심는다
        if noise(x, y, 31) < .35 and all(abs(x - u) > 13 or abs(y - v) > 7 for v, u in last[-60:]): last.append((y, x)); reeds(p, int(x), int(y) + 2, 5 + int(noise(x, y, 5) * 5), 8 + int(noise(y, x, 5) * 5), int(x) + int(y))
    return W2
