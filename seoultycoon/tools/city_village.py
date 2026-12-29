"""판자촌 자리에 들어가는 익산 마을: 함라 한옥마을(기와집·돌담)과 들녘 농촌마을(색 지붕 농가·텃밭·비닐하우스·느티나무 정자)."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from city_kit import *
from pixel_hd import tree
from pixel_hd2 import person
TREES = []                                                       # 계절 덧그림을 얹을 나무(1배 좌표, 왼쪽 위) — city_hd 가 표로 만든다
def tr(p, a, b):
    """계절 그림이 따라붙는 둥근 나무. 잎 둘레가 1배 격자의 12x11 칸에 딱 맞는다"""
    x, y = p.G(a, b); X, Y = (x - 12) // 2, (y - 28) // 2; o = (p.ox, p.oy); p.at(X * 2 + 12, Y * 2 + 11 + 17); tree(p, 0, 0, 10, 7); p.at(*o); TREES.append((X, Y))
def pine(p, a, b, h=24, s=1.0):
    """소나무(붉은 줄기, 층진 잎) — 사철 푸르다"""
    x, y = p.G(a, b); D = P('9cd050', '64a83c', '3c8438', '246434', '184c30')
    for dx in range(-6, 9):
        for dy in range(-2, 3):
            if ((dx - 2) / 7) ** 2 + (dy / 2.4) ** 2 <= 1: p.px(x + dx, y + dy, mul(p.get(x + dx, y + dy), .74))
    for v in range(h - 4): o = int(np.sin(v * .3) * 1.4); p.px(x + o, y - v, H('c07848')); p.px(x + 1 + o, y - v, H('8c4c30'))
    for (dx, dy, r) in ((-5, -h + 9, 7), (6, -h + 5, 7), (0, -h - 1, 8)):
        r = r * s
        for yy in range(-4, 5):
            for xx in range(-int(r), int(r) + 1):
                q = (xx / r) ** 2 + (yy / 3.6) ** 2
                if q <= 1 and not (yy > 1 and (xx + yy) & 1): p.px(x + dx + xx, y + dy + yy, D[max(0, min(4, int(1.2 + yy * .55 + xx * .12 + ((xx + yy) & 1) * .5)))])
def yard(p, a0, a1, b0, b1, seed=0):
    C = P('ecd8ac', 'dcc494', 'ccb07c'); p.top(a0, a1, b0, b1, 0, lambda a, b, x, y: C[int(noise(x // 2, y, seed) * 2.6)])
def grass(p, a0, a1, b0, b1, seed=0):
    C = P('98cc40', '7cb830', '64a428', '4c8c24'); p.top(a0, a1, b0, b1, 0, lambda a, b, x, y: C[max(0, min(3, int(noise(x // 2, y, seed) * 1.6 + np.sin(a * .11 + seed) * .7 + np.cos(b * .13) * .7 + .9 + ((x + y) & 1) * .35)))])
def lane(p, a0, a1, b0, b1): C = P('d8d0c4', 'c8c0b8', 'b8b0ac'); p.top(a0, a1, b0, b1, 0, lambda a, b, x, y: C[2] if min(a - a0, a1 - a, b - b0, b1 - b) < 1 else C[int(noise(x // 2, y, 9) * 1.8)])
def pavilion(p, a, b, s=9):
    """모정(마을 정자)"""
    shade(p, a - s + 3, a + s + 5, b - s + 2, b + s + 2); WD = P('c88850', '94603a', '6c4428'); box(p, a - s + 2, a + s - 2, b - s + 2, b + s - 2, 0, 3, WD[1], WD[2], WD[0])
    for (u, v) in ((-s + 3, -s + 3), (s - 3, -s + 3), (-s + 3, s - 3), (s - 3, s - 3)):
        for z in range(3, 13): x, y = p.G(a + u, b + v, z); p.px(x, y, WD[0]); p.px(x + 1, y, WD[2])
    q = s + 2; C = [(a - q, b - q, 12), (a + q, b - q, 12), (a + q, b + q, 12), (a - q, b + q, 12)]; T = (a, b, 24)
    surf(p, C[0], C[1], T, T, tile(GIR)); surf(p, C[0], C[3], T, T, tile(GIL)); surf(p, C[2], C[1], T, T, tile(GIR)); surf(p, C[3], C[2], T, T, tile(GIL))
    for c, k in ((C[3], 'b8c0d8'), (C[2], '9098b4'), (C[1], '7c84a0')): ln(p, T, c, H(k), GIL[3], 1)
    x, y = p.G(*T); [p.px(x + dx, y - dy, H('e8ecf8')) for dx in (0, 1) for dy in range(3)]
Q = 47                                                                # 집터 한 칸
def plot(p, a, b, k, sd):
    """집터 한 칸(47x47)을 (a,b) 에. k: 종류"""
    C = ('blue', 'orange', 'green', 'red', 'grey'); c = C[sd % 5]
    if k == 'han':                                                       # 기와집 + 돌담
        yard(p, a + 1, a + 45, b + 1, b + 45, sd); stonewall(p, a + 1, a + 45, b + 1, b + 3, 5); stonewall(p, a + 1, a + 3, b + 3, b + 45, 5); hanok(p, a + 9, b + 9, 30, 15, 10); jars(p, a + 9, b + 33, 2); stonewall(p, a + 43, a + 45, b + 3, b + 45, 5); stonewall(p, a + 1, a + 18, b + 43, b + 45, 5); stonewall(p, a + 27, a + 45, b + 43, b + 45, 5)
    elif k == 'hang':                                                    # ㄱ자 기와집
        yard(p, a + 1, a + 45, b + 1, b + 45, sd); stonewall(p, a + 1, a + 45, b + 1, b + 3, 5); stonewall(p, a + 1, a + 3, b + 3, b + 45, 5); hanok(p, a + 8, b + 8, 33, 13, 10); hanok(p, a + 28, b + 20, 13, 17, 9, 'b'); stonewall(p, a + 43, a + 45, b + 3, b + 45, 5); stonewall(p, a + 1, a + 14, b + 43, b + 45, 5); stonewall(p, a + 23, a + 45, b + 43, b + 45, 5)
    elif k == 'hantree':
        yard(p, a + 1, a + 45, b + 1, b + 45, sd); stonewall(p, a + 1, a + 45, b + 1, b + 3, 5); stonewall(p, a + 1, a + 3, b + 3, b + 45, 5); hanok(p, a + 9, b + 9, 28, 14, 10); tr(p, a + 16, b + 38); stonewall(p, a + 43, a + 45, b + 3, b + 45, 5); stonewall(p, a + 24, a + 45, b + 43, b + 45, 5)
    elif k == 'farm':                                                    # 농가 + 텃밭
        yard(p, a, a + 46, b, b + 24, sd); farmhouse(p, a + 10, b + 6, 28, 15, 9, c, seed=sd); paddy(p, a + 2, a + 45, b + 29, b + 45, 'yam', sd, 'a'); jars(p, a + 3, b + 22, 2)
    elif k == 'farm2':                                                   # 농가 두 채
        yard(p, a, a + 46, b, b + 46, sd); farmhouse(p, a + 8, b + 7, 24, 14, 8, c, seed=sd); farmhouse(p, a + 26, b + 27, 16, 15, 8, C[(sd + 2) % 5], 'b', True); grass(p, a + 1, a + 20, b + 28, b + 45, sd); 
    elif k == 'farmtree':
        yard(p, a, a + 46, b, b + 46, sd); farmhouse(p, a + 12, b + 9, 27, 16, 9, c, seed=sd); tr(p, a + 14, b + 39); grass(p, a + 26, a + 45, b + 32, b + 45, sd)
    elif k == 'house':                                                   # 용마루가 b 방향인 집
        yard(p, a, a + 46, b, b + 46, sd); farmhouse(p, a + 12, b + 9, 17, 26, 9, c, 'b', True, sd); paddy(p, a + 33, a + 45, b + 3, b + 44, 'yam', sd, 'b'); 
    elif k == 'green': grass(p, a, a + 46, b, b + 46, sd); greenhouse(p, a + 4, b + 8, 38, 14, 9); greenhouse(p, a + 4, b + 27, 38, 14, 9)
    elif k == 'gold': ridge(p, a, a + 46, b, b + 46, sd); paddy(p, a + 2, a + 45, b + 2, b + 45, 'gold', sd, 'a' if sd & 1 else 'b')
    elif k == 'stub': ridge(p, a, a + 46, b, b + 46, sd); paddy(p, a + 2, a + 45, b + 2, b + 45, 'stub', sd, 'b'); [bale(p, a + u, b + v) for u, v in ((14, 14), (30, 20), (18, 34))]
    elif k == 'yam': paddy(p, a + 1, a + 46, b + 1, b + 45, 'yam', sd, 'a' if sd & 1 else 'b')
    elif k == 'jeong': grass(p, a, a + 46, b, b + 46, sd); yard(p, a + 14, a + 40, b + 14, b + 40, sd); tr(p, a + 9, b + 12); pavilion(p, a + 27, b + 27); tr(p, a + 12, b + 40); person(p, a + 36, b + 42, 'e85860')
    elif k == 'pines': grass(p, a, a + 46, b, b + 46, sd); [pine(p, a + u, b + v, 22 + (u & 3)) for u, v in ((12, 12), (30, 10), (20, 26), (38, 28), (10, 36), (28, 41))]
    elif k == 'trees': grass(p, a, a + 46, b, b + 46, sd); [tr(p, a + u, b + v) for u, v in ((14, 14), (34, 20), (18, 36))]
def village(p, x, y, rows, clip=None, g=3):
    """(x, y): 구역 꼭대기 화소. rows[j][i]: b 방향 j, a 방향 i 칸의 종류. 빈 문자열은 건너뛴다. 줄·칸 사이에 골목(g 화소)이 들어간다"""
    old = p.clip
    if clip is not None: p.clip = clip if old is None else (clip & old)
    nb, na = len(rows), max(len(r) for r in rows); p.at(x, y); lane(p, 0, na * (Q + g) - g, 0, nb * (Q + g) - g)
    for s in range(na + nb - 1):
        for j in range(nb):
            i = s - j
            if 0 <= i < len(rows[j]) and rows[j][i]: p.at(x, y); plot(p, i * (Q + g), j * (Q + g), rows[j][i], i * 2 + j * 3 + x % 5)
    p.clip = old
