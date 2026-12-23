"""원본 건물의 외국·서울 상표 간판을 익산 상호로 바꾸는 도구. 지금은 성당(b13) 종탑 시계를 또렷하게 찍는다.
2배 조립 그림에 찍은 뒤 시트로 되돌려 넣고, 바뀐 화소는 1배 층에도 옮긴다. 2배 층이 다 만들어진 뒤(build_sprites 맨 끝)에 부른다."""
import io, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import yx_table, bld_edge as E, bld_sign as BS
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W, K = (255, 255, 255), (24, 20, 40)
F = {'C': '01110 11011 11000 11000 11000 11011 01110', 'O': '01110 11011 11011 11011 11011 11011 01110', 'S': '01111 11000 11000 01110 00011 00011 11110', 'T': '11111 00100 00100 00100 00100 00100 00100'}
def px(C, x, y, c):
    if 0 <= y < C.shape[0] and 0 <= x < C.shape[1]: C[y, x] = tuple(c) + (255,)
def panel(C, x0, y0, w, h, sl, bg, edge=None):
    for i in range(w):
        for j in range(h): px(C, x0 + i, int(y0 + np.floor(i * sl)) + j, edge if edge and (i in (0, w - 1) or j in (0, h - 1)) else bg)
def ink(C, g, x0, y0, sl, c, i0=0):
    for yy, xx in zip(*np.nonzero(g)): px(C, x0 + xx, int(y0 + np.floor((xx + i0) * sl)) + yy, c)
def latin(t): return np.concatenate([np.array([[int(v) for v in r] + [0] for r in F[ch].split()]) for ch in t], 1)
def gap(C, f, box):
    """상자 안에서 f(x, y, 색) 가 참인 화소를 투명하게"""
    for y in range(box[1], box[3]):
        for x in range(box[0], box[2]):
            if C[y, x, 3] and f(x, y, C[y, x, :3].astype(int)): C[y, x] = 0
def clock(C):
    for cx, cy, a, b, sl, f in ((143, 136, 8, 9, .5, 1), (162, 134, 6, 8, -.5, .86)):          # 벽 기울기를 따라 기운 시계판: 진한 테 + 크림색 판 + 시침·분침·눈금
        for dx in range(-a, a + 1):
            for dy in range(-b, b + 1):
                r = (dx / (a + .4)) ** 2 + (dy / (b + .4)) ** 2
                if r <= 1: px(C, cx + dx, int(np.floor(cy + dy + dx * sl)), [int(v * f) for v in ((62, 52, 66) if r > .66 else (255, 248, 222))])
        for k in range(0, 5): px(C, cx, cy - k, K)                                                 # 분침(12시)
        for k in range(1, 4): px(C, cx + k, int(np.floor(cy + k * sl)), K)                            # 시침(3시)
        for dx, dy in ((0, b - 3), (-(a - 3), 0)): px(C, cx + dx, int(np.floor(cy + dy + dx * sl)), (150, 60, 40))
JOBS = {13: clock}
def edit(raw, r, fn):
    e1 = raw.find(b'IEND') + 8; lo = np.asarray(Image.open(io.BytesIO(raw[:e1])).convert('RGBA')).copy(); S = np.asarray(Image.open(io.BytesIO(raw[e1:])).convert('RGBA')).copy()
    C, src = E.assemble(S, r, True); D = C.copy(); fn(D); yy, xx = np.nonzero((C != D).any(-1)); s = src[yy, xx]; ok = s[:, 0] >= 0; v = D[yy, xx][ok]; s = s[ok]; S[s[:, 0], s[:, 1]] = v
    m = (s % 2 == 0).all(1); lo[s[m, 0] // 2, s[m, 1] // 2] = v[m]; out = b''
    for a in (lo, S): b = io.BytesIO(); Image.fromarray(a, 'RGBA').save(b, format='PNG', optimize=True); out += b.getvalue()
    return out, int((~ok).sum())
def apply(out):
    T = yx_table.load(root + '/st2android/mod/yx.d')[0]
    for k, fn in JOBS.items():
        p = f'{out}/b{k}.png'; d, miss = edit(open(p, 'rb').read(), T[k], fn); open(p, 'wb').write(d)
        if miss: print('간판이 조각 밖으로 나감', k, miss)
    print('상호 간판·시계', len(JOBS), '채')
