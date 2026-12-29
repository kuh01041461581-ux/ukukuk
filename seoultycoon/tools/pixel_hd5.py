"""새 도트 다섯 번째 묶음: 시장이 걸어 들어갈 수 있는 세 곳(서동공원 b60 · 미륵산 입구 b61 · 익산천 b59). 배경의 저수지·산 위에 이어지는 그림이라 부지보다 넓다.
사진은 비율만 보고 화소는 모두 코드로 찍는다.
  서동공원: 두 층 누각 무왕루(잿빛 기와·붉은 기둥·나무 문·난간), 앞의 분수 물길, 진분홍 철쭉, 손잡은 서동·선화 석상, 금마저수지 위 나무 데크와 연등
함수는 (넓은 2배 그림, 글씨 칸, 조각 {번호: (x, y, 폭, 높이)}, 반복 조각 (번호, 2배 그림, 자리들)) 을 돌려준다 → strips.custom 이 시트로 만든다."""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_hd import P2, H, mul, noise, shadow, tree, lawn, text
from pixel_hd2 import ln, person, eave
from city_kit import Iso
P = lambda s: [H(c) for c in s.split()]
GL, GR = P('a4a8b8 7c8296 5c6278 40465c'), P('6c7086 525870 3e445a 2c3044')                             # 잿빛 기와(왼쪽 면·오른쪽 면)
RED, WOOD = P('c85040 a03830 742428'), P('d09458 b07840 865a30 5c3c24')
GRL, GRR = P('f4f0ec e2dee0 cac6d0 aca8b8'), P('c4c0cc b0acbc 9894a8 807c94')                             # 화강석
def kroof(p, a0, a1, b0, b1, z, c0, c1, d0, d1, zt, lift=3, sag=2.0, w=3):
    """추녀가 살짝 들린 기와지붕(보이는 두 면). 처마 사각형 (a0..a1, b0..b1, z) 에서 윗변 사각형 (c0..c1, d0..d1, zt) 까지"""
    for (E0, E1, T0, T1, pal) in (((a0, b1), (a1, b1), (c0, d1), (c1, d1), GL), ((a1, b1), (a1, b0), (c1, d1), (c1, d0), GR)):
        e0, e1, t0, t1 = [np.array(p.G(q[0], q[1], h), float) for q, h in ((E0, z), (E1, z), (T0, zt), (T1, zt))]; n = int(max(abs(e1 - e0).max(), 1)); m = int(max(abs(t0 - e0).max(), abs(t1 - e1).max(), 1))
        for j in range(m * 2, -1, -1):
            t = j / (m * 2)
            for i in range(n * 2 + 1):
                s = i / (n * 2); q = (e0 * (1 - s) + e1 * s) * (1 - t) + (t0 * (1 - s) + t1 * s) * t; q[1] -= lift * abs(2 * s - 1) ** 3 * (1 - t) ** 2 - sag * 4 * t * (1 - t) * .5
                u, v = int(s * n), int(t * m); k = u % 4; c = (pal[0] if k < 2 else pal[3]) if v < 2 else pal[0] if k == 0 else pal[1] if k == 1 else pal[2] if k == 2 or v % 5 == 2 else pal[3]
                p.px(int(round(q[0])), int(round(q[1])), c)
    for (E, T) in (((a0, b1), (c0, d1)), ((a1, b0), (c1, d0)), ((a1, b1), (c1, d1))):                          # 추녀마루
        e, t = np.array(p.G(*E, z), float), np.array(p.G(*T, zt), float); m = int(max(abs(t - e).max(), 1))
        for i in range(m + 1):
            r = i / m; q = e * (1 - r) + t * r; q[1] -= lift * (1 - r) ** 2 - sag * 2 * r * (1 - r)
            for v in range(w): p.px(int(round(q[0])), int(round(q[1])) - v, H('d4d8e4') if v == w - 1 else GL[3])
def bush(p, x, y, rx, ry, pal, seed=0):
    """둥근 꽃나무·회양목"""
    for dy in range(-ry, ry + 1):
        for dx in range(-rx, rx + 1):
            q = (dx / (rx + .4)) ** 2 + (dy / (ry + .4)) ** 2
            if q > 1 or q > .82 and noise(x + dx, y + dy, seed) < .35: continue
            t = 1.4 + dx / rx * .9 + dy / ry * 1.3 + (noise(x + dx, y + dy, seed + 3) - .5) * 1.6; p.px(x + dx, y + dy, pal[max(0, min(3, int(t)))])
AZ, AR, BX = P('ff9cd0 ee5cac cc3888 8c2464'), P('ff9c88 f0584c c83440 8c2030'), P('a4d850 6cb034 408428 24602c')
def jet(p, x, y, h):
    """분수 물줄기"""
    for v in range(h):
        w = 1 if v < h * .55 else 0; p.px(x, y - v, H('ffffff')); [p.px(x + e, y - v, H('d0ecfc')) for e in ((1,) if w else ())]
        if v > h - 5 and v & 1: p.px(x - 1 - (h - v) // 3, y - v + 1, H('dcf2ff')); p.px(x + 2 + (h - v) // 3, y - v + 1, H('b8e0f8'))
    for e in range(-3, 5): p.px(x + e, y + (abs(e) < 3), H('f4fcff') if e & 1 else H('b4e0f4'))
LOVERS = """
...cc..........cd...
..acd.........bccd..
..abd.........abcd..
..abc.........abbd..
...bd..........bc...
..abbcd.......abbcd.
.abbbccd.....abbbccd
.abbbbcdd...aabbbccd
.ab.bbccbbcbb.bbbccd
.ab.bbcc.ab..abbbcd.
.abcbbcd.....abbccd.
..b.bbcd....aabbbcd.
....bbcd....abbbbccd
...abbcd...aabbbbccd
...abbcd...abbbbbccd
...abbcdd.aabbbbbcccd
...abbccd.abbbbbbcccd
..aabbccdaabbbbbbcccd
..deeeeeedeeeeeeeeeee"""
def lovers(p, x, y):
    """손을 맞잡은 서동과 선화 석상. (x,y)=받침 가운데"""
    C = dict(zip('abcde', P('ffffff e8e8f0 c4c4d4 9c9cb4 6c6c88'))); R = LOVERS.strip('\n').split('\n')
    for dy in range(-6, 7):
        for dx in range(-14, 15):
            q = (dx / 14.4) ** 2 + (dy / 6.6) ** 2
            if q <= 1:
                for z in range(4): p.px(x + dx, y + dy - z, GRR[1 if dx < 2 else 2])
    for dy in range(-6, 7):
        for dx in range(-14, 15):
            q = (dx / 14.4) ** 2 + (dy / 6.6) ** 2
            if q <= 1: p.px(x + dx, y + dy - 4, GRL[0] if q > .7 else GRL[1])
    on = {(u, v) for v, row in enumerate(R) for u, ch in enumerate(row) if ch != '.'}
    for (u, v) in on:
        for (du, dv) in ((-1, 0), (1, 0), (0, -1)):
            if (u + du, v + dv) not in on: p.px(x + u + du - 10, y - 4 - (len(R) - 2 - v - dv), H('585870'))                             # 배경에 묻히지 않게 어두운 테두리
    for (u, v) in on: p.px(x + u - 10, y - 4 - (len(R) - 2 - v), C[R[v][u]])
def thatch(p, a, b, r=13, h=15):
    """통나무 기둥 초가 쉼터"""
    x, y = p.G(a, b)
    for dy in range(-4, 6):
        for dx in range(-r, r + 5):
            if ((dx - 2) / (r + 1)) ** 2 + (dy / 5) ** 2 <= 1 and 0 <= x + dx < p.A.shape[1] and 0 <= y + dy < p.A.shape[0] and p.A[y + dy, x + dx, 3]: p.px(x + dx, y + dy, mul(p.A[y + dy, x + dx, :3], .7))
    for (dx, dy) in ((-r + 4, -1), (r - 5, -1), (-3, 4), (4, 4)):
        for v in range(h - 2): p.px(x + dx, y + dy - v, H('e0b078')); p.px(x + dx + 1, y + dy - v, H('8c6038'))
    TH = P('e8d8b0 ccb488 a88c64 7c6448')
    for v in range(12):
        w = r + 2 - v * (r + 2) / 12.5
        for dx in range(-int(w), int(w) + 1):
            e = int((1 - (dx / (w + .5)) ** 2) ** .5 * 3.6 * (1 - v / 13)); n = noise(x + dx, v // 2, 5); c = TH[max(0, min(3, int(1.1 + dx / (r + 1.) * 1.3 + (n - .5) * 1.6 + (v < 2))))]; p.px(x + dx, y - h + 4 - v + e, c); p.px(x + dx, y - h + 3 - v + e, c)
NAME = {'서': """
....#....#
....#....#
...#.#...#
...#.#.###
..#...#..#
..#...#..#
.#.....#.#
#........#
.........#
.........#""", '동': """
..######..
..#.......
..#.......
..######..
....##....
##########
..........
..######..
.#......#.
..######..""", '공': """
.#######..
.......#..
.......#..
....#.....
....#.....
##########
..........
..######..
.#......#.
..######..""", '원': """
..####..#.
.#....#.#.
..####..#.
........#.
########..
....#.###.
....#...#.
.#......#.
.#........
.########.""", '미': """
..........
.#####..#.
.#...#..#.
.#...#..#.
.#...#..#.
.#...#..#.
.#####..#.
........#.
........#.
........#.""", '륵': """
..######..
.......#..
..######..
..#.......
..######..
..........
##########
..........
.########.
........#.""", '산': """
...#...#..
...#...#..
...#...###
..#.#..#..
..#.#..#..
.#...#.#..
..........
..#.......
..#.......
..#######.""", '익': """
..####....#
.#....#...#
.#....#...#
.#....#...#
..####....#
..........#
...........
..#########
..........#
..........#
..........#""", '산_': """
....#....#.
....#....#.
...#.#...#.
...#.#...##
..#...#..#.
.#.....#.#.
...........
..#........
..#........
..#........
..########.""", '천': """
....#.....#
.#######..#
....#.....#
....#..####
...#.#....#
..#...#...#
.#.....#..#
...........
..#........
..#........
..########."""}
def plank(p, x, y, s, adv=11, bg=('7c4c2c', '6c4024'), ink='fff0cc', left=True):
    """벽 기울기를 따라 누운 나무 간판과 새김 글씨. (x,y)=왼쪽 아래"""
    g = [NAME[c].strip('\n').split('\n') for c in s]; nh = len(g[0]); Ht = nh + 4; W = adv * len(s) + 5; sl = (lambda u: u // 2) if left else (lambda u: -(u // 2)); F, B = P('d8a468 a87040 54301c'), P(' '.join(bg))
    for u in (4, 5, W - 6, W - 5):
        for v in range(5): p.px(x + u, y + sl(u) + v, F[1 if u in (4, W - 6) else 2])
    for u in range(W):
        for v in range(Ht): p.px(x + u, y + sl(u) - v, F[0] if v == Ht - 1 or u == 0 else F[2] if v == 0 or u == W - 1 else B[v % 4 == 3])
        p.px(x + u, y + sl(u) - Ht, F[1]) if u > 1 else None
    p.sharp = True
    for i, rows in enumerate(g):
        for v, row in enumerate(rows):
            for u, c in enumerate(row):
                if c == '#': X = 3 + i * adv + u; p.px(x + X, y + sl(X) - 2 - (nh - 1 - v), H(ink))
    p.sharp = False
def wide(h, w, base):
    """부지 밖(배경 위)에 찍을 넓은 판. 바탕색을 깔아 그늘을 자연스럽게 하고, 찍은 화소만 log 에 남긴다"""
    W = np.zeros((h, w, 4), np.uint8); W[:] = H(base) + (255,); q = Iso(W); q.log = np.zeros((h, w), bool); return W, q
def glow():
    """연등·가로등 불빛(5x5칸)"""
    A = np.zeros((10, 10, 4), np.uint8)
    for y in range(10):
        for x in range(10):
            d = abs(x - 4.5) + abs(y - 4.5); m = max(abs(x - 4.5), abs(y - 4.5)); c = 'ffffff' if d < 2.1 else 'fff4b0' if d < 3.1 or min(abs(x - 4.5), abs(y - 4.5)) < 1 and m < 4 else 'ffd878' if d < 4.1 else None
            if c: A[y, x] = H(c) + (255,)
    return Image.fromarray(A, 'RGBA')
LOTUS = """
.......a.......
.......aa......
..b...aabb..c..
..bb.aabbbccc..
.abbbaabbbcbbc.
.abbbbabbcbbcc.
aabbbbbbccbbccd
.bbbbbbcccbccd.
..ccbbbccccdd..
....cccdddd...."""
def lotus(p, x, y, c='pink'):
    """물 위의 연등. (x,y)=물에 닿는 가운데"""
    C = dict(zip('abcd', P('fff4fa ffc0dc f484b8 c44c88') if c == 'pink' else P('fffcdc ffec98 f8c448 c48424'))); R = LOTUS.strip('\n').split('\n')
    for dx in range(-6, 7): p.px(x + dx, y + 1 + (abs(dx) < 4), H('a8d0f0')) if dx & 1 else None
    for v, row in enumerate(R):
        for u, ch in enumerate(row):
            if ch != '.': p.px(x + u - 7, y - (len(R) - 1 - v), C[ch])
    for (u, v) in ((0, 4), (0, 5), (-1, 4)): p.px(x + u, y - v, H('fffce0'))
def deck(p, a0, a1, b0, b1, along, z=4):
    """저수지 위 나무 데크: 물속 말뚝, 널, 양쪽 난간"""
    DK, RL = P('d49c68 bc8450 94643c 64402c'), P('b07448 7c4c30')
    p.top(a0 + 1, a1 + 3, b0 + 2, b1 + 5, 0, lambda a, b, x, y: mul(p.get(x, y), .76))                                               # 물에 진 그늘
    def rail(P0, P1, z0=z):
        (x0, y0), (x1, y1) = p.G(*P0, z0), p.G(*P1, z0); n = abs(x1 - x0)
        for i in range(n + 1):
            x = x0 + (i if x1 > x0 else -i); y = y0 + int(np.floor((y1 - y0) * i / max(n, 1)))
            if i % 6 == 0: [p.px(x, y - v, RL[1]) for v in range(7)]
            p.px(x, y - 6, RL[0]); p.px(x, y - 3, RL[1])
    rail((a0, b0), (a1, b0)); rail((a0, b0), (a0, b1))
    p.top(a0, a1, b0, b1, z, lambda a, b, x, y: DK[2] if int(a if along == 'a' else b) % 4 == 0 else DK[0] if noise(int(a), int(b), 2) > .5 else DK[1])
    p.wl(a0, a1, b1, z - 3, z, lambda u, v, n, h: DK[2] if v else DK[3]); p.wr(a1, b1, b0, z - 3, z, lambda u, v, n, h: DK[3])
    for (A, B) in [(a, b1) for a in range(int(a0) + 1, int(a1) + 1, 9)] + [(a1, b) for b in range(int(b0) + 1, int(b1) + 1, 9)]:
        x, y = p.G(A, B, z - 3); [p.px(x, y + v, DK[3]) for v in range(5)]
    return lambda sides: [rail(*q) for q in sides]
def seodong():
    """서동공원(b60)"""
    p = P2(60); lawn(p, 0, 1, 0, 1, 3)
    PV = P('ece4dc e0d6d0 d0c6c4 bcb2b4')
    p.top(.05, .79, .46, .90, 0, lambda a, b, x, y: PV[3] if min(a - .05, .79 - a, b - .46, .90 - b) < .012 else PV[2] if int(a * 94) % 9 == 0 or int(b * 94) % 9 == 0 else PV[1] if (int(a * 94) // 9 + int(b * 94) // 9) & 1 else PV[0])
    # 뒤쪽 나무와 철쭉
    for a, b, r in ((.10, .06, 7), (.30, .05, 8), (.88, .06, 8)): tree(p, a, b, r, 5)
    for a, b in ((.05, .20), (.05, .32)): x, y = p.G(a, b); bush(p, x, y - 3, 7, 5, AZ, int(b * 50))
    # 무왕루: 화강석 기단 → 붉은 기둥과 나무 문 → 아래 지붕 → 난간 누마루 → 위 지붕
    A0, A1, B0, B1 = .12, .74, .09, .43; shadow(p, A1, A1 + .09, B0 + .04, B1 + .03); shadow(p, A0 + .03, A1 + .09, B1, B1 + .05)
    st = lambda C: lambda u, v, n, h: C[0] if v == h - 1 else C[3] if v == 0 or v % 5 == 0 or (u + (v // 5) * 6) % 13 == 0 else C[1] if (u + v) & 1 else C[2]
    p.wl(A0, A1, B1, 0, 10, st(GRL)); p.wr(A1, B1, B0, 0, 10, st(GRR)); p.top(A0, A1, B0, B1, 10, lambda a, b, x, y: GRL[1] if (x + y) & 1 else GRL[0])
    for k in range(3): b = B1 + .062 - .02 * k; z = 3 * (k + 1); p.top(.37, .49, B1, b, z, lambda a, b, x, y: GRL[0]); p.wl(.37, .49, b, z - 3, z, lambda u, v, n, h: GRL[3] if v else GRR[2]); p.wr(.49, b, B1, 0, z, lambda u, v, n, h: GRR[2])
    a0, a1, b0, b1 = .19, .67, .15, .37; TE = P('58b498 3c9078')
    def low(L):
        W, R = (P('f0d0a8 e0bc90'), RED) if L else (P('b89478 a48068'), [mul(c, .74) for c in RED]); D = WOOD if L else [mul(c, .72) for c in WOOD]
        def f(u, v, n, h):
            c = u % 9
            if v < 1: return GRL[3] if L else GRR[3]
            if c < 2 or u >= n - 1: return R[0 if c == 0 else 1]
            if v >= h - 3: return TE[0 if L else 1] if v < h - 1 else R[2]
            mid = L and 9 <= u < 36 or not L and 9 <= u < 18
            if mid: return D[3] if c == 5 or v == h - 4 else D[0] if v % 4 == 0 and c != 2 else D[1]
            return D[2] if v == h // 2 else W[(u + v) & 1]
        return f
    p.wl(a0, a1, b1, 10, 32, low(True)); p.wr(a1, b1, b0, 10, 32, low(False))
    e = .075; eave(p, (a0 - e, b1 + e, 32), (a1 + e, b1 + e, 32), 1); eave(p, (a1 + e, b1 + e, 32), (a1 + e, b0 - e, 32), 0)
    c0, c1, d0, d1 = .25, .61, .19, .33; kroof(p, a0 - e, a1 + e, b0 - e, b1 + e, 33, c0, c1, d0, d1, 47)
    def up(L):                                                                                               # 위층: 기둥 사이로 뒤가 비치는 누마루
        R = WOOD if L else [mul(c, .72) for c in WOOD]
        def f(u, v, n, h):
            c = u % 8
            if v >= h - 3: return TE[0 if L else 1] if v == h - 2 else RED[2]
            if c < 2 and v > 1 or u >= n - 1: return RED[0 if L and c == 0 else 1 if L else 2]
            if v > 6: return H('38303c') if v > 8 else H('54484c')
            return R[0] if v in (6, 1) else R[2] if c % 3 == 0 else H('4c3c38')
        return f
    p.wl(c0, c1, d1, 46, 63, up(True)); p.wr(c1, d1, d0, 46, 63, up(False))
    for (Q, S_, L) in (((c0 - .02, d1 + .02), (c1 + .02, d1 + .02), 1), ((c1 + .02, d1 + .02), (c1 + .02, d0 - .02), 0)):                        # 밖으로 나온 계자난간
        (x0, y0), (x1, y1) = p.G(*Q, 47), p.G(*S_, 47); n = abs(x1 - x0)
        for i in range(n + 1):
            y = y0 + int(np.floor((y1 - y0) * i / n)); C = WOOD if L else [mul(c, .74) for c in WOOD]; p.px(x0 + i, y - 6, C[0]); p.px(x0 + i, y, C[1]); [p.px(x0 + i, y - v, C[1 if v == 3 else 2]) for v in range(1, 6) if i % 4 == 0 or v == 3]
    x, y = p.G((c0 + c1) / 2, d1 + .02, 57)
    for u in range(-6, 7):
        for v in range(-2, 3): p.px(x + u, y + v + int(np.floor(u / 2)), H('e8c068') if abs(u) == 6 or abs(v) == 2 else H('f8ecc8') if (u + 6) % 4 in (1, 2) and v < 1 else H('2c3c50'))
    e = .07; eave(p, (c0 - e, d1 + e, 62), (c1 + e, d1 + e, 62), 1); eave(p, (c1 + e, d1 + e, 62), (c1 + e, d0 - e, 62), 0)
    m = (d0 + d1) / 2; kroof(p, c0 - e, c1 + e, d0 - e, d1 + e, 63, c0 + .015, c1 - .015, m - .035, m + .035, 78)                                         # 팔작지붕: 아래 경사 + 맞배 윗부분
    r0, r1 = c0 + .015, c1 - .015
    for q in range(137):                                                                                                                       # 윗부분 왼쪽 면
        a = r0 + (r1 - r0) * q / 136
        for t in range(25): x, y = p.G(a, m + .035 * (1 - t / 24), 77 + t / 2.4); k = x % 4; p.px(x, y, GL[0 if k == 0 else 1 if k == 1 else 2])
    (xa, ya), (xb, yb), (xt, yt) = p.G(r1, m + .035, 78), p.G(r1, m - .035, 78), p.G(r1, m, 87)                                                                    # 박공(나무 판)
    for y in range(yt, max(ya, yb) + 1):
        for x in range(xa - 1, xb + 2):
            f = lambda X0, Y0, X1, Y1: (X1 - X0) * (y - Y0) - (Y1 - Y0) * (x - X0)
            s = (f(xa, ya, xb, yb), f(xb, yb, xt, yt), f(xt, yt, xa, ya))
            if max(s) <= 0 or min(s) >= 0: p.px(x, y, H('d08c4c') if (x + y) % 3 else H('8c5430'))
    ln(p, (r0, m, 87), (r1, m, 87), H('dce0ec'), GL[3], 3); ln(p, (r1, m, 87), (r1, m + .04, 77), H('dce0ec'), GL[3], 2); ln(p, (r1, m, 87), (r1, m - .04, 77), H('b4b8c8'), GL[3], 2)
    for r in (r0, r1): x, y = p.G(r, m, 89); [p.px(x + dx, y - dy, H('ccd0e0') if dx else H('8c90a8')) for dx in (0, 1, 2) for dy in range(4) if not (dx == 2 and dy < 2)]                 # 치미
    # 분수 물길과 철쭉
    WT = P('b8ecfc 78ccf0 48a4dc 2c7cbc'); q0, q1, w0, w1 = .07, .78, .50, .585
    p.top(q0 - .014, q1 + .014, w0 - .014, w1 + .014, 2, lambda a, b, x, y: GRL[0]); p.wl(q0 - .014, q1 + .014, w1 + .014, 0, 2, lambda u, v, n, h: GRL[3]); p.wr(q1 + .014, w1 + .014, w0 - .014, 0, 2, lambda u, v, n, h: GRR[2])
    p.top(q0, q1, w0, w1, 1, lambda a, b, x, y: WT[max(0, min(3, int(1.2 + (noise(x // 3, y, 2) - .5) * 2.2 + (b < w0 + .02) * 1.2)))])
    for i, a in enumerate((.13, .24, .35, .50, .61)): x, y = p.G(a, (w0 + w1) / 2, 1); jet(p, x, y, 13 - (i % 3 == 1) * 2)
    for a, b, rx, c in ((.15, .465, 6, AZ), (.235, .465, 6, AR), (.31, .465, 5, AZ), (.565, .465, 6, AR), (.645, .465, 6, AZ), (.72, .465, 5, BX)): x, y = p.G(a, b); bush(p, x, y - 3, rx, 4, c, rx + int(a * 90))
    x, y = p.G(.80, .36); bush(p, x, y - 4, 8, 6, AZ, 7); x, y = p.G(.82, .24); bush(p, x, y - 4, 8, 6, AR, 8)
    # 광장의 석상·사람·의자
    for a, b in ((.66, .84), (.18, .84)):
        p.wl(a, a + .10, b + .03, 2, 4, lambda u, v, n, h: WOOD[1]); p.top(a, a + .10, b, b + .03, 4, lambda a_, b_, x, y: WOOD[0]); [p.wl(a + d, a + d + .02, b + .03, 0, 2, lambda u, v, n, h: GRR[2]) for d in (.01, .07)]
    for a, b, c in ((.60, .70, 'e85868'), (.63, .71, '4878d0'), (.24, .72, 'f0c040'), (.44, .80, '58a868'), (.47, .81, 'e878a8')): person(p, a, b, c)
    # 오른쪽 잔디: 초가 쉼터·소나무, 석상과 철쭉, 앞쪽 나무 간판
    tree(p, .95, .10, 7, 5); thatch(p, .90, .34); x, y = p.G(.96, .52); bush(p, x, y - 3, 6, 5, AZ, 4)
    tree(p, .05, .60, 7, 5); x, y = p.G(.89, .70); lovers(p, x, y)
    for a, b, c in ((.965, .70, AZ), (.93, .80, AR), (.86, .86, AZ), (.80, .80, BX)): x, y = p.G(a, b); bush(p, x, y - 2, 5, 3, c, int(b * 90))
    x, y = p.G(.13, .95, 4); plank(p, x, y, '서동공원'); x, y = p.G(.08, .955); bush(p, x, y - 2, 5, 4, AR, 2); x, y = p.G(.75, .955); bush(p, x, y - 2, 6, 4, AZ, 9)
    p.out(); lot = np.asarray(p.A)
    # 저수지 위 데크와 연등(부지 밖, 배경의 금마저수지에 맞춘 자리)
    W, q = wide(lot.shape[0], 420, '60a0dc')
    q.at(200, 107); deck(q, 0, 9, -34, 0, 'b'); q.at(238, 88); deck(q, 0, 22, 0, 9, 'a')
    q.at(236, 88); fin = deck(q, -9, 11, -9, 11, 'b', 5)
    from city_village import pavilion
    q.oy -= 5; pavilion(q, 1, 1, 7); q.oy += 5; fin((((-9, 11), (11, 11), 5), ((11, 11), (11, -9), 5)))
    for x, y, c in ((206, 51, 'pink'), (189, 60, 'gold'), (226, 34, 'gold'), (246, 23, 'pink'), (226, 112, 'pink')): lotus(q, x, y, c)
    W[~q.log] = 0; ys, xs = np.nonzero(q.log); x0, y0, x1, y1 = xs.min() // 2, ys.min() // 2, xs.max() // 2 + 1, ys.max() // 2 + 1
    W[:, :192][lot[..., 3] > 0] = lot[lot[..., 3] > 0]; M = np.zeros(W.shape[:2], bool); M[:, :192] = p.M
    G = glow(); spots = [(103 - 2, 25 - 2 - 1), (94 - 2, 29 - 2), (113 - 2, 16 - 2), (123 - 2, 11 - 2), (113 - 2, 55 - 2), (31, 64), (52, 75)]
    return Image.fromarray(W, 'RGBA'), M, {1: (0, 0, 96, 64), 3: (int(x0), int(y0), int(x1 - x0), int(y1 - y0))}, (7, G, spots)
# ------------------------------------------------------------------ 미륵산 입구(b61)
def hiker(p, x, y, c, bag='e8b030', face=1):
    """배낭 멘 등산객. (x,y)=발"""
    for (u, v, q) in ((0, 0, '40405c'), (1, 0, '303048'), (0, 1, '50506c'), (1, 1, '40405c'), (0, 2, c), (1, 2, c), (0, 3, c), (1, 3, c), (0, 4, c), (1, 4, c), (0, 5, 'f8c8a0'), (1, 5, 'e0a880'), (0, 6, 'f4f0e8'), (1, 6, 'd8d4e0'), (-face + (face < 0), 2, bag), (-face + (face < 0), 3, bag), (-face + (face < 0), 4, bag)): p.px(x + u, y - v, H(q))
    for v in range(5): p.px(x + (3 if face > 0 else -2), y - v, H('c8a070'))
def trail(p, pts, w=2.6, steps=()):
    """산길: 밝은 흙, 어두운 가장자리, 가파른 곳은 통나무 계단"""
    from scipy.interpolate import splprep, splev
    x, y = np.array(pts, float).T; tck, _ = splprep([x, y], s=0, k=min(3, len(pts) - 1)); U = np.linspace(0, 1, 900); X, Y = splev(U, tck); E = P('e4c490 d0a870 b48c58 7c5c3c')
    for r, k in ((w + 1.2, 3), (w, 2)):
        for a, b in zip(X, Y):
            for dy in range(-3, 4):
                for dx in range(-5, 6):
                    if (dx / (r + .6)) ** 2 + (dy / (r * .62)) ** 2 <= 1: q = p.get(int(a) + dx, int(b) + dy); p.px(int(a) + dx, int(b) + dy, E[3] if k == 3 else E[int(noise(int(a) + dx, int(b) + dy, 6) * 1.3) + (dy > 0)])
    L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(X), np.diff(Y)))]); last = -9
    for i in range(len(U)):
        if any(s0 <= U[i] <= s1 for s0, s1 in steps) and L[i] - last >= 3.4:
            last = L[i]; a, b = int(X[i]), int(Y[i])
            for dx in range(-3, 4): p.px(a + dx, b, H('a86c40') if dx < 1 else H('8c5430')); p.px(a + dx, b + 1, H('5c3820'))
    return list(zip(X, Y))
def cabin(p, a0, a1, b0, b1, h=17, rise=15):
    """통나무 탐방안내소"""
    LG, LR = P('e0ac70 c48c54 9c683c 6c4428'), P('a87c50 906440 70482c 4c301c'); TL, TR = P('84c09c 549878 38785c 245440'), P('4c8468 34684f 24503c 183828')
    shadow(p, a1, a1 + .10, b0 + .04, b1 + .04)
    def wf(C, door):
        def f(u, v, n, hh):
            if v == 0: return C[3]
            if door and 8 <= u < 15 and v < 13: return H('5c3820') if u in (8, 14) or v == 12 else H('fff0b0') if v > 6 else H('8c5834')
            for w0 in ((20, 29) if door else (6, 18)):
                if w0 <= u < w0 + 7 and 5 <= v < 12: return C[0] if u in (w0, w0 + 6) or v in (5, 11) else H('3c6888') if (u + v) % 5 else H('b8e4f8')
            return C[0] if v % 3 == 2 else C[1] if v % 3 == 1 else C[2]
        return f
    p.wl(a0, a1, b1, 0, h, wf(LG, True)); p.wr(a1, b1, b0, 0, h, wf(LR, False)); e, m = .035, (b0 + b1) / 2
    from pixel_hd2 import surf
    rf = lambda C: lambda u, v, n, m_: C[3] if v == 0 else C[0] if u % 5 == 0 else C[1 if (v // 3 + u // 5) & 1 else 2]
    (xa, ya), (xb, yb), (xt, yt) = p.G(a1, b1, h), p.G(a1, b0, h), p.G(a1, m, h + rise)
    for x in range(xa, xb + 1):
        t = (x - xa) / max(1, xb - xa); base = ya + (yb - ya) * t; top = (ya + (yt - ya) * t * 2) if t < .5 else (yt + (yb - yt) * (t * 2 - 1))
        for y in range(int(top), int(base) + 1): p.px(x, y, LR[1] if (y & 1) else LR[2])
    surf(p, (a0 - e, b0 - e, h - 2), (a1 + e, b0 - e, h - 2), (a1 + e, m, h + rise), (a0 - e, m, h + rise), rf(TR)); surf(p, (a0 - e, b1 + e, h - 2), (a1 + e, b1 + e, h - 2), (a1 + e, m, h + rise), (a0 - e, m, h + rise), rf(TL))
    ln(p, (a0 - e, m, h + rise), (a1 + e, m, h + rise), H('b4dcc4'), TL[2], 2); ln(p, (a1 + e, m, h + rise), (a1 + e, b1 + e, h - 2), H('b4dcc4'), TL[3], 3); ln(p, (a1 + e, m, h + rise), (a1 + e, b0 - e, h - 2), H('8cc0a4'), TR[1], 3)
def totem(p, x, y, c, mouth='d83830'):
    """장승"""
    W = P(c); hh = 21
    for v in range(hh):
        for u in range(4): p.px(x + u, y - v, W[0 if u == 0 else 1 if u < 3 else 2])
    for (u, v, q) in ((0, 15, 'ffffff'), (1, 15, '201818'), (2, 15, 'ffffff'), (3, 15, '201818'), (1, 13, 'f0c090'), (2, 13, 'c88858'), (1, 12, 'f0c090'), (2, 12, 'c88858'), (0, 10, mouth), (1, 10, 'ffffff'), (2, 10, 'ffffff'), (3, 10, mouth), (0, 17, '201818'), (1, 17, '201818'), (2, 17, '201818'), (3, 17, '201818')): p.px(x + u, y - v, H(q))
    for u in range(-1, 5): p.px(x + u, y - hh, H('302830')); p.px(x + u, y - hh - 1, H('484050') if 0 <= u < 4 else None)
    for u in (1, 2): p.px(x + u, y - hh - 2, H('484050'))
    for v in range(2, 9): p.px(x + 1 + (v & 1), y - v, H('302018')) if v % 3 else None
def mapboard(p, x, y):
    """등산 안내도(기울어진 큰 판, 기와 모자)"""
    for u in (3, 27):
        for v in range(20): p.px(x + u, y + u // 2 - v, H('8c5834')); p.px(x + u + 1, y + u // 2 - v, H('5c3820'))
    for u in range(31):
        t = 9 + abs(((u * 7) % 23) - 11) * .5
        for v in range(15):
            Y = y + u // 2 - 7 - v; e = u in (0, 30) or v in (0, 14)
            h1 = 12.5 - abs(u - 10) * .9; h2 = 10.5 - abs(u - 21) * 1.0; c = 'f0d8a0' if e else 'c8ecfc' if v > max(h1, h2, 2) else 'e8e4dc' if v > max(h1, h2) - 2.4 and v > 4 else '58a840' if (u + v) & 1 else '489838'
            if not e and 4 < u < 12 and abs(v - (2 + (u - 4) * .9)) < .7: c = 'f0503c'
            p.px(x + u, Y, H(c))
        for v in range(3): p.px(x + u, y + u // 2 - 22 - v, GL[(1, 2, 3)[2 - v]])
def mireuksan():
    """미륵산 입구(b61): 등산로 들머리와 바위 사이 산길, 사자암"""
    from city_village import pine as ipine
    from city_kit import hanok, stonewall
    p = P2(61); lawn(p, 0, 1, 0, 1, 5); q0 = Iso(p.A)
    ER = P('ecd4a0 dcc088 c8a870')
    def way(a, b): return .46 + .10 * np.sin(a * 5.5 + .6) - .5 * (a - .5) * .35                                                             # 흙길의 가운데 b
    p.top(0, 1, 0, 1, 0, lambda a, b, x, y: ER[int(noise(x // 2, y, 4) * 2.7)] if abs(b - way(a, b)) < .085 or (((a - .56) / .34) ** 2 + ((b - .60) / .22) ** 2 < 1) else None)
    q0.at(96, 23)                                                                                                                         # 부지의 뒤쪽 꼭짓점(a,b 는 94 칸)
    for a, b, h in ((7, 24, 20), (20, 8, 19), (6, 50, 22)): ipine(q0, a, b, h, .8)
    cabin(p, .44, .80, .08, .30)
    tree(p, .92, .20, 7, 5); tree(p, .93, .40, 6, 4)
    x, y = p.G(.10, .50); totem(p, x - 12, y - 1, 'e0a868 c08850 8c5c38'); totem(p, x + 10, y + 5, 'c89060 a87048 784c30', 'e85048')
    x, y = p.G(.46, .56); mapboard(p, x, y + 2)
    for a, b in ((.70, .52), (.80, .66)):                                                                                                     # 나무 탁자
        p.wl(a, a + .10, b + .06, 3, 5, lambda u, v, n, h: WOOD[2]); p.wr(a + .10, b + .06, b, 3, 5, lambda u, v, n, h: WOOD[3]); p.top(a, a + .10, b, b + .06, 5, lambda a_, b_, x, y: WOOD[0] if x % 3 else WOOD[1])
        p.top(a - .01, a + .11, b + .085, b + .105, 2, lambda a_, b_, x, y: WOOD[1])
    for a, b, c, g, fc in ((.24, .53, 'e84858', 'f0c040', -1), (.31, .56, '4890d8', 'f07830', -1), (.60, .66, 'f09030', '4878d0', 1), (.90, .56, '58b060', 'e84858', -1)): x, y = p.G(a, b); hiker(p, x, y, c, g, fc)
    for a, b, rx, c in ((.90, .84, 6, BX), (.80, .90, 5, AZ), (.95, .70, 5, BX), (.08, .82, 5, BX)): x, y = p.G(a, b); bush(p, x, y - 2, rx, 4, c, rx + int(a * 70))
    x, y = p.G(.23, .92, 4); plank(p, x, y, '미륵산')
    p.out(); lot = np.asarray(p.A)
    W, q = wide(132, 384, '3c9838')
    main = trail(q, [(190, 74), (172, 79), (152, 77), (136, 68), (133, 53), (136, 39), (122, 28), (108, 22), (92, 15), (76, 13)], steps=((.30, .62), (.78, .97)))
    trail(q, [(136, 68), (121, 61), (106, 71), (92, 84), (78, 96), (62, 110)], 2.0)
    for i in range(60, 860, 55):                                                                                                              # 밧줄 난간(아래쪽)
        a, b = main[i]; a, b = int(a) + 4, int(b) + 3; [q.px(a, b - v, H('9c6840') if v else H('5c3820')) for v in range(5)]
    q.at(46, 97); stonewall(q, -16, 20, 14, 16, 4); hanok(q, -13, -8, 26, 15, 10); ipine(q, -20, 6, 22, .8); ipine(q, 22, -6, 20, .7)                    # 사자암
    x, y = q.G(17, 20)
    for i, (w, v0) in enumerate(((4, 0), (3, 4), (2, 8))):                                                                                       # 작은 석탑
        for v in range(4): [q.px(x + u, y - v0 - v, GRL[0 if u < 0 else 2] if v < 3 else GRL[3]) for u in range(-w - (v == 3), w + 1 + (v == 3))]
    for v in range(12): q.px(68, 14 - v, H('f0f0f4')) if v < 14 else None                                                                      # 정상: 깃발과 정상석
    for u in range(8):
        for v in range(5): q.px(69 + u, 7 - v + (u // 3) % 2, H('f05848') if v > 1 else H('c83838'))
    for u in range(-7, 0):
        for v in range(9 - abs(u + 3) // 2): q.px(66 + u, 16 - v, GRL[1 if u < -2 else 2] if v else GRL[3])
    for v in (4, 5, 6): q.px(62, 16 - v, H('34405c')); q.px(63, 16 - v + 1, H('34405c'))
    for x, y, c, g, fc in ((82, 15, 'e84858', 'f0c040', 1), (104, 21, '4890d8', 'f07830', -1), (134, 46, 'f0c040', '58b060', 1), (146, 76, 'f07898', '4878d0', -1), (74, 100, '9870d0', 'e8b030', 1)): hiker(q, x, y, c, g, fc)
    W[~q.log] = 0; ys, xs = np.nonzero(q.log); x0, y0, x1, y1 = xs.min() // 2, ys.min() // 2, xs.max() // 2 + 1, ys.max() // 2 + 1
    F = np.zeros((max(132, lot.shape[0]), 384, 4), np.uint8); F[:lot.shape[0], 176:368] = lot; side = W[..., 3] > 0; F[:132][side] = W[side]; M = np.zeros(F.shape[:2], bool); M[:lot.shape[0], 176:368] = p.M
    B = np.zeros((8, 8, 4), np.uint8)
    for (x, y) in ((0, 2), (1, 1), (2, 2), (3, 3), (4, 2), (5, 1), (6, 2), (3, 4)): B[y, x] = H('ffffff') + (255,); B[y + 1, x] = H('48587c') + (255,)            # 산새
    return Image.fromarray(F, 'RGBA'), M, {1: (88, 0, 96, 18), 3: (int(x0), int(y0), int(x1 - x0), int(y1 - y0))}, (6, Image.fromarray(B, 'RGBA'), [(52, 8), (60, 4), (70, 9)])
# ------------------------------------------------------------------ 익산천(b59)
def cheon():
    """익산천(b59): 갈대 우거진 자연 하천, 징검다리와 나무다리, 산책로"""
    from city_river import reeds, heron
    p = P2(59); lawn(p, 0, 1, 0, 1, 8); WT, SD = P('a4dcf4 6cb4e4 4890cc 306cac 24548c'), P('e8d4a4 d4bc88 b89c68 8c7048')
    mid = lambda a: .47 + .075 * np.sin(a * 6.3 + .4); wid = lambda a: .155 + .03 * np.sin(a * 9 + 2)
    def ground(a, b, x, y):
        d = b - mid(a); w = wid(a); e = abs(d) - w
        if e < 0:
            t = 2.0 + (noise(x // 4, y, 3) - .5) * 1.4 - (e > -.03) * 1.6 + (d < 0) * .3 - (1 if d < -w + .02 else 0) * -1.4
            if noise(x // 5 + (y // 2) * 7, y, 9) > .93: return WT[0]
            return WT[max(0, min(4, int(t + .45 * ((x + y) & 1))))]
        if e < .035: return SD[max(0, min(3, int(noise(x // 2, y, 5) * 1.8 + (d < 0) * 1.2)))]
        if .80 < b < .885 : return P('d8c8b0 ccb8a0 c0a890')[int(noise(x // 2, y, 6) * 2.7)]                                                    # 산책로
        return None
    p.top(0, 1, 0, 1, 0, ground)
    def boulder(x, y, r, k=0):
        for dy in range(-r, r + 1):
            for dx in range(-r - 1, r + 2):
                if (dx / (r + 1.3)) ** 2 + (dy / (r + .2)) ** 2 <= 1: p.px(x + dx, y + dy, GRL[max(0, min(3, int(1.2 + dx * .35 + dy * .7 + noise(x + dx, y + dy, k) * .9)))])
    for a in np.linspace(.03, .97, 17):                                                                                                        # 물가의 갈대와 돌
        i = int(a * 100)
        for sd in (-1, 1):
            if .28 < a < .44 or .62 < a < .74: continue
            x, y = p.G(a, mid(a) + sd * (wid(a) + .02))
            if noise(i, sd, 2) > .30 and sd < 0 or noise(i, sd, 2) > .45: reeds(p, x, y + (1 if sd > 0 else -1), 6 + i % 3, 9 + i % 4 if sd < 0 else 8, i + sd)
            else: boulder(x, y, 2, i)
    a0, a1 = .30, .41                                                                                                                         # 나무다리(b 방향, 가운데가 볼록)
    DK = P('d8a06c c08450 986440 684028'); lo, hi = mid(.35) - wid(.35) - .05, mid(.35) + wid(.35) + .05; N = 60; arch = lambda t: 3 + 7 * np.sin(np.pi * t)
    for side in (0, 1):
        A = a0 if side == 0 else a1
        for i in range(N + 1):
            t = i / N; b = lo + (hi - lo) * t; z = arch(t); x, y = p.G(A, b, z)
            if i % 8 == 0: [p.px(x, y - v, DK[1 if v < 7 else 0]) for v in range(8)]
            p.px(x, y - 7, DK[0]); p.px(x, y - 4, DK[2])
        if side == 0:
            for i in range(N * 3 + 1):
                t = i / N / 3; b = lo + (hi - lo) * t; z = arch(t); x0, y0 = p.G(a0, b, z); x1, y1 = p.G(a1, b, z)
                for k in range(x1 - x0 + 1): p.px(x0 + k, y0 + int(np.floor((y1 - y0) * k / max(1, x1 - x0))), DK[2] if int(i / 6) % 2 == 0 and i % 6 == 0 else DK[0] if (i // 6) & 1 else DK[1])
            for i in range(N * 2 + 1):
                t = i / N / 2; b = lo + (hi - lo) * t; x, y = p.G(a1, b, arch(t)); [p.px(x, y + v, DK[3]) for v in range(1, 4)]
    lo, hi = mid(.68) - wid(.68) + .01, mid(.68) + wid(.68) + .01; N = 5; pit = (hi - lo) / N                                                  # 징검다리: 넓적한 돌
    for i in range(N):
        b = lo + pit * (i + .18); c0, c1 = .625 + (i % 2) * .01, .735 + (i % 2) * .01
        p.top(c0, c1 + .02, b, b + pit * .64 + .025, 0, lambda a, b_, x, y: WT[3]); p.wl(c0, c1, b + pit * .64, 0, 4, lambda u, v, n, h: GRL[3] if v < 3 else GRL[2]); p.wr(c1, b + pit * .64, b, 0, 4, lambda u, v, n, h: GRR[3]); p.top(c0, c1, b, b + pit * .64, 4, lambda a, b_, x, y: GRL[0 if noise(x // 2, y, 3) > .3 else 1])
    x, y = p.G(.52, mid(.52) - .04); heron(p, x, y); x, y = p.G(.88, mid(.88) + .02); heron(p, x, y)
    for a, b in ((.18, .02), (.47, -.01)): x, y = p.G(a, mid(a) + b); [p.px(x + dx, y - dy, H(c)) for dx, dy, c in ((0, 0, 'e8e8f0'), (1, 0, 'c89058'), (2, 0, 'a87040'), (3, 0, '805030'), (1, 1, 'c89058'), (2, 1, 'a87040'), (0, 1, '389060'), (0, 2, '2c7850'), (-1, 1, 'f0b030'))]     # 오리
    tree(p, .06, .10, 6, 4); tree(p, .30, .06, 7, 4); tree(p, .56, .05, 6, 4); tree(p, .94, .10, 7, 5); tree(p, .96, .30, 5, 4)
    for a, c, d in ((.16, 'e85868', '4878d0'), (.60, 'f0c040', None), (.80, '58a868', 'e878a8')): person(p, a, .845, c); person(p, a + .03, .855, d) if d else None
    x, y = p.G(.45, .835)                                                                                                                     # 자전거 탄 사람
    for (u, v) in ((0, 0), (1, 1), (2, 1), (3, 0), (0, 2), (3, 2), (1, 3), (2, 3), (7, 3), (8, 4), (9, 4), (10, 3), (7, 5), (10, 5), (8, 6), (9, 6)): p.px(x + u - 4, y - 4 + v, H('303448'))
    for (u, v, c) in ((3, -3, '4878d0'), (4, -3, '4878d0'), (3, -4, '4878d0'), (4, -4, '4878d0'), (3, -5, '4878d0'), (5, -4, 'f8c8a0'), (4, -6, 'f8c8a0'), (3, -6, 'f8c8a0'), (3, -7, 'e84848'), (4, -7, 'e84848'), (4, -1, '303858'), (4, 0, '303858')): p.px(x + u - 2, y + v, H(c))
    for a, b, c in ((.72, .95, AZ), (.90, .92, BX), (.09, .92, AZ)): x, y = p.G(a, b); bush(p, x, y - 2, 6, 4, c, int(a * 90))
    x, y = p.G(.20, .945, 4); plank(p, x, y, ('익', '산_', '천'), 13, ('2c5c8c', '2c5c8c'), 'ffffff')
    p.out(); M = p.M.copy(); B = np.zeros((8, 8, 4), np.uint8)
    for (x, y) in ((3, 0), (3, 1), (3, 2), (3, 3), (3, 4), (3, 5), (3, 6), (0, 3), (1, 3), (2, 3), (4, 3), (5, 3), (6, 3), (2, 2), (4, 4), (4, 2), (2, 4)): B[y, x] = (255, 255, 255, 255) if abs(x - 3) + abs(y - 3) < 3 else (208, 240, 255, 255)   # 물빛 반짝임
    spots = []
    for a, d in ((.05, .0), (.15, -.06), (.24, .05), (.48, .07), (.57, -.03), (.80, .05), (.90, -.06), (.96, .04)): x, y = p.G(a, mid(a) + d); spots.append((max(0, x // 2 - 2), y // 2 - 2))
    return Image.fromarray(np.asarray(p.A).copy(), 'RGBA'), M, {1: (0, 0, 96, 18)}, (3, Image.fromarray(B, 'RGBA'), spots)
if __name__ == '__main__':
    import harmony as HA
    k, out = sys.argv[1], sys.argv[2]; C, M, parts, rep = {'59': cheon, '60': seodong, '61': mireuksan}[k](); print(C.size, parts, rep[2]); b = HA.building(C, M); z = 4
    bg = Image.new('RGBA', b.size, (96, 140, 70, 255)); bg.alpha_composite(b); bg.resize((b.width * z, b.height * z), 0).convert('RGB').save(out)
