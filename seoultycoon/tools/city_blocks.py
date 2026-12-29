"""구역 하나를 통째로 새로 그리는 것들: 국가식품클러스터(식품 공장 단지), 한반도 모양 금마저수지(지도연못), 천만송이 국화밭."""
import os, sys
import numpy as np
from scipy import ndimage as ND
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from city_kit import *
from pixel_hd2 import person
import city_village as VI, city_river as RI
def pave(p, a0, a1, b0, b1, pal=('d8e4ff', 'b8ccf8', 'a8bcec'), step=8):
    """보도블록(원본의 하늘빛 보도와 같은 색)"""
    C = [H(c) for c in pal]; p.top(a0, a1, b0, b1, 0, lambda a, b, x, y: C[0] if b1 - b < 1.2 or a1 - a < 1.2 else C[2] if int(a) % step == 0 or int(b) % step == 0 else C[1])
def asphalt(p, a0, a1, b0, b1, seed=0):
    C = P('a8a8b4', '9c9caa', '9090a0'); p.top(a0, a1, b0, b1, 0, lambda a, b, x, y: C[int(noise(x // 2, y, seed) * 2.4)])
def lines(p, a0, a1, b0, b1, n, dirn='a', c='f0f0f8'):
    """주차선"""
    for i in range(n + 1):
        t = i / n
        for k in range(int((b1 - b0) if dirn == 'a' else (a1 - a0))):
            x, y = p.G(a0 + (a1 - a0) * t, b0 + k) if dirn == 'a' else p.G(a0 + k, b0 + (b1 - b0) * t); p.px(x, y, H(c))
def car(p, a, b, c, dirn='a'):
    C = H(c)
    if dirn == 'a': box(p, a, a + 11, b, b + 6, 1, 4, lambda u, v, n, h: C, mul(C, .7), mul(C, 1.15)); box(p, a + 2, a + 8, b + 1, b + 5, 4, 7, H('48688c'), H('2c4464'), mul(C, 1.2))
    else: box(p, a, a + 6, b, b + 11, 1, 4, lambda u, v, n, h: C, mul(C, .7), mul(C, 1.15)); box(p, a + 1, a + 5, b + 3, b + 9, 4, 7, H('5c80a8'), H('2c4464'), mul(C, 1.2))
def label(p, a, b, z, s, c, face='l'):
    """벽 간판 글자: 벽면을 따라 기울어지는 작은 글자. face l 왼쪽 앞면, r 오른쪽 앞면"""
    for i, ch in enumerate(s):
        g = FONT[ch]
        for v, row in enumerate(g):
            for u, k in enumerate(row):
                if k != '#': continue
                d = i * 6 + u
                x, y = p.G(a + d, b, z - v) if face == 'l' else p.G(a, b - d, z - v)
                p.px(x, y, H(c))
FONT = {'F': ('#####', '#....', '####.', '#....', '#....', '#....'), 'O': ('.###.', '#...#', '#...#', '#...#', '#...#', '.###.'), 'D': ('####.', '#...#', '#...#', '#...#', '#...#', '####.'), 'P': ('####.', '#...#', '####.', '#....', '#....', '#....'),
        'L': ('#....', '#....', '#....', '#....', '#....', '#####'), 'I': ('.###.', '..#..', '..#..', '..#..', '..#..', '.###.'), 'S': ('.####', '#....', '.###.', '....#', '....#', '####.'), 'K': ('#...#', '#..#.', '###..', '#..#.', '#...#', '#...#')}
def office(p, a, b, w, d, h, glass=('b8ecf8', '6cb8e0', '4488c0'), glassr=('6898c4', '406c9c', '2c4c78')):
    """유리 연구동: 흰 띠와 유리창이 층층이"""
    L, R = P('fcfcff', 'dce4f4'), P('b8c0d8', 'a0a8c4'); G1, G2 = P(*glass), P(*glassr); shade(p, a + 5, a + w + 12, b + 4, b + d + 2)
    f = lambda C, G_: (lambda u, v, n, hh: C[0] if v % 8 < 3 or v > hh - 3 else C[1] if u % 10 == 0 else G_[0 if (u + v) % 10 in (3, 4) else 1 if u % 10 < 6 else 2])
    p.wl(a, a + w, b + d, 0, h, f(L, G1)); p.wr(a + w, b + d, b, 0, h, f(R, G2)); p.top(a, a + w, b, b + d, h, lambda aa, bb, x, y: H('ffffff') if min(aa - a, bb - b, a + w - aa, b + d - bb) < 2 else H('c4ccdc') if (x + y) & 1 else H('ccd4e4'))
    box(p, a + w * .3, a + w * .6, b + d * .3, b + d * .6, h, h + 5, H('e4e8f4'), H('a8b0c8'), H('f4f8ff'))
def foodpolis(p, tree=VI.tr):
    """국가식품클러스터(익산 왕궁면): 곡물 사일로·식품 공장·연구동·트럭. 원점은 구역 꼭대기, a 0..228, b 0..170"""
    pave(p, 0, 228, 0, 170); asphalt(p, 7, 221, 7, 163, 3); VI.grass(p, 7, 40, 100, 163, 2); VI.grass(p, 150, 221, 147, 163, 4); VI.grass(p, 7, 221, 7, 11, 5)
    # 뒷줄: 사일로와 승강탑
    L, R = P('fcfcff', 'e0e4f0', '4890d8'), P('b0b8d0', '9ca4bc', '30609c')
    f = lambda C: (lambda u, v, n, h: C[2] if h - 16 < v < h - 10 or v % 24 == 0 else C[1] if u % 5 == 0 else C[0])
    shade(p, 48, 72, 14, 34); box(p, 42, 58, 12, 28, 0, 84, f(L), f(R), H('f4f8ff'))
    for a in (70, 87, 104): silo(p, a, 17, 8, 66, 8)
    for a in (74, 91, 108): silo(p, a, 36, 8, 58, 8)
    p.wl(56, 112, 18, 76, 80, lambda u, v, n, h: H('f0b838') if (u + v) % 4 else H('a87414'))                 # 컨베이어 다리
    office(p, 10, 14, 24, 40, 42)
    factory(p, 128, 16, 90, 34, 24, 'blue', 'a', '3080d0')
    # 가운데
    factory(p, 12, 66, 104, 34, 26, 'red', 'a', 'e85840', saw=True); p.wl(34, 94, 100, 10, 20, lambda u, v, n, h: H('dcd8e4') if v == 0 else H('fffdf4')); label(p, 38, 100, 18, 'FOODPOLIS', '2454a4')
    factory(p, 134, 66, 56, 40, 26, 'green', 'b', '38a068')
    for a, b in ((200, 70), (200, 86), (213, 78)): tank(p, a, b, 6)
    # 앞줄
    asphalt(p, 44, 146, 112, 163, 8); lines(p, 50, 140, 116, 130, 6, 'a')
    for i, c in enumerate(('4888e0', 'f0a030', '58a868', 'e85860')): truck(p, 54 + i * 16 if i < 3 else 118, 118, c, 'b')
    factory(p, 152, 118, 50, 26, 18, 'orange', 'a', 'f09030')
    for i, c in enumerate(('f04848', 'f8f8fc', '3878d8', 'f8c840', '58b888')): car(p, 52 + i * 15, 148, c, 'b')
    for a, b in ((18, 112), (30, 128), (16, 146), (32, 154), (158, 156), (178, 156), (198, 156)): tree(p, a, b)
KOREA = ((130.7, 42.3), (129.9, 41.7), (129.7, 40.9), (129.1, 40.6), (128.3, 40.0), (127.6, 39.8), (127.4, 39.25), (127.95, 38.95), (128.45, 38.4), (128.95, 37.75), (129.4, 37.05), (129.42, 36.5), (129.58, 36.05), (129.4, 35.5), (129.1, 35.1), (128.6, 34.85), (127.8, 34.7), (127.4, 34.5), (126.85, 34.35), (126.3, 34.45), (126.4, 35.1), (126.65, 35.6), (126.6, 36.05), (126.2, 36.7), (126.75, 37.0), (126.6, 37.55),
         (126.0, 37.8), (125.3, 37.7), (124.7, 38.1), (125.3, 38.7), (125.1, 39.45), (124.4, 39.95), (125.0, 40.5), (126.0, 41.1), (126.9, 41.75), (128.1, 41.45), (128.15, 42.0), (129.2, 42.35), (129.9, 43.0), (130.5, 42.6))
def jido(p, x0, y0, x1, y1, park, seed=0):
    """한반도 모양 저수지. (x0,y0)-(x1,y1) 상자에 지도를 맞춘다. park: 풀밭으로 덮을 곳(2배 지도)"""
    from PIL import Image, ImageDraw
    h, w = p.A.shape[:2]; k = 6; im = Image.new('L', ((x1 - x0 + 20) * k, (y1 - y0 + 20) * k), 0); f = lambda q: ((10 + (q[0] - 124.3) / 6.4 * (x1 - x0)) * k, (10 + (43 - q[1]) / 8.65 * (y1 - y0)) * k)
    ImageDraw.Draw(im).polygon([f(q) for q in KOREA], fill=255); m = np.asarray(im).astype(float) / 255; m = ND.gaussian_filter(m, 1.5 * k) > .5; m = m.reshape((y1 - y0 + 20), k, (x1 - x0 + 20), k).mean((1, 3)) > .5
    W2 = np.zeros((h, w), bool); yy0, xx0 = max(0, y0 - 10), x0 - 10; W2[yy0:y1 + 10, xx0:x1 + 10] = m[yy0 - (y0 - 10):]
    G_ = P('80cc2c', '5cb814', '38a408', '189400'); D = ND.distance_transform_edt(~W2)
    for y, x in zip(*np.nonzero(park)):
        i = noise(x // 2, y, seed) * 1.5 + np.sin(x * .045 + seed) * .7 + np.cos(y * .1 + x * .02) * .7 + .9 + ((x + y) & 1) * .4; p.px(x, y, G_[max(0, min(3, int(i)))])
    S_ = P('ecdcb0', 'd4bc88', 'b09464')
    for y, x in zip(*np.nonzero(park & (D < 6))): p.px(x, y, S_[0 if D[y, x] > 4 else 1 if D[y, x] > 2 else 2])                          # 둘레 산책로
    up = np.zeros_like(W2)
    for q in range(1, 5): up[q:] |= ~W2[:-q]
    RI.water(p.A, W2, up & W2); return W2
def lotus(p, x, y, n=9, seed=0):
    """연잎과 연꽃"""
    L = P('a0dc58', '60b43c', '388c34', '206c2c')
    for i in range(n):
        u, v = int((noise(i, seed, 1) - .5) * 30), int((noise(i, seed, 2) - .5) * 14)
        for dy in range(-1, 2):
            for dx in range(-3, 4):
                if (dx / 3.4) ** 2 + (dy / 1.5) ** 2 <= 1 and not (dx == 1 and dy == 0): p.px(x + u + dx, y + v + dy, L[max(0, min(3, dy + 1 + (dx > 1)))])
        if noise(i, seed, 3) > .5: [p.px(x + u + a, y + v - 1 - b, H(c)) for a, b, c in ((-1, 0, 'f090b8'), (0, 0, 'ffd8e8'), (1, 0, 'f090b8'), (0, 1, 'ffb8d4'), (-1, 1, 'ffc8dc'), (1, 1, 'e878a8'))]
def duck(p, x, y, f=1):
    """원앙(금마저수지에 무리 지어 산다)"""
    for u, v, c in ((-2, 0, 'c86828'), (-1, 0, 'e89838'), (0, 0, 'e89838'), (1, 0, '9c4c98'), (-3, -1, '3c5ca8'), (-2, -1, 'f0a840'), (-1, -1, 'f8c860'), (0, -1, 'c86828'), (1, -1, 'f8f0e0'), (1, -2, 'f8f0e0'), (2, -2, 'f8f0e0'), (1, -3, '388858'), (2, -3, 'e87830'), (3, -2, 'e84830')): p.px(x + u * f, y + v, H(c))
    for u in range(-4, 4): p.px(x + u * f, y + 1, H('c8f0f4'))
def willow(p, x, y, h=30):
    """물가 수양버들"""
    L = P('c8e868', '94c840', '64a030', '3c7824')
    for v in range(h - 8): o = int(np.sin(v * .2) * 1.2); [p.px(x + o + u, y - v, H(c)) for u, c in ((0, 'a07850'), (1, '6c4c34'))]
    for u in range(-13, 14):
        t = h - 2 - abs(u) * .55 + noise(u, x, 2) * 3; ln_ = 10 + (1 - (u / 14) ** 2) * 8 + noise(u, x, 5) * 7
        for v in range(int(ln_)):
            i = v / ln_ * 1.8 + (1.2 if u > 4 else 0) + ((u + 20) % 3 == 0) * .9; p.px(x + u, int(y - t + v), L[max(0, min(3, int(i)))])
FL = (('ffe860', 'f8c020', 'c88c10'), ('f890c8', 'e04890', 'a02868'), ('ffffff', 'e8e4f0', 'b8b0c8'), ('ff9850', 'f06428', 'b03c14'), ('d898f0', 'a850d0', '703098'), ('ff7070', 'e03040', '981c2c'))
def bed(p, a0, a1, b0, b1, k, d='b'):
    """국화 이랑"""
    C = [H(c) for c in FL[k % len(FL)]]; g = P('5c9c34', '3c7828')
    def f(a, b, x, y):
        r = int(a if d == 'b' else b) % 6; s = int(b if d == 'b' else a)
        if r == 5: return g[1]
        if r == 4: return g[0] if (x + y) & 1 else C[2]
        return C[0 if noise(x, y, k) > .62 else 1 if noise(x, y, k + 9) > .3 else 2]
    p.top(a0, a1, b0, b1, 0, f)
def flowertower(p, a, b):
    """국화로 덮은 석탑(천만송이 국화축제의 큰 조형물)"""
    z = 0; shade(p, a - 8, a + 18, b - 6, b + 12)
    for i, (r, h) in enumerate(((12, 5), (9, 8), (8, 6), (7, 6), (5, 5))):
        k = 0 if i else 3; C = [H(c) for c in FL[k]]; g = lambda q: (lambda u, v, n, hh: C[min(2, q + (0 if noise(u, v, i) > .5 else 1))])
        box(p, a - r, a + r, b - r, b + r, z, z + h, g(0), g(1), lambda aa, bb, x, y: C[0 if noise(x, y, i) > .4 else 1])
        if i: box(p, a - r - 2, a + r + 2, b - r - 2, b + r + 2, z + h, z + h + 2, H('fff8d8'), H('d8b860'), H('fff4b0')); z += 2
        z += h
    x, y = p.G(a, b, z)
    for v in range(7): p.px(x, y - v, H('f8d048')); p.px(x + 1, y - v, H('c89020'))
def gukhwa(p):
    """천만송이 국화밭. a 0..122, b 0..104"""
    pave(p, 0, 122, 0, 104); VI.grass(p, 5, 117, 5, 99, 6); VI.yard(p, 54, 64, 5, 99, 1); VI.yard(p, 5, 117, 47, 57, 2); VI.yard(p, 38, 80, 32, 72, 3)
    bed(p, 8, 50, 8, 28, 0); bed(p, 8, 34, 31, 44, 1, 'a'); bed(p, 68, 114, 8, 28, 4); bed(p, 84, 114, 31, 44, 3, 'a'); bed(p, 8, 34, 60, 74, 2, 'a'); bed(p, 8, 50, 77, 96, 5); bed(p, 84, 114, 60, 74, 0, 'a'); bed(p, 68, 114, 77, 96, 1)
    VI.pavilion(p, 20, 18, 9); flowertower(p, 59, 52)
    for a, b, c in ((38, 62, 'e85860'), (42, 65, '3878d8'), (78, 48, 'f8c840'), (59, 82, 'f8f8fc'), (62, 86, 'e87830'), (30, 53, '9058c8'), (96, 52, '58a868')): person(p, a, b, c)
    for a, b in ((8, 99), (117, 8), (112, 101)): VI.tr(p, a - 2, b - 4)
