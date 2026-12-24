"""예전에 만든 익산 건물을 192폭 도트로 다시 그린 것: 예술의전당 20, 도서관 42, 전수관 43, 성당(나바위) 13, 승마장 9, 춘포역 21."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_hd import P2, H, mul, noise, shadow, tree, lawn, text, car

def surf(p, A, B, D, C, f):
    """네 점(처마 왼쪽 A, 처마 오른쪽 B, 용마루 오른쪽 D, 용마루 왼쪽 C) 면을 처마 방향 u, 위쪽 v 화소로 채운다"""
    a, b, c, d = [np.array(p.G(*q), float) for q in (A, B, C, D)]; n = int(max(abs(b - a).max(), 1)); m = int(max(abs(c - a).max(), abs(d - b).max(), 1))
    for j in range(m * 2, -1, -1):
        t = j / (m * 2)
        for i in range(n * 2 + 1):
            s = i / (n * 2); q = (a * (1 - s) + b * s) * (1 - t) + (c * (1 - s) + d * s) * t; col = f(int(s * n), int(t * m), n, m)
            if col: p.px(int(round(q[0])), int(round(q[1])), col)
def ln(p, P, Q, c1, c2, w=3):
    x0, y0 = p.G(*P); x1, y1 = p.G(*Q); m = max(abs(x1 - x0), abs(y1 - y0), 1)
    for q in range(m + 1):
        x, y = round(x0 + (x1 - x0) * q / m), round(y0 + (y1 - y0) * q / m)
        for v in range(w): p.px(x, y - v, c1 if v == w - 1 else c2)
GI_L = [H(c) for c in ('9ca4bc', '747c98', '545c78', '3c4260')]; GI_R = [H(c) for c in ('646a88', '4c5270', '3a3e5a', '282a44')]
def giwa(pal):
    def f(u, v, n, m):
        k = u % 4
        if v < 2: return pal[0] if k < 2 else pal[3]                                                # 막새
        if k == 0: return pal[0] if v % 5 else pal[1]
        if k == 1: return pal[1]
        return pal[2] if k == 2 and v % 5 != 2 else pal[3]
    return f
def hip(p, a0, a1, b0, b1, zc, zr, ins, fl, fr, rl=H('dce0f0'), rd=GI_L[3], gable=None, w=4):
    """a 방향 용마루 지붕. ins=0 이면 맞배(gable: 오른쪽 박공 벽 색 함수)"""
    m = (b0 + b1) / 2; C = [(a0, b0, zc), (a1, b0, zc), (a1, b1, zc), (a0, b1, zc)]; R0, R1 = (a0 + ins, m, zr), (a1 - ins, m, zr)
    surf(p, C[0], C[1], R1, R0, fl); surf(p, C[2], C[1], R1, R1, gable or fr); surf(p, C[3], C[2], R1, R0, fl)
    if ins: ln(p, R0, C[3], rl, rd); ln(p, R1, C[1], mul(rl, .7), rd); ln(p, R1, C[2], rl, rd)
    else: ln(p, R1, C[2], rl, rd, 3); ln(p, R1, C[1], mul(rl, .75), rd, 3)
    ln(p, R0, R1, rl, rd, w)
def sign(p, s, cx, cy, hw, hh, size, bg, ink, edge, sl=.5):
    for u in range(-hw, hw + 1):
        for v in range(-hh, hh + 1): p.px(cx + u, cy + v + int(np.floor(u * sl)), edge if abs(u) == hw or abs(v) == hh else bg)
    text(p, s, cx, cy, size, ink, sl)
def disc(p, cx, cy, r, sl, f=1.0):
    """벽 기울기를 따라 누운 시계판"""
    a = r if sl > 0 else r - 1
    for dx in range(-a, a + 1):
        for dy in range(-r, r + 1):
            q = (dx / (a + .4)) ** 2 + (dy / (r + .4)) ** 2
            if q <= 1: p.px(cx + dx, cy + dy + int(np.floor(dx * sl)), mul(H('4c3440') if q > .68 else H('fff8e0'), f))
    for k in range(r - 2): p.px(cx, cy - k, H('201828'))
    for k in range(1, r - 3): p.px(cx + k, cy + int(np.floor(k * sl)), H('201828'))
def person(p, a, b, c, hair='302028'):
    x, y = p.G(a, b)
    for dx in (0, 1): p.px(x + dx, y, H('303858')); p.px(x + dx, y - 1, H('303858')); p.px(x + dx, y - 2, H(c)); p.px(x + dx, y - 3, H(c)); p.px(x + dx, y - 4, H(c)); p.px(x + dx, y - 5, H('f8c8a0')); p.px(x + dx, y - 6, H(hair))

# ------------------------------------------------------------------ 예술의전당(b20)
def arts():
    p = P2(20); V = [H(c) for c in ('e8e4ec', 'dcd8e4', 'c8c4d4')]
    p.top(0, 1, 0, 1, 0, lambda a, b, x, y: V[2] if (int(a * 60) + int(b * 60)) % 7 == 0 or (int(a * 60) - int(b * 60)) % 7 == 0 else V[int(noise(x // 3, y // 2, 1) * 1.9)])
    p.top(0, 1, .95, 1, 0, lambda a, b, x, y: H('d87868') if (x + y) % 6 else H('c06458')); p.top(.95, 1, 0, 1, 0, lambda a, b, x, y: H('c87060'))
    shadow(p, .88, .97, .16, .68)
    CL, CR = [H(c) for c in ('f6f4f2', 'e8e6ea', 'd2d0da')], [H(c) for c in ('bcb8cc', 'aca8c0', '9692b0')]
    a0, a1, b0, b1, T = .18, .88, .08, .36, 78                                                  # 뒤쪽 높은 무대탑
    con = lambda pal: (lambda u, v, n, h: pal[0] if v >= h - 2 else pal[2] if u % 15 == 0 or v % 13 == 0 else pal[1] if (u + v) & 1 and v < 60 else pal[0])
    p.wl(a0, a1, b1, 0, T, con(CL)); p.wr(a1, b1, b0, 0, T, con(CR)); p.top(a0, a1, b0, b1, T, lambda a, b, x, y: CL[0] if min(a - a0, a1 - a, b - b0, b1 - b) < .015 else H('b4b4c8') if (x + y) & 1 else H('a8a8c0'))
    x, y = p.G((a0 + a1) / 2, b1, T - 13); text(p, '예술의전당', x, y, 11, H('2c3c70'))
    A0, A1, B0, B1 = .05, .88, .40, .70                                                            # 앞쪽 기울어진 콘크리트 벽
    p.top(A0, A1, B0, B1, 38, lambda a, b, x, y: H('b8b8cc') if (x + y) & 1 else H('acacc4'))
    TE, BLU = H('28b8a0'), H('5868c8'); G = [H(c) for c in ('88ccec', '3c84b4', '1c4c7c', '143058')]
    def front(u, v, n, h):
        top = 48 - u * .16 if u < 25 else 38 + (u - 25) * .10 if u < 55 else 42 + (u - 55) * .28
        if v > top: return None
        if v > top - 2: return H('ffffff')
        for (c, lean, w0, w1) in ((14, -.10, 2.2, 5.5), (26, .10, 1, 2), (43, .0, 1.2, 2), (56, .04, 1, 2), (66, .12, 2.2, 5.0)):  # 위로 벌어지는 유리 틈
            d = u - c - lean * v; w = w0 + (w1 - w0) * v / 46
            if abs(d) < w: return G[3] if abs(d) > w - .8 and w > 2 else G[2] if v % 7 == 0 else (G[0] if (v // 7 + u) % 5 == 0 else G[1] if v > 20 else G[2])
        for (m, c, q) in ((-.42, 42, TE), (.30, 6, TE), (-.62, 66, TE), (.22, 20, BLU), (-.5, 46, TE)):
            if abs(v - (m * u + c)) < .75: return q
        return CL[2] if v % 12 == 0 and u % 3 else CL[1] if (u + v) & 1 and v < 22 else CL[0]
    p.wl(A0, A1, B1, 0, 52, front)
    p.wr(A1, B1, B0, 0, 49, lambda u, v, n, h: None if v > 48 - u * .3 else CR[0] if v > 46 - u * .3 else H('48509c') if abs(v - 26 - u * .35) < .8 else CR[2] if u % 14 == 0 or v % 12 == 0 else CR[0] if (u + v) & 1 else CR[1])
    # 현관: 유리문 + 넓은 처마
    p.wl(.33, .66, .75, 0, 14, lambda u, v, n, h: H('e8f0fc') if u % 5 == 0 or v == 9 else (H('ffe49c') if (u // 5) % 3 == 1 and v < 9 else G[1] if v > 9 else G[2])); p.wr(.66, .75, .70, 0, 14, lambda u, v, n, h: G[3])
    p.top(.29, .70, .70, .82, 17, lambda a, b, x, y: H('fcfcff') if (x + y) & 1 else H('f0f0f8')); p.wl(.29, .70, .82, 14, 17, lambda u, v, n, h: CL[2] if v else H('9494ac')); p.wr(.70, .82, .70, 14, 17, lambda u, v, n, h: CR[2])
    for a in (.31, .68):
        for dx in (0, 1): p.wl(a, a + .02, .81, 0, 14, lambda u, v, n, h: CL[0] if u == 0 else CR[0])
    # 소나무 화단
    x0, y0 = p.G(.20, .86)
    for dy in range(-7, 8):
        for dx in range(-15, 16):
            q = (dx / 15.5) ** 2 + (dy / 7.5) ** 2
            if q <= 1: p.px(x0 + dx, y0 + dy, H('f0ecf4') if q > .82 else H('b87848') if (dx + dy) & 1 else H('a86c40'))
    def pine(x, y, h):
        for v in range(h): p.px(x + (v // 7) % 2, y - v, H('a86440')); p.px(x + 1 + (v // 7) % 2, y - v, H('74402c'))
        for (dx, dy, r) in ((-4, -h + 5, 5), (5, -h + 2, 5), (0, -h - 2, 6)):
            for yy in range(-3, 4):
                for xx in range(-r, r + 1):
                    if (xx / r) ** 2 + (yy / 3.2) ** 2 <= 1 and not (yy > 1 and xx & 1): p.px(x + dx + xx, y + dy + yy, H('6cb048') if yy < -1 or yy < 0 and xx < 0 else H('3c8838') if yy < 1 else H('205c30'))
    pine(x0 - 6, y0 - 1, 22); pine(x0 + 6, y0 + 1, 24); pine(x0 - 1, y0 + 3, 19)
    for a, b in ((.72, .90), (.80, .90), (.88, .90)): tree(p, a, b, 5, 3)
    tree(p, .95, .30, 6, 4); tree(p, .95, .48, 6, 4); person(p, .44, .90, 'e84858'); person(p, .47, .91, '4878d0'); person(p, .60, .93, 'f0c040')
    return p.out()

# ------------------------------------------------------------------ 도서관(b42)
def library():
    p = P2(42); V = [H(c) for c in ('ece4d8', 'e0d6c8', 'd0c4b4')]
    p.top(0, 1, 0, 1, 0, lambda a, b, x, y: V[2] if int(a * 47) % 7 == 0 or int(b * 47) % 7 == 0 else V[int(noise(int(a * 47) // 7, int(b * 47) // 7, 4) * 1.9)])
    lawn(p, 0, .5, .90, 1, 1); lawn(p, .70, 1, .90, 1, 2); lawn(p, .92, 1, 0, .8, 3); shadow(p, .86, .95, .14, .68)
    WL, WR = [H(c) for c in ('fffcf4', 'f2ece0', 'dcd4c8')], [H(c) for c in ('c4bcc4', 'b4aab8', '9c92a8')]; G = [H(c) for c in ('b0e0f4', '64a8d0', '30648c', '1c3c60')]; WD = [H(c) for c in ('d89858', 'b87840', '8c5830')]
    a0, a1, b0, b1 = .08, .86, .10, .66
    BK = ('e05848', 'f0b840', '4890d0', '58a868', 'b878c0', 'f08848')
    def low(L):                                                                                    # 1층: 불 켜진 유리 너머 책장
        def f(u, v, n, h):
            if v < 2: return H('9c94a4') if L else H('746c84')
            if u % 12 == 0 or v >= h - 2: return WL[1] if L else WR[1]
            if u % 12 in (1, 11): return G[2]
            r = (v - 2) % 5; c = H('fff0b8') if r > 2 else H(BK[int(noise(u, v // 5, 3) * 5.9)]) if r else WD[2]
            return c if L else mul(c, .72)
        return f
    p.wl(a0, a1, b1, 0, 18, low(True)); p.wr(a1, b1, b0, 0, 18, low(False))
    def up(L):                                                                                     # 2·3층: 나무 루버 + 큰 창
        def f(u, v, n, h):
            W = WL if L else WR
            if v < 2 or v >= h - 3: return W[0] if v else W[2]
            if L and 6 <= u < 34 or not L and 5 <= u < 24:
                k = u % 4; return mul(WD[0 if k == 0 else 1 if k < 3 else 2], 1 if L else .72)
            e = (u - 36) % 13 if L else (u - 26) % 12
            if (u >= 36 if L else u >= 26) and 5 <= v < h - 6 and e < 10:
                if e in (0, 9) or v in (5, h - 7): return W[2]
                g = G[0] if (e + v) % 11 < 3 else G[1] if v > h // 2 else G[2]; return g if L else mul(g, .75)
            return W[1] if (u + v) & 1 and v < 8 else W[0]
        return f
    A0, A1, B1 = .05, .89, .70                                                                      # 위층은 앞으로 조금 내민다
    p.wl(A0, A1, B1, 18, 46, up(True)); p.wr(A1, B1, .08, 18, 46, up(False))
    for u in range(int(94 * (A1 - A0))):                                                            # 내민 층 아래 그늘
        x, y = p.G(A0, B1); X, Y = x + u, y + u // 2 - 17
        for k in range(2): p.px(X, Y + k - 1, mul(WL[2], .7))
    p.top(A0, A1, .08, B1, 46, lambda a, b, x, y: WL[0] if min(a - A0, A1 - a, b - .08, B1 - b) < .014 else H('c8c4cc') if (x + y) & 1 else H('bcb8c4'))
    LG = [H(c) for c in ('8ccc3c', '6cae28')]; p.top(.12, .40, .16, .60, 46, lambda a, b, x, y: LG[(x // 2 + y) & 1])                 # 옥상 정원과 천창
    p.top(.50, .82, .16, .36, 46, lambda a, b, x, y: G[0] if int(a * 47) % 4 and int(b * 47) % 4 else WL[0])
    o = p.yc; p.yc = o - 23; tree(p, .18, .24, 6, 3); tree(p, .30, .22, 5, 3); tree(p, .20, .48, 5, 3); person(p, .32, .46, 'e84858'); p.yc = o
    x, y = p.G(.50, B1, 49); sign(p, '익산도서관', x, y, 34, 8, 12, H('1c4c74'), H('ffffff'), H('ffffff'))
    # 입구 + 펼친 책 조형물
    p.wl(.56, .72, .67, 0, 15, lambda u, v, n, h: WL[0] if u in (0, n - 1, n // 2) or v == h - 1 else G[0] if v > 9 else H('ffe49c'))
    p.top(.52, .76, .66, .76, 16, lambda a, b, x, y: WD[0]); p.wl(.52, .76, .76, 14, 16, lambda u, v, n, h: WD[1]); p.wr(.76, .76, .70, 14, 16, lambda u, v, n, h: WD[2])
    x, y = p.G(.30, .86)
    for dx in range(-13, 14):
        top = -8 - int(4 * np.sin(np.pi * min(abs(dx), 12) / 13)); 
        for v in range(top, 1):
            c = H('e05848') if v > -2 else H('fffdf0') if dx < 0 else H('e4dccc')
            if v <= -2 and dx and (v - top) % 3 == 2 and 2 < abs(dx) < 11: c = H('8c98b0')
            if dx == 0: c = H('b8a890')
            p.px(x + dx, y + v - abs(dx) // 4, c)
    for a in (.06, .14, .42): tree(p, a, .95, 6, 4)
    tree(p, .80, .95, 6, 4); tree(p, .96, .20, 6, 4); tree(p, .96, .42, 6, 4); person(p, .60, .84, '4878d0'); person(p, .64, .88, 'f0c040'); person(p, .52, .92, 'e87898')
    return p.out()

# ------------------------------------------------------------------ 통합전수관(b43): 한옥 전수관 + 정자 마당
TM = [H(c) for c in ('b86c38', '8c4c2c', '643422')]; HW = [H(c) for c in ('fff8e8', 'f0e4cc', 'd8c8ac')]; HR = [H(c) for c in ('ccb4b0', 'b8a0a4', '9c8490')]
def hanok(L, cw=15):
    def f(u, v, n, h):
        W = HW if L else HR; t = TM if L else TM[1:] + [H('482418')]
        if v < 5: return (H('c4c0cc') if L else H('8c88a0')) if (u // 6 + v // 3) & 1 else (H('b0acbc') if L else H('7c7890'))
        c = u % cw
        if c < 2 or v >= h - 3 or v in (5, 6): return t[0 if c == 0 else 1]
        if 9 <= v < h - 6 and 3 <= c < cw - 1:
            if c in (3, cw - 2) or v in (9, h - 7) or c == cw // 2 + 1: return t[1]
            if v % 4 == 0 or c % 3 == 0: return t[0] if L else t[1]
            return H('fff4d0') if L else H('d4bca4')
        return W[1] if (u + v) & 1 else W[0]
    return f
def eave(p, P, Q, L, n=3):
    """처마 밑 단청 서까래"""
    x0, y0 = p.G(*P); x1, y1 = p.G(*Q); m = abs(x1 - x0)
    for u in range(m + 1):
        x = x0 + (u if x1 > x0 else -u); y = round(y0 + (y1 - y0) * u / m)
        for v, c in enumerate((GI_L[3], H('3c9c7c') if u % 4 < 2 else H('d85c40'), TM[2])[:n]): p.px(x, y + 1 + v, c if L else mul(c, .72))
def jeonsu():
    p = P2(43); V = [H(c) for c in ('f0e0bc', 'e6d4ac', 'd8c498')]
    p.top(0, 1, 0, 1, 0, lambda a, b, x, y: V[int(noise(x // 2, y, 7) * 2.6)]); lawn(p, 0, .07, 0, 1, 1); lawn(p, 0, 1, 0, .06, 2); lawn(p, 0, 1, .95, 1, 3); lawn(p, .95, 1, 0, 1, 4)
    p.wl(.02, .98, .04, 0, 9, lambda u, v, n, h: H('d8b48c') if (u // 5 + v // 3) & 1 else H('c8a078')); p.top(.01, .99, .01, .06, 11, lambda a, b, x, y: GI_L[1] if x % 4 < 2 else GI_L[3])
    shadow(p, .90, .97, .14, .52); a0, a1, b0, b1 = .08, .88, .14, .52
    p.top(a0 - .03, a1 + .03, b0, b1 + .05, 5, lambda a, b, x, y: H('dcd8e4')); p.wl(a0 - .03, a1 + .03, b1 + .05, 0, 5, lambda u, v, n, h: H('b8b4c4') if u % 10 and v % 3 else H('9c98ac')); p.wr(a1 + .03, b1 + .05, b0, 0, 5, lambda u, v, n, h: H('8c88a0'))
    p.wl(a0, a1, b1, 5, 36, hanok(True)); p.wr(a1, b1, b0, 5, 36, hanok(False))
    e = .055; hip(p, a0 - e, a1 + e, b0 - e, b1 + e, 37, 66, .13, giwa(GI_L), giwa(GI_R)); eave(p, (a0 - e, b1 + e, 37), (a1 + e, b1 + e, 37), 1); eave(p, (a1 + e, b1 + e, 37), (a1 + e, b0 - e, 37), 0)
    x, y = p.G(.47, b1 + e, 41); sign(p, '통합전수관', x, y, 34, 8, 12, H('3c2418'), H('ffe8a8'), H('d8a048'))
    for k in range(3): p.top(.40, .56, b1 + .05, b1 + .11 - .02 * k, 2 * k, lambda a, b, x, y: H('ccc8d8'))
    # 앞마당 정자(소리 마루)
    a0, a1, b0, b1 = .62, .88, .66, .90; shadow(p, a1, .95, b0 + .02, b1 + .02)
    p.wl(a0, a1, b1, 0, 7, lambda u, v, n, h: TM[0] if v > 4 else TM[1] if v > 3 else H('c4c0cc') if u % 9 < 3 else H('6c5c60')); p.wr(a1, b1, b0, 0, 7, lambda u, v, n, h: TM[1] if v > 4 else TM[2] if v > 3 else H('8c88a0') if u % 9 < 3 else H('4c4050'))
    p.top(a0, a1, b0, b1, 7, lambda a, b, x, y: H('e0a868') if int(b * 60) % 3 else H('c88c50'))
    def post(a, b):
        x, y = p.G(a, b, 7)
        for v in range(20): p.px(x, y - v, TM[0]); p.px(x + 1, y - v, TM[2])
    post(a0 + .01, b0 + .02); post(a1 - .02, b0 + .02)
    x, y = p.G(.75, .77, 7)                                                                        # 소리꾼과 고수
    for v, c, w in ((0, 'e84878', 3), (1, 'e84878', 3), (2, 'e84878', 3), (3, 'e84878', 2), (4, 'f8f0a0', 2), (5, 'f8f0a0', 2), (6, 'f8f0a0', 1), (7, 'f8c8a0', 1), (8, 'f8c8a0', 1), (9, '282028', 1)):
        for u in range(-w, w + 1): p.px(x - 4 + u, y - v, H(c))
    for v in range(6):
        for u in range(-3, 4): p.px(x + 6 + u, y + 2 - v, H('fff0d0') if u in (-3, 3) else H('c84030') if v % 3 else H('3868b0'))
    for v, c in ((4, 'f8f8ff'), (5, 'f8f8ff'), (6, 'f8f8ff'), (7, 'f8c8a0'), (8, 'f8c8a0'), (9, '181820')):
        for u in (0, 1, 2): p.px(x + 9 + u, y - v + 1, H(c))
    post(a0 + .01, b1 - .02); post(a1 - .02, b1 - .02)
    e = .05; hip(p, a0 - e, a1 + e, b0 - e, b1 + e, 27, 45, .155, giwa(GI_L), giwa(GI_R), w=5); eave(p, (a0 - e, b1 + e, 27), (a1 + e, b1 + e, 27), 1); eave(p, (a1 + e, b1 + e, 27), (a1 + e, b0 - e, 27), 0)
    p.top(.14, .46, .72, .88, 0, lambda a, b, x, y: H('d8c070') if (x // 3) & 1 else H('ccb060'))                 # 멍석 + 풍물패
    for i, c in enumerate(('e84848', '3878d0', 'f0c030', '48a860')): person(p, .19 + .075 * i, .80, c, 'f8f8f8')
    tree(p, .04, .62, 8, 6); tree(p, .05, .92, 7, 5); tree(p, .52, .96, 6, 4); tree(p, .96, .58, 6, 5)
    return p.out()

# ------------------------------------------------------------------ 성당(b13): 나바위성당
BL, BR = [H(c) for c in ('d87860', 'c46450', 'a84c40', 'ecb49c')], [H(c) for c in ('a85448', '94443e', '783436', 'bc8078')]; TL, TR = [H(c) for c in ('dcc8a4', 'c8b08c', 'a89070')], [H(c) for c in ('a89080', '907868', '746054')]
def brick(pal, u, v): return pal[3] if v % 3 == 0 and (u + v) % 4 == 0 else pal[2] if v % 3 == 0 else pal[1] if (u + (v // 3) * 2) % 5 == 0 else pal[0]
def church():
    p = P2(13); lawn(p, 0, 1, 0, 1, 6); [tree(p, a, b, r, 6) for a, b, r in ((.06, .18, 9), (.18, .07, 9), (.05, .36, 7), (.36, .06, 8), (.05, .54, 7), (.58, .07, 7))]; V = [H(c) for c in ('ecdcc0', 'e0ceb0', 'd0bc9c')]
    p.top(0, 1, .74, .84, 0, lambda a, b, x, y: V[int(noise(x // 2, y, 5) * 2.6)]); p.top(.90, 1, .0, 1, 0, lambda a, b, x, y: V[int(noise(x // 2, y, 6) * 2.6)])
    a0, a1, b0, b1 = .12, .70, .27, .60; shadow(p, .83, .92, .37, .58)
    def wall(L):
        def f(u, v, n, h):
            pal = BL if L else BR
            if v < 3: return H('b8b0b0') if L else H('847c8c')
            c = u % 11
            if c < 2: return (H('8c4030') if c else H('b05840')) if L else H('5c2c2c')                    # 붉은 나무 기둥
            if 5 <= v < 15 and 3 <= c < 10:
                if c in (3, 9) or v in (5, 14): return H('fff4e4') if L else H('b8a4a8')
                return H('fff4e4') if c == 6 or v == 10 else (H('58809c') if v < 10 else H('88b8cc'))
            return brick(pal, u, v)
        return f
    p.wl(a0, a1, b1, 0, 19, wall(True)); p.wr(a1, b1, b0, 0, 19, wall(False))
    e = .04; m = (b0 + b1) / 2; q = .10                                                           # 아래 처마 → 팔각 채광창 띠 → 윗지붕
    surf(p, (a0 - e, b1 + e, 19), (a1, b1 + e, 19), (a1, m + q, 27), (a0 + .03, m + q, 27), giwa(GI_L)); eave(p, (a0 - e, b1 + e, 19), (a1, b1 + e, 19), 1)
    def clere(u, v, n, h):
        c = u % 7
        return H('b05840') if v in (0, h - 1) else H('f8ecd4') if c in (0, 6) else H('8c4030') if (c in (1, 5) and v in (1, h - 2)) else H('88c0d8') if (c + v) & 1 else H('5088ac')
    p.wl(a0 + .02, a1, m + q, 27, 37, clere)
    hip(p, a0 - .01, a1, m - q - .04, m + q + .045, 37, 55, .0, giwa(GI_L), giwa(GI_R), gable=lambda u, v, n, h: brick(BR, u, v)); eave(p, (a0 - .01, m + q + .045, 37), (a1, m + q + .045, 37), 1, 2)
    x, y = p.G(a0 + .02, m, 57)
    for v in range(8): p.px(x, y - v, H('e8e8f4'))
    for u in (-2, -1, 1, 2): p.px(x + u, y - 5, H('e8e8f4'))
    # 종탑(오른쪽 앞): 벽돌 + 화강암 모서리, 첨탑
    a0, a1, b0, b1, T = .67, .83, .355, .555, 62
    def tw(L):
        def f(u, v, n, h):
            pal, t = (BL, TL) if L else (BR, TR); e = min(u, n - 1 - u); k = u - n // 2
            if v < 4: return t[1] if v else t[2]
            if v in (18, 19, 38, 39) or v >= h - 3: return t[0] if v in (19, 39) or v == h - 1 else t[2]
            if e < 2: return t[0] if (v // 4) & 1 else t[1]
            if v < 18:                                                                              # 아치 출입구
                r = (k / 5) ** 2 + (max(0, v - 10) / 5.5) ** 2
                if r <= .62: return H('3c2028') if k == 0 or not L else H('6c3c2c') if v % 6 else H('4c2820')
                if r <= 1: return t[0]
            elif 40 <= v:                                                             # 종루 살창 두 개
                for c in (-3, 3):
                    r = ((k - c) / 2.5) ** 2 + (max(0, v - 52) / 4) ** 2
                    if v > 42 and r <= .5: return H('2c2434') if v % 3 else t[2]
                    if v > 41 and r <= 1.1: return t[0]
            return brick(pal, u, v)
        return f
    p.wl(a0, a1, b1, 0, T, tw(True)); p.wr(a1, b1, b0, 0, T, tw(False))
    x, y = p.G((a0 + a1) / 2, b1, 29); disc(p, x, y, 6, .5); x, y = p.G(a1, (b0 + b1) / 2, 29); disc(p, x, y, 6, -.5, .84)
    e = .022; p.wl(a0 - e, a1 + e, b1 + e, T - 1, T + 3, lambda u, v, n, h: TL[0] if v > 1 else TL[1] if u % 3 else TL[2]); p.wr(a1 + e, b1 + e, b0 - e, T - 1, T + 3, lambda u, v, n, h: TR[0] if v > 1 else TR[1] if u % 3 else TR[2])
    SL, SR = [H(c) for c in ('a89484', '94806f', '7c685c')], [H(c) for c in ('706068', '5c4e58', '483c48')]; ap = ((a0 + a1) / 2, (b0 + b1) / 2, T + 37); z = T + 3
    sp = lambda pal: (lambda u, v, n, h: pal[2] if v % 5 == 0 else pal[1] if (u + v // 5) % 4 == 0 else pal[0])
    surf(p, (a0 - e, b0 - e, z), (a1 + e, b0 - e, z), ap, ap, sp(SL)); surf(p, (a0 - e, b1 + e, z), (a1 + e, b1 + e, z), ap, ap, sp(SL)); surf(p, (a1 + e, b1 + e, z), (a1 + e, b0 - e, z), ap, ap, sp(SR)); ln(p, (a1 + e, b1 + e, z), ap, H('d0c0b0'), SL[1], 1)
    x, y = p.G(*ap)
    for v in range(9): p.px(x, y - v, H('f8f0e0')); p.px(x + 1, y - v, H('a89c98'))
    for u in range(-2, 4): p.px(x + u, y - 6, H('f8f0e0'))
    x, y = p.G(.40, .885)                                                                       # 흰 성모상
    for v in range(15):
        w = 3 if v < 4 else 2 if v < 12 else 1
        for u in range(-w, w + 1): p.px(x + u, y - v, (H('d8d0c8') if v < 4 else H('ffffff')) if u < 1 else H('b4b0c0'))
    for a, b, c in ((.60, .79, 'e84858'), (.64, .80, '4878d0'), (.94, .50, 'f0c040')): person(p, a, b, c)
    for a, b, r in ((.07, .92, 7), (.20, .93, 6), (.56, .93, 7), (.72, .93, 6), (.96, .14, 7), (.86, .20, 6)): tree(p, a, b, r, 5)
    return p.out()

# ------------------------------------------------------------------ 춘포역(b21)
def chunpo():
    p = P2(21); lawn(p, 0, 1, 0, .85, 2); GV = [H(c) for c in ('b8a898', '9c8c84', '7c7074', 'd4c8b8')]
    p.top(0, 1, .80, 1, 0, lambda a, b, x, y: GV[int(noise(x, y, 3) * 3.9)])
    for a in np.arange(.01, .99, .045): p.top(a, a + .018, .83, .97, 0, lambda a_, b, x, y: H('8c5838') if (x + y) % 3 else H('70442c'))
    for b in (.865, .935): p.top(0, 1, b, b + .012, 1, lambda a_, b_, x, y: H('e8ecf8')); p.wl(0, 1, b + .012, 0, 1, lambda u, v, n, h: H('686c88'))
    p.top(.04, .96, .20, .79, 3, lambda a, b, x, y: H('dccfb8') if (int(a * 40) + int(b * 40)) & 1 else H('d0c2a8')); p.wl(.04, .96, .79, 0, 3, lambda u, v, n, h: H('a8988c') if u % 8 else H('847870')); p.wr(.96, .79, .20, 0, 3, lambda u, v, n, h: H('847880'))
    CR_, CD = [H(c) for c in ('fff4c4', 'f4e4a8', 'e0cc8c')], [H(c) for c in ('d0b48c', 'c0a480', 'a88c74')]; MT, MD = [H(c) for c in ('5cd8b8', '44c0a0')], [H(c) for c in ('349880', '2c8470')]
    a0, a1, b0, b1, T = .10, .86, .24, .58, 32
    def win(u, v, L, w=9, z0=9, z1=23):
        if u in (0, w - 1) or v in (z0, z1 - 1) or u == w // 2 or v == (z0 + z1) // 2: return H('2c84b4') if L else H('1c5c88')
        return H('c0ecf8') if (u + v) % 7 < 3 else H('78b4d4') if L else H('5888ac')
    def wall(L):
        def f(u, v, n, h):
            for s in ((6, 22, 60) if L else (5, 18)):
                if s <= u < s + 9 and 9 <= v < 23: return win(u - s, v, L)
            if L and 34 <= u < 42 and v < 21: return H('1c6890') if u in (34, 41, 38) or v == 20 else H('2c90c4') if v < 11 else H('a8dcf0')
            if v < 10: return (MT if L else MD)[1 if (u % 9 == 0 or v < 2) else 0]
            if v == 10: return H('2c9880') if L else H('207060')
            return (CR_ if L else CD)[1 if noise(u, v, 2) > .72 else 0]
        return f
    tree(p, .05, .12, 8, 6); tree(p, .16, .06, 7, 5); tree(p, .95, .10, 7, 5)
    p.wl(a0, a1, b1, 3, T, wall(True)); p.wr(a1, b1, b0, 3, T, wall(False))
    SL, SD = [H(c) for c in ('78b8b0', '58989c', '3c7480', 'c0e8dc')], [H(c) for c in ('487c84', '386470', '284c5c', '80b0ac')]
    def slate(pal):                                                                                # 가로 슬레이트 단 + 드문드문 밝은 장
        def f(u, v, n, m):
            r = v // 4
            if v % 4 == 0: return pal[2]
            c = (u + (r % 2) * 4) // 8
            return pal[3] if noise(c, r, 9) > .84 else pal[1] if noise(c, r, 5) > .5 else pal[0]
        return f
    trim = H('48c4a4'); e = .045
    hip(p, a0 - e, a1 + e, b0 - e, b1 + e, T, T + 26, 0, slate(SL), slate(SD), H('a0f0d8'), H('2c9880'), gable=lambda u, v, n, h: CD[1 if noise(u, v, 4) > .7 else 0] if v > 2 else H('2c8470'), w=3)
    ln(p, (a0 - e, b1 + e, T), (a1 + e, b1 + e, T), trim, H('2c8470'), 2)
    # 승강장 쪽 달개지붕 + 민트 기둥
    surf(p, (a0 - e, b1 + .17, 20), (.52, b1 + .17, 20), (.52, b1, 27), (a0 - e, b1, 27), slate(SL)); ln(p, (a0 - e, b1 + .17, 19), (.52, b1 + .17, 19), H('fff4d8'), trim, 2)
    for a in (.07, .21, .35, .50):
        x, y = p.G(a, b1 + .15, 3)
        for v in range(15): p.px(x, y - v, H('88f0d4')); p.px(x + 1, y - v, H('34a088'))
    # 가운데 박공 현관
    c0, c1, cb = .54, .76, b1 + .10; mid = (c0 + c1) / 2; x0, y0 = p.G(c0, cb); n = p.G(c1, cb)[0] - x0
    p.wr(c1, cb, b1 - .02, 3, T + 1, wall(False))
    surf(p, (c1 + .025, cb + .02, T + 1), (c1 + .025, b1 - .14, T + 1), (mid, b1 - .20, T + 17), (mid, cb + .02, T + 17), slate(SD))
    for u in range(n):
        for v in range(3, T + 18 - int(abs(u - n / 2) * 1.5)):
            w = v - 3; k = u - n // 2
            if 7 <= abs(k) + 6 and w < 8: c = MT[0 if w > 1 else 1]
            elif w == 8: c = H('2c9880')
            elif 11 <= w < 25 and -7 <= k <= 6 : c = H('2c84b4') if k in (-7, -1, 0, 6) or w in (11, 24, 18) else H('c0ecf8') if (k + w) % 7 < 3 else H('78b4d4')
            else: c = CR_[1 if noise(u, v, 8) > .72 else 0]
            p.px(x0 + u, y0 + u // 2 - v, c)
    surf(p, (c0 - .025, cb + .02, T + 1), (c0 - .025, cb + .015, T + 1), (mid, cb + .015, T + 17), (mid, cb + .02, T + 17), lambda u, v, n, h: trim)
    for (P, Q) in (((c0 - .03, cb + .02, T), (mid, cb + .02, T + 17)), ((c1 + .03, cb + .02, T), (mid, cb + .02, T + 17))): ln(p, P, Q, H('b8fce8'), trim, 4)
    x, y = p.G(mid, cb, T + 6)                                                                    # 박공의 둥근 등
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            if dx * dx + dy * dy <= 10: p.px(x + dx, y + dy + dx // 2, H('b06838') if dx * dx + dy * dy > 5 else H('fff0a0'))
    x, y = p.G(.24, .77, 3)                                                                       # 승강장 역 이름판(정면을 보게 세워 글자가 또렷하다)
    for q in (-12, 11):
        for v in range(24): p.px(x + q, y - v, H('f4f4fc')); p.px(x + q + 1, y - v, H('8c90a8'))
    sign(p, '춘포', x, y - 18, 16, 8, 13, H('fffef4'), H('1c4870'), H('2c90a8'), 0)
    x, y = p.G(.90, .72, 3)                                                                       # 역 이름판과 우체통
    for v in range(10): p.px(x, y - v, H('d83c38')); p.px(x + 1, y - v, H('d83c38')); p.px(x + 2, y - v, H('a02830'))
    for u in range(-1, 4): p.px(x + u, y - 10, H('f06858')); p.px(x + u, y - 6, H('fff0e0')) if u in (0, 1) else None
    person(p, .42, .74, 'e84858'); person(p, .60, .75, '4878d0'); tree(p, .97, .74, 5, 4)
    return p.out()

# ------------------------------------------------------------------ 공공승마장(b9)
def rider(p, x0, y0, ph, C, coat, face=1):
    """옆모습 말과 기수. ph 0/1: 걷는 두 동작, face -1: 왼쪽을 본다"""
    Z = 4; w, h = 46, 46; im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c0, c1, c2, mn = [H(c) + (255,) for c in C]
    def leg(x, y, k, c, hoof=(48, 36, 40, 255)):
        x1, y1 = x + k[0], y + 7; x2 = x1 + k[1]; d.line([(x, y), (x1, y1)], fill=c, width=3); d.line([(x1, y1), (x2, y1 + 6 - k[2])], fill=c, width=2); d.rectangle([x2 - 1, y1 + 6 - k[2], x2 + 1, y1 + 7 - k[2]], fill=hoof)
    F = (((3, -1, 0), (-2, -1, 0), (-2, -1, 0), (2, 1, 0)), ((-1, -2, 1), (3, 0, 1), (2, -1, 0), (-2, -2, 1)))[ph]; b = ph
    leg(30, 29 - b, F[1], c2); leg(14, 29 - b, F[3], c2)                                              # 뒤쪽 다리
    d.polygon([(8, 19 - b), (4, 22 - b), (2, 30 - b), (4, 34 - b), (6, 28 - b), (9, 24 - b)], fill=mn)                # 꼬리
    d.ellipse([7, 17 - b, 21, 31 - b], fill=c1); d.ellipse([22, 17 - b, 34, 31 - b], fill=c1); d.rectangle([13, 18 - b, 29, 30 - b], fill=c1); d.polygon([(26, 19 - b), (33, 6 - b), (38, 9 - b), (34, 25 - b)], fill=c1)
    d.polygon([(33, 5 - b), (38, 5 - b), (44, 12 - b), (42, 15 - b), (39, 14 - b), (34, 12 - b)], fill=c1); d.polygon([(34, 6 - b), (35, 2 - b), (37, 5 - b)], fill=c1)
    d.line([(10, 18 - b), (27, 18 - b)], fill=c0); d.line([(9, 19 - b), (13, 19 - b)], fill=c0); d.line([(35, 6 - b), (41, 11 - b)], fill=c0); d.line([(35, 12 - b), (34, 20 - b)], fill=c0)
    d.line([(11, 30 - b), (30, 30 - b)], fill=c2); d.line([(12, 29 - b), (29, 29 - b)], fill=c2); d.point([(42, 13 - b), (39, 8 - b)], fill=(24, 16, 24, 255))
    d.line([(32, 4 - b), (26, 17 - b)], fill=mn, width=3); d.line([(33, 6 - b), (41, 12 - b)], fill=(70, 50, 60, 255)); d.line([(40, 12 - b), (27, 16 - b)], fill=(70, 50, 60, 255))
    leg(29, 29 - b, F[0], c1); leg(12, 29 - b, F[2], c1)
    d.rectangle([17, 17 - b, 25, 21 - b], fill=(248, 248, 255, 255)); d.rectangle([18, 15 - b, 24, 17 - b], fill=(110, 58, 40, 255))
    d.line([(21, 15 - b), (24, 21 - b)], fill=(252, 250, 255, 255), width=3); d.line([(24, 21 - b), (23, 28 - b)], fill=(36, 30, 44, 255), width=3); d.point([(25, 28 - b), (26, 28 - b)], fill=(36, 30, 44, 255))
    ct = H(coat); d.polygon([(18, 15 - b), (19, 6 - b), (24, 6 - b), (24, 15 - b)], fill=ct + (255,)); d.line([(24, 7 - b), (24, 14 - b)], fill=mul(ct, .72) + (255,)); d.line([(22, 8 - b), (27, 13 - b)], fill=mul(ct, 1.15) + (255,), width=2); d.point([(28, 14 - b)], fill=(248, 200, 160, 255))
    d.rectangle([20, 2 - b if b == 0 else 1, 24, 5 - b], fill=(248, 200, 160, 255)); d.rectangle([19, 0, 24, 2], fill=(40, 40, 60, 255)); d.point([(25, 2), (26, 2)], fill=(40, 40, 60, 255))
    A = np.asarray(im); A = A[:, ::-1] if face < 0 else A
    for dx in range(-16, 17):
        for dy in range(-3, 4):
            if (dx / 16.5) ** 2 + (dy / 3.4) ** 2 <= 1:
                X, Y = x0 + dx, y0 + dy
                if 0 <= X < 192 and 0 <= Y < p.A.shape[0] and p.A[Y, X, 3]: p.px(X, Y, mul(p.A[Y, X, :3], .74))
    for yy, xx in zip(*np.nonzero(A[..., 3])): p.px(x0 + xx - w // 2, y0 + yy - 43, [int(v) for v in A[yy, xx, :3]])
def horse(ph=0):
    p = P2(9); lawn(p, 0, 1, 0, 1, 5); SD = [H(c) for c in ('f4dca4', 'e8cc90', 'd8b87c')]
    p.top(.06, .96, .34, .96, 0, lambda a, b, x, y: SD[int(noise(x // 2, y, 4) * 2.7)])
    for i in range(26): x, y = p.G(.12 + .8 * noise(i, 3), .42 + .5 * noise(i, 8)); p.px(x, y, H('c09c64')); p.px(x + 1, y, H('c09c64'))
    # 실내마장(회색 지붕)과 마사
    a0, a1, b0, b1 = .30, .92, .05, .26; WL, WR = [H(c) for c in ('f4ece0', 'e4d8c8')], [H(c) for c in ('b8a8a8', 'a89898')]
    p.wl(a0, a1, b1, 0, 20, lambda u, v, n, h: H('9c7458') if u % 14 < 1 else (H('b88058') if (u % 14) % 3 else H('946040')) if v < 13 and (u // 14) == 2 else (H('a8dcf0') if (u + v) % 5 < 2 else H('6ca4c8')) if 9 <= v < 16 and 3 < u % 14 < 12 else WL[1 if v % 4 == 0 else 0])
    p.wr(a1, b1, b0, 0, 20, lambda u, v, n, h: H('7c5444') if v < 14 and 5 < u < 14 else WR[1 if v % 4 == 0 else 0])
    rf = lambda pal: (lambda u, v, n, m: pal[2] if u % 5 == 0 else pal[0] if u % 5 == 1 else pal[1])
    e = .03; hip(p, a0 - e, a1 + e, b0 - e, b1 + e, 20, 34, 0, rf([H(c) for c in ('a4b4cc', '8494b0', '64748f')]), rf(GI_R), H('d8e4f4'), H('54647c'), gable=lambda u, v, n, h: WR[1 if v % 4 == 0 else 0], w=2)
    tree(p, .07, .12, 9, 7); tree(p, .18, .08, 8, 6); tree(p, .05, .27, 7, 5); tree(p, .97, .07, 6, 5)
    WH, WD = H('ffffff'), H('b4b4cc')
    def fence(P, Q, n):
        x0, y0 = p.G(*P); x1, y1 = p.G(*Q); m = abs(x1 - x0)
        for u in range(m + 1):
            x = x0 + (u if x1 > x0 else -u); y = round(y0 + (y1 - y0) * u / m)
            for v in (4, 8): p.px(x, y - v, WH); p.px(x, y - v + 1, WD)
        for i in range(n + 1):
            x, y = round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n)
            for v in range(11): p.px(x, y - v, WH); p.px(x + 1, y - v, WD)
    fence((.06, .34), (.96, .34), 11); fence((.06, .34), (.06, .96), 8)
    def jump(a, b, c):                                                                              # 장애물
        x, y = p.G(a, b)
        for q in (0, 15):
            for v in range(14): p.px(x + q, y + q // 2 - v, WH if v % 4 else H(c)); p.px(x + q + 1, y + q // 2 - v, WD)
        for z in (5, 9):
            for u in range(2, 15): p.px(x + u, y + u // 2 - z, H(c) if (u // 3) & 1 else WH); p.px(x + u, y + u // 2 - z + 1, mul(H(c), .7) if (u // 3) & 1 else WD)
    jump(.44, .40, '3878d0'); jump(.12, .50, 'e84848')
    x, y = p.G(.82, .50); rider(p, x, y, 0, ('ffffff', 'e4e0ec', 'a8a4bc', 'c8c0d4'), '3868c0', 1)
    x, y = p.G(.545, .70); rider(p, x + ph * 2, y, ph, ('d89058', 'a86038', '6c3824', '2c1c20'), 'd83038', 1)
    # 게임이 바꿔 그리는 칸은 (50,52)~(114,122) 뿐이라 갈색 말만 그 안에서 걷는다
    jump(.80, .84, 'f0b030'); tree(p, .985, .30, 5, 4)
    fence((.96, .34), (.96, .96), 8); fence((.06, .96), (.96, .96), 11)
    return p.out()
