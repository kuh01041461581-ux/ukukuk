"""미륵사지 석탑(b2)과 익산야구장(b33)을 192폭 도트로 다시 그린 것. 석탑은 보수를 마친 서탑: 1·2층은 온전하고 3~6층은 오른쪽만 처마가 남고 왼쪽은 돌을 쌓아 받친 모습."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pixel_hd import P2, H, mul, noise, shadow, tree, lawn, text
from pixel_hd2 import surf, ln, person, sign

SL = [H(c) for c in ('eee8dc', 'd9d1c4', 'c3baae', 'a29a94', '7e7678', '585258')]; SR = [H(c) for c in ('b8b0b2', 'a29aa0', '8a828e', '6e6678', '544c60', '3c3648')]; OL, OR = [H(c) for c in ('d6be98', 'c4a982')], [H(c) for c in ('a48c78', '8e7868')]
def ashlar(L, sd, cw=11, ch=6, base=0):
    """돌쌓기: 줄마다 이음매가 어긋나고 옛 돌(누런 것)과 새 돌(흰 것)이 섞인다"""
    P, O = (SL, OL) if L else (SR, OR)
    def f(u, v, n, h):
        r = v // ch; k = u + int(noise(r, sd) * cw); c = k // cw
        if v % ch == 0 or k % cw == 0: return P[3]
        if v % ch == ch - 1 or k % cw == 1: return P[max(0, base)]
        q = noise(c, r, sd); old = q > .68
        if old: return O[(u + v) & 1 if q > .84 else 0]
        return P[base + 1 + (q < .28) - (1 if (u + v) & 1 and q > .5 else 0) * (base + 1 > 0)]
    return f
def mireuk(K=.64):
    """보수를 마친 서탑(실제 높이 14.5m)과 넓은 절터. K: 탑 크기"""
    p = P2(2); lawn(p, 0, 1, 0, 1, 4); SD = [H(c) for c in ('f0e0bc', 'e4d2a8', 'd6c292')]
    sd = lambda a, b, x, y: SD[int(noise(x // 2, y, 5) * 2.8)]
    p.top(.44, .56, .60, 1, 0, sd); p.top(.60, 1, .44, .56, 0, sd); p.top(.84, .90, 0, 1, 0, sd); p.top(0, 1, .84, .90, 0, sd)
    def base(a0, a1, b0, b1, na, nb, z=4):                                                      # 금당 터: 돌 기단과 주춧돌
        p.top(a0, a1, b0, b1, z, lambda a, b, x, y: SL[0] if min(a - a0, a1 - a, b - b0, b1 - b) < .014 else SD[int(noise(x // 2, y, 8) * 1.9)] if noise(x // 3, y // 2, 3) > .25 else H('a4cc58'))
        p.wl(a0, a1, b1, 0, z, lambda u, v, n, h: SL[3] if u % 9 == 0 or v == 0 else SL[1]); p.wr(a1, b1, b0, 0, z, lambda u, v, n, h: SR[3] if u % 9 == 0 or v == 0 else SR[1])
        for i in range(na):
            for j in range(nb):
                x, y = p.G(a0 + (a1 - a0) * (i + .5) / na, b0 + (b1 - b0) * (j + .5) / nb, z)
                for dx in range(-2, 3): p.px(x + dx, y - 1, SL[0]); p.px(x + dx, y, SL[2] if dx < 1 else SR[2])
    base(.26, .66, .03, .11, 6, 1); base(.03, .11, .26, .66, 1, 6)
    for a, b, r in ((.05, .17, 9), (.16, .05, 9), (.04, .05, 9), (.75, .05, 8), (.05, .76, 8), (.95, .06, 7), (.05, .95, 7)): tree(p, a, b, r, 6)
    c = .46; p.top(.13, .80, .13, .80, 0, sd); p.zoom(K, c, (.46, .46)); E = max(3, round(4 * K)); shadow(p, c, c + .50, c - .30, c + .36, .78)
    tp = lambda i, sd: (lambda a, b, x, y: SL[i + (noise(int(a * 94) // 9, int(b * 94) // 9, sd) > .6)] if int(a * 94) % 9 and int(b * 94) % 9 else SL[i + 2])
    def box(h, z0, z1, fl, fr, top=0, sd=1):
        p.top(c - h, c + h, c - h, c + h, z1, tp(top, sd)); p.wl(c - h, c + h, c + h, z0, z1, fl); p.wr(c + h, c + h, c - h, z0, z1, fr)
    def edge(L, i=0): P = SL if L else SR; return lambda u, v, n, h: P[i] if v == h - 1 else P[i + 2] if v == 0 or u % 23 == 0 else P[i + 1]
    # 두 단 기단 + 네 면 돌계단
    box(.41, 0, 5, ashlar(1, 3, 15, 5), ashlar(0, 4, 15, 5), 0, 2); box(.345, 5, 12, ashlar(1, 5, 13, 7), ashlar(0, 6, 13, 7), 0, 3)
    for k in range(6):
        d = .345 + .11 - k * .018; z = 2 * k
        p.top(c - .07, c + .07, c, c + d, z + 2, lambda a, b, x, y: SL[0]) if False else None
        p.wl(c - .07, c + .07, c + d, z, z + 2, lambda u, v, n, h: SL[3] if v == 0 else SL[1]); p.top(c - .07, c + .07, c + d - .018, c + d, z + 2, lambda a, b, x, y: SL[0])
        p.wr(c + d, c + .07, c - .07, z, z + 2, lambda u, v, n, h: SR[3] if v == 0 else SR[1]); p.top(c + d - .018, c + d, c - .07, c + .07, z + 2, lambda a, b, x, y: SL[1])
    def storey(h, z0, z1, wide):
        """기둥 네 개·가운데 문·양옆 판석. wide: 1층"""
        def f(L):
            P, O = (SL, OL) if L else (SR, OR); dk = (H('2c2834'), H('3c3644')) if L else (H('221e2c'), H('2c2838'))
            def g(u, v, n, h_):
                if v >= h_ - (5 if wide else 3): return P[2] if v == h_ - (5 if wide else 3) or u % 19 == 0 else P[0] if v == h_ - 1 else P[1]       # 창방
                if wide and v < 2: return P[2]
                t = u / n * 3; e = min(t % 1, 1 - t % 1) * n / 3 / min(1, p.k * 1.15); k = int(min(2, t))
                if e < 2.2 or u < 3 or u >= n - 3: return P[0] if (t % 1) < .5 and e > 1 or u < 2 else P[2] if e < .6 else P[1]             # 기둥(민흘림)
                if k == 1 and wide:
                    return P[1] if e < 3.4 else dk[0]
                if e < 4: return P[3]
                if not wide: return P[4] if (u + v) & 1 or L else P[5]
                return O[1] if noise(u // 5, v // 5, h_) > .55 else O[0] if (u + v) & 1 else P[2]
            return g
        p.wl(c - h, c + h, c + h, z0, z1, f(True)); p.wr(c + h, c + h, c - h, z0, z1, f(False))
    def corbel(h0, h1, z, n):
        for k in range(n):
            h = h0 + (h1 - h0) * (k + 1) / (n + 1.6); box(h, z + 2 * k, z + 2 * k + 2, lambda u, v, n_, h_: SL[2] if v else SL[4], lambda u, v, n_, h_: SR[2] if v else SR[4], 3)
        return z + 2 * n
    def roof(h, m, z, rise, sd):
        """얇고 넓은 지붕돌: 완만한 윗면 + 두꺼운 처마 끝이 모서리에서 들린다"""
        t = lambda L, i, s: (lambda u, v, n, q: (SL if L else SR)[i + 2] if (u + int(noise(v // 6, s) * 14)) % 14 == 0 or v % 6 == 5 else (OL if L else OR)[0] if noise(u // 14, v // 6, s) > .78 else (SL if L else SR)[i + ((u + v) & 1 and noise(u // 14, v // 6, s) < .4)])
        q = lambda x, y, zz: (c + x, c + y, zz); a = z + 3; b = z + 3 + rise
        surf(p, q(-h, -h, a), q(h, -h, a), q(m, -m, b), q(-m, -m, b), t(1, 1, sd)); surf(p, q(-h, h, a), q(-h, -h, a), q(-m, -m, b), q(-m, m, b), t(1, 0, sd + 1))
        surf(p, q(-h, h, a), q(h, h, a), q(m, m, b), q(-m, m, b), t(1, 0, sd + 2)); surf(p, q(h, h, a), q(h, -h, a), q(m, -m, b), q(m, m, b), t(0, 0, sd + 3))
        for L in (1, 0):
            x0, y0 = p.G(c - h, c + h) if L else p.G(c + h, c + h); W = p.W(2 * h); P = SL if L else SR
            for u in range(W):
                e = min(u, W - 1 - u); up = 3 if e < 3 else 2 if e < 7 else 1 if e < 13 else 0; yb = y0 + (u // 2 if L else -(u // 2)) - int(round(z * p.k)) - up
                for k in range(E): p.px(x0 + u, yb - k, P[4] if k == 0 else P[0] if k == E - 1 else P[3] if (u + sd) % 17 == 0 else P[1])
        return b
    def shade(h, z, n):                                                                          # 처마 밑 그늘
        for L in (1, 0):
            x0, y0 = p.G(c - h, c + h) if L else p.G(c + h, c + h)
            for u in range(p.W(2 * h)):
                for k in range(max(1, round(n * p.k))):
                    X, Y = x0 + u, y0 + (u // 2 if L else -(u // 2)) - (int(round(z * p.k)) - 1 - k) - 1; p.px(X, Y, mul(p.A[Y, X, :3], .62 + .38 * k / n))
    box(.265, 12, 15, edge(1), edge(0), 1); storey(.25, 15, 38, True); shade(.25, 38, 5); z = corbel(.25, .36, 38, 2); z = roof(.355, .245, z, 6, 11) - 1
    box(.225, z, z + 2, edge(1), edge(0), 1); storey(.215, z + 2, z + 12, False); shade(.215, z + 12, 3); z = corbel(.215, .32, z + 12, 2); z = roof(.315, .20, z, 6, 21) - 1
    # 3~6층: 오른쪽 면은 남은 처마, 왼쪽 앞은 계단처럼 물러나는 돌쌓기
    z3 = z; ZT = z3 + 52; hw = lambda zz: .195 - .085 * (zz - z3) / 52; cut = lambda zz: c + .195 - .235 * (zz - z3) / 52; lo = lambda zz: c - .19 + .10 * (zz - z3) / 52
    N = 10; ch = 52 / N
    for r in range(N):
        za, zb = int(z3 + r * ch), int(z3 + (r + 1) * ch); hi = c + hw(za); b1 = cut(za); b0 = c - hw(za); a = lo(za); i = 0
        while a < hi - .004:
            w = .055 + .05 * noise(i, r, 7); a2 = hi if hi - a - w < .035 else a + w; j = (noise(i, r, 9) - .5) * .028 * (a2 < hi); q = noise(i, r, 3); old = q > .72
            col = lambda u, v, n, h, old=old, q=q: SL[3] if v == 0 or u == n - 1 else SL[0] if v == h - 1 or u == 0 else OL[(u + v) & 1] if old else SL[1 + (q < .3)] if (u + v) & 1 else SL[1]
            p.top(a, a2, b0, b1 + j, zb, lambda x_, y_, x, y, q=q: SL[0] if q > .3 else SL[1]); p.wl(a, a2, b1 + j, za, zb, col)
            if a2 == hi: p.wr(hi, b1 + j, b0, za, zb, ashlar(0, 40 + r, 10, 5))
            a = a2; i += 1
        fl, k = divmod(r, 2.5)                                                                     # 층마다: 몸돌 → 받침 → 지붕돌
        if int((r + 1) / 2.5) > int(r / 2.5):
            o = .085 - .008 * fl; e1 = c + hw(zb) + o; bb = cut(zb) + .012; b_ = c - hw(zb) - .05
            for t in range(2): p.wr(c + hw(zb) + o * (.3 + .3 * t), bb - .012, b_ + .03, zb - 4 + 2 * t, zb - 2 + 2 * t, lambda u, v, n, h: SR[3] if v else SR[5]); p.wl(c + hw(zb) - .01, c + hw(zb) + o * (.3 + .3 * t), bb - .012, zb - 4 + 2 * t, zb - 2 + 2 * t, lambda u, v, n, h: SL[3])
            p.top(c + hw(zb) - .05, e1, b_, bb, zb + 3, lambda a_, b__, x, y: SL[0] if (x + y) & 1 or noise(x // 9, y // 4, 6) > .5 else SL[1])
            p.wl(c + hw(zb) - .05, e1, bb, zb, zb + 3, lambda u, v, n, h: SL[1] if v else SL[4])
            x0, y0 = p.G(e1, bb); W = p.W(bb - b_)
            for u in range(W):
                up = (0, 0, 1, 2)[int(3.99 * u / W)] if u > W - 14 else 1 if u < 3 else 0
                for v in range(E): p.px(x0 + u, y0 - u // 2 - int(round(zb * p.k)) - up - v, SR[5] if v == 0 else SL[1] if v == E - 1 else SR[1] if (u + 5) % 15 else SR[3])
    zz = ZT; p.wl(c - .03, c + .09, cut(zz) - .01, zz, zz + 4, ashlar(1, 71, 7, 4)); p.wr(c + .09, cut(zz) - .01, c - .10, zz, zz + 4, ashlar(0, 72, 9, 4)); p.top(c - .03, c + .09, c - .10, cut(zz) - .01, zz + 4, lambda a, b, x, y: SL[0])
    p.zoom()
    for a in (.20, .27):                                                                        # 당간지주
        x, y = p.G(a, .95)
        for v in range(13):
            for u in range(3): p.px(x + u, y - v + u // 2, SL[0] if u == 0 else SL[2] if u < 2 else SR[2])
    x, y = p.G(.62, .92)                                                                       # 안내판
    for v in range(7): p.px(x, y - v, H('7c5038')); p.px(x + 7, y + 3 - v, H('7c5038'))
    for u in range(-1, 10):
        for v in range(5): p.px(x + u, y - 7 - v + u // 2, H('a86c44') if v in (0, 4) or u in (-1, 9) else H('fff4dc') if v % 2 else H('d8c4a0'))
    for a, b, q in ((.30, .87, 'e84858'), (.34, .88, '4878d0'), (.87, .62, 'f0c040'), (.50, .84, 'e87898'), (.88, .30, '58a868')): person(p, a, b, q)
    for a, b, r in ((.95, .95, 7), (.95, .70, 6), (.95, .30, 7), (.80, .96, 6), (.38, .97, 5)): tree(p, a, b, r, 5)
    return p.out()

# ------------------------------------------------------------------ 익산야구장(b33)
def mini(p, a, b, c):
    x, y = p.G(a, b); p.px(x, y, H('404868')); p.px(x, y - 1, H(c)); p.px(x, y - 2, H(c)); p.px(x, y - 3, H('f8c8a0')); p.px(x, y - 4, H('202430')); p.px(x + 1, y - 1, mul(H(c), .8)); p.px(x + 1, y - 2, mul(H(c), .8))
def ballpark():
    p = P2(33); lawn(p, 0, 1, 0, 1, 7); hx, hy = .185, .185; R = .80; GR = [H(c) for c in ('6cc838', '54b02c', '409820')]; DT = [H(c) for c in ('e09858', 'd08848', 'c07c40')]
    dirt = lambda x, y: DT[int(noise(x // 2, y, 2) * 2.8)]
    def field(a, b, x, y):
        u, v = a - hx, b - hy; r = (u * u + v * v) ** .5
        if u < -.012 or v < -.012:                                                                 # 파울 지역
            if a < .115 or b < .115 or r > R + .02: return None
            if r < .062: return dirt(x, y)
            return GR[1] if (x // 2 + y) & 1 else GR[2]
        if r > R: return None
        if r > R - .04: return dirt(x, y)                                                          # 워닝 트랙
        if min(abs(u), abs(v)) < .0085: return H('ffffff')
        if r < .045: return dirt(x, y)
        m = ((u - .11) ** 2 + (v - .11) ** 2) ** .5
        if m < .022: return H('f0b070') if m < .013 else dirt(x, y)                                 # 마운드
        if .026 < u < .192 and .026 < v < .192 and not (u > .165 and v > .165): return GR[0] if int((a + b) * 26) & 1 else GR[1]
        if ((u - .11) ** 2 + (v - .11) ** 2) ** .5 < .185: return dirt(x, y)
        t = int(np.degrees(np.arctan2(v, u)) / 9); return (GR[0] if t & 1 else GR[1]) if (x + y) & 1 or noise(x // 3, y // 2, 8) < .85 else GR[1 if t & 1 else 2]
    p.top(0, 1, 0, 1, 0, field)
    for a, b in ((hx, hy), (hx + .205, hy), (hx + .205, hy + .205), (hx, hy + .205)):
        x, y = p.G(a, b)
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, -1), (0, 1), (2, 0), (-2, 0)): p.px(x + dx, y + dy, H('ffffff'))
    x, y = p.G(hx + .11, hy + .11); [p.px(x + d, y, H('ffffff')) for d in (-1, 0, 1)]
    # 관중석: 뒤쪽 두 변을 따라 다섯 단, 파란 의자와 관중
    BL, BD = [H(c) for c in ('4c8cf0', '2c68d0', '1c48a0')], [H(c) for c in ('3468c0', '2450a0', '183878')]; CR = ('f0f0f8', 'e84040', 'f0c838', '383848', 'f8f8ff', '58b868')
    def seat(L, k):
        P = BL if L else BD
        def f(u, v, n, h):
            if u % 24 < 2: return H('d8dcec') if L else H('a0a4bc')                                    # 통로 계단
            q = noise(u // 4, k, 3 if L else 5)
            if v == 0: return P[2]
            if q > .46 and u % 4 in (1, 2): return H('f8c8a0') if v == h - 1 else mul(H(CR[int(q * 97) % 6]), 1 if L else .8)
            return P[0] if u % 4 == 0 else P[1]
        return f
    WHT, GRY = H('f8f8ff'), H('c8ccdc'); ST0 = .118; n = 4
    # 본부석 건물과 흰 지붕이 뒤에 선다
    lim = .90
    p.wl(.0, .62, .03, 0, 22, lambda u, v, n_, h: H('2c4c78') if 15 <= v < 19 and u % 8 > 1 else GRY if v % 6 == 0 else H('e4e6f0')); p.wr(.03, .62, .0, 0, 22, lambda u, v, n_, h: H('20385c') if 15 <= v < 19 and u % 8 > 1 else H('9498b0') if v % 6 == 0 else H('b0b4c8'))
    for k in range(n - 1, -1, -1):
        d = ST0 - .022 * k; z = 3 + 3 * k; b0 = .03
        p.top(b0, lim, b0, d, z + 0, lambda a, b, x, y: H('b8bcd0')); p.top(b0, d, b0, lim, z, lambda a, b, x, y: H('b8bcd0'))
    for k in range(n - 1, -1, -1):
        d = ST0 - .022 * k; z = 3 + 3 * k
        p.wl(d, lim, d, z, z + 3, seat(True, k)); p.wr(d, lim, d, z, z + 3, seat(False, k))
        p.top(d, lim, d, d + .0, z, lambda a, b, x, y: GRY)
    p.wl(ST0, lim, ST0, 0, 3, lambda u, v, n_, h: WHT if v == 2 else H('1c50b0')); p.wr(ST0, lim, ST0, 0, 3, lambda u, v, n_, h: GRY if v == 2 else H('143c88'))
    # 관중석 끝 옆벽(계단꼴)
    for k in range(n):
        d = ST0 - .022 * k; z = 3 + 3 * k; p.wr(lim, d, d - .022, 0, z + 3, lambda u, v, n_, h: H('a4a8c0') if v % 5 else H('8c90ac')); p.wl(d - .022, d, lim, 0, z + 3, lambda u, v, n_, h: H('e0e2ee') if v % 5 else GRY)
    # 흰 지붕(가운데)
    def post(a, b, z0, z1, c1='d8dce8', c2='8488a0'):
        x, y = p.G(a, b)
        for v in range(z0, z1): p.px(x, y - v, H(c1)); p.px(x + 1, y - v, H(c2))
    for t in (.12, .30, .48): post(t, .075, 9, 21); post(.075, t, 9, 21)
    rf = lambda a, b, x, y: H('ffffff') if int((a + b) * 47) % 5 else H('d4d8e8')
    p.top(.0, .52, .0, .08, 22, rf); p.top(.0, .08, .0, .52, 22, rf); p.wl(.08, .52, .08, 20, 22, lambda u, v, n_, h: H('2c68d0')); p.wr(.08, .52, .08, 20, 22, lambda u, v, n_, h: H('1c48a0')); p.wr(.52, .08, 0, 20, 22, lambda u, v, n_, h: H('8c90ac')); p.wl(0, .08, .52, 20, 22, lambda u, v, n_, h: GRY)
    # 더그아웃
    for L in (1, 0):
        f = lambda u, v, n_, h: H('1c48a0') if v >= h - 2 else H('343c58') if (u % 5) else H('e8e8f4')
        if L: p.top(.34, .54, .122, .148, 6, lambda a, b, x, y: H('3c78e0')); p.wl(.34, .54, .148, 0, 6, f); p.wr(.54, .148, .122, 0, 6, lambda u, v, n_, h: H('183878'))
        else: p.top(.122, .148, .34, .54, 6, lambda a, b, x, y: H('3c78e0')); p.wr(.148, .54, .34, 0, 6, f); p.wl(.122, .148, .54, 0, 6, lambda u, v, n_, h: H('2c60c0'))
    # 전광판(왼쪽 끝)
    post(.03, .84, 0, 14); post(.03, .96, 0, 14)
    p.wr(.04, .985, .815, 12, 36, lambda u, v, n_, h: H('c8ccdc') if v in (0, h - 1) or u in (0, n_ - 1) else H('141c30')); p.top(.02, .04, .815, .985, 36, lambda a, b, x, y: WHT)
    x, y = p.G(.04, .90, 30); 
    for i, c in enumerate(('f8d040', '58e078')):
        for u in range(-6, 7):
            if u % 3: p.px(x + u, y + 6 + i * 5 - u // 2, H(c)); p.px(x + u, y + 7 + i * 5 - u // 2, H(c))
    for u in range(-6, 7):
        for v in range(3): p.px(x + u, y - 1 + v - u // 2, H('3c78e0') if v < 2 else H('ffffff'))
    # 외야 담장(둥근 파란 벽): 안쪽은 앞에서 안 보이므로 바깥면과 윗선
    pts = [(hx + R * np.cos(t), hy + R * np.sin(t)) for t in np.linspace(0, np.pi / 2, 260)]
    for i, (a, b) in enumerate(pts):
        x, y = p.G(a, b); L = i > 130; ad = (i // 16) % 3
        for v in range(6):
            c = WHT if v == 5 else H('f8d040') if v == 4 else (BL[1] if ad else H('e8ecf8')) if L else (BD[1] if ad else H('b8bcd0'))
            for w in (0, 1): p.px(x + w, y - v, c)
    for t in (0, np.pi / 2):                                                                    # 노란 파울 기둥
        x, y = p.G(hx + R * np.cos(t), hy + R * np.sin(t))
        for v in range(24): p.px(x, y - v, H('ffe040')); p.px(x + 1, y - v, H('c89820'))
    for a, b, c in ((hx + .11, hy + .105, 'f8f8ff'), (hx + .24, hy + .08, 'f8f8ff'), (hx + .08, hy + .24, 'f8f8ff'), (hx + .21, hy + .14, 'f8f8ff'), (hx + .60, hy + .22, 'f8f8ff'), (hx + .46, hy + .46, 'f8f8ff'), (hx + .22, hy + .60, 'f8f8ff'), (hx - .02, hy + .035, '2c3040'), (hx - .035, hy - .03, 'd83838')): mini(p, a, b, c)
    def lamp(a, b, h):                                                                          # 조명탑
        post(a, b, 0, h, 'c8ccd8', '70748c'); x, y = p.G(a, b, h)
        for u in range(-6, 8):
            for v in range(7): p.px(x + u, y - v, H('70748c') if v in (0, 3, 6) or u in (-6, 7) else H('fff8c0') if (u % 3) else H('c8ccd8'))
    lamp(.66, .015, 40); lamp(.015, .66, 40); lamp(.985, .52, 34); lamp(.52, .985, 34)
    for a, b in ((.93, .90), (.90, .96), (.97, .97), (.97, .84), (.84, .97)): tree(p, a, b, 5, 3)
    return p.out()
