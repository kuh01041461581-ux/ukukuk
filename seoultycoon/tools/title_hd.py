"""제목 그림(1.m) — 원작의 구도·만화풍(남색 외곽선, 둥근 언덕, 구름, 먹구름·회오리)은 그대로 두고 서울 명소를 익산 명소로 바꿔 그린다.
63빌딩→미륵사지 석탑, 무역센터→익산시청, 남산타워→미륵산 송신탑, 서울역→보석박물관, 숭례문→백제왕궁, 왼쪽 건물들→나바위성당, 전철→KTX.
좌표는 모두 원작 그림(176x178) 기준 화소. 8배로 그려 2배·1배로 줄인다. python3 -I tools/title_hd.py [미리보기.png]"""
import sys, os, io, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
import pixup
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OX, W, H, K = 32, 240, 178, 8; OUT = (16, 22, 42)
def hx(s): return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
def C(c): return np.array(hx(c) if isinstance(c, str) else c, np.float32)
def spline(P, n=10):
    """점들을 부드럽게 잇는다(캣멀롬)"""
    P = [np.array(p, float) for p in P]; Q = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]; r = []
    for i in range(1, len(Q) - 2):
        a, b, c, d = Q[i - 1:i + 3]
        for t in np.linspace(0, 1, n, endpoint=False): r.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    r.append(P[-1]); return [tuple(p) for p in r]
class Pic:
    def __init__(s, base): s.A = base.astype(np.float32)
    def _box(s, pts, m=2.):
        x = [p[0] + OX for p in pts]; y = [p[1] for p in pts]; return max(0, int((min(x) - m) * K)), max(0, int((min(y) - m) * K)), min(W * K, int((max(x) + m) * K) + 1), min(H * K, int((max(y) + m) * K) + 1)
    def mask(s, pts, w=0, close=True):
        x0, y0, x1, y1 = s._box(pts, 2 + w)
        if x1 <= x0 or y1 <= y0: return None
        im = Image.new('L', (x1 - x0, y1 - y0)); d = ImageDraw.Draw(im); q = [((p[0] + OX) * K - x0, p[1] * K - y0) for p in pts]
        if not w: d.polygon(q, fill=255)
        else:
            q = q + ([q[0]] if close else []); r = w * K / 2; d.line(q, fill=255, width=max(1, round(w * K)), joint='curve'); [d.ellipse((a - r, b - r, a + r, b + r), fill=255) for a, b in (q if w > .5 else [])]
        return (x0, y0, x1, y1), np.asarray(im) > 127
    def put(s, bm, c0, c1=None, g=None, a=1.):
        if bm is None: return
        (x0, y0, x1, y1), m = bm; c0 = C(c0); R = s.A[y0:y1, x0:x1]
        if c1 is None: v = np.broadcast_to(c0, R.shape)
        else:                                              # g = ((x,y) 처음색, (x,y) 끝색)
            Y, X = np.mgrid[y0:y1, x0:x1] / K; X = X - OX; (ax, ay), (bx, by) = g; dx, dy = bx - ax, by - ay; t = np.clip(((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy), 0, 1)[..., None]; v = c0 + (C(c1) - c0) * t
        R[m] = R[m] * (1 - a) + v[m] * a
    def poly(s, pts, c0, c1=None, g=None, ol=1.15, oc=OUT, a=1.):
        if c1 is not None and g is None: y = [p[1] for p in pts]; x = [p[0] for p in pts]; mx = (min(x) + max(x)) / 2; g = ((mx, min(y)), (mx, max(y)))
        s.put(s.mask(pts), c0, c1, g, a); ol and s.line(pts, oc, ol, True)
    def line(s, pts, c, w=1., close=False, a=1.): s.put(s.mask(pts, w, close), c, a=a)
    def ell(s, x, y, rx, ry, c0, c1=None, ol=1.15, oc=OUT, a=1., rot=0.):
        n = 40; cr, sr = math.cos(rot), math.sin(rot); p = [(x + rx * math.cos(t) * cr - ry * math.sin(t) * sr, y + rx * math.cos(t) * sr + ry * math.sin(t) * cr) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]; s.poly(p, c0, c1, None, ol, oc, a)
class Frame:
    """건물마다 두는 비스듬한 틀: e1=오른쪽 앞, e2=왼쪽 앞, 위쪽은 lean(도)만큼 기울고 위로 갈수록 grow 만큼 벌어진다"""
    def __init__(s, x, y, lean=0., e1=(.94, .36), e2=(-.97, .30), grow=0.):
        t = math.radians(lean); s.o = (x, y); s.u = (math.sin(t), -math.cos(t)); s.gr = grow; c, d = math.cos(t * .6), math.sin(t * .6); s.e1 = (e1[0] * c - e1[1] * d, e1[0] * d + e1[1] * c); s.e2 = (e2[0] * c - e2[1] * d, e2[0] * d + e2[1] * c)
    def __call__(s, p, q, z): k = 1 + s.gr * z; return s.o[0] + (p * s.e1[0] + q * s.e2[0]) * k + z * s.u[0], s.o[1] + (p * s.e1[1] + q * s.e2[1]) * k + z * s.u[1]
    def L(s, a, b, u0, u1, z0, z1): return [s(a * 0 + u0, b, z0), s(u1, b, z0), s(u1, b, z1), s(u0, b, z1)]          # 왼쪽 앞면(q=b): u 는 p 방향
    def R(s, a, b, u0, u1, z0, z1): return [s(a, u0, z0), s(a, u1, z0), s(a, u1, z1), s(a, u0, z1)]                  # 오른쪽 앞면(p=a): u 는 q 방향
    def T(s, a0, a1, b0, b1, z): return [s(a0, b0, z), s(a1, b0, z), s(a1, b1, z), s(a0, b1, z)]
def box(c, F, a0, a1, b0, b1, z0, z1, top, left, right, ol=1.15, l2=None, r2=None):
    f = F(a1, b1, z0); h = F(a1, b1, z1); c.poly(F.L(0, b1, a0, a1, z0, z1), left, l2, l2 and (h, f), ol); c.poly(F.R(a1, 0, b0, b1, z0, z1), right, r2, r2 and (h, f), ol); c.poly(F.T(a0, a1, b0, b1, z1), top, ol=ol)
# ---------------------------------------------------------------- 명소
def pagoda(c):
    """미륵사지 석탑(동탑 9층): 넓은 바닥에서 층층이 좁아지는 돌탑, 끝이 살짝 들린 지붕돌, 1층 문"""
    F = Frame(53.5, 98, -4, grow=.0); LT, LD, SH, SD, TP = 'faf2dc', 'ddcfac', 'b0a184', '857860', 'fffaea'
    box(c, F, -16.4, 16.4, -16.4, 16.4, -4, 0, 'f0e8d0', 'e2d6b8', 'a2947a'); z = 0; a = 13.4
    for i in range(9):
        h = 9.2 if i == 0 else 3.7 - i * .1; o = 3.1 - i * .16; t = 1.9 - i * .05
        c.poly(F.L(0, a, -a, a, z, z + h), LT, LD, (F(0, a, z + h), F(0, a, z)), 1.); c.poly(F.R(a, 0, -a, a, z, z + h), SH, SD, (F(a, 0, z + h), F(a, 0, z)), 1.)
        if i == 0:                                         # 1층: 기둥과 가운데 문
            for u in (-.62, .62): c.line([F(u * a, a, z), F(u * a, a, z + h)], '9a8250', .7); c.line([F(a, u * a, z), F(a, u * a, z + h)], '6a5836', .7)
            c.poly(F.L(0, a, -3.4, 3.4, z, z + 6.6), '4a3a28', ol=.8); c.poly(F.R(a, 0, -3.4, 3.4, z, z + 6.6), '2c2220', ol=.8); c.line([F(-a, a, z + 7.6), F(a, a, z + 7.6)], 'fffbe8', .6)
        else:
            for u in (-.36, .36): c.line([F(u * a, a, z), F(u * a, a, z + h)], 'b39c68', .5); c.line([F(a, u * a, z), F(a, u * a, z + h)], '6a5836', .5)
        z += h; b = a + o; up = 1.5 - i * .07               # 지붕돌: 처마 끝이 들린다
        c.poly([F(-b, b, z + up), F(-b * .6, b, z + .15), F(b * .6, b, z + .15), F(b, b, z + up), F(b, b, z + t + up), F(b * .55, b, z + t), F(-b * .55, b, z + t), F(-b, b, z + t + up)], 'f8eed2', 'c4b592', (F(0, b, z + t), F(0, b, z)), 1.)
        c.poly([F(b, -b, z + up), F(b, -b * .6, z + .15), F(b, b * .6, z + .15), F(b, b, z + up), F(b, b, z + t + up), F(b, b * .55, z + t), F(b, -b * .55, z + t), F(b, -b, z + t + up)], '9c8d70', '736650', (F(b, 0, z + t), F(b, 0, z)), 1.)
        z += t; a2 = a - 1.02 if i else a - 1.5
        c.poly([F(-b, b, z + up), F(-b * .55, b, z), F(b * .55, b, z), F(b, b, z + up), F(a2, a2, z + 1.1), F(-a2, a2, z + 1.1)], TP, 'eee2c4', (F(0, a2, z), F(0, b, z)), .8); c.poly([F(b, -b, z + up), F(b, -b * .55, z), F(b, b * .55, z), F(b, b, z + up), F(a2, a2, z + 1.1), F(a2, -a2, z + 1.1)], 'c8b896', ol=.8)
        z += .9; a = a2
    c.poly(F.T(-a, a, -a, a, z), TP, ol=.8); z += .2       # 상륜부
    box(c, F, -3.2, 3.2, -3.2, 3.2, z, z + 2.6, 'fff6d8', 'eadcae', 'a08a58', .9); z += 2.6; x, y = F(0, 0, z); c.ell(x, y - 1.2, 3.6, 2.4, 'fff3cc', 'b39c68', .9)
    for j in range(5): x, y = F(0, 0, z + 4.4 + j * 2.5); c.ell(x, y, 3.1 - j * .42, 1.35, 'ffe27a', 'b07c1c', .85)
    x, y = F(0, 0, z + 16.6); c.line([F(0, 0, z + 13), F(0, 0, z + 20)], OUT, 1.5); c.ell(x, y, 1.9, 1.9, 'fff0a8', 'd89a20', .9); x, y = F(0, 0, z + 20.4); c.ell(x, y, 1.1, 1.3, 'ffe27a', ol=.8)
def cityhall(c):
    """익산시청: 흰 10층 본관, 층마다 푸른 창 띠, 옥상 태양광판, 이마에 시 상징"""
    F = Frame(101, 84, 4, e1=(.95, .30), e2=(-.93, .36), grow=.0022); a, b, h = 5.6, 7.4, 53
    c.poly(F.L(0, b, -a, a, 0, h), 'ffffff', 'cfe0ec', (F(0, b, h), F(0, b, 0))); c.poly(F.R(a, 0, -b, b, 0, h), '5fa8d8', '2c6ea8', (F(a, 0, h), F(a, 0, 0)))
    for i in range(10):
        z = 3 + i * 4.3; c.poly(F.L(0, b, -a + .9, a - .9, z, z + 2.3), '2f86c0', '63b4e4', (F(-a, b, z), F(a, b, z)), 0); c.poly(F.R(a, 0, -b + .6, b - .5, z, z + 2.4), '9fdcfa', '4a94cc', (F(a, b, z), F(a, -b, z)), 0); c.line([F(a, -b, z + 3.3), F(a, b, z + 3.3)], '1d5488', .5)
    for u in (-.33, .33): c.line([F(u * a, b, 0), F(u * a, b, 45.6)], 'f4f9fc', .7)
    c.line(F.L(0, b, -a, a, 0, h), OUT, 1.15, True); c.line(F.R(a, 0, -b, b, 0, h), OUT, 1.15, True)
    for i, q in enumerate(('e8463c', 'f5b41c', '58b848', '2f6cc0')): c.line([F(-3.2 + i * .5, b, 50.6 - i * 1.1), F(3.2 - i * .1, b, 50.6 - i * 1.1)], q, .95)
    c.poly(F.T(-a, a, -b, b, h), 'e6eef4'); c.poly(F.T(-a + 1.3, a - 1.3, -b + 1.6, b - 1.6, h + .6), '2c5ca0', '5a94d4', (F(-a, 0, h), F(a, 0, h)), .8)
    for u in (-.4, 0, .4): c.line([F(-a + 1.4, u * b, h + .6), F(a - 1.4, u * b, h + .6)], '9cc4ee', .4)
    x, y = F(-a + 1, b - 1.4, h); c.line([(x, y), (x, y - 9.6)], OUT, 1.2); c.poly(spline([(x, y - 9.6), (x + 3, y - 8.8), (x + 6.4, y - 9.8)], 4) + spline([(x + 6.4, y - 5), (x + 3, y - 4.2), (x, y - 5)], 4), 'ffffff', ol=.9); c.ell(x + 3.1, y - 7, 1.4, 1.4, 'e8463c', '2f6cc0', 0)
def mountain(c):
    """미륵산: 넓게 뻗은 능선과 바위, 꼭대기 송신탑"""
    top = spline([(100, 60), (105, 47), (109.6, 38), (113.4, 31), (117.6, 26.4), (121.4, 24.8), (125.2, 27), (128.6, 31.6), (131.6, 33.4), (134.6, 32.6), (138, 35.6), (141.4, 41), (145.6, 46), (150, 54), (154, 66)], 6)
    c.poly(top + [(154, 90), (100, 90)], 'a8e070', '3f9a48', ((114, 24), (136, 62)), 1.3)
    c.poly(spline([(121.6, 25.4), (126, 28.6), (129.4, 34), (131.6, 40), (133.6, 50), (131, 60), (127.6, 50), (125, 41), (122.4, 33)], 5), '68b852', '4a9c46', ol=0); c.poly(spline([(135, 33.4), (138.6, 37.4), (142.6, 44), (147, 52), (149, 64), (141, 60), (138, 48), (136, 40)], 5), '56a84c', '3c8c42', ol=0)
    c.poly(spline([(110.6, 41), (114.6, 32.4), (120, 27), (119, 33), (115, 41), (111.6, 47)], 5), 'd4f49c', ol=0); c.poly(spline([(129.4, 38), (132.4, 35.4), (134.4, 35.4), (134.8, 40), (132.8, 43)], 5), 'c4ec90', ol=0)
    for q in ([(117, 33), (118.6, 30.4), (120.4, 29.6), (122.4, 31), (123.4, 34), (121, 33.4), (119.6, 35)], [(125.4, 36), (126.8, 32.6), (128.8, 34), (130, 37.6), (128, 37)], [(113.4, 42.4), (114.6, 39), (116.8, 37.8), (118, 40.6), (116, 41.4)], [(134, 41), (135.6, 37.4), (137.6, 38.6), (138.8, 42.6), (136.4, 41.6)], [(141.4, 50), (142.6, 47), (144.6, 48), (145.6, 51.4), (143.4, 50.8)], [(121, 44.4), (122.4, 41), (124.6, 42), (125.4, 45), (123, 44.6)]): c.poly(q, 'f8f5ea', 'a09c90', ((min(p[0] for p in q), 0), (max(p[0] for p in q), 0)), .65, oc='56664e')      # 바위
    F = Frame(121.4, 26, 6)                                 # 송신탑: 붉은·흰 띠
    for i in range(6): z = i * 2.6; w0, w1 = 2.1 - i * .24, 2.1 - (i + 1) * .24; (ax, ay), (bx, by) = F(0, 0, z), F(0, 0, z + 2.6); c.poly([(ax - w0, ay), (ax + w0, ay), (bx + w1, by), (bx - w1, by)], 'e8402c' if i % 2 == 0 else 'ffffff', ol=.8)
    c.line([F(0, 0, 15.6), F(0, 0, 21)], OUT, 1.5); c.line([F(0, 0, 15.6), F(0, 0, 20.4)], 'ff6a50', .7); x, y = F(0, 0, 9); c.ell(x + 2.6, y, 1.5, 1.8, 'f4f8fa', 'a8b4c0', .8)
def palace(c):
    """백제왕궁 전각: 푸른 기와 팔작지붕과 황금 치미, 붉은 기둥, 돌 기단"""
    f = lambda u, z: (117 + u * .955 + z * .10, 96.4 - u * .275 - z)      # u=정면을 따라 오른쪽 위로, z=높이
    c.poly([f(-3, -3.4), f(31.5, -3.4), f(31.5, .6), f(-3, .6)], 'f0ead6', 'b6ad98', (f(0, .6), f(0, -3.4))); c.line([f(-2.4, -1.4), f(31, -1.4)], '8a8270', .5)
    c.poly([f(0, .6), f(29, .6), f(29, 15), f(0, 15)], 'fffaf0', 'e6dcc4', (f(0, 15), f(0, 0)))
    for i in range(5):
        u = .9 + i * 5.7
        if i == 2: c.poly([f(u + .9, .6), f(u + 4.8, .6), f(u + 4.8, 10.6), f(u + .9, 10.6)], '4a2c20', ol=.7); c.line([f(u + 2.85, .6), f(u + 2.85, 10.6)], 'c89040', .6)
        else:
            c.poly([f(u + .9, 3), f(u + 4.8, 3), f(u + 4.8, 10.6), f(u + .9, 10.6)], '4fae84', '2c7a5c', ol=.7)
            for v in (1.9, 2.85, 3.8): c.line([f(u + v, 3), f(u + v, 10.6)], 'c8f0d0', .4)
            c.line([f(u + .9, 6.8), f(u + 4.8, 6.8)], 'c8f0d0', .4)
    for i in range(6): u = .7 + i * 5.6; c.poly([f(u - .85, .6), f(u + .85, .6), f(u + .85, 14), f(u - .85, 14)], 'ea5a3c', 'a82c20', (f(u - .85, 7), f(u + .85, 7)), .6)
    c.poly([f(-1.6, 12.4), f(30.6, 12.4), f(30.6, 16), f(-1.6, 16)], '2c8a70', ol=.8); [c.ell(*f(-.2 + j * 2.4, 14.2), .7, .7, 'ffd860' if j % 2 else 'f06a4a', ol=0) for j in range(13)]
    ev = spline([(110.4, 80.6), (118.5, 82.2), (130, 78.6), (141, 73.6), (150.4, 67.8)], 8); rl, rr = (118, 60.4), (140.4, 53.8)      # 처마 곡선과 용마루
    side = spline([rr, (144.6, 60.4), (150.4, 67.8)], 5); ls = spline([(110.4, 80.6), (114.8, 71), rl], 5)
    c.poly(ev + side[::-1] + ls[::-1][:1], '6cc4e6', '2874a4', ((126, 57), (133, 80)), 1.3)
    n = 15
    for i in range(1, n): t = i / n; e = ev[int(t * (len(ev) - 1))]; r = (rl[0] + (rr[0] - rl[0]) * t, rl[1] + (rr[1] - rl[1]) * t); m = ((r[0] * .55 + e[0] * .45) , (r[1] * .5 + e[1] * .5) + 1.1); c.line(spline([r, m, e], 5), '1f5f8c', .75); c.line([(p[0] + .75, p[1]) for p in spline([r, m, e], 5)], 'a4e4f8', .4)
    c.line(ev, OUT, 2.5); c.line([(x, y - .1) for x, y in ev], 'e4eef0', .9); c.line(ls, OUT, 2.6); c.line(ls, 'dce8ec', 1.1); c.line(side, OUT, 2.4); c.line(side, 'b4c8d4', 1.); c.line([rl, rr], OUT, 3.6); c.line([rl, rr], 'f0f6f6', 1.9)
    for (x, y), d in ((rl, -1), (rr, 1)): c.poly(spline([(x - d * 1.8, y + 1.2), (x + d * 1.4, y + .8), (x + d * 2.6, y - 2.4), (x + d * 1.2, y - 5.2), (x - d * 1.6, y - 5.6), (x + d * .2, y - 3.4), (x - d * 1.2, y - 1.6)], 4), 'ffe27a', 'c88a1c', ol=.9)
def museum(c):
    """보석박물관: 유리 피라미드와 비스듬한 지붕의 흰 전시관, 앞마당의 큰 보석"""
    F = Frame(108, 113, 3, e1=(.80, .40), e2=(-.93, .37))    # 흰 전시관
    c.poly([F(-9, 9.6, 0), F(9.5, 9.6, 0), F(9.5, 9.6, 12), F(-9, 9.6, 20)], 'ffffff', 'cdd9e2', (F(0, 9.6, 24), F(0, 9.6, 0))); c.poly([F(9.5, 9.6, 0), F(9.5, -9, 0), F(9.5, -9, 12), F(9.5, 9.6, 12)], 'aebccb', '7a8aa0', (F(9.5, 0, 12), F(9.5, 0, 0)))
    c.poly([F(-10.6, 11, 21.4), F(11, 11, 12), F(11, -10.4, 12), F(-10.6, -10.4, 21.4)], '5a6c86', '39465e', (F(-9, 0, 20), F(9, 0, 12)), 1.2)
    for t in (.2, .4, .6, .8): c.line([F(-10.6 + 21.6 * t, 11, 21.4 - 9.4 * t), F(-10.6 + 21.6 * t, -10.4, 21.4 - 9.4 * t)], '8c9eb8', .5)
    for u in (-6.4, -1.4, 3.6): c.poly(F.R(9.5, 0, u - 1.8, u + 1.8, 2, 8.6), '7cd4f0', '2c84b8', ol=.7)
    A, B, D, E = (89.6, 58.6), (60, 106), (84, 130.4), (114.6, 114.6)                                             # 유리 피라미드: 꼭대기, 왼쪽, 앞, 오른쪽
    c.poly([(B[0] - 2.4, B[1] + 1.2), (B[0] - 2.4, B[1] + 4), (D[0], D[1] + 4), (E[0] + 2.4, E[1] + 3), (E[0] + 2.4, E[1]), D], 'e8ecee', 'a4acb8')
    c.poly([A, B, D], 'effffc', '6cd8dc', (A, ((B[0] + D[0]) / 2, (B[1] + D[1]) / 2)), 1.4); c.poly([A, D, E], '5cb0c4', '2a6c8c', (A, ((E[0] + D[0]) / 2, (E[1] + D[1]) / 2)), 1.4)
    mix = lambda p, q, t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
    c.poly([mix(A, B, .16), mix(A, B, .5), mix(A, mix(B, D, .3), .62), mix(A, mix(B, D, .3), .16)], 'ffffff', ol=0, a=.75); c.poly([mix(A, mix(B, D, .48), .3), mix(A, mix(B, D, .48), .94), mix(A, mix(B, D, .6), .94), mix(A, mix(B, D, .6), .3)], 'ffffff', ol=0, a=.55); c.poly([mix(A, mix(D, E, .35), .3), mix(A, mix(D, E, .35), .9), mix(A, mix(D, E, .55), .9), mix(A, mix(D, E, .55), .3)], '8ce0ec', ol=0, a=.5)
    for i in range(1, 6): t = i / 6; c.line([mix(A, B, t), mix(A, D, t)], '3c98ac', .6); c.line([mix(A, D, t), mix(A, E, t)], '184c6c', .6)
    for i in range(1, 5): t = i / 5; c.line([A, mix(B, D, t)], '3c98ac', .5); c.line([A, mix(D, E, t)], '184c6c', .5)
    c.line([A, B], OUT, 1.5); c.line([A, D], OUT, 1.5); c.line([A, E], OUT, 1.5); c.line([mix(A, D, .04), mix(A, D, .98)], 'dffcff', .55)
    c.poly([mix(D, B, .28), mix(D, B, .52), (mix(D, B, .52)[0] + .4, mix(D, B, .52)[1] - 8), (mix(D, B, .28)[0] + .6, mix(D, B, .28)[1] - 8.6)], '1c3a5c', ol=.9)      # 문
    x, y = 66.4, 119.4                                                                                              # 큰 보석
    c.poly([(x - 7.4, y + 7.6), (x + 6.4, y + 7), (x + 8.4, y + 10.4), (x - 9.4, y + 11)], 'eef0f2', 'a8aebc'); G = [(x - 9.6, y - 3.4), (x - 5, y - 8.6), (x + 5, y - 9), (x + 9.4, y - 4.2), (x + .2, y + 8.6)]; c.poly(G, '3c8cf4', '1c4cc4', ol=1.4); mL, mR = (x - 3.4, y - 3.2), (x + 3.6, y - 3.6)
    c.poly([G[0], G[1], mL], 'a8dcff', ol=.6); c.poly([G[1], G[2], mR, mL], 'e4f8ff', ol=.6); c.poly([G[2], G[3], mR], '5ca8f8', ol=.6); c.poly([G[0], mL, G[4]], '5cb4fc', ol=.6); c.poly([mL, mR, G[4]], '8cd4ff', '2c74e0', ol=.6); c.poly([mR, G[3], G[4]], '1c50c0', ol=.6)
    for sx, sy, r in ((76.6, 108.6, 2.4), (74.6, 80, 2.4), (89.8, 57.6, 3.2)): c.line([(sx - r, sy), (sx + r, sy)], 'ffffff', .7); c.line([(sx, sy - r), (sx, sy + r)], 'ffffff', .7); c.ell(sx, sy, .9, .9, 'ffffff', ol=0)
def cathedral(c):
    """나바위성당: 붉은 벽돌 종탑과 뾰족지붕, 뒤로 한옥 지붕을 얹은 벽돌 본당"""
    F = Frame(41, 116, -9, e1=(.93, -.36), e2=(-.60, .36))                                                         # e1=본당 뒤쪽(오른쪽 위), 앞면은 왼쪽
    BL, BD, BS = 'e07a54', 'c05a3c', '9a4430'
    c.poly([F(0, 6, 0), F(22, 6, 0), F(22, 6, 14), F(0, 6, 14)], BD, BS, (F(0, 6, 7), F(22, 6, 7)))
    for i in range(4): u = 3.4 + i * 4.8; c.poly([F(u, 6, 2.6), F(u + 2.6, 6, 2.6), F(u + 2.6, 6, 8.4), F(u + 1.3, 6, 10.6), F(u, 6, 8.4)], '7cc4e8', '2c5c94', ol=.7); c.line([F(u + 3.75, 6, 0), F(u + 3.75, 6, 13)], '7c3426', .7)
    e0, e1, r0, r1 = F(-2.4, 8.2, 12.8), F(24.4, 8.2, 13.6), F(-1, -1, 25.5), F(22.6, -1, 26); ev = spline([e0, F(10, 8, 11.9), e1], 7); c.poly(ev + [r1, r0], '8a9cb4', '4c5a74', (r0, e0), 1.2)
    for i in range(1, 9): t = i / 9; c.line([(r0[0] + (r1[0] - r0[0]) * t, r0[1] + (r1[1] - r0[1]) * t), ev[int(t * (len(ev) - 1))]], '3a465c', .6)
    c.line(ev, OUT, 2.1); c.line(ev, 'd8e0e8', .8); c.line([r0, r1], OUT, 2.6); c.line([r0, r1], 'dfe7ee', 1.2)
    T = Frame(31.4, 124.6, -10, e1=(.86, -.32), e2=(-.80, -.30)); w, h = 11.4, 33.6                                   # 종탑: 앞 모서리가 가운데, 왼쪽 면이 밝다
    fl = lambda u0, u1, z0, z1: [T(0, u0, z0), T(0, u1, z0), T(0, u1, z1), T(0, u0, z1)]; fr = lambda u0, u1, z0, z1: [T(u0, 0, z0), T(u1, 0, z0), T(u1, 0, z1), T(u0, 0, z1)]
    c.poly(fl(0, w, 0, h), 'f0906a', BL, (T(0, 0, h), T(0, 0, 0))); c.poly(fr(0, w * .86, 0, h), BD, BS, (T(0, 0, h), T(0, 0, 0)))
    for z in range(2, 33, 3): c.line([T(0, .5, z), T(0, w - .5, z)], 'c86848', .4); c.line([T(.5, 0, z), T(w * .86 - .5, 0, z)], '80382a', .4)
    for z in (13.6, 23.4): c.poly(fl(-.4, w + .4, z, z + 1.7), 'fff2dc', ol=.7); c.poly(fr(-.4, w * .86 + .4, z, z + 1.7), 'cdb8a0', ol=.7)
    ar = lambda f, u0, u1, z0, z1: [f(u0, z0), f(u1, z0), f(u1, z1), f((u0 + u1) / 2, z1 + 2.6), f(u0, z1)]; gl, gr = (lambda u, z: T(0, u, z)), (lambda u, z: T(u, 0, z))
    c.poly(ar(gl, 3.4, 8, 0, 6.8), '5a2c20', ol=.8); c.poly(ar(gr, 3, 6.8, 0, 6.6), '40201a', ol=.8); x, y = T(0, 5.7, 19.2); c.ell(x, y, 2.1, 2.5, 'bfe8fa', '4c94c4', .8)
    c.poly(ar(gl, 2, 4.8, 26, 29.4), '3c2420', ol=.7); c.poly(ar(gl, 6.4, 9.2, 26, 29.4), '3c2420', ol=.7); c.poly(ar(gr, 3.2, 6.4, 26, 29.4), '2c1a18', ol=.7)
    m = (T(0, w, h)[0] + T(w * .86, 0, h)[0]) / 2; ap = T(w * .43, w * .5, h + 19)                                    # 뾰족지붕과 십자가
    c.poly([T(0, w + 1, h), T(-.8, -.8, h), ap], 'a4bcc4', '6c8c98', (ap, T(0, 5, h)), 1.2); c.poly([T(-.8, -.8, h), T(w * .86 + 1, 0, h), ap], '5c7884', '3c5260', (ap, T(4, 0, h)), 1.2); c.line([T(0, w * .62, h + .6), (ap[0] - .4, ap[1] + 4)], 'dcecf0', .6)
    q = lambda z: (ap[0] + math.sin(math.radians(-10)) * z, ap[1] - z); c.line([q(-1), q(6.6)], OUT, 1.9); c.line([(q(4.2)[0] - 2, q(4.2)[1] + .3), (q(4.2)[0] + 2, q(4.2)[1] - .3)], OUT, 1.9); c.line([q(0), q(6.2)], 'ffe27a', .8); c.line([(q(4.2)[0] - 1.6, q(4.2)[1] + .25), (q(4.2)[0] + 1.6, q(4.2)[1] - .25)], 'ffe27a', .8)
def ktx(c):
    """KTX: 뾰족하고 매끈한 앞머리, 흰 몸에 남색 창 띠와 파란 줄, 아래로 콘크리트 고가와 기둥"""
    n = 12; T_ = spline([(94, 121.4), (111, 115.6), (125.4, 107.6), (138, 98), (147, 90.4), (154.6, 86.4)], n); M = spline([(96, 130), (113.4, 124.6), (128.6, 116), (141.6, 105.4), (150.6, 96), (157.4, 90)], n); B = spline([(98, 149), (115, 142.6), (131.4, 132.6), (145.4, 119.8), (155, 106.4), (160.6, 94)], n)
    for px, py, h in ((84, 153, 13), (127, 134.6, 12.6), (150.6, 115, 8)): c.poly([(px - 2.6, py), (px + 3, py - 1), (px + 1.6, py + h), (px - 2.4, py + h + .6)], 'f2efe2', 'b4b2a4', ((px - 3, py), (px + 3, py)))
    dk = spline([(51, 168.4), (62, 164), (80, 158.4), (98, 151.4), (115, 145), (131.4, 135), (145.4, 122.2), (155.4, 108.6), (161.2, 95)], 8); c.poly([(x, y - 4.6) for x, y in dk] + [(x + .3, y + .6) for x, y in dk[::-1]], 'e4e8ee', '9aa4b6', ((90, 146), (96, 156)), 1.3); c.line([(x + .1, y - 1.6) for x, y in dk], '6c788e', .6)
    c.poly([(51, 163.8), (48.6, 165), (49, 169.4), (51.2, 169)], '8894a8')
    nose_t = spline([(94, 121.4), (84, 125.8), (74.6, 133.6), (66.4, 143.6), (59, 154.2), (56.6, 158.4)], 8); nose_b = spline([(56.6, 158.4), (57.6, 161.6), (63, 162), (72, 159), (84, 154.6), (98, 149)], 7)
    c.poly(T_ + B[::-1] + nose_b[::-1] + nose_t[::-1], 'ffffff', 'c6cfdc', ((112, 118), (121, 143)), 0)                         # 몸통
    c.poly(T_ + M[::-1] + spline([(96, 130), (86, 134.4), (76, 141.6), (66.4, 150.6), (56.6, 158.4)], 8) + nose_t[::-1], 'ffffff', 'e6ecf4', ((104, 118), (110, 128)), 0)          # 지붕(밝은 면)
    lo = lambda t: [(m[0] + (b[0] - m[0]) * t, m[1] + (b[1] - m[1]) * t) for m, b in zip(M, B)]
    c.poly(lo(.62) + lo(.80)[::-1] + spline([(97.4, 145.2), (84, 150.6), (72, 154.6), (58, 158.6)], 7) + spline([(58.4, 157), (72, 150.6), (84, 146.2), (97, 141.6)], 7), '2c5cd0', '1c3c98', ((104, 138), (109, 146)), 0); c.line(lo(.87), '9fb4dc', .5)
    w0, w1 = lo(.14), lo(.50); c.poly(w0 + w1[::-1] + [(88, 140.6), (84.4, 140), (88.6, 136.6)], '12305c', '2a5c98', ((110, 126), (118, 136)), .7)
    for i in range(3, len(w0) - 2, 3):                                                                               # 창에 비친 하늘
        if (i // 3) % 5 in (1, 2, 4): p, q, r, s_ = w0[i], w0[min(i + 2, len(w0) - 1)], w1[min(i + 2, len(w0) - 1)], w1[i]; k = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t); c.poly([k(p, s_, .14), k(q, r, .14), k(q, r, .86), k(p, s_, .86)], '8cdcfa', '3c8cc8', ol=0)
    ws = spline([(90.6, 125.4), (83, 129.6), (75.4, 137.6), (72.8, 143.4), (79.6, 141), (86.4, 135.8), (93.6, 130.4)], 7); c.poly(ws, '1a3a6c', '4c9cd8', ((90, 126), (76, 143)), 1.); c.poly(spline([(88.6, 128.6), (82.4, 133), (77.6, 138.8), (80.4, 138.4), (85, 133.8), (89.8, 130)], 5), 'c8f2ff', ol=0, a=.85)
    c.poly(spline([(66, 151.4), (70.6, 148), (73.4, 148.4), (70, 151.4), (66.6, 153)], 5), 'fff6b0', 'ffc83c', ol=.8)
    for i in (12, 36): c.line([T_[i], M[i], B[i]], OUT, 1.3); c.line([(T_[i][0] + 1.1, T_[i][1] - .4), (M[i][0] + 1.1, M[i][1] - .4), (B[i][0] + 1.1, B[i][1] - .5)], '8a94a8', .6)
    c.line(T_, OUT, 1.5); c.line(B, OUT, 1.5); c.line(nose_t, OUT, 1.5); c.line(nose_b, OUT, 1.5); c.line([T_[-1], M[-1], B[-1]], OUT, 1.5); c.line([(x + .8, y + 1.5) for x, y in T_[2:-3]], 'ffffff', .9)
def flowers(c):
    """앞 잔디: 천만송이 국화"""
    for i, (x, y) in enumerate(((61, 172), (68, 175), (75.4, 171.4), (83, 175), (91, 170.6), (99, 174.4), (106.4, 169.4), (114, 173.2), (54, 174.6), (120.6, 167.6))):
        q = (('ffe04c', 'f0a018'), ('ff9cc8', 'd8508c'), ('ffffff', 'c8d0e8'), ('c89cf0', '8450c0'))[i % 4]; c.ell(x + .4, y + 1.7, 3.5, 2.1, '145c28', ol=0)
        for j in range(9): t = j * math.tau / 9; c.ell(x + 2.1 * math.cos(t), y + 1.7 * math.sin(t), 1.15, 1., q[0], ol=.5, oc=C(q[1]) * .6)
        c.ell(x, y, 1.7, 1.4, q[0], q[1], ol=0); c.ell(x - .3, y - .2, .7, .6, 'fff8d8' if i % 4 else 'c86c10', ol=0)
# ---------------------------------------------------------------- 바탕과 둘레
SKY = ((0, '2ca4dc'), (14, '38a3da'), (25, '44a8dc'), (37, '54acdd'), (46, '66b8e4'), (56, '7bc4e4'), (64, '8bcbec'), (178, '9ad0ee'))
def discs(c, L, col, dx=0., dy=0., gr=0.): [c.ell(x + dx, y + dy, r + gr, r + gr, col, ol=0) for x, y, r in L]
def backdrop(c):
    """하늘, 떠 있는 구름, 지평선 구름, 덤불 언덕"""
    ys = (np.arange(H * K) + .5) / K; t = np.array([y for y, _ in SKY], float); v = np.stack([np.interp(ys, t, [hx(q)[i] for _, q in SKY]) for i in range(3)], -1); c.A[:] = v[:, None]
    for L in (((-22, 53, 3), (-15, 50.4, 5), (-7, 48.4, 6.4), (1, 49, 6), (8, 45.6, 6.4), (14.6, 45, 5.4), (18, 49, 3.4), (4, 53, 5), (-4, 53.4, 4)), ((156, 12.4, 4.6), (163, 14.6, 5), (171, 12.4, 6), (179, 14.4, 6.4), (188, 16.4, 5), (195, 19, 3.2), (174, 17.4, 5.4)), ((61.6, 9, 2.2), (65.4, 7.4, 3), (69.6, 7.6, 2.4)), ((107, 12.6, 1.9), (110.4, 11.4, 2.6), (114, 12.4, 1.9)), ((174, 47.4, 2.8), (181, 46, 4.4), (189, 44.4, 5.4), (197, 46, 4.4), (203, 48, 2.6))): discs(c, L, 'b5e0f9', .6, 2.2); discs(c, L, 'ffffff')
    BL = ((-28, 74, 9), (-17, 71, 9.4), (-6, 74.4, 9), (4, 76, 8), (12, 73.4, 7), (21, 75, 7.4), (30, 74, 7)); BR = ((150, 72, 7), (159, 70, 6.6), (168, 68.4, 7.4), (178, 70.4, 8), (188, 67.4, 9.4), (199, 70, 9), (209, 72.6, 8))
    for L in (BL, BR): discs(c, L, 'ffffff')
    c.poly([(-34, 74), (40, 74), (40, 130), (-34, 130)], 'b5e0f9', ol=0); c.poly([(140, 71), (212, 71), (212, 130), (140, 130)], 'b5e0f9', ol=0)
    for L, d in ((BL, 1.), (BR, 1.)): discs(c, L, 'b5e0f9', 0, 4.4, -.6)
    p = []                                                                        # 덤불 언덕: 뾰족뾰족한 잎 가장자리
    for i in range(104): a = i / 104 * math.tau; r = 1 + (.032 if i % 2 else -.012) + .012 * math.sin(i * 2.7); p.append((91 + 79 * r * math.cos(a), 122 + (60 if math.sin(a) < 0 else 74) * r * math.sin(a)))
    c.poly(p, '1b8134', ol=0)
    for x, y, r in ((22, 90, 5), (30, 86, 6), (18, 100, 4), (24, 112, 5), (158, 84, 6), (165, 96, 5), (163, 108, 4), (152, 78, 5), (40, 82, 6)): discs(c, ((x, y, r), (x - r * .8, y + r * .5, r * .7), (x + r * .8, y + r * .5, r * .7)), '249440'); discs(c, ((x - r * .2, y - r * .25, r * .5),), '3cb452')
    c.poly(spline([(38, 150), (60, 143), (86, 134), (118, 120), (150, 128), (138, 148), (128, 160), (126, 180), (44, 180)], 8), '31b74f', ol=0)
def front_clouds(c):
    """앞쪽 구름: 흰 몸 안쪽(언덕 쪽)으로 하늘빛 테"""
    L = ((-34, 118, 22), (-18, 106, 14), (-3, 104, 10), (-1, 117, 10), (0, 131, 13), (-12, 126, 10), (12, 143, 9), (12, 156, 14), (25, 159, 9.4), (32, 170, 9), (27, 182, 14), (-8, 160, 34), (-30, 150, 30)); R = ((206, 112, 22), (194, 100, 12), (184, 97, 8), (181, 108, 7), (188, 122, 14), (174, 126, 7), (163, 141, 11.4), (149, 153, 10), (144, 166, 11), (135, 177, 9), (162, 168, 22), (186, 150, 30), (206, 160, 26))
    discs(c, L, 'b5e0f9', 5.4, -1.6, .6); discs(c, R, 'b5e0f9', -5.4, -1.6, .6); discs(c, L, 'ffffff'); discs(c, R, 'ffffff')
    for x, y, r in ((-6, 116, 7), (-22, 136, 8), (6, 146, 6), (184, 116, 6), (196, 134, 8), (168, 156, 6)): discs(c, ((x, y, r), (x + r * 1.2, y + r * .3, r * .7)), 'd8effc'); discs(c, ((x, y, r), (x + r * 1.2, y + r * .3, r * .7)), 'ffffff', -.4, 1.9, .5)
def sky_things(c):
    """원작의 재해 소재: 먹구름과 번개, 비행기, 회오리바람"""
    L = ((21.4, 22, 9), (28.6, 13.6, 9.2), (39.6, 11.6, 8), (46.2, 15, 6.8), (44, 20.4, 6), (34, 22, 9.6), (27, 26, 7)); discs(c, L, OUT, 0, 0, 1.); discs(c, L, '5b6b89'); discs(c, ((26, 27.4, 5.6), (35, 25, 6.8), (43.6, 21.6, 4.6), (18.6, 26.4, 4.6)), '394669'); discs(c, ((21.4, 19.6, 6.4), (29, 12.6, 7.4), (39.6, 12, 6.2), (34, 18, 7)), '5b6b89')
    for x, y, a, b in ((18.8, 16.6, 4.4, 2.1), (28, 8.6, 5.4, 2.6), (40, 7.2, 4.6, 2.), (35, 13.4, 2.8, 1.7), (47.4, 11.6, 2.4, 1.8)): c.ell(x, y, a, b, '9dacc3', ol=0)
    c.poly([(31, 21), (39.6, 22.6), (37, 27), (45, 29.6), (42.4, 31.6), (50, 36.6), (36.6, 35.4), (39.4, 32.4), (30.6, 28.6), (34.6, 25.2)], 'fff6b0', 'f8d440', ((36, 21), (42, 36)), 1.1)
    F = lambda u, v: (84.6 + u * .90 - v * .42, 9.4 + u * .44 + v * .80)                                              # 비행기: u=뒤쪽, v=왼 날개(앞)
    c.poly([F(-1, 1), F(4, 1), F(7, 11), F(3.4, 11)], 'dfe5ee', '96a4ba', ol=1.); c.poly([F(-1, -1), F(4, -1), F(8.6, -8.6), F(5.4, -9.4)], 'aeb9ca', '7c8aa4', ol=1.)
    c.poly(spline([F(-13.6, 0), F(-12, -2.2), F(-7, -3), F(6, -2), F(12.4, -.8), F(12.4, 1), F(6, 2.2), F(-7, 3), F(-12, 2.4), F(-13.6, 0)], 5), 'ffffff', 'a8b4c8', (F(0, -3), F(0, 3)), 1.1); c.line([F(-9, 1.1), F(9, .8)], '2c6cc8', .9)
    c.poly([F(8, -.4), F(12.4, -.6), F(15.8, -5.6), F(13, -5.8)], '3c78d0', '24509c', ol=1.); c.poly([F(9.4, .8), F(12.4, .8), F(14.4, 5), F(12.4, 5)], 'c4cede', ol=.9); c.poly([F(-11.8, -1.8), F(-9.6, -2.3), F(-9.8, -.2), F(-12.2, .2)], '294468', ol=0)
    lf = spline([(135, 25.6), (142.6, 31), (147.4, 39), (150, 49), (151.4, 60), (152.6, 74)], 6); rt = spline([(159, 14.4), (160.4, 26), (160, 39), (158.4, 51), (156, 62), (153.4, 74)], 6)      # 회오리
    c.poly(lf + rt[::-1], 'f0e8c0', '868d94', ((153, 20), (150, 58)), 1.2)
    for t in (.14, .28, .42, .56, .70, .84):
        i, j = int(t * (len(lf) - 1)), int(t * (len(rt) - 1)); (ax, ay), (bx, by) = lf[i], rt[j]; d = 3.4 * (1 - t); L = spline([(ax, ay), (ax * .7 + bx * .3, ay * .7 + by * .3 + d), (ax * .3 + bx * .7, ay * .3 + by * .7 + d * .8), (bx, by)], 6); c.line(L, '7c8088', .9); c.line([(x, y + 1.1) for x, y in L[2:-2]], 'fffbe0', .6)
    c.line(lf, OUT, 1.2); c.line(rt, OUT, 1.2)
    c.ell(147, 19.8, 12.6, 4.9, '5a636e', '2f3843', 1.2, rot=-.44); c.ell(147.6, 20.6, 8.8, 2.8, '8c949c', '5a636e', 0, rot=-.44); c.ell(148, 21.2, 4.6, 1.3, '3c4652', ol=0, rot=-.44)
    for q in ([(164, 24), (167.4, 27), (165, 31), (160.6, 34.4)], [(144, 47.6), (142, 50), (145, 53), (150, 54.6)], [(162.4, 45), (163.4, 47.4), (160.4, 50)]): c.line(spline(q, 5), 'f4f4ea', 1.2); c.line([(x, y + 1) for x, y in spline(q, 5)], 'a4aab0', .6)
    for x, y, r in ((132.6, 19, 2.6), (165.6, 52, 1.9), (169.4, 38, 1.4), (140, 40.6, 1.3)): c.poly([(x - r, y + r), (x - r * .6, y - r * .9), (x + r * .5, y - r * .6), (x + r, y + r * .7), (x + .2, y + r * 1.3)], 'e4dcb8', '8c8672', ol=1.)
def block(c, x, y, lean, a, b, h, top, l, l2, r, r2, win=None, nz=5, e1=(.94, .34), e2=(-.95, .32)):
    """뒤쪽 채움 건물"""
    F = Frame(x, y, lean, e1, e2); box(c, F, -a, a, -b, b, 0, h, top, l, r, 1.1, l2, r2)
    if win:
        for i in range(nz): z = 2.4 + i * (h - 3) / nz; c.poly(F.L(0, b, -a + 1, a - 1, z, z + (h - 3) / nz * .5), win, ol=0, a=.8); c.poly(F.R(a, 0, -b + 1, b - 1, z, z + (h - 3) / nz * .5), win, ol=0, a=.45)
    return F
def town_back(c):
    block(c, 74.6, 66, -3, 6.4, 5, 33, 'c4fce4', '7cd8b8', '4c9c88', '3f7f78', '2a5a5c', 'e4fff4', 6); block(c, 84.4, 84, 0, 5.6, 5, 31, 'd8d0f4', '8c78dc', '5c48b8', '4a3aa0', '34287c', 'f0ecff', 6)
def town_right(c):
    block(c, 121.8, 74, 4, 3.6, 3.4, 20, 'e4e8f4', 'b4bcd4', '8c98b8', '6c789c', '505c80', 'f4f8ff', 4); block(c, 113.6, 74, 3, 3, 3, 22, 'f87c6c', 'd8483c', 'a83028', '8c2420', '6c1a18', 'ffd8cc', 4); block(c, 131, 70, 7, 4.2, 3.2, 14, 'f4f0a8', 'd8d068', 'b0a848', '8c8438', '6c642c', 'fffce0', 3)
def town_far(c): block(c, 146.4, 84, 6, 4, 3.2, 27, 'ffe88c', 'f4cc4c', 'd0a030', 'ac7c20', '886018', 'fff8d8', 5)
def tree(c, x, y, w, h):
    c.line([(x, y), (x, y - 2)], '5c3c1c', 1.4); c.poly(spline([(x, y - h), (x + w * .74, y - h * .55), (x + w, y - h * .2), (x + w * .5, y), (x - w * .5, y), (x - w, y - h * .2), (x - w * .74, y - h * .55), (x, y - h)], 5), 'a0dc78', '4c9c48', ((x - w, y - h), (x + w, y)), 1.05); c.ell(x - w * .28, y - h * .55, w * .26, h * .2, 'd0f4a4', ol=0, rot=-.2)
def road(c, top, d=4.2, dash=()):
    """길판: 윗면과 앞쪽 두께, 흰 차선"""
    lo = [(x, y) for x, y in top]; c.poly(lo + [(x, y + d) for x, y in lo[::-1]][:0] or lo, 'b2bbcc', ol=0); c.poly([(x, y + d) for x, y in lo], '4c5a71', ol=1.2); c.poly(lo, 'c4ccda', '9ca8bc', ol=1.2); [c.line(q, 'ffffff', 1.3) for q in dash]
def car(c, x, y):
    f = lambda u, v, z=0.: (x + u * .90 + v * .46, y - u * .40 + v * .42 - z)
    for u, v in ((-4.6, 3.2), (4.2, 3.2), (-4.6, -3), (4.2, -3)): px, py = f(u, v); c.ell(px, py + .3, 1.7, 1.9, '20242c', ol=0)
    c.poly([f(-8, 3.2, .4), f(8, 3.2, .4), f(8, 3.2, 3.6), f(-8, 3.2, 3.2)], 'f07828', 'c4501c', ol=1.); c.poly([f(-8, 3.2, .4), f(-8, -3.2, .4), f(-8, -3.2, 3.2), f(-8, 3.2, 3.2)], 'ffa054', 'e06c28', ol=1.); c.poly([f(-8, 3.2, 3.2), f(8, 3.2, 3.6), f(8, -3.2, 3.6), f(-8, -3.2, 3.2)], 'ffb070', ol=1.)
    c.poly([f(-3.6, 3, 3.3), f(6.4, 3, 3.5), f(4.8, 2.4, 6.8), f(-1.4, 2.4, 6.8)], '3c78b8', '1c3c6c', ol=.9); c.poly([f(-3.6, 3, 3.3), f(-3.6, -3, 3.3), f(-1.4, -2.4, 6.8), f(-1.4, 2.4, 6.8)], 'b4e4fc', '5ca4d8', ol=.9); c.poly([f(-1.4, 2.4, 6.8), f(4.8, 2.4, 6.8), f(4.8, -2.4, 6.8), f(-1.4, -2.4, 6.8)], 'ffc48c', ol=.9); c.line([f(1.6, 2.8, 3.6), f(1.8, 2.4, 6.6)], 'f07828', .8); [c.ell(*f(-8, v, 1.9), .9, .8, 'fff8c8', ol=.5) for v in (2.2, -2.2)]
def scene():
    """뒤에서 앞으로: 하늘 → 재해 소재 → 미륵산·건물 → 시청 → 왕궁 → 석탑 → 길 → 박물관 → 성당 → KTX → 국화 → 앞 구름"""
    c = Pic(np.zeros((H * K, W * K, 3), np.float32)); backdrop(c); sky_things(c)
    c.line(spline([(152, 64), (155, 68), (152, 74), (151.4, 80), (156, 84), (160, 90), (160, 97)], 7), OUT, 5.); c.line(spline([(152, 64), (155, 68), (152, 74), (151.4, 80), (156, 84), (160, 90), (160, 97)], 7), 'dfe4ec', 2.7); c.line(spline([(152, 64), (155, 68), (152, 74), (151.4, 80), (156, 84), (160, 90), (160, 97)], 7), '8894a8', .7)      # 멀리 이어지는 철길
    mountain(c); town_right(c); town_far(c); town_back(c); cityhall(c); palace(c)
    for t in ((143, 93, 4.4, 14), (150.6, 90, 4, 11), (134.6, 99, 3.6, 9.6)): tree(c, *t)
    road(c, [(118, 99), (121, 97.4), (132.6, 104), (146, 111.6), (163.6, 113.6), (164.6, 118.6), (157, 126), (147, 135), (134, 128), (119.6, 112)], 4.4, ([(120, 103.6), (125.6, 106.6)], [(146, 116), (153.6, 121)]))
    pagoda(c); road(c, spline([(33.6, 133.6), (46, 127), (58, 121), (68, 113.6), (71.6, 120), (68.6, 129), (58, 136), (51.6, 142), (49.6, 147), (41, 141.4), (33.6, 133.6)], 5), 4.2, ([(40.4, 135), (44, 133.4)], [(63.6, 122), (66.8, 120)]))
    museum(c); cathedral(c); car(c, 52.4, 132.6); ktx(c); flowers(c); front_clouds(c); return c.A
def small(A, k): h, w = A.shape[:2]; return A.reshape(h // k, k, w // k, k, 3).mean((1, 3))
if __name__ == '__main__':
    A = scene(); sm = lambda k: Image.fromarray(small(A, k).round().clip(0, 255).astype(np.uint8))
    if len(sys.argv) > 1: q = sm(4); q.resize((q.width * 3, q.height * 3), 0).save(sys.argv[1])
    else:
        b = io.BytesIO(); b2 = io.BytesIO(); sm(8).convert('RGBA').save(b, 'PNG', optimize=True); sm(4).quantize(256, Image.MEDIANCUT, dither=Image.NONE).convert('RGBA').save(b2, 'PNG', optimize=True)      # 1배 + 2배(색 256개로 추려 도트처럼)
        open(f'{ROOT}/st2android/mod/1.m', 'wb').write(b.getvalue() + b2.getvalue()); print('제목 그림', len(b.getvalue()) + len(b2.getvalue()), '바이트')
