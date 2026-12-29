"""도트 전용 2배 확대: 체크무늬 디더는 고운 중간 톤으로 풀고, 2:1 사선·곡선은 계단을 잘게(색은 섞지 않는다). 도트 느낌은 그대로."""
import numpy as np
from PIL import Image
def _ycc(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return np.stack([.299 * r + .587 * g + .114 * b, .5 * b - .169 * r - .331 * g, .5 * r - .419 * g - .081 * b], -1)
def dist(a, b):
    d = np.abs(a - b); return 48 * d[..., 0] + 7 * d[..., 1] + 6 * d[..., 2]
def undither(a, lim=150, both=True):
    """체크무늬(가로세로 이웃이 서로 비슷하고 나와 다르며, 대각 이웃은 나와 비슷)를 찾아 중간색으로. 되돌림: (중간색 그림, 체크 차이값)"""
    h, w = a.shape[:2]; P = np.pad(a.astype(np.float32), ((1, 1), (1, 1), (0, 0)), mode='edge'); c = P[1:-1, 1:-1]
    N, S_, W, E = P[:-2, 1:-1], P[2:, 1:-1], P[1:-1, :-2], P[1:-1, 2:]; D = [P[:-2, :-2], P[:-2, 2:], P[2:, :-2], P[2:, 2:]]
    def df(x, y): return np.abs(x[..., :3] - y[..., :3]).sum(-1) + 2000 * ((x[..., 3] > 0) != (y[..., 3] > 0))
    four = np.stack([N, S_, W, E]); dn = np.stack([df(x, c) for x in four]); m = np.median(four, 0)
    near = np.stack([df(x, m) for x in four]) < 40; far = dn > 10
    ok4 = (near & far).sum(0) >= 3; dg = (np.stack([df(x, c) for x in D]) < 40).sum(0) >= 2
    dm = df(m, c); hit = ok4 & dg & (dm < lim) & (dm > 10) & (a[..., 3] > 0)
    out = a.astype(np.float32).copy(); out[hit, :3] = (c[hit][:, :3] + m[hit][:, :3]) / 2; amp = np.zeros((h, w, 3), np.float32); amp[hit] = (c[hit][:, :3] - m[hit][:, :3]) / 2
    return out, amp, hit
def xbr2(a, blend=False):
    """2배 xBR(섞지 않음/조금 섞음). a: float (h,w,4)"""
    h, w = a.shape[:2]; P = np.pad(a, ((2, 2), (2, 2), (0, 0)), mode='edge').astype(np.float32); Y = _ycc(P[..., :3]); Y[..., 0] += 0; al = (P[..., 3] > 127).astype(np.float32); Y = np.concatenate([Y, al[..., None] * 400], -1)
    def dd(x, y): d = np.abs(x - y); return 48 * d[..., 0] + 7 * d[..., 1] + 6 * d[..., 2] + 48 * d[..., 3]
    out = np.repeat(np.repeat(a.astype(np.float32), 2, 0), 2, 1)
    for rot in range(4):                                    # 네 모서리를 돌려 가며 처리(오른쪽 아래 기준)
        Yr = np.rot90(Y, rot); Pr = np.rot90(P, rot); H, W = Yr.shape[0] - 4, Yr.shape[1] - 4
        g = lambda dy, dx: Yr[2 + dy:2 + dy + H, 2 + dx:2 + dx + W]; q = lambda dy, dx: Pr[2 + dy:2 + dy + H, 2 + dx:2 + dx + W]
        E_, F, H_, I, B, C, D, G = g(0, 0), g(0, 1), g(1, 0), g(1, 1), g(-1, 0), g(-1, 1), g(0, -1), g(1, -1); F4, I4, H5, I5 = g(0, 2), g(1, 2), g(2, 0), g(2, 1)
        e1 = dd(E_, C) + dd(E_, G) + dd(I, F4) + dd(I, H5) + 4 * dd(H_, F); e2 = dd(H_, D) + dd(H_, I5) + dd(F, I4) + dd(F, B) + 4 * dd(E_, I)
        ne = (dd(E_, F) > 200) & (dd(E_, H_) > 200)
        eq = lambda x, y: dd(x, y) < 600
        rule = ne & (e1 < e2) & ((~eq(F, B) & ~eq(H_, D)) | (eq(E_, I) & ~eq(F, I4) & ~eq(H_, I5)) | eq(E_, G) | eq(E_, C))
        px = np.where((dd(E_, F) <= dd(E_, H_))[..., None], q(0, 1), q(1, 0))
        o = np.rot90(out, rot).copy(); t = o[1::2, 1::2]; t[rule] = px[rule]; o[1::2, 1::2] = t
        if blend:                                          # 얕은 사선: 옆 칸도 조금 물들인다
            ex2 = (dd(E_, C) > 0); left = rule & (2 * dd(F, G) <= dd(H_, C)) & ~eq(E_, G) & ~eq(D, G); up = rule & (dd(F, G) >= 2 * dd(H_, C)) & ~eq(E_, C) & ~eq(B, C) & ex2
            for m, sl in ((left, (slice(1, None, 2), slice(0, None, 2))), (up, (slice(0, None, 2), slice(1, None, 2)))):
                t = o[sl]; m = m & (t[..., 3] > 127) & (px[..., 3] > 127); t[m] = t[m] * (1 - blend) + px[m] * blend; o[sl] = t
        out = np.rot90(o, -rot)
    return out
def tone(a, o, sig=26., k=1.):
    """같은 재질 안의 색 단차만 부드럽게 잇는다(비슷한 이웃하고만 섞는다 → 윤곽은 또렷). o: 2배 그림, a: 1배 그림"""
    h, w = a.shape[:2]; P = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode='edge'); c = P[1:-1, 1:-1]; r = o.copy(); base = np.repeat(np.repeat(a, 2, 0), 2, 1)
    keep = (np.abs(o - base).sum(-1) < 1)                  # 윤곽 처리로 이미 바뀐 화소는 그대로
    for sy in (0, 1):
        for sx in (0, 1):
            dy, dx = (-1, 1)[sy], (-1, 1)[sx]; acc = c[..., :3] * 9.; ws = np.full((h, w), 9., np.float32)
            for (yy, xx, w0) in ((dy, 0, 3.), (0, dx, 3.), (dy, dx, 1.)):
                n = P[1 + yy:1 + yy + h, 1 + xx:1 + xx + w]; d = np.abs(n[..., :3] - c[..., :3]).sum(-1); q = w0 * k * np.exp(-(d / (sig * 3)) ** 2) * (n[..., 3] > 127); acc += n[..., :3] * q[..., None]; ws += q
            v = acc / ws[..., None]; kp = keep[sy::2, sx::2]; t = r[sy::2, sx::2]; t[kp, :3] = v[kp]; r[sy::2, sx::2] = t
    return r
def _lum(a): return a[..., 0] * .299 + a[..., 1] * .587 + a[..., 2] * .114
def _nb(a, dy, dx, pad=None):
    H, W = a.shape[:2]; P = np.pad(a, ((2, 2), (2, 2)) + (((0, 0),) if a.ndim == 3 else ()), mode='edge'); return P[2 + dy:2 + dy + H, 2 + dx:2 + dx + W]
def comps(key, mask):
    """같은 색끼리 4방향으로 이어진 덩어리의 크기·가로·세로를 화소마다 돌려준다"""
    h, w = mask.shape; lab = -np.ones((h, w), np.int32); size = []; K = key.tolist(); M = mask.tolist(); LB = [[-1] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if not M[y][x] or LB[y][x] >= 0: continue
            n = len(size); LB[y][x] = n; st = [(y, x)]; c = 0; x0 = x1 = x; y0 = y1 = y; k = K[y][x]
            while st:
                q, p = st.pop(); c += 1; x0 = min(x0, p); x1 = max(x1, p); y0 = min(y0, q); y1 = max(y1, q)
                for a, b in ((q - 1, p), (q + 1, p), (q, p - 1), (q, p + 1)):
                    if 0 <= a < h and 0 <= b < w and M[a][b] and LB[a][b] < 0 and K[a][b] == k: LB[a][b] = n; st.append((a, b))
            size.append((c, x1 - x0 + 1, y1 - y0 + 1))
    lab = np.array(LB); T = np.array(size + [(9999, 999, 999)], np.int32); return T[lab]
def glint(m, o, a0, amt=.22):
    """창문처럼 둘레보다 어두운(또는 밝은) 작은 점에 2배 해상도의 빛·그늘을 넣는다: 왼쪽 위는 밝게, 오른쪽 아래는 어둡게"""
    L = _lum(m); al = m[..., 3] > 127; st = np.stack([_nb(L, dy, dx) for dy in (-2, -1, 0, 1, 2) for dx in (-2, -1, 0, 1, 2)]); med = np.median(st, 0); inn = np.stack([_nb(al, dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]).all(0)
    key = (a0[..., 0].astype(np.int64) << 16) | (a0[..., 1].astype(np.int64) << 8) | a0[..., 2]; dk = inn & (L < med - 20); lt = inn & (L > med + 24); r = o.copy()
    C = comps(np.where(dk, -1, np.where(lt, -2, key)), dk | lt); small = (C[..., 0] <= 9) & (C[..., 1] <= 3) & (C[..., 2] <= 5); dk &= small; lt &= small & (C[..., 0] <= 4)
    up_ = _nb(L, -1, 0); lf = _nb(L, 0, -1); dn = _nb(L, 1, 0); rt = _nb(L, 0, 1)
    tl = (up_ > L + 14) & (lf > L + 14); br = (dn > L + 14) & (rt > L + 14); tl2 = (up_ < L - 14) & (lf < L - 14); br2 = (dn < L - 14) & (rt < L - 14)
    t = r[0::2, 0::2]; q = dk & tl; t[q, :3] = t[q, :3] * (1 - amt) + np.array([176, 206, 240.]) * amt; q = lt & tl2; t[q, :3] = t[q, :3] * .7 + 255 * .3; r[0::2, 0::2] = t
    t = r[1::2, 1::2]; q = dk & br; t[q, :3] = t[q, :3] * .8; q = lt & br2; t[q, :3] = t[q, :3] * .9; r[1::2, 1::2] = t
    return r
def crisp(o, amt=.4, lim=14):
    """면과 면이 만나는 윤곽에 아주 약한 밝은 선·어두운 선을 세운다(2배 해상도 한 화소)"""
    al = (o[..., 3] > 127); w = al.astype(np.float32); acc = np.zeros(o.shape[:2] + (3,), np.float32); ws = np.zeros(o.shape[:2], np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): q = _nb(w, dy, dx); acc += _nb(o[..., :3], dy, dx) * q[..., None]; ws += q
    b = acc / np.maximum(ws, 1)[..., None]; d = np.clip(_lum(o) - _lum(b), -lim / amt, lim / amt) * amt; r = o.copy(); r[..., :3] += d[..., None]; return r
def up(im, gl=.22, cr=.4, sig=26., k=1.3, tex=.32, lim=150, blend=.5):
    a = np.asarray(im.convert('RGBA')); m, amp, hit = undither(a, lim)
    o = xbr2(m, blend); h, w = a.shape[:2]
    if sig: o = tone(m, o, sig, k)
    if gl: o = glint(m, o, a, gl)
    if cr: o = crisp(o, cr)
    if tex:                                                # 풀린 디더 자리에는 진폭을 줄인 고운 체크를 남긴다
        A = np.repeat(np.repeat(amp, 2, 0), 2, 1); yy, xx = np.mgrid[:2 * h, :2 * w]; y1, x1 = yy // 2, xx // 2; s = np.where(((yy + xx) & 1) == 0, 1., -1.) * np.where(((y1 + x1) & 1) == 0, 1., -1.); par = np.where(((yy + xx) & 1) == 0, 1., -1.)
        base = np.abs(A) ; o[..., :3] += base * par[..., None] * tex
    al = o[..., 3] > 127; r = np.zeros((2 * h, 2 * w, 4), np.uint8); r[..., :3] = np.clip(o[..., :3], 0, 255); r[..., 3] = al * 255; r[~al] = 0
    return Image.fromarray(r, 'RGBA')
def sheet(im, rects, f=up):
    """건물 시트: 게임이 조각으로 잘라 쓰므로 조각마다 따로 키운다(경계 너머 화소가 섞이지 않게). rects = yx.d 의 조각 칸"""
    im = im.convert('RGBA'); H = im.height; out = Image.new('RGBA', (im.width * 2, H * 2), (0, 0, 0, 0)); done = set()
    for q in sorted(set(map(tuple, rects)) | {(im.width - 96, H - 8, 64, 8), (im.width - 32, H - 8, 32, 8)}, key=lambda r: -r[2] * r[3]):
        x, y, w, h = q
        if w < 2 or h < 2: continue
        c = im.crop((x, y, min(im.width, x + w), min(H, y + h))); out.paste(c.resize((c.width * 2, c.height * 2), 0) if min(c.size) < 3 else f(c), (x * 2, y * 2))
    return out
