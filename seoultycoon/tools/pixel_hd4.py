"""새 도트 네 번째 묶음: 왕궁보석박물관(b62, 원작의 동물원 자리). 사진은 비율만 보고 화소는 모두 코드로 찍는다.
실물 특징: 다이아몬드 무늬 유리 피라미드(짧은 다리 위, 앞에 물) · 흰 타일의 긴 벽 · 주황 띠와 세로 창 4+4 · 띠 아래 뚫린 길 · 흰 처마와 어두운 경사 지붕 · 뒤쪽 흰 원통 · 칠선녀 광장의 둥근 분수와 별 무늬 바닥"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_hd import P2, H, mul, noise, shadow, tree, lawn, text
from pixel_hd2 import surf, ln, person
P = lambda s: [H(c) for c in s.split()]
WHT_L, WHT_R = P('fbfaf6 efeeee dcdce4 c4c4d2'), P('d6d2e0 c8c4d6 b4b0c8 9c98b4')
TILE = H('cac6d8')
ROOF, ORG = P('6c7488 5c6478 4c5268 3c4056'), P('d8904c c87c40 b06834 8c5030')
GL, GR = P('dcf8fe b4e8f6 88d0ea 60b4d8 4494c0 2c70a0'), P('a8d8ec 80bcdc 5c9cc4 4480ac 306694 204c78')
RIB = P('f0fbff c4e4f4')
def pyramid(p, a0, a1, b0, b1, z0, z1, n=4.1, k=1.7):
    """유리 피라미드. 면마다 엇갈린 두 방향 살과 가로 살로 다이아몬드 무늬를 만든다. 속에 금빛 보석탑이 비친다"""
    m = ((a0 + a1) / 2, (b0 + b1) / 2, z1); L, F, R, T = [np.array(p.G(*q), float) for q in ((a0, b1, z0), (a1, b1, z0), (a1, b0, z0), m)]
    for A, B, pal, left in ((L, F, GL, 1), (F, R, GR, 0)):
        M = np.linalg.inv(np.array([[A[0], B[0], T[0]], [A[1], B[1], T[1]], [1, 1, 1]])); rows = [(M[1] - M[0] + k * M[2]) * n, (M[1] - M[0] - k * M[2]) * n, M[2] * n * 1.9]; wid = [np.hypot(*r[:2]) for r in rows]
        x0, x1 = int(min(A[0], B[0], T[0])) - 1, int(max(A[0], B[0], T[0])) + 2; y0, y1 = int(T[1]) - 1, int(max(A[1], B[1])) + 2
        for y in range(y0, y1):
            for x in range(x0, x1):
                u, v, t = M @ (x, y, 1.)
                if min(u, v, t) < -.012: continue
                g = [float(r @ (x, y, 1.)) + 40 for r in rows]; on = [min(q % 1, 1 - q % 1) < w * .42 for q, w in zip(g, wid)]
                cell = noise(int(g[0]) * 7 + int(g[1]), int(g[2]), left); q = 1.2 + (1 - t) * 1.9 + (v if left else v * .5) * .9 + (cell - .5) * 1.3 + (.45 if (x + y) & 1 else 0); c = pal[max(0, min(5, int(q)))]
                d, h = x - T[0], F[1] - y                                                                                              # 속에 비치는 보석탑(가운데 아래)
                if 9 <= h < 40 and abs(d) < 11 - (h - 9) * .27 and int(h) % 6 < 4: c = mul(P('ffe88c f8cc50 dca030')[0 if d < -3 else 1 if d < 4 else 2], .98 if left else .88)
                if on[0] or on[1]: c = RIB[0] if left else RIB[1]
                elif on[2]: c = pal[1] if left else pal[2]
                p.px(x, y, c)
    for A, w in ((L, 1), (R, 1), (F, 2)):
        N = int(max(abs(A - T)))
        for i in range(N + 1):
            x, y = A + (T - A) * i / N
            for e in range(w): p.px(int(round(x)) + e, int(round(y)), H('ffffff') if e == 0 and A is not R else H('8cb4d0'))
    for A, B, c in ((L, F, 'f4f8fc'), (F, R, 'b0b8d0')):
        N = int(abs(B[0] - A[0]))
        for i in range(N + 1): x, y = A + (B - A) * i / N; p.px(int(x), int(round(y)), H(c)); p.px(int(x), int(round(y)) + 1, mul(H(c), .74))
def cyl(p, a, b, r, z0, z1, f, roof):
    """원통. f(각 0~1, 높이)"""
    cx, cy = p.G(a, b); rx, ry = r * 94, r * 47
    for x in range(int(cx - rx), int(cx + rx) + 1):
        q = (x - cx) / rx
        if abs(q) > 1: continue
        e = ry * (1 - q * q) ** .5
        for v in range(z0, z1): p.px(x, int(round(cy + e)) - v, f((q + 1) / 2, v - z0, z1 - z0))
        for y in range(int(round(cy - e)), int(round(cy + e)) + 1): p.px(x, y - z1, roof(x, y))
GEM = """
....aabbbcc....
..aaabbbbccdd..
.aabaabbccdcdd.
aabbbaabccddddd
.abbbbaccddddd.
..abbbbccddde..
...abbbccdde...
....abbccde....
.....abcce.....
......ace......
.......e......."""
def gem(p, x, y):
    """광장의 보석 조각상(왼쪽 위가 밝은 다이아몬드). (x,y)=아래 꼭짓점"""
    C = dict(zip('abcde', P('ffffff b4ecfc 74ccf4 3c94dc 245cac'))); R = GEM.strip('\n').split('\n')
    for v, row in enumerate(R):
        for u, ch in enumerate(row):
            if ch != '.': p.px(x + u - 7, y - (len(R) - 1 - v), C[ch])
def glitter(p, x, y, r=3):
    """십자 반짝임"""
    for d in range(-r, r + 1):
        c = H('ffffff') if abs(d) < r else H('dcf4fc'); p.px(x + d, y, c); p.px(x, y + d, c)
    for d in (-1, 1): p.px(x + d, y + d, H('e8f8ff')); p.px(x + d, y - d, H('e8f8ff'))
def museum(ph=0):
    p = P2(62); V = P('dcc8b0 cfb89e bea68e a88e7c')
    p.top(0, 1, 0, 1, 0, lambda a, b, x, y: V[3] if int(a * 94) % 12 == 0 or int(b * 94) % 12 == 0 else V[int(noise(int(a * 94) // 12, int(b * 94) // 12, 3) * 1.6 + noise(x // 2, y, 1) * .9)])
    fa, fb, R = .865, .56, .105                                                                                                        # 칠선녀 광장: 별 무늬 바닥 + 둥근 분수
    def star(a, b, x, y):
        d = ((a - fa) ** 2 + (b - fb) ** 2) ** .5; t = np.arctan2(b - fb, a - fa); q = (t / (2 * np.pi) * 8) % 1
        if d > .215 or a < .78: return None
        return P('a87c6c 94685c')[(x + y) & 1] if d < .215 * (1 - 1.3 * min(q, 1 - q)) else P('f0e2cc e4d2ba')[(x // 2 + y) & 1]
    p.top(.70, 1, .22, .90, 0, star)
    lawn(p, 0, .10, 0, 1, 2); lawn(p, 0, .70, 0, .03, 3); lawn(p, .0, .72, .955, 1, 4); lawn(p, .955, 1, 0, .30, 5); lawn(p, .955, 1, .84, 1, 6); lawn(p, .72, 1, .965, 1, 7)
    for i, a in enumerate((.735, .752, .769)): p.top(a, a + .009, .05, .95, 0, lambda A, b, x, y: P('fbf6ec d8ccc4')[0 if x % 9 else 1])             # 광장 계단
    p.top(.10, .70, .945, .958, 0, lambda a, b, x, y: H('c8c4cc')); p.top(.12, .68, .62, .945, 0, lambda a, b, x, y: P('78b4c4 5494ac 3c7894')[int(noise(x // 3, y, 4) * 2.9)])        # 반사 연못
    for a, b, r in ((.05, .10, 9), (.05, .30, 8), (.045, .50, 8), (.05, .70, 9), (.045, .90, 8), (.14, .05, 8)): tree(p, a, b, r, 6)
    shadow(p, .70, .735, .06, .66)
    # 뒤쪽 흰 원통과 주황 판
    cyl(p, .20, .40, .13, 0, 60, lambda q, v, h: mul((WHT_L[0] if v >= h - 3 else ORG[0 if (v + int(q * 23)) % 5 else 1] if 16 < v < h - 11 and .30 < q < .74 else WHT_L[2] if v % 9 == 0 else WHT_L[1]), 1.02 - q * .26), lambda x, y: ROOF[1 if (x + y) & 1 else 2])
    # 큰 전시동: 어두운 경사 지붕 + 흰 처마
    a0, a1, b0, b1, z = .24, .70, .04, .345, 46
    p.wl(a0, a1, b1, 0, z, lambda u, v, n, h: WHT_L[2 if v % 8 == 0 else 1])
    def blank(u, v, n, h):
        if v < 2: return WHT_R[3]
        if v >= h - 4: return H('585c74') if u % 9 not in (0, 1) else WHT_R[0]                                                                    # 처마 밑 띠창
        if n - 9 < u < n - 2 and 4 < v < 11 and u % 3: return H('4c5878')
        return TILE if v % 7 == 0 or u % 8 == 0 else WHT_R[1 if (u + v) & 1 and v < 16 else 0]
    p.wr(a1, b1, b0, 0, z, blank); e = .03
    def slope(u, v, n, m): return ROOF[0] if u % 6 == 0 else ROOF[1 + ((u // 6 + v // 5) & 1)] if (u + v) & 1 else ROOF[2 if v < m * .5 else 1]
    surf(p, (a1 + e, b1 + e, z), (a1 + e, b0 - e, z), (a0, b0 - e, z + 17), (a0, b1 + e, z + 17), slope)
    ln(p, (a1 + e, b1 + e, z), (a1 + e, b0 - e, z), H('fffefa'), H('c4c0d4'), 4); ln(p, (a1 + e, b1 + e, z), (a0, b1 + e, z + 17), H('fffefa'), H('d4d0dc'), 4); ln(p, (a0, b0 - e, z + 17), (a1 + e, b0 - e, z), H('d8d4e0'), H('9c98b0'), 2)
    pyramid(p, .10, .62, .42, .94, 8, 88)
    for q in (.0, .33, .66, 1.):                                                                                                       # 짧은 다리
        for (A, B) in (((.10 + .52 * q, .94), 1), ((.62, .42 + .52 * q), 0)):
            x, y = p.G(*A, 0)
            for v in range(9):
                for s in (-1, 1): p.px(x + s * (v // 3), y - v, H('e8ecf4') if B else H('a8aec4'))
    # 앞쪽 흰 벽: 모서리 탑(간판) - 주황 띠와 세로 창 4+4, 그 아래 뚫린 길
    c0, d1, d0, zt = .47, .715, b1, 40
    def side(u, v, n, h): return WHT_L[3] if v < 2 else H('4c6484') if u in (6, 7, 13, 14) and 14 < v < 20 else WHT_L[1] if v % 7 == 0 or u % 8 == 0 else WHT_L[0]
    p.wl(c0, a1, d1, 0, zt, side)
    def front(u, v, n, h):
        band = 10 <= u < n
        if v >= h - 2: return WHT_R[0]
        if band and v < 11: return H('2c3048') if u in (10, n - 1) or v > 8 else (H('5c5468') if (u + v) & 1 else H('4c4660')) if v > 2 else H('8c7c78')
        if band and 14 <= v < 26:
            k = u - 13
            if 16 <= v < 24 and (0 <= k < 8 or 11 <= k < 19) and (k if k < 8 else k - 11) % 2 == 0: return H('34405c')
            return ORG[2] if v in (14, 25) else ORG[0 if (u + v) % 3 else 1]
        return TILE if v % 7 == 0 or u % 8 == 0 else WHT_R[1 if (u + v) & 1 and v < 10 else 0]
    p.wr(a1, d1, d0, 0, zt, front)
    p.top(c0, a1, d0, d1, zt, lambda a, b, x, y: WHT_L[0] if a > a1 - .014 or b > d1 - .014 else ROOF[1 + ((x // 2 + y) & 1)])
    # 간판: 벽을 따라 기운 남색 판에 금색 글씨
    x0, y0 = p.G(a1, d1); board(p, x0, y0 - 25)
    # 분수
    fx, fy = p.G(fa, fb); rx, ry = R * 94, R * 47
    for y in range(int(fy - ry) - 1, int(fy + ry) + 3):
        for x in range(int(fx - rx) - 1, int(fx + rx) + 2):
            q = ((x - fx) / rx) ** 2 + ((y - fy) / ry) ** 2; q2 = ((x - fx) / rx) ** 2 + ((y - 2 - fy) / ry) ** 2
            if q <= 1: p.px(x, y, H('fbf4e4') if q > .72 else P('a8e4f4 6cc0e4 4498c8')[int(noise(x // 2, y, 9) * 2.9)])
            elif q2 <= 1: p.px(x, y, H('a89c9c'))
    for (dx, h) in ((-5, 6), (-2, 9), (0, 12), (2, 9), (5, 6)):
        for v in range(h): p.px(fx + dx, fy - v + abs(dx) // 3, H('ffffff') if v > h - 4 or v & 1 else H('a8dcf4'))
    gx, gy = p.G(.875, .20)                                                                                                            # 보석 조각상
    for v in range(4):
        for u in range(-6 + v // 2, 7 - v // 2): p.px(gx + u, gy - v + (1 if abs(u) < 4 else 0), WHT_L[1] if u < 1 else WHT_R[1])
    gem(p, gx, gy - 4)
    for a, b, r in ((.985, .05, 7), (.73, .985, 7), (.975, .955, 7)): tree(p, a, b, r, 6)
    for a, b, c in ((.80, .32, 'e85848'), (.80, .35, 'f8d050'), (.93, .40, '50a0e0'), (.80, .80, 'f0f0f8'), (.92, .76, 'f088b0')): person(p, a, b, c)
    if ph:
        for x, y, r in ((58, 84, 3), (44, 112, 4), (74, 98, 3), (36, 134, 3), (60, 126, 3), (80, 122, 2)): glitter(p, x, y, r)
    return p.out()
NAME = ("""
.#.....#..
.#.....#..
.#######..
.#.....#..
.#.....#..
.#######..
....#.....
....#.....
##########
..........""", """
...#....#.
...#....#.
...#..###.
..#.#...#.
.#...#..#.
#.....#.#.
..........
..#######.
........#.
........#.""", """
#....#.#..
#....#.#..
######.##.
#....#.#..
######.#..
.......#..
..........
.#######..
.......#..
.......#..""", """
..######..
..#....#..
..######..
..........
##########
....#.....
.#######..
.......#..
.#######..
.#........
.#######..""", """
######.#..
.....#.#..
.....#.##.
...#...#..
...#...#..
########..
.......#..
.#........
.#........
.########.""")
def board(p, x, y, W=59, Ht=15, adv=11):
    """오른쪽 벽(오른쪽으로 갈수록 올라감)에 붙은 남색 간판과 금색 글씨. (x,y)=왼쪽 아래"""
    G, S_, B = H('ffeeb0'), H('e8b848'), P('24305c 1c2650')
    for u in range(W):
        for v in range(Ht): p.px(x + u, y - u // 2 - v, S_ if u in (0, W - 1) or v in (0, Ht - 1) else B[(u + v) & 1])
    p.sharp = True
    for i, g in enumerate(NAME):
        R = g.strip('\n').split('\n')
        for v, row in enumerate(R):
            for u, ch in enumerate(row):
                if ch == '#': X = 3 + i * adv + u; p.px(x + X, y - X // 2 - 2 - (10 - v), G)
    p.sharp = False
if __name__ == '__main__':
    from PIL import Image
    import dotify as DT, harmony as HA
    museum(); im = DT.LAST_HD; b = np.asarray(HA.building(im, DT.LAST_M))
    W = Image.new('RGBA', (192 * 2 * 4, 200 * 4), (112, 118, 120, 255))
    for i, q in enumerate((im, Image.fromarray(b, 'RGBA'))): z = q.resize((192 * 4, 200 * 4), 0); W.alpha_composite(z, (i * 192 * 4, 0))
    W.convert('RGB').save(sys.argv[1])
