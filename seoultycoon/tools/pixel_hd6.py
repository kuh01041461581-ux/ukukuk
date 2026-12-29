"""새 도트 여섯 번째 묶음: 테슬라(b15, 원작의 게임기 모양 건물 자리). 흰 처마의 유리 전시장, 뒤의 업무동과 붉은 벽, 지붕 태양광, 앞마당 급속 충전기와 전기차."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_hd import P2, H, mul, noise, shadow, tree, lawn
from pixel_hd2 import person
P = lambda s: [H(c) for c in s.split()]
WL, WR = P('fcfcff ececf4 d4d4e0 b0b0c4'), P('ccccdc b8b8cc a0a0b8 80809c')
GL, GR, RED = P('d8f4fc 9cd4f0 5ca0d0 34689c 1c3c64'), P('9cc8e0 6c9cc4 40709c 284c78 142c4c'), P('ff5c4c e02c2c b01c24 78141c')
SOL = P('88b0e8 3c64b4 24408c 182c64')
LET = {'T': '#######,#######,..###..,..###..,..###..,..###..,..###..,..###..', 'E': '######,######,......,######,######,......,######,######', 'S': '.######,#######,##.....,#######,.######,.....##,#######,######.', 'L': '##....,##....,##....,##....,##....,##....,######,######', 'A': '.#####.,#######,.......,#######,#######,##...##,##...##,##...##'}
def word(p, s, x, y, sl, ink, gap=2):
    """(x,y)=첫 글자 왼쪽 아래, sl=면의 기울기"""
    p.sharp = True; X = 0
    for ch in s:
        R = LET[ch].split(',')
        for v, row in enumerate(R):
            for u, c in enumerate(row):
                if c == '#': p.px(x + X + u, y + int(np.floor((X + u) * sl)) - (len(R) - 1 - v), ink)
        X += len(R[0]) + gap
    p.sharp = False
def ev(p, x, y, col, left=True, truck=False):
    """전기차(뒤 유리까지 이어지는 매끈한 지붕). (x,y)=왼쪽 앞바퀴 자리, 오른쪽 아래(left) 로 뻗는다"""
    C = P(col); GLS = P('4c7898 243c58'); L = 19
    for u in range(L + 1):                                                                       # 긴 옆면
        b = y + (u + 1) // 2
        for v in range(1, 6): p.px(x + u, b - v, C[1] if v > 3 else C[2])
        roof = 0 if u < 3 or u > L - 2 else min(4, (u - 2)) if u < 7 else 4 if u < 13 else max(1, 4 - (u - 12) // 2)
        if truck: roof = max(0, 5 - abs(u - 7) // 2) if u > 1 else 0
        for v in range(roof): p.px(x + u, b - 6 - v, GLS[0 if u < 9 else 1] if v < roof - 1 else C[0])
        if u in (2, 3, 4, 14, 15, 16): p.px(x + u, b, H('20202c')); p.px(x + u, b - 1, H('585868') if u in (3, 15) else H('20202c'))
    for u in range(1, 9):                                                                        # 앞면(오른쪽)
        b = y + (L + 1) // 2 - u // 2
        for v in range(1, 6): p.px(x + L + u, b - v, mul(C[2], .8) if v < 5 else C[1])
        if u in (1, 7): p.px(x + L + u, b - 4, H('fffce0'))
        if 1 < u < 8: p.px(x + L + u, b - 2, H('30303c'))
    for k in range(1, 8):                                                                        # 보닛·앞유리·지붕 윗면
        for u in range(L + 1):
            b = y + (u + 1) // 2 - k // 2; h = 6 + (0 if u < 3 or u > L - 2 else min(4, (u - 2)) if u < 7 else 4 if u < 13 else max(0, 4 - (u - 12) // 2) if not truck else 0)
            if truck: h = 6 + (max(0, 5 - abs(u - 7) // 2) if u > 1 else 0)
            p.px(x + u + k, b - h, C[0] if u < 13 else GLS[0] if 12 < u < 18 and not truck else C[0] if (u + k) & 1 else C[1])
def tesla():
    p = P2(15); G0 = P('e4e4ec d8d8e2 c8c8d6 a8a8bc')
    p.top(0, 1, 0, 1, 0, lambda a, b, x, y: G0[2] if int(a * 94) % 16 == 0 or int(b * 94) % 16 == 0 else G0[int(noise(x // 2, y, 3) * 1.7)])
    lawn(p, 0, .06, 0, 1, 2); lawn(p, 0, 1, 0, .05, 3); lawn(p, .94, 1, .05, .70, 4); lawn(p, .06, .80, .955, 1, 5)
    AS = P('8c8ca4 80809a 747490')                                                              # 충전 구역 바닥
    p.top(.10, .76, .70, .93, 0, lambda a, b, x, y: H('f4f4ff') if abs((a - .10) * 94 % 15.5) < 1.2 or b < .712 else AS[int(noise(x // 2, y, 8) * 2.4)])
    tree(p, .035, .16, 6, 4); tree(p, .035, .40, 6, 4)                                          # 건물 뒤쪽 나무는 먼저
    a0, a1, b0, b1, T = .10, .90, .09, .56, 27; shadow(p, a1, .985, b0 + .05, b1 + .02); shadow(p, a0 + .02, a1 + .03, b1, b1 + .05)
    # 뒤쪽 업무동
    c0, c1, d0, d1, Z = .10, .47, .09, .36, 78
    def office(L):
        W, G = (WL, GL) if L else (WR, GR)
        def f(u, v, n, h):
            if u < 2 or u >= n - 2 or v >= h - 3: return W[0] if v >= h - 1 or u == 0 else W[1]
            if v % 9 == 0: return W[1]
            if u % 6 == 0: return W[2] if L else W[3]
            k = v % 9; q = noise(u // 6, v // 9, 5 if L else 6)
            if q > .78 and k < 7: return H('fff0b4') if L else H('dcc890')
            return G[1] if k > 6 else G[2 if (u + v // 2) % 11 > 3 else 1] if k > 2 else G[3]
        return f
    p.wl(c0, c1, d1, T, Z, office(True)); p.wr(c1, d1, d0, T, Z, office(False)); p.top(c0, c1, d0, d1, Z, lambda a, b, x, y: WL[0] if min(a - c0, c1 - a, b - d0, d1 - b) < .02 else H('b4b4c8') if (x + y) & 1 else H('a8a8c0'))
    for (u0, u1, v0, v1) in ((.16, .26, .14, .24), (.31, .40, .16, .27)): p.wl(u0, u1, v1, Z, Z + 6, lambda u, v, n, h: H('c4c4d8') if u % 3 else H('8c8ca8')); p.wr(u1, v1, v0, Z, Z + 6, lambda u, v, n, h: H('8484a4')); p.top(u0, u1, v0, v1, Z + 6, lambda a, b, x, y: H('dcdce8'))
    # 붉은 벽(업무동 왼쪽 면 가운데)과 흰 T
    r0, r1 = .20, .37; p.wl(r0, r1, d1 + .02, T, Z + 5, lambda u, v, n, h: RED[0] if v == h - 1 or u == 0 else RED[2] if u == n - 1 else RED[1]); p.wr(r1, d1 + .02, d1, T, Z + 5, lambda u, v, n, h: RED[3])
    x, y = p.G((r0 + r1) / 2, d1 + .02, T + 33); p.sharp = True
    for dx in range(-6, 7):
        t = int(np.floor(dx / 2)); [p.px(x + dx, y + t - 8 - v + (abs(dx) > 4), WL[0]) for v in range(2)]
        w = 1 if abs(dx) < 2 else 0
        for v in range(12): p.px(x + dx, y + t - 5 + v, WL[0]) if abs(dx) <= max(0, 2 - v // 4) else None
        if 2 <= abs(dx) <= 6: p.px(x + dx, y + t - 5 + (abs(dx) > 4), WL[0])
    p.sharp = False
    # 전시장: 유리 벽 너머 차
    def show(L):
        G = GL if L else GR; K = [('f05040', 'b02020'), ('f8f8ff', 'b0b0c8'), ('5088e0', '2850a0')]
        def f(u, v, n, h):
            if v < 2: return WL[2] if L else WR[2]
            if u % (15 if L else 14) == 0 or u >= n - 1: return WL[0] if L else WR[0]
            if L:
                c = (u - 6) % 24; k = (u - 6) // 24
                if 0 <= k < 3 and 0 < c < 20:
                    top = 7 if c in (1, 19) else 8 + min(4, c - 3, 17 - c) if 3 <= c <= 17 else 7
                    if v == 2 and c in (4, 5, 14, 15): return H('202030')
                    if 2 <= v < top: return H('2c4460') if v > 7 and 5 < c < 15 else H(K[k][0]) if v > 4 else H(K[k][1])
                if v > h - 5: return H('fff8d8')
                return H('ffffff') if (u + v * 2) % 37 < 2 else G[0] if v > 14 else G[1] if (u + v) % 3 else G[0]
            if 14 < u < 28 and v < 17: return WR[0] if u in (15, 27, 21) or v == 16 else GR[3] if v > 8 else GR[2]
            return H('e4d8b0') if v > h - 5 else G[0] if (u + v * 2) % 31 < 2 else G[1] if v > 12 else G[2]
        return f
    p.wl(a0, a1, b1, 0, T, show(True)); p.wr(a1, b1, b0, 0, T, show(False))
    e = .03; F = 12                                                                             # 흰 처마와 붉은 글씨
    p.wl(a0 - e, a1 + e, b1 + e, T, T + F, lambda u, v, n, h: WL[0] if v > 1 and v < h - 1 else WL[2]); p.wr(a1 + e, b1 + e, b0 - e, T, T + F, lambda u, v, n, h: WR[0] if v > 1 and v < h - 1 else WR[2] if v else WR[3])
    p.top(a0 - e, a1 + e, b0 - e, b1 + e, T + F, lambda a, b, x, y: None if a < c1 and b < d1 + .02 else WL[0] if a > a1 + e - .02 or b > b1 + e - .02 else H('c8c8d8') if (x + y) & 1 else H('bcbcd0'))
    x, y = p.G(.32, b1 + e, T + 2); word(p, 'TESLA', x, y, .5, RED[1]); x, y = p.G(a1 + e, .40, T + 2)
    for (q0, q1) in ((.11, .20), (.23, .32), (.35, .44)):                                         # 태양광 판(남쪽으로 기울임)
        for i in range(3):
            u0, u1 = .53 + i * .125, .53 + i * .125 + .11
            p.top(u0, u1, q0, q1, T + F + 3, lambda a, b, x, y: SOL[0] if min(a - u0, u1 - a) < .01 or min(b - q0, q1 - b) < .012 else SOL[1] if int(a * 94) % 4 == 0 or int(b * 94) % 4 == 0 else SOL[2] if (a - u0) + (b - q0) > .07 else H('4c78c8')); p.wl(u0, u1, q1, T + F, T + F + 3, lambda u, v, n, h: SOL[3])
    # 앞마당: 급속 충전기와 차
    for i, a in enumerate((.155, .32, .485, .65)):
        x, y = p.G(a + .02, .70)
        for v in range(17):
            for u in range(5): p.px(x + u, y - v + u // 2, H('ffffff') if v > 14 or u == 0 else RED[1] if u in (1, 2, 3) and 5 < v < 14 else WL[2 if u == 4 else 1])
    x, y = p.G(.115, .80); ev(p, x + 1, y + 1, 'ffffff f0f0f8 c0c0d4'); x, y = p.G(.445, .80); ev(p, x + 1, y + 1, 'ff7c68 e83830 a81820')
    x, y = p.G(.80, .82); ev(p, x - 2, y + 1, 'e8ecf4 c4ccd8 98a4b8', truck=True)
    x, y = p.G(.95, .78)                                                                        # 세로 표지 기둥
    for v in range(40):
        for u in range(7): p.px(x + u, y - v - (u // 2 if u > 3 else -(u // 2) + 2), RED[1] if v > 24 and u < 4 else RED[2] if v > 24 else WL[1] if u < 4 else WR[1])
    p.sharp = True; [p.px(x + u, y - 33 + (v if v else 0) - 2 + u // 2, H('ffffff')) for u, v in ((0, 0), (1, 0), (2, 0), (3, 0), (1, 1), (2, 1), (1, 2), (2, 2), (1, 3), (2, 3), (1, 4))]; p.sharp = False
    tree(p, .035, .72, 6, 4); tree(p, .97, .20, 6, 4); tree(p, .97, .46, 6, 4)
    for a, b, c in ((.60, .63, '4878d0'), (.63, .64, 'f0c040'), (.92, .64, 'e85868')): person(p, a, b, c)
    return p.out()
if __name__ == '__main__':
    from PIL import Image
    import dotify as DT, harmony as HA
    tesla(); im = DT.LAST_HD; b = HA.building(im, DT.LAST_M); z = 5; W = Image.new('RGBA', (192 * z, im.height * z), (112, 128, 112, 255)); W.alpha_composite(b.resize((192 * z, im.height * z), 0)); W.convert('RGB').save(sys.argv[1])
