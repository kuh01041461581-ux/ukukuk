"""들어가서 걷는 안쪽 지도 네 장을 익산 모습으로: a0 익산천 · a1 미륵산 · a2 서동공원 · a3 보석박물관(동물원 자리, 전부 새로). 걸을 수 있는 칸(a4~a7)은 그대로다.
결과: st2android/mod/a0~a3.d 와 공룡 로봇(a46·a56), 부서진 울타리(a93). 모두 [1배][2배] 두 층. 사용: python3 -I tools/inside_hd.py [cheon|mountain|park|museum 미리보기.png]"""
import io, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from inside_kit import *
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); mod = root + '/st2android/mod'
# ======================= 보석박물관 =======================
MA, MB = P('f4ecdc e8dfcc dcd2bc c4b8a0 a89c88'), P('e4d8c4 d8cbb4 ccbda4 b4a48c 988a78')       # 두 가지 대리석
NAVY = P('5468b0 3c4c94 2c3878 20285c 141a40'); GOLD = P('fff4b0 f4d060 d49c34 9c6820 603c18')
AME, SAP, RUB, EME, CIT, DIA = P('f4d8ff c890f0 9450d0 6428a0 3c1468'), P('d0ecff 7cc0fc 3c84e8 2050b4 142c78'), P('ffd8dc fc8498 e03858 a01838 600c28'), P('d8ffe4 7ce8a8 30b870 187c50 0c4c38'), P('fffcd0 fce070 f0b030 b87818 704410'), P('ffffff e4f8ff b0dcf8 78a8e0 5070b8')
ROCK = P('c8c4c8 a09ca8 787484 545064 343048')
def crystal(c, x, y, h, w, pal, lean=0.):
    """뾰족한 육각기둥 수정. (x,y)=밑동 가운데"""
    for v in range(int(h) + 1):
        t = v / h; half = w / 2 * (1 if t < .7 else (1 - t) / .3); cx = x + lean * v
        for X in range(int(np.floor(cx - half)), int(np.ceil(cx + half)) + 1):
            k = (X + .5 - cx) / max(half, .8)
            if abs(k) > 1.15: continue
            c.px(X, y - v, pal[0] if k < -.55 and t > .12 else pal[1] if k < -.1 else pal[2] if k < .5 else pal[3])
        if t < .1: c.px(cx, y - v, pal[4])
def cluster(c, x, y, r, pal, sd=0, n=9, tall=1.):
    """바위에 박힌 수정 무더기"""
    c.shade(x + 3, y + 2, r + 6, r * .34)
    c.ell(x, y - r * .1, r * 1.05, r * .42, lambda u, v, X, Y: ramp(ROCK, .45 + u * .25 + v * .4 + (noise(X // 2, Y // 2, sd) - .5) * .5))
    L = sorted(((noise(i, 3, sd) - .5) * 2, noise(i, 7, sd), noise(i, 11, sd)) for i in range(n)); L.sort(key=lambda q: q[1])
    for (a, b, d) in L: crystal(c, x + a * r * .74, y - r * .3 + b * r * .42, (r * .75 + d * r * .8) * (1.15 - abs(a) * .55) * tall, r * (.26 + d * .16), pal, a * .42)
    for i in range(n * 2): u = (noise(i, 5, sd + 1) - .5) * 1.9; q = r * .24 * (1 - u * u) ** .5 if abs(u) < 1 else 0; c.ell(x + u * r, y - r * .02 + q, 2.4 + noise(i, 2, sd) * 2, 1.8, lambda U, V, X, Y: ramp(ROCK, .3 + U * .3 + V * .35))
def star(c, x, y, r=3, col=H('ffffff')):
    c.sharp = True
    for i in range(-r, r + 1): c.px(x + i, y, col if abs(i) < r else mix(c.get(x + i, y), col, .5)); c.px(x, y + i, col if abs(i) < r else mix(c.get(x, y + i), col, .5))
    c.sharp = False
def brilliant(c, x, y, r, pal=DIA):
    """옆에서 본 다이아몬드(윗면·관부·아래 뾰족)"""
    for v in range(-int(r * .5), int(r) + 1):
        half = r * (.62 + (v + r * .5) / (r * .5) * .38) if v < 0 else r * (1 - v / (r + .5))
        for u in range(-int(half), int(half) + 1):
            k = u / max(half, 1); s = int(np.floor((k + 1) * 3)); q = pal[(0, 2, 1, 0, 3, 2, 3)[min(6, s)]] if v < 0 else pal[(1, 0, 2, 1, 3, 4, 3)[min(6, s)]]; c.px(x + u, y + v, pal[0] if v == -int(r * .5) else pal[4] if v == 0 else q)
def floor(c):
    T = 24
    for y in range(W):
        for x in range(W):
            i, j = (x - 164) // T, (y - 170) // T; u, v = (x - 164) % T, (y - 170) % T; M = MA if (i + j) & 1 else MB; k = noise(i, j, 3)
            if u == 0 or v == 0: q = M[3]
            elif u == 1 or v == 1: q = M[0]
            else:
                w = np.sin((x * .5 + y * .9) * .21 + 3 * np.sin(x * .05 + k * 9) + k * 20); q = M[2] if w > .93 and k > .35 else M[0] if (u - v) % T < 4 and k > .5 else M[1]
            c.px(x, y, q)
def inlay(c, pts, w=5):
    """바닥에 박은 갈색 띠와 금선(어느 방향으로 굽어도 폭이 같다)"""
    B = P('a87860 94644e 7c5040'); E = np.array(spline(pts, 700)); Y, X = np.mgrid[:W, :W]; m = np.full((W, W), 99.)
    for (x, y) in E: q = np.s_[max(0, int(y) - 9):max(0, int(y) + 10), max(0, int(x) - 9):max(0, int(x) + 10)]; m[q] = np.minimum(m[q], np.hypot(X[q] + .5 - x, (Y[q] + .5 - y) * 1.12))
    c.fill(m < w, lambda x, y: GOLD[2] if m[y, x] > w - 1.1 else B[int(noise(x, y, 5) * 2.2)])
def medal(c, x, y, r=30):
    """광장 가운데: 위에서 본 보석 무늬"""
    k = .8
    c.ell(x, y, r + 5, (r + 5) * k, H('94644e')); c.ell(x, y, r + 3, (r + 3) * k, GOLD[1]); c.ell(x, y, r + 1, (r + 1) * k, H('38487c')); B = P('f4fcff cce8fc 9cc8f0 74a4dc 5480c0')
    def f(u, v, X, Y):
        a = np.arctan2(v, u); d = (u * u + v * v) ** .5; s = (a / np.pi * 8 + 16.5) % 2; o = int((a / np.pi * 4 + 8.5) % 8); lit = (o * 5 + 2) % 8 / 8
        if d > .97: return GOLD[0]
        if d < .48: return B[0] if (a + 3.2) % 1.57 < .75 else B[1]
        if d < .52: return B[4]
        if d < .76: return B[2] if s < 1 else B[1 if lit < .5 else 3]
        return B[3 if lit < .5 else 4] if abs(s - 1) < .5 else B[2 if lit < .6 else 1]
    c.ell(x, y, r, r * k, f)
def back_wall(c):
    """뒤쪽 남색 벽: 금테, 조명, 벽 진열창"""
    def f(x, y):
        if y < 20: return NAVY[4]
        if y < 23: return GOLD[1 if y == 20 else 2 if y == 21 else 3]
        if y > 59: return NAVY[3] if y < 62 else GOLD[2] if y < 64 else NAVY[4]
        if x % 44 in (0, 1): return NAVY[1] if x % 44 == 0 else NAVY[4]
        return NAVY[3] if noise(x // 2, y // 2, 4) > .8 else NAVY[2]
    c.rect(0, 0, W, 66, f)
    for cx in (22, 66, 110, 242, 286, 330):                                                       # 벽 조명
        for y in range(24, 60):
            for x in range(cx - 20, cx + 21):
                if abs(x - cx) < 3 + (y - 22) * .5: c.dim(x, y, max(0, .34 - (y - 24) * .007), (190, 206, 255))
        c.rect(cx - 3, 23, cx + 4, 26, GOLD[1]); c.rect(cx - 2, 26, cx + 3, 27, H('ffffff'))
def window(c, x0, y0, w, h, what):
    """벽 진열창"""
    c.rect(x0 - 3, y0 - 3, x0 + w + 3, y0 + h + 3, lambda x, y: GOLD[1] if y == y0 - 3 or x == x0 - 3 else GOLD[3] if y == y0 + h + 2 or x == x0 + w + 2 else GOLD[2])
    c.rect(x0, y0, x0 + w, y0 + h, lambda x, y: mix((250, 252, 255), (120, 160, 230), min(1, abs(x - x0 - w / 2) / w + (y - y0) / h * .5)) if y < y0 + h - 5 else NAVY[1] if y < y0 + h - 3 else NAVY[2]); cx, b = x0 + w // 2, y0 + h - 5
    if what == 'neck':                                                                             # 목걸이
        c.ell(cx, b - 7, 9, 9, H('30386c')); c.rect(cx - 9, b - 3, cx + 9, b, H('30386c')); [c.ell(cx + 8 * np.cos(a), b - 10 + 8 * np.sin(a), 1.8, 1.8, GOLD[0]) for a in np.linspace(.2, 2.95, 9)]; brilliant(c, cx, b - 1, 4, RUB)
    elif what == 'ring':
        c.ell(cx, b - 6, 7, 6.5, GOLD[2]); c.ell(cx, b - 6, 4.6, 4.2, H('c8d8f4')); brilliant(c, cx, b - 14, 6, DIA)
    elif what == 'crown':
        for u in range(-11, 12): t = (0, 3, 6, 9, 6, 3)[(u + 14) % 6]; [c.px(cx + u, b - v, GOLD[0] if v > 4 + t - 2 else GOLD[1] if u < 3 else GOLD[2]) for v in range(5 + t)]
        [c.ell(cx + u, b - 2, 1.6, 1.6, q[1]) for u, q in ((-8, RUB), (0, SAP), (8, EME))]
    else: [brilliant(c, cx + u, b - 6, 6, q) for u, q in ((-11, SAP), (0, EME), (11, RUB))]
    for i in range(h): c.dim(x0 + w - 6 - i // 2, y0 + i, .5, (255, 255, 255)); c.dim(x0 + w - 5 - i // 2, y0 + i, .5, (255, 255, 255))
def pillar(c, x0, x1, y0, y1):
    M = P('ffffff f0ecf4 d8d2e0 b4acc0 888098'); w = x1 - x0
    c.rect(x0, y0, x1, y1, lambda x, y: ramp(M, (x - x0) / w * .95 + (.1 if (x - x0) % 4 == 3 else 0)))
    c.rect(x0 - 2, y1 - 7, x1 + 2, y1, lambda x, y: GOLD[1] if y == y1 - 7 else ramp(M, .1 + (x - x0) / w * .7)); c.rect(x0 - 2, y1, x1 + 2, y1 + 3, M[4])
def dais(c, edge, base, top, front, h=9):
    """앞 가장자리가 굽은 진열대: edge=앞선 점들(왼→오), base=뒤쪽 꼭짓점들"""
    E = spline(edge); m = c.inside(list(E) + base); c.fill(m, top)
    for (x, y) in spline(edge, 1600):
        for v in range(h): c.px(x, y + v, front(v))
        for v in range(4): c.dim(x + 2, y + h + v, .8 + v * .05)
    return m
def pagoda(c, x, y, n=6, k=1.):
    """금빛 보석탑(미륵사지 석탑 모양). (x,y)=받침 아래 가운데"""
    for (w, h, q) in ((31, 5, 2), (27, 4, 1)):                                                     # 기단
        c.rect(x - w, y - h, x + w + 1, y, lambda X, Y: GOLD[0] if Y == y - h else ramp(GOLD, .22 + (X - x + w) / (2 * w) * .55)); y -= h
    for i in range(n):
        w = 22 - i * 3; h = 9 - i // 2 if i else 13
        def body(X, Y):
            u = X - x
            if i == 0 and abs(u) < 5 and Y > y - 10: return H('48280c') if abs(u) < 4 else GOLD[3]
            if abs(u) % 9 > 7 or abs(u) >= w - 2: return GOLD[0] if u < w * .3 else GOLD[1]
            return ramp(GOLD, .3 + (u + w) / (2 * w) * .5)
        c.rect(x - w, y - h, x + w + 1, y, body); y -= h
        for v in range(3): c.rect(x - w - 2 - v * 2, y - v - 1, x + w + 3 + v * 2, y - v, lambda X, Y: ramp(GOLD, .42 + (X - x + w) / (2 * w) * .4 + v * .03))   # 처마 받침
        y -= 3; W2 = w + 8
        for u in range(-W2, W2 + 1): up = int(max(0, abs(u) - W2 + 6) * .5); [c.px(x + u, y - v - up, GOLD[0] if v == 3 else GOLD[1] if v > 1 and u < W2 * .4 else GOLD[2] if v else GOLD[3]) for v in range(4)]
        for u, q in ((-W2 + 1, RUB), (W2 - 1, SAP), (0, (EME, AME, DIA)[i % 3])): c.ell(x + u + .5, y - 1.5, 1.8, 1.8, lambda a, b, X, Y: q[0] if a + b < -.3 else q[2])
        y -= 4
    c.rect(x - 4, y - 4, x + 5, y, GOLD[2]); c.rect(x - 1, y - 18, x + 2, y - 4, lambda X, Y: GOLD[0] if X < x + 1 else GOLD[2]); [c.ell(x + .5, y - 7 - j * 4, 4 - j, 1.6, GOLD[1]) for j in range(3)]; brilliant(c, x, y - 21, 5, RUB); star(c, x + 1, y - 25, 4)
def stage(c, x, y, rx=62, ry=30, h=12):
    """둥근 흰 무대와 푸른 조명 띠"""
    M = P('ffffff f0f0f8 d8d8e8 b0b0c8 8888a4'); c.shade(x + 4, y + h + 1, rx + 5, ry + 3)
    for (r0, q0, z) in ((1., 0, h), (.8, 1, 8)):
        RX, RY = rx * r0, ry * r0; yy = y - (0 if q0 == 0 else 8)
        for v in range(z, -1, -1): c.ell(x, yy + v, RX, RY, lambda a, b, X, Y: (H('8ce4ff') if (X // 3) % 5 else H('ffffff')) if 3 <= v <= 5 and q0 == 0 else ramp(M, .3 + (a + 1) * .3))
        c.ell(x, yy, RX, RY, lambda a, b, X, Y: M[0] if a * a + b * b > .9 else M[1] if a - b < .5 else M[2])
    return y - 8
def case(c, x, y, w, what, bh=17, gh=27, d=13):
    """섬처럼 놓인 유리 진열장. (x,y)=앞면 왼쪽 아래"""
    M = P('fcfcff e4e4f0 c4c4d8 9494b0 646484'); c.shade(x + w / 2 + 3, y - 2, w / 2 + 8, 8)
    c.rect(x, y - bh, x + w, y, lambda X, Y: M[0] if Y == y - bh or X == x else M[3] if X == x + w - 1 or Y > y - 3 else NAVY[2] if x + 4 <= X < x + w - 4 and y - bh + 4 <= Y < y - 5 else M[1])
    c.rect(x + w // 2 - 8, y - bh + 6, x + w // 2 + 8, y - 7, lambda X, Y: GOLD[1] if Y % 3 else GOLD[3])                            # 설명판
    y -= bh; c.rect(x, y - gh, x + w, y, lambda X, Y: mix((70, 96, 176), (30, 40, 96), (Y - y + gh) / gh)); c.rect(x + 1, y - 6, x + w - 1, y, lambda X, Y: H('903048') if Y > y - 5 else H('c04c64')); cx, b = x + w // 2, y - 4
    if what == 'crown':                                                                             # 금동관
        c.ell(cx, b - 2, 15, 4, H('381830'))
        for u in range(-13, 14):
            e = int(3 * (1 - (u / 13) ** 2) ** .5)
            for v in range(5): c.px(cx + u, b - 4 - v + e, GOLD[0] if v == 4 else GOLD[1] if u < 4 else GOLD[2])
        for u, t in ((-10, 9), (-5, 12), (0, 15), (5, 12), (10, 9)):
            for v in range(t): c.px(cx + u, b - 7 - v, GOLD[0]); c.px(cx + u + 1, b - 7 - v, GOLD[2]); v % 4 == 3 and [c.px(cx + u + a, b - 8 - v, GOLD[1]) for a in (-2, -1, 2, 3)]
            c.ell(cx + u + .5, b - 8 - t, 1.8, 1.8, EME[1])
    elif what == 'casket':                                                                          # 금제 사리함
        c.rect(cx - 13, b - 12, cx + 14, b + 1, lambda X, Y: GOLD[0] if Y == b - 12 or X == cx - 13 else ramp(GOLD, .3 + (X - cx + 13) / 27 * .5) if (X + Y) % 5 else GOLD[3])
        for v in range(8): c.rect(cx - 13 + v, b - 13 - v, cx + 14 - v, b - 12 - v, lambda X, Y: GOLD[0] if X < cx else GOLD[1] if v % 3 else GOLD[2])
        brilliant(c, cx, b - 22, 4, SAP)
    elif what == 'flower':                                                                          # 보석꽃
        for (u, t, q) in ((-15, 11, AME), (-8, 17, RUB), (0, 13, CIT), (8, 18, SAP), (15, 11, EME)):
            c.line([(cx + u * .5, b), (cx + u, b - t)], EME[3]); c.ell(cx + u * .7 + 2, b - t * .5, 2.6, 1.4, EME[1])
            for a in range(6): c.ell(cx + u + 3 * np.cos(a * 1.047), b - t + 3 * np.sin(a * 1.047), 2, 2, q[1 if a in (3, 4, 5) else 2])
            c.ell(cx + u + .5, b - t + .5, 1.4, 1.4, GOLD[0])
    else:                                                                                           # 큰 다이아몬드
        c.rect(cx - 5, b - 5, cx + 6, b + 1, H('e4e4f4')); brilliant(c, cx, b - 16, 13, DIA); star(c, cx - 7, b - 20, 3)
    for Y in range(y - gh, y):                                                                      # 유리 앞면의 빛과 모서리
        for X in range(x, x + w):
            k = (X - x) + (Y - y + gh) * .7; (6 < k < 12 or 15 < k < 18) and c.dim(X, Y, .3, (220, 240, 255))
        c.px(x, Y, H('e8f8ff')); c.px(x + w - 1, Y, H('8cb0dc'))
    for v in range(d): c.rect(x + v // 3, y - gh - v, x + w - v // 3, y - gh - v + 1, lambda X, Y: H('f4fcff') if v in (0, d - 1) or X in (x + v // 3, x + w - 1 - v // 3) else mix((168, 208, 244), (216, 238, 255), 1 if (X + v * 2) % 23 < 6 else 0))
def fern(c, x, y, r=13, sd=0, pal=P('b0dc50 78b830 4c9424 2c6c20 184818')):
    """소철(부챗살 잎). (x,y)=밑동"""
    c.shade(x + 2, y, r * .9, 4); n = 11
    for i in sorted(range(n), key=lambda i: abs(i - (n - 1) / 2), reverse=True):
        a = np.pi * (.04 + .92 * i / (n - 1)); L = r * (1.05 + .25 * noise(i, 1, sd)); q = pal[1 + (i + sd) % 3]
        for t in np.linspace(0, 1, int(L * 2)):
            X, Y = x + np.cos(a) * L * t, y - np.sin(a) * L * t * 1.1 + t * t * L * .62; c.px(X, Y, pal[0] if t > .25 and i % 2 else q); w = 2.6 * (1 - t) * (t > .1) + .6
            for s in (1, -1): [c.px(X, Y + s * k, q if s < 0 else pal[3]) for k in np.arange(1, w + .5)]
    c.ell(x, y - 2, 3.4, 3.6, lambda u, v, X, Y: WOOD[2] if (X + Y) % 3 else WOOD[4])
def fence(c, pts, broken=None, h=21):
    """나무 울타리. pts=밑선. broken=(x0,x1) 사이는 부서졌다"""
    F = P('f0b860 c88830 945c1c 5c3410'); E = spline(pts, 900); n = 0; last = None; L = []; acc = 0
    for a, b in zip(E, E[1:]):
        acc += ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** .5
        if acc >= 9: acc = 0; L.append(a)
    ok = lambda x: broken is None or not broken[0] < x < broken[1]
    for (x, y) in E:
        if ok(x): c.dim(x + 2, y + 1, .8); c.dim(x + 3, y + 2, .88)
        if ok(x):
            for z in (6, 15): c.px(x, y - z, F[1]); c.px(x, y - z + 1, F[2]); c.px(x, y - z + 2, F[3])
    for (x, y) in L:
        if not ok(x): continue
        for v in range(h): c.px(x - 1, y - v, F[0] if v > 2 else F[2]); c.px(x, y - v, F[1]); c.px(x + 1, y - v, F[2]); c.px(x + 2, y - v, F[3])
        c.px(x, y - h, F[0]); c.px(x + 1, y - h, F[1])
    if broken:                                                                                      # 부러진 기둥과 흩어진 조각
        for (x, y) in L:
            if ok(x): continue
            t = 4 + int(noise(int(x), int(y), 2) * 7); [(c.px(x - 1, y - v, F[0]), c.px(x, y - v, F[1]), c.px(x + 1, y - v, F[2 if v < t - 1 else 0])) for v in range(t)]
        for i in range(9):
            u, v = noise(i, 4, 7), noise(i, 9, 3); x = broken[0] + 4 + (broken[1] - broken[0] - 14) * u; y = np.interp(x, [e[0] for e in E], [e[1] for e in E]) + 5 + v * 17; a = (noise(i, 2, 5) - .5) * 2.4; q = 5 + noise(i, 6, 1) * 7
            c.line([(x + 1, y + 2), (x + q + 1, y + a * q * .5 + 2)], mul(c.get(x, y), .72), 2); c.line([(x, y), (x + q, y + a * q * .5)], F[1], 2); c.line([(x, y - 1), (x + q, y - 1 + a * q * .5)], F[0])
def museum(broken=False):
    c = Cv(); floor(c)
    inlay(c, [(140, 66), (140, 100), (128, 124), (96, 146), (40, 156), (-6, 160)]); inlay(c, [(208, 66), (212, 92), (232, 116), (270, 136), (320, 146), (358, 150)]); inlay(c, [(-6, 214), (60, 218), (116, 226), (132, 250), (134, 300), (134, 358)]); inlay(c, [(358, 214), (290, 214), (244, 222), (226, 246), (224, 300), (224, 358)])
    medal(c, 176, 184); back_wall(c)
    window(c, 12, 30, 42, 26, 'neck'); window(c, 66, 30, 42, 26, 'crown')
    # 입구: 벽이 트이고 복도가 이어진다
    c.rect(134, 0, 214, 66, lambda x, y: mul(c.get(x, y + 72), .46 + .5 * y / 66) if y > 0 else H('000000'))
    pillar(c, 122, 136, 0, 70); pillar(c, 212, 226, 0, 70)
    # 화석전시관 벽화(노을·화산)
    def mural(x, y):
        if y < 20 or x < 236: return None
        if y < 23: return GOLD[1 if y == 20 else 2 if y == 21 else 3]
        h1 = 46 - max(0, 22 - abs(x - 318) * .62) + 2 * np.sin(x * .3); h2 = 54 - 5 * np.sin(x * .09 + 1) - 2 * np.sin(x * .33)
        if y > h2: return H('3c7428') if noise(x // 2, y // 2, 2) > .4 else H('2c5c20')
        if y > h1: return H('f86c28') if abs(x - 318) < 3 and y < h1 + 7 else H('74486c') if x < 318 else H('543458')
        if abs(x - 318 - (h1 - y) * .5) < 5 + (h1 - y) * .3 and y < h1: return H('c0a0a8') if (x + y) % 3 else H('dcc0b8')
        return ramp(P('f8c878 f8b070 f09468 d87c70 a46c88'), 1 - (y - 22) / 28)
    c.rect(236, 0, W, 60, mural)
    # 왼쪽 위: 원석 전시대
    top = lambda x, y: ramp(P('5c5478 484066 383052 28223e'), .2 + noise(x // 3, y // 3, 6) * .5 + noise(x, y, 8) * .2)
    G9 = P('ffffff f0ecf4 e0dae8 c4bcd0 c4bcd0 a49cb4 a49cb4 8c849c 6c6480'); dais(c, [(120, 66), (112, 84), (92, 100), (54, 112), (0, 116)], [(0, 60), (120, 60)], top, lambda v: GOLD[1] if v == 2 else G9[v])
    cluster(c, 30, 98, 22, AME, 1, 11, .92); cluster(c, 76, 86, 15, SAP, 4, 9, .9); cluster(c, 104, 74, 9, CIT, 6, 6); cluster(c, 62, 105, 9, RUB, 9, 6); cluster(c, 7, 110, 9, EME, 12, 6)
    [star(c, x, y, r) for x, y, r in ((22, 72, 4), (40, 82, 3), (72, 71, 3), (108, 65, 2), (64, 96, 2))]
    rope(c, [(132, 86), (118, 108), (90, 124), (54, 134), (16, 138)])
    # 오른쪽 위: 화석전시관(공룡 로봇 자리)
    E = [(222, 66), (230, 80), (252, 100), (290, 114), (356, 126)]; GR = P('b4c848 98b83c 7ca434 60902c 487c28'); sand = c.A.copy(); m = c.inside(list(spline(E)) + [(356, 58), (222, 58)])
    gap = lambda x, y: broken and 226 < x < 268 and y > np.interp(x, [222, 230, 252, 290], [66, 80, 100, 114]) - 13 + 4 * np.sin(x * .7)
    c.fill(m, lambda x, y: None if gap(x, y) else ramp(GR, .15 + (y - 58) / 110 + (noise(x // 4, y // 3, 5) - .5) * .5 + (noise(x, y, 1) - .5) * .2))
    fern(c, 246, 72, 15, 1); fern(c, 336, 70, 17, 3); fern(c, 344, 112, 14, 5)
    c.shade(284, 104, 17, 6); c.ell(282, 101, 16, 7, lambda u, v, X, Y: ramp(WOOD, .3 + v * .4 + (noise(X, Y, 3) - .5) * .5)); [c.ell(x, y, 4.4, 5.4, lambda u, v, X, Y: ramp(P('fff8e4 ecdcbc c8b088 a08860'), .35 + u * .3 + v * .4)) for x, y in ((275, 98), (283, 95), (290, 99))]
    fence(c, E, (226, 268) if broken else None)
    # 화석 판과 이름표
    x0, y0 = 288, 159; c.shade(x0 + 28, y0 - 2, 32, 6); c.rect(x0, y0 - 11, x0 + 56, y0, lambda x, y: G9[1] if y == y0 - 11 else GOLD[2] if y == y0 - 8 else ramp(P('ece8f0 d0cad8 aca4b8 847c94'), .1 + (x - x0) / 56 * .7))
    c.rect(x0 + 3, y0 - 36, x0 + 53, y0 - 11, lambda x, y: ramp(P('d8bc90 c4a478 a88860 88694a'), .2 + (x - x0) / 60 * .4 + (noise(x // 2, y // 2, 5) - .5) * .5) if 0 < (x + y * 3) % 97 else None)
    for t in np.linspace(0, 4.4 * np.pi, 420): r = 1.2 + t * .74; x, y = x0 + 19 + r * np.cos(t), y0 - 23 + r * .9 * np.sin(t); c.px(x, y, H('5c4430')); (int(t * 6) % 3 == 0) and c.px(x + np.cos(t), y + np.sin(t), H('5c4430'))
    c.line([(x0 + 35, y0 - 16), (x0 + 47, y0 - 31)], H('fff0d0'), 2); [c.line([(x0 + 37 + i * 3, y0 - 19 - i * 3.6), (x0 + 42 + i * 3, y0 - 16 - i * 3.6)], H('f0dcb4')) for i in range(4)]
    planter(c, 252, 146, 15, sd=4)
    # 왼쪽 아래: 유리 진열장
    planter(c, 116, 250, 14, sd=8)
    case(c, 12, 262, 50, 'crown'); case(c, 66, 262, 36, 'casket'); case(c, 12, 330, 40, 'dia'); case(c, 58, 330, 60, 'flower')
    # 오른쪽 아래: 보석탑 무대
    y = stage(c, 290, 308); pagoda(c, 290, y + 6, 6); rope(c, [(226, 300), (238, 328), (262, 344), (300, 350)])
    planter(c, 334, 246, 14, sd=11)
    return c
# ======================= 움직이는 공룡 로봇(트리케라톱스): 원작 코끼리와 같은 크기·같은 조각 =======================
BD = P('cfe0dc a0c0c0 749ca4 507888 345468 1f3448'); FR = P('ffd898 f4a850 d87c30 a85424 6c3018'); IV = P('fffcec ece0bc c0a878 806848'); MET = P('f0f4fc b4bccc 7c869c 484f66')
def dino(ph=0):
    """오른쪽을 보는 로봇 110x70(2배). ph=걸음 0/1"""
    c = Cv(w=110, h=70)
    def limb(x, y0, y1, w, far, dx):                                                                # 다리: 허벅지 → 발, 마디에 금속 고리
        for y in range(y0, y1):
            t = (y - y0) / (y1 - y0); cx = x + dx * t; hw = w * (1.12 - .34 * t) if t < .8 else w * (.86 + (t - .8) * 1.2)
            for X in range(int(cx - hw), int(cx + hw) + 1): k = (X + .5 - cx) / hw; c.px(X, y, (MET[1] if k < 0 else MET[2]) if .55 < t < .63 else ramp(BD, (.5 if far else .3) + k * .26 + t * .1))
        fx = x + dx; [c.px(fx + u, y1 - v - 1, IV[0] if v else IV[2]) for u in (-w * .62, 0, w * .62) for v in range(2)]
        c.ell(x, y0 + 5, 3.4, 3.4, lambda u, v, X, Y: MET[3] if u * u + v * v > .6 else MET[0] if u + v < -.3 else MET[1]) if not far else None
    a, b = (4, -4) if ph == 0 else (-4, 4)
    limb(27, 42, 67, 6.2, True, b); limb(61, 42, 67, 5.6, True, a)
    for t in np.linspace(0, 1, 60):                                                                 # 꼬리
        x, y, r = 24 - 23 * t, 33 + 2 * t - 7 * t * t * (1 if ph else .5), 11.5 * (1 - t) ** .75 + .9; c.ell(x, y, r * .9, r, lambda u, v, X, Y: ramp(BD, .42 + u * .12 + v * .42))
    c.ell(40, 35, 27, 17, lambda u, v, X, Y: ramp(BD, .4 + u * .12 + v * .44 + (noise(X // 2, Y // 2, 4) - .5) * .06) if v < .62 else ramp(P('d8d4b8 b8b090 908868'), .3 + (v - .62)))
    for i, x in enumerate((22, 31, 40, 49)):                                                        # 등 줄무늬와 철판 이음새
        for y in range(19, 34 - abs(i - 1) * 2):
            q = x + int((y - 19) * .25)
            if c.new[min(69, y), q]: c.px(q, y, FR[2]); c.px(q + 1, y, FR[2] if y < 28 else FR[3]); c.px(q + 2, y, FR[3])
    for x in range(15, 66): y = 41 + 2.4 * np.sin((x - 15) / 51 * np.pi); c.px(x, y, BD[4]); x % 7 == 3 and (c.px(x, y - 3, MET[0]), c.px(x + 1, y - 3, BD[4]))
    limb(21, 40, 69, 7.4, False, a); limb(55, 41, 69, 6.6, False, b)
    c.rect(30, 17, 38, 20, lambda x, y: MET[1] if y == 17 else MET[3]); [c.px(33, 17 - v, MET[2]) for v in range(1, 7)]; c.ell(33.5, 9.5, 2, 2, lambda u, v, X, Y: H('ffb0a0') if u + v < -.2 else H('e83020'))        # 등의 빨간 불 안테나
    c.ell(66, 34, 11, 13, lambda u, v, X, Y: ramp(BD, .45 + u * .1 + v * .35))
    for r, q in ((1, 0), (.8, 1)):                                                                  # 목 프릴
        for y in range(70):
            for x in range(110):
                u, v = (x + .5 - 68) / 14.5, (y + .5 - 22) / 21; U, V = u * .92 + v * .4, v * .92 - u * .4; d = (U * U + V * V) ** .5; an = np.arctan2(V, U); e = 1 + .07 * np.cos(an * 11)
                if d < r * e and (U < .6): c.px(x, y, FR[3] if d > r * e - .09 else (FR[1] if U + V < -.1 else FR[2]) if q == 0 else ramp(BD, .36 + V * .3 + U * .1) if min(((U - .56 * np.cos(q_)) / .13) ** 2 + ((V - .56 * np.sin(q_)) / .1) ** 2 for q_ in (-2.7, -2.1, -1.5, -.9, 2.95)) > 1 else FR[0])
    for (x0, y0, x1, y1, w) in ((80, 21, 108, 3, 3.4),):                                            # 뒤쪽 이마 뿔
        for t in np.linspace(0, 1, 60): c.ell(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + 5 * np.sin(t * np.pi), w * (1 - t) + .5, w * (1 - t) + .5, lambda u, v, X, Y: IV[1] if v < 0 else IV[3])
    P2_ = [(69, 22), (78, 17), (88, 23), (98, 32), (104, 41), (101, 48), (95, 49), (88, 47), (78, 46), (70, 40)]                                                         # 얼굴
    m = c.inside(spline(P2_, 200, True)); c.fill(m, lambda x, y: ramp(BD, .12 + (y - 17) / 52 + (x - 70) / 300))
    [c.px(x, 45 - (x - 82) * .1, BD[5]) for x in range(82, 99)]; m2 = m & (np.mgrid[:70, :110][1] > 97); c.fill(m2, lambda x, y: ramp(IV, .25 + (y - 34) / 22))              # 입과 부리
    c.line([(97, 32), (97, 49)], BD[4]); [c.px(x, y, MET[0]) for x, y in ((75, 40), (81, 41), (87, 42))]
    c.ell(83, 29, 4.4, 4, lambda u, v, X, Y: MET[3] if u * u + v * v > .5 else H('fff48c') if u + v < 0 else H('f0a820')); c.px(83, 29, H('ffffff')); c.line([(78, 24), (87, 26)], BD[5])   # 불 켜진 눈
    for t in np.linspace(0, 1, 40): c.ell(94 + 7 * t, 32 - 10 * t, 2.6 * (1 - t) + .5, 2.6 * (1 - t) + .5, lambda u, v, X, Y: IV[0] if u < 0 else IV[2])                      # 코뿔
    for t in np.linspace(0, 1, 70): c.ell(77 + 26 * t, 20 - 17 * t + 5 * np.sin(t * np.pi), 3.6 * (1 - t) + .6, 3.6 * (1 - t) + .6, lambda u, v, X, Y: IV[0] if v < -.1 else IV[1] if v < .5 else IV[2])
    n = c.new; p = np.pad(n, 1); edge = n & ~(p[2:, 1:-1] & p[1:-1, 2:]); hi = n & ~(p[:-2, 1:-1] & p[1:-1, :-2]) & ~edge
    for y, x in np.argwhere(edge): c.A[y, x] = c.A[y, x] * .45 + np.array([18, 24, 44]) * .5
    for y, x in np.argwhere(hi): c.A[y, x] = np.minimum(255, c.A[y, x] * 1.12 + 8)
    return c
def ending():
    """임기 뒤 '보석박물관장' 소식 그림 112x90(2배): 원작의 사자·북극곰 자리에 자수정·다이아몬드와 공룡 로봇"""
    import pixel_hd4 as PH4
    c = Cv(w=112, h=90); fl = 70
    c.rect(0, 0, 112, fl, lambda x, y: mix(NAVY[1], NAVY[3], min(1, y / 60 + abs(x - 56) / 150)) if x % 28 else NAVY[4]); c.rect(0, fl, 112, 90, lambda x, y: mul(MA[3] if (x - (y - fl) * (x - 56) / 60) // 16 % 2 else MA[2], .7 + (y - fl) / 60))
    c.rect(0, fl - 3, 112, fl, lambda x, y: GOLD[2] if y == fl - 3 else NAVY[4])
    for cx in (20, 92):
        for y in range(0, fl):
            for x in range(cx - 34, cx + 35):
                if abs(x - cx) < 5 + y * .42: c.dim(x, y, .26 * (1 - y / 90), (200, 214, 255))
    c.rect(20, 4, 92, 23, lambda x, y: GOLD[1] if y in (4, 5) or x in (20, 21) else GOLD[3] if y in (21, 22) or x in (90, 91) else NAVY[4] if (x + y) & 1 else NAVY[3])
    c.glyphs({k: g for k, g in zip('보석박물관', PH4.NAME)}, '보석박물관', 28, 8, lambda v, n: GOLD[0] if v < 6 else GOLD[1], 2, sh=H('0c1230')); [c.line([(x, 0), (x, 4)], GOLD[3]) for x in (32, 80)]
    cluster(c, 26, 82, 25, AME, 1, 13, .98); [star(c, x, y, r) for x, y, r in ((18, 46, 4), (36, 54, 3))]
    d = dino(0); D = d.A[:, ::-1]; M = d.new[:, ::-1]; c.shade(92, 88, 34, 5)
    for y, x in np.argwhere(M): c.px(x + 40, y + 21, D[y, x])
    c.ell(50, 84, 9, 3.4, H('30386c')); brilliant(c, 50, 73, 11, DIA); star(c, 44, 69, 3)
    return c
def pair(im):
    """[1배][2배] 두 층짜리 PNG"""
    b = io.BytesIO(); a = np.asarray(im); Image.fromarray(a[::2, ::2].copy(), im.mode).save(b, format='PNG', optimize=True); im.save(b, format='PNG', optimize=True); return b.getvalue()
def write(name, im): open(f'{mod}/{name}.d', 'wb').write(pair(im))
def rgba(c):
    import harmony as HA
    A = np.dstack([np.clip(c.A, 0, 255), c.new * 255.]); r = A.copy(); q = HA.soften(A, .72, .7); r[c.new, :3] = HA.tone(q[c.new], HA.CURVE_B, 1.); return Image.fromarray(np.clip(r, 0, 255).astype(np.uint8), 'RGBA')
# ======================= 익산천: 원작의 물·모래길·자전거길은 살리고, 돌벽 → 풀 둑, 돌다리 → 나무다리, 울타리 나무 → 억새밭 =======================
SRC = root + '/work/st2'
def cheon():
    import pixel_hd5 as PH5
    c = Cv(base(SRC + '/a0.d')); Y, X = np.mgrid[:W, :W]; o = c.A.copy()
    grass(c, Y < 24, 11, .40, .5, .012); gravel(c, (Y >= 50) & (Y < 80), 3)
    for y in (50, 51): c.rect(0, y, W, y + 1, H('f0ecd8') if y == 50 else H('8c7c5c'))
    top = 78 + 1.5 * np.sin(X * .11) + np.sin(X * .043 + 1) * 1.5; grass(c, (Y >= top) & (Y < 122), 21, .30, .42, .010)                     # 둑 비탈: 위는 밝고 아래는 짙다
    for y in range(78, 122):
        for x in range(W):
            if y >= top[y, x]: c.dim(x, y, 1.10 - max(0, y - 84) * .009)
            if top[y, x] <= y < top[y, x] + 2: c.px(x, y, GRN[0])
    ropeway(c, [(x, 80) for x in (4, 30)]); ropeway(c, [(x, 80) for x in range(94, 246, 30)]); ropeway(c, [(x, 80) for x in (286, 316, 346)])
    for i, x in enumerate(range(98, 246, 13)): tuft(c, x + noise(i, 1) * 8, 96 + noise(i, 2) * 18, 7, i)
    for i, (x, y) in enumerate(((104, 120), (150, 121), (186, 119), (300, 122), (344, 121), (10, 121))): silver(c, x, y, 22, 7, i)
    logsteps(c, 250, 282, 80, 120, 5)
    sign(c, 287, 116, PH5.NAME, ('익', '산_', '천'), 2, legs=9)
    sand = (o[..., 0] > 200) & (o[..., 1] > 190) & (o[..., 2] < 130) & (Y > 118); q = np.array([212, 188, 116.]); c.A[sand] = c.A[sand] * .62 + q * .38; c.new |= sand                       # 노란 모래길은 흙빛을 조금 섞는다
    # 물: 원작 물빛 그대로, 모래톱·여울·징검다리
    def bar(cx, cy, rx, ry, sd):
        S_ = P('f0e0b0 e0cc94 ccb478 a88c58'); c.ell(cx, cy + 2, rx + 3, ry + 3, lambda u, v, x, y: H('6cd0f0') if u * u + v * v > .8 else H('4898b8')); c.ell(cx, cy, rx, ry, lambda u, v, x, y: ramp(S_, .25 + v * .3 + u * .1 + (noise(x // 2, y, sd) - .5) * .4))
    bar(306, 206, 30, 9, 3); bar(136, 222, 20, 6, 5); [boulder(c, x, y, rx, ry, i) for i, (x, y, rx, ry) in enumerate(((286, 214, 6, 4), (326, 212, 8, 6), (120, 226, 5, 4), (244, 190, 6, 5), (252, 226, 5, 4)))]
    for i in range(5):                                                                              # 징검다리(걸어서 건널 수 있다: 칸 25~27)
        x, y = 212 + (5 if i & 1 else -4), 175 + i * 15; c.ell(x + 1, y + 4, 18, 6, H('1c78b0')); c.ell(x - 1, y + 5, 19, 5, lambda u, v, a, b: H('c8f4ff') if .80 < u * u + v * v and v > .1 else None)
        for z in range(3, -1, -1): c.ell(x, y + z, 15, 4, lambda u, v, a, b: ramp(STONE, (.66 if z else .14) + u * .14 + v * .14 + (noise(a // 2, b // 2, i) - .5) * .20))
    for i, (x, y) in enumerate(((100, 178), (128, 180), (160, 177), (246, 179), (272, 180), (344, 178), (8, 178))): cattail(c, x, y, 17, 6, i)
    for i, (x, y) in enumerate(((104, 243), (126, 245), (168, 242), (186, 244), (246, 243), (290, 245), (314, 242), (342, 244), (10, 243))): (cattail if i % 3 else silver)(c, x, y, 25, 7, i + 20)
    stork(c, 300, 202, -1); stork(c, 142, 218, 1, False); duck(c, 176, 212, -1); duck(c, 160, 204, -1, False); duck(c, 262, 208, 1)
    # 아래쪽: 억새밭과 둑길
    m = (Y >= 280) & (Y < 316); grass(c, m, 31, .50, .4); [c.dim(x, y, 1.05 - (y - 280) * .012) for y in range(280, 316) for x in range(W)]
    for r, (y, h) in enumerate(((297, 24), (307, 25), (316, 24))):
        for i, x in enumerate(range(94 + r * 6, 352, 17)):
            if not 240 < x < 290: silver(c, x + noise(i, r, 3) * 8 - 4, y + noise(i, r, 5) * 3, h, 7, i * 3 + r, dark=(i + r) % 4 == 0)
        silver(c, 10 + r * 6, y, h, 7, r + 90)
    gravel(c, Y >= 316, 5); c.rect(0, 316, W, 318, lambda x, y: GRN[2] if noise(x // 3, 1, 4) > .3 else GRN[3]); logsteps(c, 250, 282, 288, 320, 4)
    # 나무다리
    PL = P('dcac74 c89458 b07c44 8c5c30 5c381c'); [c.dim(x, y, .62) for y in range(170, 246) for x in range(89, 98) if (x + y) & 1 or x < 94]
    c.rect(34, 78, 88, 322, lambda x, y: PL[4] if (y - 78) % 9 == 8 else PL[0] if (y - 78) % 9 == 0 else PL[1 + (noise((y - 78) // 9, 3, 1) > .6)] if noise(x // 7, y // 9 * 3 + y % 3, 6) < .86 else PL[2 + (noise(x // 5, y, 2) > .7)])
    for y in range(82, 320, 9): c.px(41, y, PL[4]); c.px(80, y, PL[4])
    for X0, q in ((34, 0), (82, 1)):
        for y in range(64, 318):                                                                    # 난간(위에서 본 손잡이와 옆면)
            for u in range(6): c.px(X0 + u, y, (WOOD[0] if u == 0 else WOOD[1] if u < 4 else WOOD[3]) if y % 40 != 7 else WOOD[3])
        for y in range(82, 322, 34):
            for v in range(20):
                for u in range(-1, 8): c.px(X0 + u, y - v, WOOD[0] if v > 15 and u < 6 else WOOD[1] if u < 3 else WOOD[2] if u < 6 else WOOD[3])
            c.rect(X0 - 2, y - 22, X0 + 9, y - 19, lambda x, yy: WOOD[0] if yy < y - 20 else WOOD[2]); [c.dim(X0 + 8 + k, y + k // 3, .75) for k in range(5)]
    return c
# ======================= 미륵산: 원작의 산비탈과 산길은 살리고, 소나무·화강암·미륵산성·사자암·대나무숲 =======================
SAJA = {'사': """
..#....#..
..#....#..
..#....#..
..#....##.
.#.#...#..
.#.#...#..
#...#..#..
#...#..#..
.......#..
.......#..""", '자': """
#####..#..
..#....#..
..#....#..
..#....##.
.#.#...#..
.#.#...#..
#...#..#..
.......#..
.......#..
.......#..""", '암': """
.###...#..
#...#..#..
#...#..##.
.###...#..
.......#..
..........
.#######..
.#.....#..
.#.....#..
.#######.."""}
def mountain():
    import pixel_hd5 as PH5
    c = Cv(base(SRC + '/a1.d')); Y, X = np.mgrid[:W, :W]; o = c.A.copy(); path = (np.abs(o[..., 0] - o[..., 1]) < 90) & (o[..., 0] > 150) & (o[..., 1] > 120) & (o[..., 2] < 60) & ~((o[..., 1] > o[..., 0] + 25)); A = smooth(5, 6)
    olive, green = stamp(o, 188, 211), stamp(o, 142, 79)                        # 원작 나무 두 가지는 오려 두었다가 다시 심는다
    from scipy import ndimage as ND
    m = np.zeros((W, W), bool); tm = treemask(o)
    for (x0, y0, x1, y1) in ((108, 50, 170, 114), (100, 142, 214, 246), (208, 118, 312, 194), (298, 200, 352, 262), (30, 248, 84, 312), (8, 284, 64, 350), (128, 278, 282, 352)): m[y0:y1, x0:x1] |= tm[y0:y1, x0:x1]
    m = ND.binary_dilation(ND.binary_closing(np.pad(m, 8, mode='edge'), iterations=5)[8:-8, 8:-8], iterations=3); keep = path & ~ND.binary_dilation(m & tm, iterations=2); m &= ~keep; heal(c, m, tm | path, 5)
    # 산길: 원작 길 위에 잔돌과 통나무 디딤
    for y, x in np.argwhere(path):
        if noise(x, y, 6) > .985 and noise(y, x, 2) > .6: c.px(x, y, H('f8e0a0')); c.px(x, y + 1, H('8c6c10'))
        elif noise(x // 2, y // 2, 9) > .975: c.px(x, y, H('a08818'))
    c.A[path] = c.A[path] * .72 + np.array([206, 170, 96.]) * .28; c.new |= path                       # 노란 길에 흙빛을 섞는다
    for i, (x0, y0, x1, y1) in enumerate(((172, 146, 214, 142), (178, 158, 220, 154), (186, 171, 226, 166), (194, 184, 234, 178), (204, 197, 244, 190), (88, 286, 128, 292), (84, 300, 124, 305), (82, 314, 120, 318), (81, 328, 118, 331))):
        c.line([(x0, y0 + 3), (x1, y1 + 3)], mul(WOOD[4], 1.), 1); c.line([(x0, y0), (x1, y1)], WOOD[1], 3); c.line([(x0, y0 - 1), (x1, y1 - 1)], WOOD[0], 1); c.line([(x0, y0 + 2), (x1, y1 + 2)], WOOD[3], 1); [c.rect(x - 1, y - 3, x + 2, y + 4, lambda a, b: WOOD[1 if a < x else 3]) for x, y in ((x0, y0), (x1, y1))]
    # 미륵산성(왼쪽 위 능선)과 화강암
    fortress(c, [(-6, 34), (28, 26), (62, 22), (100, 24), (138, 14), (150, 4)])
    boulder(c, 24, 150, 26, 24, 3, moss=.12); boulder(c, 52, 158, 15, 13, 8); boulder(c, 338, 168, 20, 22, 11, moss=.1); boulder(c, 314, 176, 11, 10, 14); boulder(c, 344, 312, 17, 19, 17, moss=.1); boulder(c, 320, 330, 24, 17, 21); boulder(c, 292, 338, 11, 8, 23); boulder(c, 262, 88, 13, 9, 26); boulder(c, 160, 262, 8, 6, 29)
    # 사자암
    hanok(c, 30, 246, 78, 19, 25, 10, 3); cairn(c, 128, 246, 26, 5)
    # 정상석·돌탑·이정표
    standstone(c, 212, 104, 17, 42, PH5.NAME, ('미', '륵', '산'))
    cairn(c, 242, 98, 25, 2)
    sign(c, 262, 306, SAJA, '사자암', 2, bg=('8c5830', '7c4a26'), ink='fff4d0', legs=11, rim='5c3418', wood=True)
    # 소나무와 원작 나무, 대나무
    put(c, olive, 236, 184); put(c, green, 266, 190); put(c, green, 192, 322); put(c, olive, 214, 338)
    for i, (x, y, h, l, w) in enumerate(((142, 108, 58, 6, 20), (16, 232, 54, 5, 17), (128, 214, 58, -5, 19), (166, 232, 62, 6, 21), (300, 182, 60, -6, 20), (334, 256, 62, -7, 21), (158, 340, 58, 5, 20), (252, 344, 56, -5, 19))): pine(c, x, y, h, i + 1, l, w)
    bamboo(c, 0, 70, 284, 352, 4)
    for i, (x, y) in enumerate(((186, 106), (96, 262), (286, 268), (196, 252), (330, 104))): ball(c, x, y, 10, 7, sd=i, spots=(H('f8a8d8'), H('d868b0')))
    for i, (x, y) in enumerate(((180, 60), (236, 60), (110, 150), (276, 220), (150, 285), (226, 296), (90, 270), (320, 66))): tuft(c, x, y, 7, i)
    return c
# ======================= 서동공원: 원작의 연못과 둘레길은 살리고, 연꽃·수변 데크·정자·서동선화 상·유등 =======================
def lily(c, x, y, r=7, flower=None, sd=0):
    """연잎(한쪽이 트인 둥근 잎)과 연꽃"""
    L = P('b8e070 84c040 549c2c 34781c 1c5418'); c.ell(x + 1, y + 2, r + 1, r * .56 + 1, H('0c50b4')); a0 = noise(sd, 3) * 6.28
    c.ell(x, y, r, r * .56, lambda u, v, X, Y: None if abs((np.arctan2(v, u) - a0 + 9.42) % 6.28 - 3.14) < .26 and u * u + v * v > .05 else L[4] if u * u + v * v > .84 and v > 0 else L[3] if int((np.arctan2(v, u) + 3.2) * 3.2) % 3 == 0 and u * u + v * v > .1 else ramp(L, .2 + v * .28 + u * .1 + u * u * .1))
    if flower:
        F = P('fff4f8 fcc8dc f094bc d05c94') if flower == 1 else P('ffffff f4f4fc d8dcf0 a8b4d8')
        for (dx, dy, rx, ry, q) in ((-5, -3, 2.6, 4, 2), (5, -3, 2.6, 4, 2), (-3, -5, 2.6, 5, 1), (3, -5, 2.6, 5, 1), (0, -4, 3, 5.4, 0)): c.ell(x + dx, y + dy, rx, ry, lambda u, v, X, Y: F[min(3, q + (1 if v > .3 or u > .5 else 0))])
        c.ell(x, y - 6, 1.6, 1.4, H('f8d848'))
def deckway(c, pts, w=26):
    """수변 데크길: 물 위에 뜬 나무 널길. pts=가운데 선(가로·세로로만 꺾인다)"""
    D = P('e4bc84 cca068 b48850 906838 64441f'); M = np.zeros((W, W), bool)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]): M[int(min(y0, y1) - w / 2):int(max(y0, y1) + w / 2), int(min(x0, x1) - w / 2):int(max(x0, x1) + w / 2)] = True
    sh = np.roll(np.roll(M, 9, 0), 3, 1) & ~M; c.fill(sh, lambda x, y: mul(c.get(x, y), .58) if (x + y) & 1 else mul(c.get(x, y), .72))
    for y, x in np.argwhere(np.roll(M, 5, 0) & ~M): c.px(x, y, D[4] if (x % 15 < 4) else D[3] if not M[y - 2, x] else D[4])        # 옆면과 받침 기둥
    for y, x in np.argwhere(M):
        v = y % 7; c.px(x, y, D[4] if v == 6 else D[0] if v == 0 else D[1 + (noise(y // 7, 5, x // 40) > .55)] if noise(x // 6, y, 3) < .9 else D[2])
    P_ = np.pad(M, 1); top, bot, lf, rt = M & ~P_[:-2, 1:-1], M & ~P_[2:, 1:-1], M & ~P_[1:-1, :-2], M & ~P_[1:-1, 2:]
    return M, (top, bot, lf, rt)
def railing(c, pts, h=13):
    """데크 난간(기둥과 가로대)"""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) or 1
        for i in range(n + 1):
            x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n; [c.px(x, y - z, q) for z, q in ((h, WOOD[0]), (h - 1, WOOD[1]), (h - 2, WOOD[3]), (h - 7, WOOD[1]), (h - 8, WOOD[3]))]
        k = max(1, round(n / 13))
        for i in range(k + 1): x, y = x0 + (x1 - x0) * i / k, y0 + (y1 - y0) * i / k; [c.px(x + u, y - v, WOOD[1 + u] if v < h else WOOD[0]) for v in range(h + 2) for u in (0, 1, 2)]
def pavilion(c, x, y, r=40):
    """물 위의 정자. (x,y)=마루 앞면 가운데 아래"""
    RD, DR = P('d86848 b04830 803020 4c1c18'), P('58b890 2c8468 1c5c50'); c.ell(x + 4, y + 8, r + 4, 13, lambda u, v, X, Y: mul(c.get(X, Y), .6))
    for u in (-r + 6, -r // 3, r // 3, r - 8): c.rect(x + u, y, x + u + 5, y + 10, lambda X, Y: STONE[1 if X < x + u + 2 else 3])
    c.ell(x, y - 7, r, 11, WOOD[1]); c.rect(x - r, y - 7, x + r, y + 2, lambda X, Y: WOOD[0] if Y == y - 7 else WOOD[2] if Y < y - 1 else WOOD[4]); c.ell(x, y - 9, r - 2, 9, lambda u, v, X, Y: WOOD[0] if Y % 4 else WOOD[2])
    zt = y - 44
    for u in (-r + 12, r - 14): c.rect(x + u, zt, x + u + 4, y - 14, lambda X, Y: RD[1 if X < x + u + 2 else 2])
    c.rect(x - r + 6, y - 22, x + r - 6, y - 20, RD[1]); [c.rect(X, y - 22, X + 1, y - 13, RD[2]) for X in range(int(x - r + 8), int(x + r - 6), 6)]
    for u in (-r + 4, -13, 9, r - 8): c.rect(x + u, zt, x + u + 5, y - 5, lambda X, Y: RD[0] if X < x + u + 1 else RD[1] if X < x + u + 3 else RD[2]); c.rect(x + u - 1, y - 7, x + u + 6, y - 4, STONE[1])
    for a, b in ((-r + 9, -13), (14, r - 8)): c.rect(x + a, y - 15, x + b, y - 13, RD[0]); c.rect(x + a, y - 10, x + b, y - 9, RD[1]); [c.rect(X, y - 13, X + 1, y - 6, RD[1]) for X in range(int(x + a + 2), int(x + b), 5)]
    c.rect(x - r + 2, zt - 3, x + r - 2, zt + 4, lambda X, Y: DR[0] if Y == zt - 3 else RD[1] if (X // 4) % 2 and Y < zt else DR[1] if Y < zt + 2 else DR[2])
    n = 34; W2 = r + 13
    for v in range(n + 1):
        q = v / n; hw = 4 + (W2 - 4) * (q ** 1.35)
        for X in range(int(x - hw), int(x + hw) + 1):
            u = (X - x) / hw; up = 8 * abs(u) ** 4 * q; Y = zt - n - 1 + v - up; f = 0 if u < -.42 else 1 if u < .42 else 2; k = (u * hw / (1.6 + q * 2.4)) % 1; c.px(X, Y, TILE[0] if abs(abs(u) - .42) * hw < 1.1 else ramp(TILE, (.22, .40, .58)[f] + (.22 if k > .6 else 0) - q * .05)); v == n and [c.px(X, Y + j, TILE[3 if j < 2 else 4]) for j in (1, 2, 3)]
    for j, (w_, q) in enumerate(((5, 1), (3, 0), (4, 1), (2, 0), (1, 0))): c.rect(x - w_, zt - n - 3 - j * 3, x + w_ + 1, zt - n - j * 3, lambda X, Y: STONE[q if X < x + 1 else q + 1])
def lantern(c, x, y, col):
    """물가의 연꽃등(유등)"""
    C = P({'pink': 'ffe8f0 fcb0cc f078a8 b84878', 'gold': 'fff8d0 fce078 f0b040 b87020', 'blue': 'e8f8ff a8d8fc 68a8ec 3868b0'}[col]); c.ell(x, y + 1, 13, 5, lambda u, v, X, Y: mix(c.get(X, Y), C[1], .45 * (1 - (u * u + v * v)))); c.ell(x, y, 9, 3, mul(C[3], .7))
    for (dx, dy, rx, ry, q) in ((-6, -4, 3.4, 5, 2), (6, -4, 3.4, 5, 2), (-3, -6, 3.6, 6.4, 1), (3, -6, 3.6, 6.4, 1), (0, -5, 3.8, 6.8, 0)): c.ell(x + dx, y + dy, rx, ry, lambda u, v, X, Y: C[min(3, q + (1 if v > .4 or abs(u) > .72 else 0))])
    c.ell(x, y - 6, 2, 2.6, H('fffce0'))
def statue(c, x, y):
    """손을 잡은 서동과 선화공주(청동상)와 화강암 받침. (x,y)=받침 아래 가운데"""
    B = P('d8e8d0 9cc0a4 688c7c 446458 283c3c 182428'); c.shade(x + 5, y, 32, 6)
    for k, (w, h, q) in enumerate(((29, 6, 1), (25, 11, 0))):
        c.rect(x - w, y - h, x + w, y, lambda X, Y: STONE[0] if Y == y - h else ramp(STONE, .16 + (X - x + w) / (2 * w) * .5 + (noise(X // 2, Y // 2, 5) - .5) * .14)); y -= h
    c.rect(x - 12, y + 3, x + 12, y + 9, lambda X, Y: H('38343c') if Y % 3 else H('c8a860')); L, R = x - 11, x + 11
    def shp(pts, t=0.): c.poly(pts, lambda X, Y: ramp(B, t + .1 + (X - min(p[0] for p in pts)) / max(1, max(p[0] for p in pts) - min(p[0] for p in pts)) * .62 + (noise(X, Y // 2, 7) - .5) * .12))
    shp([(L - 5, y), (L - 6, y - 14), (L - 7, y - 28), (L - 4, y - 32), (L + 5, y - 32), (L + 7, y - 27), (L + 6, y - 13), (L + 6, y)]); c.rect(L - 1, y - 13, L + 1, y, B[4]); c.line([(L - 6, y - 17), (L + 6, y - 17)], B[4], 1)      # 서동: 저고리와 바지
    shp([(L - 7, y - 30), (L - 11, y - 20), (L - 9, y - 14), (L - 6, y - 18), (L - 5, y - 28)]); c.ell(L, y - 38, 5.6, 6.4, lambda u, v, X, Y: ramp(B, .18 + u * .3 + v * .2)); c.ell(L, y - 42, 5.8, 3.6, B[3]); c.ell(L, y - 47, 2.6, 2.8, B[2])
    shp([(R - 11, y), (R - 7, y - 16), (R - 5, y - 24), (R - 5, y - 30), (R + 4, y - 30), (R + 6, y - 24), (R + 8, y - 16), (R + 12, y)], .02)                                                                    # 선화공주: 긴 치마
    for k in (-6, -1, 4, 8): c.line([(R + k * .5, y - 20), (R + k, y - 1)], B[3])
    c.line([(R - 6, y - 21), (R + 6, y - 21)], B[4], 1); c.ell(R, y - 36, 5.2, 6, lambda u, v, X, Y: ramp(B, .14 + u * .3 + v * .2)); c.ell(R + 1, y - 40, 6, 3.4, B[3]); c.ell(R + 5, y - 35, 2.6, 5, B[4]); c.px(R - 4, y - 44, B[0]); c.line([(R - 3, y - 43), (R + 4, y - 45)], H('d8b860'))
    c.line([(L + 6, y - 28), (x, y - 19)], B[1], 3); c.line([(R - 6, y - 27), (x, y - 19)], B[2], 3); c.ell(x, y - 19, 2.6, 2.4, B[0])                                              # 맞잡은 손
def park():
    import pixel_hd5 as PH5
    c = Cv(base(SRC + '/a2.d')); Y, X = np.mgrid[:W, :W]; o = c.A.copy(); from scipy import ndimage as ND
    walk = (np.abs(o[..., 0] - o[..., 1]) < 14) & (o[..., 2] > o[..., 0] + 12) & (o[..., 0] > 80) & (o[..., 0] < 175); sh = walk & (o[..., 0] < 134); A = smooth(3, 8)      # sh: 덤불 밑 보랏빛 그늘
    # 둘레길: 보도블록(밝은 테두리 돌 + 엷은 줄눈)
    ed = walk & ~ND.binary_erosion(walk, iterations=5, border_value=1); PV = P('c8c4c4 b4b0b4 a29ea6 8c8894')
    def pave(x, y):
        if ed[y, x]: return PV[0] if (x + y) % 11 else PV[2]
        i, j = x // 14 + (y // 9 % 2) * 0, y // 9; u = (x + (j % 2) * 7) % 14; return PV[3] if u == 0 or y % 9 == 0 else ramp(PV, .36 + (noise((x + (j % 2) * 7) // 14, j, 4) - .5) * .30 + (A[y, x] - .5) * .3)
    c.fill(walk, pave); [c.dim(x, y, .74) for y, x in np.argwhere(sh)]
    # 왼쪽 위 긴 의자 자리 → 서동선화 상, 이름돌
    m = np.zeros((W, W), bool); m[0:66, 26:96] = True; heal(c, m, treemask(o) | walk | (o[..., 0] > 150) & (o[..., 1] < 190), 7); g = np.zeros((W, W), bool); g[62:92, 34:76] = (o[62:92, 34:76, 0] > 150); heal(c, g, walk, 9)
    for i, (x, y, r) in enumerate(((36, 18, 20), (66, 12, 22), (94, 20, 18))): ball(c, x, y, r, r * .95, sd=i + 5, pal=P('8cc030 5c9c1c 387c14 1c5c10 0c400c 042808'))
    for i, (x, y) in enumerate(((36, 62), (98, 58), (30, 82), (92, 74))): ball(c, x, y, 11, 8, sd=i, spots=(H('f88cc4'), H('d84c98')))
    statue(c, 64, 82)
    # 연못: 물 위 데크길(위 둘레길 → 아래 둘레길), 정자, 연꽃, 유등
    M, E = deckway(c, [(206, 90), (206, 164), (244, 164), (244, 240)], 36)                               # 걸어서 건널 수 있다(walk_park)
    pavilion(c, 116, 206, 30)
    for i, (x, y, r, f) in enumerate(((80, 190, 7, 0), (110, 238, 8, 1), (126, 248, 7, 0), (92, 252, 8, 0), (142, 256, 8, 2), (158, 248, 6, 0), (166, 262, 8, 1), (118, 266, 7, 0), (142, 128, 7, 0), (162, 130, 8, 1), (152, 146, 6, 0), (236, 140, 6, 0), (270, 158, 6, 0), (268, 180, 7, 2), (270, 200, 6, 0), (178, 196, 6, 0), (196, 212, 8, 1), (184, 226, 6, 0), (208, 226, 6, 0), (82, 222, 7, 2))): lily(c, x, y, r, f, i)
    for x, y, q in ((172, 176, 'pink'), (212, 202, 'gold'), (158, 222, 'blue'), (172, 146, 'gold')): lantern(c, x, y, q)
    duck(c, 158, 192, -1); duck(c, 172, 204, -1, False)
    # 둘레 덤불에 철쭉, 오른쪽 아래 이름표
    hedge = (o[..., 1] > 90) & (o[..., 0] < 130) & (o[..., 2] < 60) & (Y > 80) & (Y < 294) & (X > 46) & (X < 304)
    for i in range(60):
        x, y = int(48 + noise(i, 1, 5) * 254), int(82 + noise(i, 2, 7) * 210)
        if hedge[y, x] and hedge[min(W - 1, y + 5), x] and not M[y, x]: [c.ell(x + u, y + v, 2, 1.7, lambda a, b, p, q: H('fc9cd0') if b < 0 else H('d85ca4')) for u, v in ((0, 0), (5, 2), (-4, 3), (2, 6))]
    sign(c, 212, 342, PH5.NAME, '서동공원', 2, bg=('8c5830', '7c4a26'), ink='fff4d0', legs=9, rim='5c3418', wood=True)
    return c
WALK = {4: ((25, 21, 28, 30),), 6: ((25, 11, 27, 22), (25, 19, 32, 22), (30, 19, 32, 32))}                     # 새로 걸을 수 있게 된 칸(왼쪽, 위, 오른쪽, 아래): 익산천 징검다리, 서동공원 데크
def walkmap(k):
    im = Image.open(f'{SRC}/a{k}.d'); a = im.convert('RGBA'); px = a.load(); [px.__setitem__((x, y), (0, 0, 0, 255)) for x0, y0, x1, y1 in WALK[k] for y in range(y0, y1) for x in range(x0, x1)]; q = a.convert('RGB').convert('P', palette=Image.ADAPTIVE, colors=2); q.save(f'{mod}/a{k}.d', format='PNG', optimize=True)
SCENES = {'museum': museum, 'cheon': cheon, 'mountain': mountain, 'park': park}
CURVE = ((0, 0), (40, 36), (85, 72), (128, 110), (171, 148), (200, 176), (225, 200), (245, 220), (255, 230))          # 안쪽 지도: 원작 a0~a3 의 밝기(평균 126~163, 95% 172~214)
def tone(c, raw=False):
    """새로 찍은 칸만 원작의 밝기·색 진하기로 가라앉히고(색표에 맞춘 색과 반씩) 고운 디더 테두리를 두른다"""
    import harmony as HA
    if raw: return border(c.A)
    A = np.dstack([np.clip(c.A, 0, 255), np.full((c.h, c.w), 255.)]); m = c.new; q = HA.soften(A, np.where(c.keep, 1.1, .66), .75); r = A[..., :3].copy(); r[m] = HA.tone(q[m], CURVE, .94)
    Y, X = np.mgrid[:c.h, :c.w]; d = ((X + Y) % 2 * 2 - 1) * 3.2 * (~c.keep); r[m] += d[m][:, None]; return border(np.clip(r, 0, 255))
def main():
    """네 장과 딸린 조각을 모두 써 둔다"""
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(4) as ex:
        for (name, _), A in zip(JOBS, ex.map(render, JOBS)):
            im = Image.fromarray(A.astype(np.uint8)); write(name, im.crop((218, 58, 272, 112)) if name == 'a93' else im)
    top, low = Image.new('RGBA', (220, 34)), Image.new('RGBA', (220, 72))                              # 공룡 로봇: 위쪽 17줄(110x17) + 아래쪽 18줄씩 걸음 둘(110x36), 왼쪽 보기는 거울상
    for i in (0, 1):
        r = rgba(dino(i)); l = r.transpose(Image.FLIP_LEFT_RIGHT)
        for x, q in ((0, r), (110, l)): (i == 0) and top.paste(q.crop((0, 0, 110, 34)), (x, 0)); low.paste(q.crop((0, 34, 110, 70)), (x, i * 36))
    write('a46', top); write('a56', low); write('e_7', rgba(ending())); [walkmap(k) for k in WALK]
JOBS = (('a0', 'cheon'), ('a1', 'mountain'), ('a2', 'park'), ('a3', 'museum'), ('a93', 'broken'))
def render(j): return tone(museum(True) if j[1] == 'broken' else SCENES[j[1]]())
if __name__ == '__main__' and len(sys.argv) < 2: main(); print('안쪽 지도 4장, 공룡 로봇, 결말 그림')
if __name__ == '__main__' and len(sys.argv) > 2 and sys.argv[1] == 'ending': q = rgba(ending()); q.resize((q.width * 8, q.height * 8), 0).convert('RGB').save(sys.argv[2])
if __name__ == '__main__' and len(sys.argv) > 2 and sys.argv[1] == 'dino':
    L = [rgba(dino(i)) for i in (0, 1)]; T = Image.new('RGBA', (230, 72), (120, 160, 70, 255)); [T.alpha_composite(q, (i * 114 + 2, 1)) for i, q in enumerate(L)]; T.resize((230 * 7, 72 * 7), 0).convert('RGB').save(sys.argv[2])
if __name__ == '__main__' and len(sys.argv) > 2 and sys.argv[1] in SCENES:
    o = sys.argv[3:]; c = SCENES[sys.argv[1]](*([True] if 'broken' in o else [])); Image.fromarray(tone(c, 'raw' in o).astype(np.uint8)).resize((W * 3, W * 3), 0).save(sys.argv[2])
