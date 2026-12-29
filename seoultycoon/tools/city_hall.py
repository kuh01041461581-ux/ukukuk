"""익산시청 구역(204x204)을 2배 도트로 새로 그린다. 뉴스 사진과 조감도를 보고 비율·부품을 맞췄다(사진은 보기만 했다).
본관: 흰 세로 핀 격자, 오른쪽은 곧고 왼쪽은 계단으로 파인 미륵사지 석탑 모양 유리 홈, 왼쪽 위 무지개 석탑 상징 + 익산시청, 지붕 태양광판 / 베이지색 저층부 / 금빛 간판이 달린 의회동 / 앞마당: 태극 무늬 꽃밭이 있는 잔디 광장.
게임이 덧그리는 작은 시민들의 길은 비워 둔다: b 153·170 (a 83~176), a 109 (b 15~170), a 179 (b 47~155), b 10 (a 105~200), 아래 두 변의 보도."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from city_kit import *
from pixel_hd import text, tree
from pixel_hd2 import person
import city_village as VI
FIN, SPAN = P('ffffff', 'ccd4e6'), P('e8ecf6', 'b8c0d6'); GLS = P('c4ecf8', '84c4e0', '5498c4', '34689c', '244c7c'); SFIN, SGL = P('b0b8d2', '9099b8', '7c86a8'), P('6c90b4', '486c94', '304c74')
W, HT, D, R_ = 108, 95, 7, 80                                              # 정면 너비, 높이, 홈 깊이, 홈 오른쪽 끝
STEP = {8: 53, 7: 47, 6: 39, 5: 32, 4: 25, 3: 0, 2: 52, 1: 52, 0: 52}                # 층마다 홈이 시작하는 자리(석탑처럼 위로 갈수록 좁다)
def inside(u, v): return 0 <= v < 72 and STEP[int(v) // 8] <= u < R_
def glass(u, v, lo=0, s=1): i = 1.1 + (1 - v / HT) * 1.5 + (noise(u // 4, v // 8, s) - .5) * 1.5 + lo + (.5 if u % 4 == 3 else 0); return GLS[max(0, min(4, int(i)))]
def facade(u, v, n, h):
    if v >= 79:                                                          # 맨 위 흰 띠
        return H('ffffff') if v == h - 1 else H('c4cce0') if v == 79 else H('f4f6fc')
    if inside(u, v):
        for t in range(1, D + 1):
            x, y = u + t, v - t
            if x >= R_: return P('a4acc4', '8c94b0', '747c9c')[min(2, (0 if int(y) % 4 < 2 else 1) + (t > 4))]
            if not inside(x, y): return H('dcd4c4')
        k = int(y) % 8
        if k < 2: return H('fff2d4') if k == 1 else H('bcae98')                               # 층 띠(밤에 불이 들어오는 석탑 지붕돌)
        return GLS[1] if x % 4 == 0 else GLS[min(4, 2 + (k < 5) + (noise(x // 4, int(y) // 8, 5) > .7))]
    if inside(u + 1, v) or inside(u, v - 1) or (0 <= v < 73 and u == R_): return H('ffffff')                               # 홈 테두리
    k, b = v % 8, u % 4
    if b == 0: return FIN[0]
    if b == 1: return FIN[1]
    return SPAN[0] if k == 7 else SPAN[1] if k == 0 else glass(u, v)
def side(u, v, n, h):
    if v >= 79: return H('c0c8de') if v < h - 1 else H('dce2f0')
    if 19 <= u < 30:
        return SGL[2] if 21 <= u < 28 and v % 16 in range(4, 12) and v > 24 else SFIN[1] if v % 8 == 0 else SFIN[0]
    k = u % 4; return SFIN[0] if k == 0 else SFIN[1] if k == 1 or v % 8 in (0, 7) else SGL[0 if noise(u // 4, v // 8, 3) > .75 else 1 if v % 8 > 3 else 2]
def solar(a0, b0, pa=13, pb=11):
    N = P('5c7cc0', '34508c', '243c70')
    return lambda a, b, x, y: H('ccd4e4') if (a - a0) % pa > pa - 2.4 else N[0] if (b - b0) % pb < 1 or (a - a0) % pa < 1 else N[1 if (a - a0) % pa < pa * .5 else 2]
def logo(p, x, y):
    """무지개 석탑 상징"""
    for i, (w, c) in enumerate(((2, 'f89820'), (4, 'f8c830'), (6, '58b848'), (8, '38a0d8'), (10, '7848b0'), (12, 'e84890'))):
        for u in range(w): X = x + 6 - w // 2 + u; p.px(X, y + i * 2 - (X - x) // 2, H(c)); p.px(X, y + i * 2 + 1 - (X - x) // 2, mul(H(c), .8) if u % 3 == 1 and 0 < i < 5 else H(c))
NAME = ('''
..####....##.
.##..##...##.
.##..##...##.
.##..##...##.
..####....##.
..........##.
.............
.##########..
.........##..
.........##..
.........##..''', '''
....##....##.
....##....##.
....##....###
...####...##.
..##..##..##.
.##....##.##.
..........##.
..##.........
..##.........
..##.........
..#########..''', '''
....##....##.
....##....##.
....##....##.
....##....##.
...####...##.
...#..#...##.
..##..##..##.
.##....##.##.
.#......#.##.
..........##.
..........##.''', '''
...####...##.
.........###.
.########.##.
...####...##.
.###..###.##.
..........##.
....#####....
...##...##...
...##...##...
...##...##...
....#####....''')
def letters(p, x, y, c, adv=14):
    """벽을 따라 비스듬히 붙인 글자(왼쪽 아래 기준)"""
    for i, g in enumerate(NAME):
        R = g.strip('\n').split('\n')
        for v, row in enumerate(R):
            for u, ch in enumerate(row):
                if ch == '#': X = x + i * adv + u; p.px(X, y - (X - x) // 2 - (len(R) - 1 - v), c)
def bays(col, step=5, win=2, z0=5, z1=16, base=5):
    """저층부: 세로로 긴 창"""
    def f(u, v, n, h):
        if v < base: return H('585070') if (u % 10) > 1 else col[1]
        if v == base or v >= h - 2: return col[0]
        if u % step in range(2, 2 + win) and z0 + 2 <= v < z1 and 1 < u < n - 2: return GLS[2 if v > z1 - 4 else 3]
        return col[1] if v % 6 == 0 else col[0] if u % step < 3 else col[2]
    return f
def council(p):
    """의회동: 엇갈린 세로 창, 금빛 살 간판, 필로티"""
    a0, a1, b0, b1, h = 44, 94, 0, 46, 48
    def f(u, v, n, hh):
        if v < 9: return H('e4e8f4') if u % 11 < 2 else H('4c5070') if v < 7 else H('34385c')
        if v < 11: return H('f0c860') if v == 10 else H('b88c34')
        if v >= hh - 3: return H('ffffff')
        k = (v - 11) // 9; j = (u + (k * 3) % 5) % 6; vv = (v - 11) % 9
        return glass(u, v * 2, .4, 7) if j in (2, 3) and 1 < vv < 8 and 2 < u < n - 2 else H('d8deec') if j == 4 or vv == 0 else H('f6f8fd')
    def fl(u, v, n, hh): return H('c4cce0') if v >= hh - 3 else H('5c6080') if v < 9 else SGL[1] if u % 6 in (2, 3) and (v - 11) % 9 > 1 else SFIN[0]
    p.wl(a0, a1, b1, 0, h, fl); p.wr(a1, b1, b0, 0, h, f); p.top(a0, a1, b0, b1, h, lambda a, b, x, y: H('ffffff') if min(a - a0, a1 - a, b - b0, b1 - b) < 2 else H('ccd4e4') if min(a - a0, a1 - a, b - b0, b1 - b) < 5 else solar(a0 + 5, b0 + 5, 12, 9)(a, b, x, y))
    # 금빛 살 간판 + 의회 상징
    p.wr(a1 + 2, 26, 4, 26, 47, lambda u, v, n, hh: H('fcdc88') if u in (0, n - 1) or v in (0, hh - 1) else H('d8a850') if v % 3 else H('a87830'))
    x, y = p.G(a1 + 2, 15, 39)
    for dx in range(-4, 5):
        for dy in range(-4, 5):
            q = dx * dx + dy * dy
            if q <= 18: p.px(x + dx, y + dy - dx // 2, H('fff8d0') if q > 12 or q < 3 else H('f0b030') if (dx * dy) % 2 == 0 else H('fcd860'))
    for i in (0, 1): [p.px(p.G(a1 + 2, 21 - k, 32 - i * 2)[0], p.G(a1 + 2, 21 - k, 32 - i * 2)[1], H('fff4c8')) for k in range(12) if (k + i) % 4]
def main(p):
    a0, a1, b0, b1 = 32, 78, 52, 160
    p.wl(a0, a1, b1, 0, HT, side); p.wr(a1, b1, b0, 0, HT, facade)
    p.top(a0, a1, b0, b1, HT, lambda a, b, x, y: H('ffffff') if min(a - a0, a1 - a, b - b0, b1 - b) < 2 else H('b4bcd0') if min(a - a0, b - b0) < 4 else H('ccd4e4') if min(a1 - a, b1 - b) < 5 else solar(a0 + 5, b0 + 5)(a, b, x, y))
    box(p, a0 + 4, a0 + 15, 78, 112, HT, HT + 8, H('b8c0d6'), lambda u, v, n, h: H('8c94b0') if v % 2 and 3 < u < n - 3 else H('e8ecf6'), H('f8faff'))
    x, y = p.G(a1, b1 - 4, HT - 14); letters(p, x, y, H('24387c')); x, y = p.G(a1, b1 - 62, HT - 2); logo(p, x, y)                    # 글씨가 먼저: 시장 말풍선 화살표에 가리지 않는다
def podium(p):
    L, R = P('d8ac78', 'c0925f', 'a87c50'), P('ffe8bc', 'f8d498', 'e8bc80'); h = 23
    for a1, b0, b1 in ((90, 110, 122), (102, 122, 163)):
        p.wl(78, a1, b1, 0, h, bays(L)); p.wr(a1, b1, b0, 0, h, bays(R)); p.top(78, a1, b0, b1, h, lambda a, b, x, y: H('fff8e8') if min(a1 - a, b1 - b) < 2 or (b0 > 115 and b - b0 < 1.5) else H('ecdcc4') if (x + y) & 1 else H('e4d2b6'))
    p.top(83, 97, 128, 158, h, lambda a, b, x, y: H('4c9028') if min(97 - a, 158 - b) < 1 else GRN[int(noise(x // 2, y, 3) * 2.9)]); [p.px(p.G(a, b, h)[0], p.G(a, b, h)[1] - k, H(c)) for a, b in ((84, 134), (90, 140), (86, 150), (94, 152), (95, 134)) for k, c in enumerate(('3c7c28', '64a838', '98d050'))]
def entrance(p):
    """현관: 유리 지붕과 파란 현수막, 붉은 바닥"""
    p.top(79, 108, 86, 100, 0, lambda a, b, x, y: H('e05050') if min(b - 86, 100 - b) > 1.5 else H('b83440'))
    for b in (84, 102): p.wr(92, b + 1, b - 1, 0, 13, lambda u, v, n, h: H('f4f8ff') if u == 0 else H('a8b0c8'))
    box(p, 79, 93, 82, 104, 13, 16, H('c8d8ec'), lambda u, v, n, h: H('ffffff') if v == 2 else H('2c6cd0') if u % 5 else H('ffffff'), lambda a, b, x, y: H('c8f0fc') if int(b) % 5 else H('ffffff'))
def pergola(p, a, b, w, d, h=11):
    shade(p, a + 3, a + w + 3, b + 2, b + d + 2, .8)
    for u, v in ((0, 0), (w, 0), (0, d), (w, d)):
        for z in range(h): x, y = p.G(a + u, b + v, z); p.px(x, y, H('5c4038')); p.px(x + 1, y, H('3c2828'))
    p.top(a - 1, a + w + 1, b - 1, b + d + 1, h, lambda aa, bb, x, y: H('a06c50') if int(aa) % 3 == 0 else H('6c4438')); p.wl(a - 1, a + w + 1, b + d + 1, h - 2, h, lambda u, v, n, hh: H('7c5040')); p.wr(a + w + 1, b + d + 1, b - 1, h - 2, h, lambda u, v, n, hh: H('543430'))
def bush(p, a, b, c='g', r=4):
    C = {'g': P('a8d850', '64ac34', '347c28'), 'r': P('f8a898', 'd85850', '903038'), 'y': P('fff088', 'f0c030', 'b08418'), 'p': P('ffd0e4', 'f090b8', 'b85888')}[c]; x, y = p.G(a, b)
    for dy in range(-r, 2):
        for dx in range(-r, r + 1):
            if (dx / (r + .3)) ** 2 + ((dy + r / 2 - .5) / (r / 2 + 1.2)) ** 2 <= 1: p.px(x + dx, y + dy, C[max(0, min(2, int(1 + (dx + dy) / r * .8 + (noise(dx + x, dy + y, 2) - .5) * 1.6 + .4)))])
def flowerbed(p, a, b, r=17):
    """태극 무늬 둥근 꽃밭 + 가운데 나무(시청 광장의 상징)"""
    S_ = P('e4dcd4', 'b8aca8', '8c7f84'); x0, y0 = p.G(a, b)
    for dx in range(-r - 2, r + 3):
        for dy in range(-r // 2 - 3, r // 2 + 5):
            q = (dx / r) ** 2 + (dy / (r / 2)) ** 2; q2 = (dx / r) ** 2 + ((dy - 3) / (r / 2)) ** 2
            if q <= .74:
                th = np.arctan2(dy * 2, dx); w = (th / (2 * np.pi) + np.sqrt(q) * .55) % 1 * 4; p.px(x0 + dx, y0 + dy, P('f05c50', 'c83848')[int(noise(x0 + dx, dy, 2) > .6)] if int(w) % 2 == 0 else P('ffffff', 'f4e4d0')[int(noise(dx, dy + y0, 3) > .6)])
            elif q <= 1: p.px(x0 + dx, y0 + dy, S_[0] if (dx + dy) % 5 else S_[1])
            elif q2 <= 1: p.px(x0 + dx, y0 + dy, S_[1] if (dx + 40) % 5 else S_[2])
def steps(p, a, b):
    """둥근 돌계단 객석과 무대(왼쪽 위로 갈수록 높다)"""
    C = P('f6fbff', 'c0d8ec', '8cb0d0', '6888ac')
    for i, r in enumerate((27, 23, 19, 15, 11)):
        z = (5 - i) * 2; x0, y0 = p.G(a, b, z)
        for dx in range(-r, r + 1):
            e = int(r / 2 * (max(0, 1 - (dx / (r + .4)) ** 2)) ** .5 + .5); hi = min(e, 0 if dx < 0 else -int(dx * .12))
            if hi < -e: continue
            for dy in range(-e, hi + 1): p.px(x0 + dx, y0 + dy, C[0] if dy == -e or dy == -e + 1 and abs(dx) > r - 5 else C[1])
            for k in range(1, z + 1 if i == 0 else 3): p.px(x0 + dx, y0 + hi + k, C[2] if k < 2 or i else C[3])
    x0, y0 = p.G(a, b)
    for dx in range(-14, 15):
        for dy in range(-6, 8):
            if (dx / 14.4) ** 2 + (dy / 7.2) ** 2 <= 1 and dy > -3: p.px(x0 + dx, y0 + dy, H('e8c890') if (dx + dy * 2) % 6 else H('d0aa70'))
def sculpture(p, a, b):
    """붉은 쇠로 한글 자음(ㅁ ㄷ ㅂ ㄴ ㅇ ㄱ)을 어긋나게 쌓은 높은 조형물"""
    T = (P('f09860', 'c86438', '8c3c24', '5c2418'), P('e08850', 'b85830', '7c3420', '4c2018')); shade(p, a - 2, a + 14, b - 3, b + 4); z = 2
    J = (('#####', '#...#', '#...#', '#####'), ('#####', '#....', '#....', '#####'), ('#...#', '#####', '#...#', '#####'), ('#....', '#....', '#####'), ('#####', '#...#', '#####'), ('#####', '....#', '....#'))
    box(p, a - 6, a + 6, b - 6, b + 6, 0, 2, flat(H('a09aa4')), flat(H('c8c4cc')), H('e8e4ea'))
    for i, (g, o, w) in enumerate(zip(J, (0, 1, -1, 1, 0, 0), (5, 4, 5, 4, 4, 3))):
        n = len(g); C = T[i % 2]
        def face(k): return lambda u, v, m, hh: C[k] if g[n - 1 - min(n - 1, int(v * n / hh))][min(4, int(u * 5 / m))] == '#' else C[k + 2]
        box(p, a - w + o, a + w + o, b - w - o, b + w - o, z, z + n * 2, face(0), face(1), H('fcb888')); z += n * 2
def pavilion(p, a, b, w, d, h=12):
    """태양광 지붕을 인 흰 쉼터 건물"""
    shade(p, a + 4, a + w + 5, b + 3, b + d + 2); L, R = P('ccd2e4', 'a4acc6'), P('fbfcff', 'dfe4f0')
    p.wl(a, a + w, b + d, 0, h, lambda u, v, n, hh: H('9c5c48') if u < 5 else SGL[1] if u % 9 > 2 and 1 < v < hh - 3 else L[0]); p.wr(a + w, b + d, b, 0, h, lambda u, v, n, hh: GLS[2 + (u % 9 > 5)] if u % 9 > 2 and 1 < v < hh - 3 else R[0] if v > 1 else R[1])
    p.top(a - 1, a + w + 1, b - 1, b + d + 1, h, lambda aa, bb, x, y: H('ffffff') if min(aa - a, a + w - aa, bb - b, b + d - bb) < 1.4 else solar(a + 2, b + 2, 10, 8)(aa, bb, x, y))
GRN = P('a4d848', '84c034', '64a428')
def hall(p):
    BR = P('f0e2cc', 'e4d2b8', 'd4bfa4', 'fbf2e2')
    p.top(0, 204, 0, 204, 0, lambda a, b, x, y: BR[3] if a > 202.4 or b > 202.4 else BR[2] if (int(a) + (int(b) // 4 % 2) * 5) % 10 == 0 or int(b) % 4 == 0 and noise(x // 4, y, 2) > .5 else BR[int(noise(x // 3, y, 4) * 1.7)])
    def green(a0, a1, b0, b1, sd):
        p.top(a0 - 2, a1 + 2, b0 - 2, b1 + 2, 0, lambda a, b, x, y: H('b8a48c') if (int(a + b) % 6) else H('94806c')); p.top(a0, a1, b0, b1, 0, lambda a, b, x, y: GRN[max(0, min(2, int(noise(x // 2, y, sd) * 1.3 + (.7 if (int(a) // 9) % 2 else 0) + ((x + y) & 1) * .3)))])
    green(2, 28, 4, 200, 3); green(32, 98, 178, 198, 4); green(117, 171, 20, 144, 5); green(116, 172, 161, 164, 6); green(142, 190, 176, 190, 7); green(186, 190, 18, 150, 8)
    for a, b in ((8, 14), (20, 34), (8, 56), (22, 80), (10, 104), (20, 128), (8, 150), (20, 172)): VI.tr(p, a, b)
    council(p); main(p); entrance(p); podium(p)
    for i in range(9): bush(p, 112, 24 + i * 5, 'gyg'[i % 3], 3) if 1 < i < 6 else None
    pavilion(p, 122, 24, 34, 20)
    for i in range(6): bush(p, 162, 26 + i * 6, 'yg'[i % 2], 3)
    flowerbed(p, 145, 88); VI.tr(p, 145, 88); pergola(p, 122, 114, 16, 18); pergola(p, 146, 122, 18, 14)
    for i in range(12): bush(p, 119, 50 + i * 5, 'g', 3) if i not in (3, 4) else None
    for i in range(7): bush(p, 168, 72 + i * 6, 'grg'[i % 3], 3)
    for i in range(10): bush(p, 119 + i * 6, 162, 'gpg'[i % 3], 3)
    for i in range(11): bush(p, 36 + i * 6, 181, 'gy'[i % 2], 3)
    for a, b in ((40, 192), (60, 192), (80, 192)): VI.tr(p, a, b)
    steps(p, 118, 184)
    for i in range(9): bush(p, 188, 24 + i * 15, 'pg'[i % 2], 4)
    for a, b in ((188, 32), (188, 62), (188, 92), (188, 122), (140, 186), (160, 190)): VI.tr(p, a, b)
    sculpture(p, 186, 184)
    for a, b, c in ((104, 92, '3878d8'), (106, 97, 'e85860'), (132, 104, 'f8c840'), (158, 104, 'f8f8fc'), (128, 60, '58a868')): person(p, a, b, c)
