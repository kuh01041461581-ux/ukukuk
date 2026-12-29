"""도시 배경(2배 해상도 한 장)에 직접 찍는 익산 풍경 부품: 논, 고구마밭, 석재 야적장, 농가, 기와집, 비닐하우스, 공장, 나무, 갈대.
좌표는 화소 단위의 2:1 바닥: a 는 오른쪽 아래, b 는 왼쪽 아래로 1 화소씩. 화면 x = ox + a - b, y = oy + (a + b) / 2 - z. 빛은 왼쪽 위."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_hd import P2, H, mul, noise
from pixel_hd2 import surf, ln
class Iso(P2):
    def __init__(s, A, ox=0, oy=0): s.A = A; s.k = 1; s.ox, s.oy = ox, oy; s.clip = None; s.log = None
    def at(s, ox, oy): s.ox, s.oy = ox, oy; return s
    def G(s, a, b, z=0): return int(round(s.ox + a - b)), int(round(s.oy + (a + b) / 2 - z))
    def px(s, x, y, c):
        if c is not None and 0 <= x < s.A.shape[1] and 0 <= y < s.A.shape[0] and (s.clip is None or s.clip[y, x]):
            s.A[y, x, :3] = c[:3]; s.A[y, x, 3] = 255
            if s.log is not None: s.log[y, x] = True
    def get(s, x, y): return tuple(int(v) for v in s.A[y, x, :3]) if 0 <= x < s.A.shape[1] and 0 <= y < s.A.shape[0] and s.A[y, x, 3] else (0, 0, 0)
    def top(s, a0, a1, b0, b1, z, f):
        xs = [s.G(a, b, z) for a in (a0, a1) for b in (b0, b1)]
        for y in range(min(q[1] for q in xs) - 1, max(q[1] for q in xs) + 1):
            for x in range(min(q[0] for q in xs), max(q[0] for q in xs) + 1):
                u, v = x + .5 - s.ox, (y + .5 - s.oy + z) * 2; a, b = (u + v) / 2, (v - u) / 2; e = .8 if z else 0
                if a0 <= a <= a1 + e and b0 <= b <= b1 + e: s.px(x, y, f(min(a, a1), min(b, b1), x, y))
def P(*a): return [H(c) for c in a]
def shade(p, a0, a1, b0, b1, f=.74): p.top(a0, a1, b0, b1, 0, lambda a, b, x, y: mul(p.get(x, y), f))
def box(p, a0, a1, b0, b1, z0, z1, L, R, T):
    """상자. L·R·T: 색 하나 또는 함수(u, v, n, h) / (a, b, x, y)"""
    fl = L if callable(L) else (lambda u, v, n, h: L); fr = R if callable(R) else (lambda u, v, n, h: R); ft = T if callable(T) else (lambda a, b, x, y: T)
    p.wl(a0, a1, b1, z0, z1, fl); p.wr(a1, b1, b0, z0, z1, fr); p.top(a0, a1, b0, b1, z1, ft)
# ---- 지붕
def tin(pal, n0=3):
    """골 지붕(칼라강판·슬레이트)"""
    def f(u, v, n, m):
        if v < 1: return pal[3]
        return pal[0] if u % n0 == 0 else pal[1] if (u % n0 == 1 or v > m * .7) else pal[2]
    return f
def tile(pal):
    """기와: 세로 골 + 가로 이음"""
    def f(u, v, n, m):
        if v < 1: return pal[0] if u % 3 == 0 else pal[3]
        return pal[0] if u % 3 == 0 and v % 4 else pal[1] if u % 3 == 0 or u % 3 == 1 and v % 4 != 2 else pal[2]
    return f
def flat(c): return lambda u, v, n, m: c
def roof(p, a0, a1, b0, b1, zc, zr, dirn, fl, fr, gab, cap, dark, ins=0, w=2):
    """맞배(ins=0)·우진각 지붕. dirn='a' 면 용마루가 a 방향(왼쪽 앞면이 넓은 경사), 'b' 면 b 방향(오른쪽 앞면이 넓은 경사). gab: 박공 벽 색 함수"""
    if dirn == 'a':
        m = (b0 + b1) / 2; R0, R1 = (a0 + ins, m, zr), (a1 - ins, m, zr); C = [(a0, b0, zc), (a1, b0, zc), (a1, b1, zc), (a0, b1, zc)]
        surf(p, C[0], C[1], R1, R0, fl); surf(p, C[2], C[1], R1, R1, fr if ins else gab); surf(p, C[3], C[2], R1, R0, fl)
        ln(p, R1, C[2], cap, dark, w); ln(p, R1, C[1], mul(cap, .75), dark, w)
        if ins: ln(p, R0, C[3], cap, dark, w)
    else:
        m = (a0 + a1) / 2; R0, R1 = (m, b0 + ins, zr), (m, b1 - ins, zr); C = [(a0, b0, zc), (a1, b0, zc), (a1, b1, zc), (a0, b1, zc)]
        surf(p, C[0], C[3], R1, R0, fl); surf(p, C[3], C[2], R1, R1, fl if ins else gab); surf(p, C[2], C[1], R0, R1, fr)
        ln(p, R1, C[3], cap, dark, w); ln(p, R1, C[2], cap, dark, w)
        if ins: ln(p, R0, C[1], mul(cap, .8), dark, w)
    ln(p, R0, R1, cap, dark, w + (1 if w > 1 else 0))
GIL, GIR = P('8c94ac', '6a728e', '4e5470', '363c56'), P('626a86', '4c526e', '3a3e58', '282c42')
TIN = {'blue': (P('78b8f0', '4a90d8', '3474bc', '24589c'), P('4478b8', '305c98', '244880', '1a3868')), 'red': (P('f08868', 'd85c44', 'b84434', '903428'), P('b04c40', '8c3830', '702a28', '541e20')),
       'orange': (P('fcb468', 'ec8c3c', 'd0702c', 'a45424'), P('c07038', '9c5428', '7c4020', '5c2e18')), 'green': (P('78cc94', '48a870', '348c5c', '246c48'), P('3c8460', '2c6c50', '205440', '183f32')),
       'grey': (P('d0d4e0', 'aeb4c4', '949ab0', '747a94'), P('9096ac', '787e96', '60667e', '4a5068'))}
def wall(pal, win=None, door=None, base=2, step=9, w0=3):
    """작은 집 벽: 아래 돌단 + 창(step 간격)·문"""
    def f(u, v, n, h):
        if v < base: return pal[2]
        if door is not None and door <= u < door + 5 and v < h - 2: return pal[4] if u in (door, door + 4) else pal[5]
        if win is not None and (u - win) % step < w0 + 1 and win <= u < n - 3 and base + 2 <= v < h - 2:
            k = (u - win) % step; return pal[3] if k < w0 else pal[1]
        return pal[0] if v < h - 1 else pal[1]
    return f
CREAM_L, CREAM_R = P('fff4d8', 'e8d4ac', 'b8a07c', '4c6c94', '94683c', '6c4828'), P('d8c0a4', 'bca488', '907860', '30486c', '6c4a30', '4c3020')
WHITE_L, WHITE_R = P('fcfcf4', 'dcdce0', 'b0a898', '5078a4', 'a87848', '70482c'), P('ccc4c8', 'b0a8b4', '888090', '34507c', '785434', '50341f')
def farmhouse(p, a, b, w=30, d=20, h=11, col='blue', dirn='a', white=False, seed=0):
    """시골집: 벽 + 색 강판 맞배지붕"""
    L, R = (WHITE_L, WHITE_R) if white else (CREAM_L, CREAM_R); T = TIN[col]; shade(p, a + 4, a + w + 7, b + 3, b + d + 1)
    p.wl(a, a + w, b + d, 0, h, wall(L, 3, (w // 2 + 1) if dirn == 'a' else None)); p.wr(a + w, b + d, b, 0, h, wall(R, 4, None if dirn == 'a' else d // 2))
    gb = lambda u, v, n, m: (R if dirn == 'a' else L)[0 if (u + v) % 5 else 1]
    roof(p, a - 2, a + w + 2, b - 2, b + d + 2, h, h + (d if dirn == 'a' else w) * .36 + 2, dirn, tin(T[0]), tin(T[1]), gb, mul(T[0][0], 1.12), T[1][2])
def hanok(p, a, b, w=36, d=20, h=11, dirn='a', seed=0):
    """기와집: 돌단 + 흰 벽·나무 기둥 + 검은 기와"""
    shade(p, a + 4, a + w + 8, b + 3, b + d + 2); WD = P('a8703c', '7c4c28')
    def wf(L):
        W = P('fcf8ec', 'e4d8c0') if L else P('cfc4bc', 'b0a4a4')
        def f(u, v, n, hh):
            if v < 3: return (P('c8c0b0', 'a89c8c') if L else P('948c88', '787070'))[(u // 4 + v // 2) & 1]
            if u % 9 in (0, 1) or v == hh - 1 or u >= n - 1: return WD[0 if L else 1]
            k = u % 9
            if (u // 9) % 2 == 1 and 3 <= v < hh - 2: return (H('f4e8c4') if (k + v) & 1 else H('c89c60')) if L else (H('c4b090') if (k + v) & 1 else H('94704c'))
            return W[0] if (u + v) % 3 else W[1]
        return f
    p.wl(a, a + w, b + d, 0, h, wf(True)); p.wr(a + w, b + d, b, 0, h, wf(False))
    gb = lambda u, v, n, m: P('e0d0b4', 'b89c78')[(u + v) & 1]
    roof(p, a - 4, a + w + 4, b - 4, b + d + 4, h - 1, h + (d if dirn == 'a' else w) * .38 + 4, dirn, tile(GIL), tile(GIR), gb, H('d8dcec'), GIL[3], 5, 2)
def stonewall(p, a0, a1, b0, b1, h=6):
    """돌담 + 기와 얹음"""
    L, R = P('d8c4a0', 'b89c78', '98805f'), P('a88c70', '8a7058', '6c5644')
    if a1 - a0 > b1 - b0: p.wl(a0, a1, b1, 0, h, lambda u, v, n, hh: L[0 if (u // 3 + v // 2 * 2) % 3 == 0 else 1 if v % 2 else 2])
    else: p.wr(a1, b1, b0, 0, h, lambda u, v, n, hh: R[0 if (u // 3 + v // 2 * 2) % 3 == 0 else 1 if v % 2 else 2])
    p.top(a0 - 1, a1 + 1, b0 - 1, b1 + 1, h + 1, lambda a, b, x, y: GIL[0] if min(a - a0, b - b0) < 0 else GIL[2] if x % 3 else GIL[1])
def jars(p, a, b, n=3):
    """장독대: 배가 둥근 항아리"""
    C = P('e0986c', 'b86c40', '8c4a2c', '5c2c1c'); W = ((-1, 1), (-2, 2), (-2, 2), (-2, 2), (-1, 1), (-1, 1))
    for j in range(2):
        for i in range(n):
            x, y = p.G(a + i * 6, b + j * 6); big = (i + j) % 2
            for u in range(-1, 4): p.px(x + u, y + 1, mul(p.get(x + u, y + 1), .75))
            for v, (u0, u1) in enumerate(W[:5 + big]):
                for u in range(u0, u1 + 1): p.px(x + u, y - v, C[3] if v == 0 or (v == 4 + big and u > 0) else C[0] if u == u0 + 1 and v > 1 or v == 4 + big else C[2] if u >= u1 else C[1])
def bale(p, a, b, r=5):
    """흰 볏짚 말이(곤포)"""
    x, y = p.G(a, b)
    for dx in range(-r, r + 3): p.px(x + dx + 2, y + 1, mul(p.get(x + dx + 2, y + 1), .72)); p.px(x + dx + 2, y + 2, mul(p.get(x + dx + 2, y + 2), .8))
    for dy in range(-r - 2, 2):
        for dx in range(-r, r + 1):
            q = dx / (r + .5); t = (dy + 3) / 5.
            if q * q + max(0, abs(t) - .3) ** 2 <= 1.02: p.px(x + dx, y + dy, P('ffffff', 'eceef8', 'cfd4e8', 'a8b0cc')[min(3, max(0, int((dx + r) / (2 * r + 1) * 2.6 + (dy + 5) * .18 + ((dx + dy) & 1) * .4)))])
def paddy(p, a0, a1, b0, b1, kind='gold', seed=0, d='a'):
    """논·밭 한 배미. kind: gold 익은 벼, green 자라는 벼, stub 벤 자리, water 물 댄 논, yam 고구마 두둑"""
    if kind in ('gold', 'green'):
        C = P('ffe468', 'f8cc3c', 'e4ac28', 'c48c1c') if kind == 'gold' else P('b8e850', '8cd038', '64b428', '48941c')
        def f(a, b, x, y):
            r = (b if d == 'a' else a); i = 1 + (np.sin(a * .09 + seed) + np.cos(b * .11 + seed * 2)) * .45 + (1 if int(r) % 4 == 3 else 0) - (.9 if (x + 2 * (y & 1)) % 4 == 0 else 0) + (noise(x, y, seed) - .5) * .7
            return C[max(0, min(3, int(round(i))))]
    elif kind == 'stub':
        C = P('ecd094', 'dcb878', 'c49c5c', 'a07c40'); f = lambda a, b, x, y: C[3] if int(b if d == 'a' else a) % 5 == 0 and (x & 1) else C[2] if int(b if d == 'a' else a) % 5 == 1 else C[int(noise(x // 2, y, seed) * 1.9)]
    elif kind == 'water':
        C = P('d8f4fc', 'a4dcf0', '7cc0e0', '5ca4cc'); f = lambda a, b, x, y: H('78b838') if int(b if d == 'a' else a) % 6 == 0 and x % 3 == 0 else C[max(0, min(3, int(1.6 + np.sin(x * .13 + y * .5) * .9 + (noise(x // 4, y, seed) - .5))))]
    else:
        S, L = P('c8784c', 'ac5c38', '8c4428'), P('88d048', '58ac30', '388c24', '20701c')
        def f(a, b, x, y):
            r = int(b if d == 'a' else a) % 8; s = a if d == 'a' else b
            if r in (0, 7): return S[2] if r == 0 else S[1]
            if r == 1: return S[0]
            return L[max(0, min(3, int((r - 2) * .55 + (noise(int(s) // 2, int(b if d == 'a' else a) // 2, seed)) * 1.8 - .2)))]
    p.top(a0, a1, b0, b1, 0, f)
def ridge(p, a0, a1, b0, b1, seed=0):
    """논둑: 풀이 자란 좁은 둑"""
    C = P('b0c050', '8ca038', '6c842c'); p.top(a0, a1, b0, b1, 1, lambda a, b, x, y: C[int(noise(x // 2, y, seed) * 2.9)])
def scarecrow(p, a, b):
    x, y = p.G(a, b)
    for v in range(12): p.px(x, y - v, H('8c5c30'))
    for u in range(-4, 5): p.px(x + u, y - 8, H('e85840') if abs(u) < 4 else H('f8d0a0')); p.px(x + u, y - 7, H('c03c30') if abs(u) < 3 else None)
    for v in (6, 5, 4): [p.px(x + u, y - v, H('e85840') if u < 1 else H('b03028')) for u in (-1, 0, 1)]
    for u in (-1, 0, 1): p.px(x + u, y - 10, H('f8d8a8')); p.px(x + u, y - 11, H('f8d8a8')); p.px(x + u, y - 13, H('e0b040'))
    for u in range(-3, 4): p.px(x + u, y - 12, H('d8a030'))
def combine(p, a, b, col=('f05840', 'c83828', '902820')):
    """콤바인·트랙터"""
    C = [H(c) for c in col]; shade(p, a + 2, a + 21, b + 2, b + 12)
    box(p, a, a + 18, b, b + 10, 2, 9, lambda u, v, n, h: H('383848') if v < 2 else C[0] if v > 4 else C[1], C[2], mul(C[0], 1.12)); box(p, a + 9, a + 17, b + 1, b + 8, 9, 16, lambda u, v, n, h: H('78b0d8') if 1 < v < 6 and 0 < u < n - 1 else C[1], H('385878'), H('f8f8fc'))
    p.wl(a + 18, a + 24, b + 11, 0, 4, lambda u, v, n, h: H('f0c040') if (u + v) & 1 else H('b88820'))
def greenhouse(p, a, b, L=52, w=16, h=11, dirn='a'):
    """비닐하우스: 둥근 지붕의 반투명 비닐 + 흰 활대"""
    C = P('ffffff', 'e8f4fc', 'c8e0f0', 'a0c4dc', '7ca4c4'); shade(p, a + 3, a + (L if dirn == 'a' else w) + 4, b + 2, b + (w if dirn == 'a' else L) + 1, .78)
    for i in range(w * 2 + 1):
        t = i / (w * 2); z = h * (max(0, 1 - (2 * t - 1) ** 2)) ** .5; q = t * w
        for u in range(L):
            x, y = p.G(a + u, b + q, z) if dirn == 'a' else p.G(a + q, b + u, z); s = (t - .28) * 3.4 if dirn == 'a' else (t - .25) * 4.0; s = (.4 + max(0, s)) if dirn == 'a' else 1 + max(0, s) * 1.0
            c = C[0] if u % 7 == 0 else C[max(0, min(4, int(s + ((x + y) & 1) * .35)))]
            p.px(x, y, c); p.px(x, y + 1, c)
    if dirn == 'a':
        for i in range(w):
            z = h * (max(0, 1 - (2 * i / w - 1) ** 2)) ** .5
            for v in range(int(z)): x, y = p.G(a + L, b + w - i, v); p.px(x, y, C[3] if 5 < i < 10 and v < 7 else C[4] if (i + v) & 1 else C[3])
    else:
        for i in range(w):
            z = h * (max(0, 1 - (2 * i / w - 1) ** 2)) ** .5
            for v in range(int(z)): x, y = p.G(a + i, b + L, v); p.px(x, y, C[4] if 5 < i < 10 and v < 7 else C[1] if (i + v) & 1 else C[2])
def granite(p, a, b, w, d, h, z=0, seed=0):
    """화강암 원석 덩이(황등석: 흰 회색, 분홍빛 점)"""
    L, R, T = P('e8e4dc', 'd4cec4', 'bcb4aa'), P('b0a8a8', '989094', '80787e'), P('fcfaf4', 'f0ece4', 'e0dad0')
    g = lambda C: (lambda u, v, n, hh: C[2] if u in (0, n - 1) and v % 3 == 0 else C[int(noise(u // 2, v, seed) * 2.3)])
    box(p, a, a + w, b, b + d, z, z + h, g(L), g(R), lambda aa, bb, x, y: T[int(noise(x // 2, y, seed + 1) * 2.6)])
def gantry(p, a0, a1, b0, b1, h=26):
    """석재 공장의 노란 문형 크레인: 다리 둘 + 가로보 + 매단 돌"""
    Y = P('ffdc48', 'e8b020', 'b07c14'); 
    def leg(a, b):
        for v in range(h):
            for u in (0, 1, 2): x, y = p.G(a, b, v); p.px(x + u, y, Y[u])
    leg(a0, b0); leg(a1, b0)
    p.wl(a0 - 2, a1 + 4, b1, h - 1, h + 4, lambda u, v, n, hh: Y[0] if v > 2 else (Y[2] if (u // 2) & 1 else Y[1])); p.top(a0 - 2, a1 + 4, b0, b1, h + 4, lambda a, b, x, y: Y[0] if b < b0 + 1 or b > b1 - 1 else Y[2])
    leg(a0, b1); leg(a1, b1)
def silo(p, a, b, r=8, h=34, cap=8, pal=('fcfcff', 'e0e4f0', 'b8c0d8', '8c94b4', '646c90'), ring=9):
    """둥근 저장탑"""
    C = [H(c) for c in pal]; x0, y0 = p.G(a, b)
    for dx in range(-r, r + 9):
        for dy in range(-r // 2, r // 2 + 1):
            if ((dx - 5) / (r + 3)) ** 2 + (dy / (r / 2 + .5)) ** 2 <= 1: p.px(x0 + dx, y0 + dy, mul(p.get(x0 + dx, y0 + dy), .74))
    for dx in range(-r, r + 1):
        e = int((r / 2) * (max(0, 1 - (dx / (r + .4)) ** 2)) ** .5 + .5); i = (dx + r) / (2 * r + 1) * 4.4 - .5
        for v in range(h): p.px(x0 + dx, y0 + e - v, C[max(0, min(4, int(i + (.9 if v % ring == 0 else 0) + ((dx + v) & 1) * .35)))])
        z = cap * (1 - abs(dx) / (r + .6))
        for v in range(int(z + e * 2) + 1): p.px(x0 + dx, y0 + e - h - v, C[max(0, min(4, int(i * .8 + (.6 if dx > 0 else -.2))))])
def factory(p, a, b, w, d, h, col='blue', dirn='a', bands=None, doors=True, saw=False, sky=True):
    """공장 건물: 흰 패널 벽 + 색 띠 + 낮은 강판 지붕(saw: 톱날 지붕)"""
    T = TIN[col]; L, R = P('fcfcff', 'e4e8f4', 'c8d0e4'), P('b4bcd4', '9ca4c0', '8088a8'); band = H(bands) if bands else T[0][1]; shade(p, a + 6, a + w + 12, b + 4, b + d + 2)
    def wf(C, k):
        def f(u, v, n, hh):
            if hh - 5 <= v < hh - 2: return band if k else mul(band, .68)
            if doors and v < 10 and u % 16 in range(4, 13) and (4 < u < n - 6): return (H('7888a8') if v % 2 else H('94a4c4')) if k else (H('4c5878') if v % 2 else H('606c8c'))
            if 12 <= v < 15 and u % 5 < 3 and hh > 20: return H('5c98cc') if k else H('38608c')
            return C[2] if u % 6 == 0 else C[1] if v < 2 else C[0]
        return f
    p.wl(a, a + w, b + d, 0, h, wf(L, 1)); p.wr(a + w, b + d, b, 0, h, wf(R, 0))
    if saw:
        n = max(2, int(d // 16)); s = d / n
        for i in range(n):
            q0, q1 = b + i * s, b + (i + 1) * s
            surf(p, (a, q1, h), (a + w, q1, h), (a + w, q0 + s * .25, h + 9), (a, q0 + s * .25, h + 9), tin(T[0], 4)); surf(p, (a + w, q1, h), (a + w, q0 + s * .25, h), (a + w, q0 + s * .25, h + 9), (a + w, q0 + s * .25, h + 9), flat(R[1])); ln(p, (a, q0 + s * .25, h + 9), (a + w, q0 + s * .25, h + 9), L[0], T[0][3], 2)
    else:
        rz = h + (d if dirn == 'a' else w) * .16 + 3; roof(p, a - 1, a + w + 1, b - 1, b + d + 1, h, rz, dirn, tin(T[0], 4), tin(T[1], 4), lambda u, v, n, m: (R if dirn == 'a' else L)[0 if (u + v) % 4 else 1], mul(T[0][0], 1.1), T[1][1])
def tank(p, a, b, r=6): silo(p, a, b, r, 12, 3, ring=6)
def truck(p, a, b, col='4888e0', dirn='a'):
    c = H(col)
    if dirn == 'a': box(p, a, a + 14, b, b + 7, 2, 10, P('f4f4fc', 'd8d8e8')[0], H('b8b8cc'), H('ffffff')); box(p, a + 15, a + 20, b, b + 7, 1, 8, lambda u, v, n, h: H('304860') if v > 3 and u > 1 else c, lambda u, v, n, h: H('38587c') if v > 3 else mul(c, .72), mul(c, 1.15)); X = (3, 12, 17); [p.px(p.G(a + u, b + 7)[0] + k, p.G(a + u, b + 7)[1] - 1 + j, H('282830')) for u in X for k in (0, 1) for j in (0, 1)]
    else: box(p, a, a + 7, b, b + 14, 2, 10, H('f4f4fc'), H('c4c4d8'), H('ffffff')); box(p, a, a + 7, b + 15, b + 20, 1, 8, lambda u, v, n, h: H('78a8d0') if v > 3 else c, lambda u, v, n, h: mul(c, .72), mul(c, 1.15))
