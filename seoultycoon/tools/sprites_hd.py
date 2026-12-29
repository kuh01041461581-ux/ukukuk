"""원작의 작은 그림(시민·자동차·소품·장면 그림·알림창 장식)을 두 배 해상도로 다듬어 st2android/mod/ 에 쓴다.
게임이 한 장을 여러 칸으로 잘라 쓰므로 칸마다 따로 키운다(옆 칸 색이 번지지 않게). 1배 그림은 원작 그대로 두고 그 뒤에 2배 그림을 이어 붙인다.
새로 그리는 것: v1.d(알림창 아래 도시 그림자 → 익산), i7.d(이순신 동상 → 서동왕 동상), i5a.d(전광판 글꼴의 N). python3 -I tools/sprites_hd.py [미리보기.png 이름…]"""
import sys, os, io, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw
import pixup
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SRC, DST = f'{ROOT}/work/st2', f'{ROOT}/st2android/mod'
def raw(n): b = open(f'{SRC}/{n}', 'rb').read(); return b[b.find(b'\x89PNG'):]
def load(n): return Image.open(io.BytesIO(raw(n))).convert('RGBA')
def write(n, im2, im1=None):
    b = raw(n)
    if im1 is not None: q = io.BytesIO(); im1.save(q, 'PNG'); b = q.getvalue()
    else: b = b[:b.find(b'IEND') + 8]
    q = io.BytesIO(); im2.save(q, 'PNG', optimize=True); open(f'{DST}/{n}', 'wb').write(b + q.getvalue())
def grid(w, h, nx, ny=1): return [(x * w, y * h, w, h) for y in range(ny) for x in range(nx)]
def pair(w, h): k = (w + 1) // 2; return [(0, 0, k, h), (w - k, 0, k, h)]                     # 왼쪽·오른쪽 보기가 가운데서 맞닿은 그림
W1 = [(0, 0, 999, 999)]                                                                       # 한 장을 통째로 쓰는 그림
CELLS = {**{f'a{k}.d': grid(15, 13, 4) for k in (10, 11, 20, 21)}, 'a12.d': grid(19, 16, 4), 'a22.d': grid(19, 16, 4), **{f'a{k}.d': grid(15, 14, 4, 2) for k in (30, 31, 32)},
    'a40.d': grid(15, 13, 2), 'a41.d': grid(14, 13, 2), 'a42.d': grid(16, 14, 2), 'a43.d': grid(14, 12, 2), 'a44.d': grid(19, 15, 2), 'a45.d': grid(23, 13, 2), 'a47.d': grid(14, 12, 2), 'a48.d': grid(15, 13, 2), 'a49.d': W1,
    'a50.d': grid(14, 14, 2, 2), 'a51.d': grid(15, 14, 2, 2), 'a52.d': grid(14, 14, 2, 2), 'a53.d': grid(14, 13, 2, 2), 'a54.d': grid(14, 14, 2, 2), 'a55.d': grid(23, 11, 2, 2), 'a57.d': grid(12, 12, 2, 2), 'a58.d': grid(15, 14, 2, 2), 'a59.d': grid(23, 16, 1, 2), 'a60.d': grid(18, 10, 2, 2),
    'a70.d': W1, 'a90.d': W1, 'a91.d': [(0, 0, 4, 24), (4, 0, 41, 24)], 'a92.d': [(0, 7, 40, 16), (40, 7, 26, 16)], 'a94.d': W1, 'a9.d': grid(11, 10, 2),
    '14.m': [(0, 0, 19, 24), (18, 0, 19, 24)], '19.m': W1, '20.m': W1, '21.m': W1, '58.m': W1, '59.m': W1, '60.m': W1, '61.m': W1,
    **{f'{k}.m': pair(w, h) for k, w, h in ((62, 29, 10), (63, 29, 10), (64, 44, 11), (65, 47, 20), (66, 47, 20), (67, 47, 27), (68, 61, 21), (69, 29, 9), (70, 51, 23), (71, 43, 19))}, **{f'{k}.m': W1 for k in (72, 73, 74, 75, 76)}, 'v22.d': W1, 'v21.d': W1,
    'i2.d': [(0, 0, 6, 45)] + [(6 + x * 11, y * 9, 11, 9) for y in range(5) for x in range(2)], 'i3.d': W1, 'i4.d': [(0, 0, 47, 36), (47, 0, 10, 36)], 'i5.d': W1, 'i6.d': W1, 'i8.d': W1, 'i9.d': W1, 'i10.d': W1, 'i11.d': W1, 'ex8.d': W1, 'f16.d': W1, 'jh3.d': W1, 'fm.d': W1, 'fkid.d': grid(14, 24, 4),
    **{f'e{k}.d': W1 for k in range(11)}, **{f'new{k}.d': W1 for k in range(3)}, **{f'e_{k}.d': W1 for k in (0, 1, 3, 6, 8, 9, 10, 11, 12, 13)}, **{f'ef{k}.d': W1 for k in range(7)},
    'cu.d': [(0, 0, 17, 18), (47, 0, 17, 18), (17, 0, 30, 18), (0, 18, 17, 18), (47, 18, 17, 18), (17, 18, 30, 18)], '46.m': [(0, 0, 9, 12), (9, 0, 9, 12), (18, 0, 9, 12), (27, 0, 10, 12)], '47.m': [(0, 0, 12, 13), (12, 0, 14, 13)], '8.m': W1, '9.m': W1, '5.m': W1, '6.m': W1}
TILE = {'16.m': ((0, 0, 18, 39), (18, 9)), 'v17.d': ((0, 0, 14, 17), (14, 7))}                  # 비스듬히 이어 붙여 그리는 철로: 이웃까지 붙여 키운 뒤 가운데만 쓴다
KEEP = {'e_12.d': ((0, 26, 56, 11),), 'e3.d': ((2, 2, 52, 13), (82, 24, 4, 5)), 'new1.d': ((45, 14, 20, 6),), 'e_8.d': ((16, 14, 24, 8),), 'e_13.d': ((14, 13, 16, 18),), 'e4.d': (), 'a91.d': ((16, 10, 6, 6), (7, 11, 8, 4), (6, 6, 4, 3), (16, 6, 4, 3), (25, 6, 4, 3), (23, 11, 6, 1)), 'a70.d': ((4, 6, 7, 3),), 'a9.d': ((4, 1, 3, 6), (12, 2, 9, 3))}      # 글자·십자 표시는 네모난 화소 그대로
SOFT = ('19.m', '20.m', '21.m', '5.m', '6.m', '8.m', '9.m', 'cu.d', 'a92.d', 'v22.d', 'v21.d')                                      # 점 무늬뿐이라 보호할 화소가 없는 그림
def tiles(im, box, step):
    x, y, w, h = box; c = im.crop((x, y, x + w, y + h)); t = Image.new('RGBA', (w * 3, h + 2 * step[1]), (0, 0, 0, 0)); [t.alpha_composite(c, (i * step[0], i * step[1])) for i in range(3)]; return pixup.up(t).crop((2 * w, 2 * step[1], 4 * w, 2 * (step[1] + h)))
def guard(im, big, t=34):
    """한 화소짜리 눈·입·바퀴살이 무늬로 오해되어 지워진 곳을 되돌린다: 2x2 칸의 평균 밝기가 원작 화소와 크게 다르면 그 칸은 원작 색으로"""
    a = np.asarray(im).astype(int); b = np.asarray(big).copy(); L = lambda v: v[..., 0] * .3 + v[..., 1] * .59 + v[..., 2] * .11; h, w = a.shape[:2]; m = L(b.astype(int)).reshape(h, 2, w, 2).mean((1, 3)); al = b[..., 3].reshape(h, 2, w, 2).min((1, 3)) > 0; bad = (np.abs(m - L(a)) > t) & (a[..., 3] > 0) & al
    q = bad.repeat(2, 0).repeat(2, 1); b[q] = np.asarray(im).repeat(2, 0).repeat(2, 1)[q]; return Image.fromarray(b, 'RGBA')
WAVE = {(0, 182, 255): (112, 164, 212), (73, 219, 255): (152, 196, 228), (146, 219, 255): (196, 220, 240), (0, 146, 255): (76, 124, 188)}      # 유람선 물살: 새 만경강 물색으로
def fitted(n):
    """새 도시 배경에 맞춰 1배 그림부터 고쳐 쓰는 물건. 없으면 원작 그대로"""
    im = load(n)
    if n == 'i4.d':
        a = np.asarray(im).copy(); [a.__setitem__(((a[..., :3] == k).all(-1), slice(0, 3)), v) for k, v in WAVE.items()]; im = Image.fromarray(a, 'RGBA')
    return im
def behind_hall(big, one, at=(780, 402)):
    """누각(i6.d)의 앞자락은 새 시청 옥상보다 뒤에 있다: 시청에 가려질 화소를 비운다. at: 게임이 놓는 자리(2배 도시 좌표)"""
    from city_kit import Iso
    import city_hall as CH
    A = np.zeros((1248, 1824, 4), np.uint8); A[...] = (255, 0, 255, 255); p = Iso(A); p.at(832, 535); CH.hall(p); m = (A[..., :3] != (255, 0, 255)).any(-1)[at[1]:at[1] + big.height, at[0]:at[0] + big.width]
    b, a = np.asarray(big).copy(), np.asarray(one).copy(); b[m] = 0; a[m.reshape(a.shape[0], 2, a.shape[1], 2).sum((1, 3)) >= 2] = 0; return Image.fromarray(b, 'RGBA'), Image.fromarray(a, 'RGBA')
def hd(n):
    im = fitted(n); W, H = im.size; o = im.resize((W * 2, H * 2), 0)
    if n in TILE:
        (x, y, w, h), st = TILE[n]
        for k in range(H // h):
            q = tiles(im, (x, k * h, w, h), st); base = np.asarray(im.crop((x, k * h, x + w, k * h + h)).resize((w * 2, h * 2), 0)); a = np.asarray(q).copy(); m = a[..., 3] < 128; a[m] = base[m]; o.paste(Image.fromarray(a, 'RGBA'), (x * 2, k * h * 2))
        return o
    if n == 'a92.d': a = np.asarray(im).copy(); m = (a[..., 0] > 200) & (a[..., 1] < 60) & (a[..., 2] > 200) & (a[..., 3] > 0); a[m] = (74, 144, 172, 255); im = Image.fromarray(a, 'RGBA')      # 죽은 물고기 그림의 자홍색 티
    for x, y, w, h in CELLS[n]:
        c = im.crop((x, y, min(W, x + w), min(H, y + h))); q = pixup.up(c); q = q if n in SOFT else guard(c, q); z = Image.new('RGBA', q.size, (0, 0, 0, 0)); o.paste(z, (x * 2, y * 2)); o.alpha_composite(q, (x * 2, y * 2))
    if n in [f'{k}.m' for k in range(62, 72)] + ['14.m']:                                      # 가운데 겹친 한 줄: 두 칸을 다시 얹는다
        o = Image.new('RGBA', o.size, (0, 0, 0, 0)); [o.alpha_composite(guard(im.crop((x, y, x + w, y + h)), pixup.up(im.crop((x, y, x + w, y + h)))), (x * 2, y * 2)) for x, y, w, h in CELLS[n]]
    if n == 'a91.d':                                                                            # 왼쪽 네 줄은 구급차가 아니라 부서진 다리 난간: 새 나무 다리와 같은 색으로
        b = np.asarray(o).copy(); q = b[:, :8]; m = q[..., 3] > 0; l = (q[..., 0] * .3 + q[..., 1] * .59 + q[..., 2] * .11)[m]; q[m, :3] = np.stack([np.interp(l, (0, 60, 120, 200), c) for c in ((58, 112, 152, 196), (36, 76, 108, 152), (24, 48, 66, 100))], -1); o = Image.fromarray(b, 'RGBA')
    for x, y, w, h in KEEP.get(n, ()): o.paste(im.crop((x, y, x + w, y + h)).resize((w * 2, h * 2), 0), (x * 2, y * 2))
    return o
# ---------------------------------------------------------------- 알림창 아래 도시 그림자(30x15·23·13·30 네 조각이 왼쪽부터 이어진다)
def skyline():
    """1조각 보석박물관·왕궁, 2조각 미륵사지 석탑, 3조각 KTX, 4조각 미륵산과 송신탑·시청"""
    S = 4; parts = []
    def cv(h): im = Image.new('L', (60 * S, h * S), 0); return im, ImageDraw.Draw(im)
    P = lambda d, L, v=255: d.polygon([(x * S, y * S) for x, y in L], fill=v)
    B = lambda d, x0, y0, x1, y1, v=255: d.rectangle((x0 * S, y0 * S, x1 * S - 1, y1 * S - 1), fill=v)
    def win(d, xs, ys, w=2, h=2): [B(d, x, y, x + w, y + h, 0) for x in xs for y in ys]
    im, d = cv(28); B(d, 0, 22, 60, 28); P(d, [(3, 28), (18, 3), (34, 28)]); [d.line([(18 * S, 3 * S), (x * S, 28 * S)], fill=0, width=3) for x in (13, 23)]; d.line([(9 * S, 18 * S), (27.5 * S, 18 * S)], fill=0, width=3)      # 유리 피라미드
    P(d, [(33, 15), (37, 9.6), (39, 8), (53, 8), (55, 9.6), (60, 15), (57.6, 16), (35.4, 16)]); P(d, [(38, 8.6), (37.4, 5), (40.4, 6.6), (41, 8.6)]); P(d, [(54, 8.6), (54.6, 5), (51.6, 6.6), (51, 8.6)]); B(d, 37, 16, 56, 28); win(d, (39.4, 43.4, 47.4, 51.4), (18.6,), 2.2, 6); parts.append(im)
    im, d = cv(44); B(d, 0, 34, 60, 44); B(d, 0, 26, 9, 44); win(d, (2, 5.4), (29, 33.4, 37.8)); z = 44; B(d, 12, 40, 52, 44); z = 40; w = 15.4       # 미륵사지 석탑 9층
    for i in range(9): h = 4.4 if i == 0 else 2.; B(d, 32 - w + 2.6, z - h, 32 + w - 2.6, z); (i == 0) and B(d, 30.4, z - 3.4, 33.6, z, 0); z -= h; P(d, [(32 - w - .8, z - 1.1), (32 - w * .6, z + .1), (32 + w * .6, z + .1), (32 + w + .8, z - 1.1), (32 + w - 2.4, z - 1.7), (32 - w + 2.4, z - 1.7)]); z -= 1.5; w -= 1.42
    B(d, 30.6, z - 1.4, 33.4, z); B(d, 31.4, 1.4, 32.6, z); [d.ellipse(((32 - r) * S, (y - .8) * S, (32 + r) * S, (y + .8) * S), fill=255) for y, r in ((z - 2, 1.9), (z - 4, 1.6), (2.4, 1.2))]; B(d, 53, 30, 60, 44); win(d, (55,), (33, 37.4)); parts.append(im)
    im, d = cv(24); B(d, 0, 19, 60, 24); [B(d, x, 15, x + 3, 24) for x in range(1, 60, 9)]; B(d, 0, 13.6, 60, 16.4); [d.ellipse(((x - 2.6) * S, 18.4 * S, (x + 2.6) * S, 25 * S), fill=255) for x in (8, 25, 34, 52)]      # 고가 위 KTX
    P(d, [(3, 13), (6, 9), (11, 5.6), (17, 4), (60, 4), (60, 13)]); P(d, [(9.6, 8.4), (13, 6), (15.6, 5.6), (14.6, 8.4)], 0); win(d, range(19, 58, 5), (6.4,), 3, 2.4); B(d, 37, 4, 37.8, 13, 0); parts.append(im)
    im, d = cv(58); P(d, [(0, 45), (5, 39), (9, 35), (13, 30), (16, 27), (19, 25.4), (22, 26.6), (26, 31), (29, 32.4), (32, 31.6), (36, 35), (41, 41), (46, 46), (60, 50), (60, 58), (0, 58)])                                # 미륵산과 송신탑
    P(d, [(16.4, 27), (18.4, 9), (19.6, 9), (21.6, 27)]); B(d, 18.6, 1, 19.4, 10); [d.line([(a * S, y * S), (b * S, (y + 3) * S)], fill=0, width=2) for y, a, b in ((12, 18.4, 19.8), (16, 18, 20.2), (20, 17.6, 20.6))]; P(d, [(20, 14), (23, 13), (23, 16.4), (20, 16)])
    B(d, 41, 21, 53, 58); P(d, [(40.4, 21), (43, 18), (53.6, 18), (53.6, 21)]); win(d, (43, 46.4, 49.8), range(24, 50, 5)); B(d, 53, 38, 60, 58); win(d, (55.4,), (41, 46)); parts.append(im)
    org = np.asarray(load('v1.d')); A = np.zeros((162, 60, 4), np.uint8); y = 0; errs = []
    for im in parts:                                                                                             # 빗금무늬는 원작 조각의 것을 그대로 잇는다(조각마다 어긋난 자리까지)
        h = im.height // S; y1 = y // 2; g = org[y1:y1 + h // 2]; q = g[..., 3] > 0; Y, X = np.mgrid[:h // 2, :30]; best = min(((np.where((X * a + Y * b + p) % k < k // 2, 65, 56)[q] != g[..., 0][q]).mean(), a, b, p, k) for k in (4, 6, 8) for a in range(1, k) for b in range(1, k) for p in range(k)); e, a_, b_, p_, k_ = best; errs.append(round(float(e), 3))
        t = ((X * a_ + Y * b_ + p_) % k_ < k_ // 2).repeat(2, 0).repeat(2, 1); A[y:y + h, :, :3] = np.where(t[..., None], (65, 65, 76), (56, 56, 66)); A[y:y + h, :, 3] = (np.asarray(im.resize((60, h), Image.BOX)) > 127) * 255; A[y + h:y + h + 2] = (0, 0, 85, 255); y += h + 2
    A[A[..., 3] == 0] = (255, 0, 255, 0); a1 = (A[..., 3].reshape(81, 2, 30, 2).astype(int).mean((1, 3)) > 120); O = A[::2, ::2].copy(); O[..., 3] = a1 * 255; O[~a1] = (255, 0, 255, 0); return Image.fromarray(A, 'RGBA'), Image.fromarray(O, 'RGBA'), errs
# ---------------------------------------------------------------- 서동왕(무왕) 동상
def king():
    """받침대는 원작을 다듬어 쓰고, 갑옷 입은 장군 대신 금관과 도포 차림의 왕을 청동빛으로 새로 세운다"""
    S = 6; im = load('i7.d'); base = pixup.up(im); A = np.zeros((114 * S, 64 * S, 4), np.float32); O = (18, 16, 26)
    def poly(L, c, ol=.9):
        x = [p[0] for p in L]; y = [p[1] for p in L]; m = Image.new('L', (64 * S, 114 * S), 0); d = ImageDraw.Draw(m); q = [(a * S, b * S) for a, b in L]; d.polygon(q, fill=255); m = np.asarray(m) > 127; c = [np.array([int(k[i:i + 2], 16) for i in (0, 2, 4)], np.float32) for k in ((c,) if isinstance(c, str) else c)]
        if len(c) == 1: v = np.broadcast_to(c[0], (m.sum(), 3))
        else: X = np.mgrid[:114 * S, :64 * S][1][m] / S; t = np.clip((X - min(x)) / max(max(x) - min(x), 1), 0, 1)[:, None] * (len(c) - 1); i = np.minimum(t.astype(int), len(c) - 2)[:, 0]; C_ = np.stack(c); v = C_[i] + (C_[i + 1] - C_[i]) * (t - i[:, None])
        A[m, :3] = v; A[m, 3] = 255; ol and line(L + [L[0]], O, ol)
    def line(L, c, w=.8):
        m = Image.new('L', (64 * S, 114 * S), 0); d = ImageDraw.Draw(m); d.line([(a * S, b * S) for a, b in L], fill=255, width=max(1, round(w * S)), joint='curve'); m = np.asarray(m) > 127; A[m, :3] = np.array(c if not isinstance(c, str) else [int(c[i:i + 2], 16) for i in (0, 2, 4)]); A[m, 3] = 255
    def ell(x, y, a, b, c, ol=.9): poly([(x + a * math.cos(t), y + b * math.sin(t)) for t in np.linspace(0, math.tau, 28, endpoint=False)], c, ol)
    HI, L1, M1, D1, D2 = 'd2cbb0', 'a29a86', '6e6a6c', '45435a', '2b2a40'
    poly([(20, 65), (22, 46), (25, 32), (39, 32), (42, 46), (44, 65), (38, 67), (32, 67.6), (26, 67)], (L1, M1, D1, D2))                                          # 도포 자락
    for a, b in ((25.4, 24), (29, 28.6), (35.4, 36), (39, 40.6)): line([(a, 50), (b, 66)], D2, .7); line([(a - .9, 50), (b - .9, 65.4)], '8a8478' if a < 33 else '5a5868', .6)
    poly([(24, 26), (18.4, 32), (14.4, 43), (15, 52), (20, 55), (26, 50), (30, 42), (28, 30)], (HI, L1, M1)); poly([(40, 26), (45.6, 32), (49.6, 43), (49, 52), (44, 55), (38, 50), (34, 42), (36, 30)], (M1, D1, D2))      # 넓은 소매
    line([(17, 48), (21, 51), (26, 46)], 'e4dec6', .8); line([(47, 48), (43, 51), (38, 46)], '7a7680', .8)
    poly([(25, 24), (39, 24), (41, 30), (37, 41), (32, 44), (27, 41), (23, 30)], (HI, L1, M1, D1)); line([(28, 24.4), (33.6, 33), (36.6, 24.4)], D2, 1.); line([(33.6, 33), (33, 43)], D2, .9)      # 저고리 깃
    poly([(24.6, 44), (39.4, 44), (39.8, 47.6), (24.2, 47.6)], (HI, 'c0b48c', M1)); poly([(30.6, 43.4), (33.6, 43.4), (33.6, 48.4), (30.6, 48.4)], 'e8ddb0', .7)      # 허리띠
    poly([(30.6, 22), (33.8, 22), (33.9, 40.6), (30.4, 40.6)], (HI, L1)); ell(28.9, 39.6, 3., 2.6, (HI, L1), .8); ell(35.3, 39.9, 3., 2.6, (L1, M1), .8)                                         # 홀을 쥔 손
    ell(32, 15.4, 6.2, 7.2, (HI, L1, M1, D1)); poly([(28.4, 19), (32, 20.4), (35.6, 19), (34.4, 25), (32, 28), (29.6, 25)], (L1, M1, D1), .7)                                                # 얼굴과 수염
    line([(28.6, 14.2), (30.8, 14.)], D2, .9); line([(33.4, 14.), (35.6, 14.2)], D2, .9); line([(32, 14.8), (31.6, 17.2)], M1, .6); line([(30, 18.6), (34, 18.6)], D2, .7)
    poly([(24.8, 12), (26, 6.6), (32, 4.4), (38, 6.6), (39.2, 12), (32, 10.6)], (HI, L1, M1, D1)); poly([(24.4, 12.6), (39.6, 12.6), (39.2, 10.4), (24.8, 10.4)], ('ece2b4', L1, M1), .7)           # 관모
    for s_, c in ((-1, ('ece2b4', L1)), (1, (L1, D1))): poly([(32 + s_ * 6, 10.6), (32 + s_ * 9.4, 5.4), (32 + s_ * 8, 4), (32 + s_ * 9.6, .8), (32 + s_ * 6.2, 2.6), (32 + s_ * 4.8, -.2), (32 + s_ * 3.6, 4.4)], c, .8)      # 불꽃 모양 금제 관식
    q = A.reshape(114, S, 64, S, 4).mean((1, 3)); al = q[..., 3] > 120; q[..., :3] = np.where(al[..., None], q[..., :3] * 255 / np.maximum(q[..., 3:], 1), 0); yy, xx = np.mgrid[:114, :64]; q[..., :3] += (((xx + yy) % 2) * 2 - 1)[..., None] * 3.; q[..., 3] = al * 255; fig = Image.fromarray(np.clip(q, 0, 255).astype(np.uint8), 'RGBA')
    b = np.asarray(base).copy(); yy, xx = np.mgrid[:114, :64]; stand = (yy >= 66) & ~((yy < 70) & (np.abs(xx - 32) < 12) & (b[..., :3].astype(int).sum(-1) < 210)); b[~stand] = 0; t = np.abs(xx - 31.5) / 18. + np.abs(yy - 66.5) / 8.4 <= 1; r = np.hypot((xx - 31.5) / 13., (yy - 66.) / 5.4)      # 받침대 윗면과 발밑 그늘
    top = np.where((r < 1)[..., None], (74, 72, 88), np.where((xx < 31.5)[..., None], (150, 148, 160), (176, 174, 190))); m = t & ((b[..., 3] == 0) | (yy < 73) & (b[..., :3].astype(int).sum(-1) < 300)); b[m, :3] = top[m]; b[m, 3] = 255; base = Image.fromarray(b, 'RGBA'); return base, fig
# ---------------------------------------------------------------- 메인 메뉴 뒤의 산(두 장이 좌우로 이어진다): 봉우리 둘이 나란한 미륵산과 용화산
def hills():
    W, H, S = 246, 104, 4; L1, D1, F1 = (90, 156, 123), (74, 140, 107), (148, 189, 189); A = np.zeros((H * S, W * S, 4), np.uint8); rng = np.random.default_rng(7)
    def rough(L, k):                                                                                             # 능선을 잘게 꺾어 숲이 덮인 산처럼
        o = []
        for (ax, ay), (bx, by) in zip(L, L[1:]):
            n = max(1, int(math.hypot(bx - ax, by - ay) / 3.4)); o += [(ax + (bx - ax) * i / n + (rng.uniform(-k, k) if i else 0), ay + (by - ay) * i / n + (rng.uniform(-k, k) * .7 if i else 0)) for i in range(n)]
        return o + [L[-1]]
    def fill(L, c, inside=None):
        m = Image.new('L', (W * S, H * S), 0); d = ImageDraw.Draw(m); [d.polygon([((x + o) * S, y * S) for x, y in L], fill=255) for o in (-W, 0, W)]; m = np.asarray(m) > 127
        if inside is not None: m &= inside
        A[m] = (*c, 255); return m
    far = [(-30, 40), (-14, 28), (-4, 20), (6, 22), (18, 32), (34, 44), (96, 44), (108, 32), (118, 23), (126, 21), (136, 27), (148, 37), (160, 44), (216, 40)]; fill(rough(far, .5) + [(216, 110), (-30, 110)], F1)
    ridge = [(-12, 50), (4, 45), (16, 38), (28, 27), (38, 17), (47, 9.6), (55, 5.4), (62, 4.6), (69, 7.6), (76, 13), (83, 13.4), (90, 10), (97, 9.4), (104, 12.6), (112, 20), (122, 30), (134, 39), (146, 43), (158, 39), (168, 31.6), (177, 26.4), (185, 25.4), (194, 28), (204, 35), (216, 43), (228, 48.4), (234, 50)]; r = rough(ridge, .55); body = fill(r + [(234, 110), (-12, 110)], L1)
    for q in ([(62, 4.6), (69, 7.6), (76, 13), (83, 13.4), (82, 22), (87, 34), (84, 46), (93, 60), (101, 76), (99, 92), (107, 110), (78, 110), (81, 92), (73, 78), (77, 64), (68, 52), (72, 38), (64, 28), (67, 16)],
              [(97, 9.4), (104, 12.6), (112, 20), (122, 30), (134, 39), (133, 50), (143, 62), (150, 76), (161, 90), (166, 110), (137, 110), (133, 94), (121, 82), (123, 68), (110, 58), (111, 46), (101, 36), (104, 24)],
              [(185, 25.4), (194, 28), (204, 35), (216, 43), (218, 54), (227, 66), (230, 80), (240, 94), (243, 110), (212, 110), (208, 96), (198, 86), (201, 72), (190, 62), (193, 48), (185, 38)],
              [(30, 40), (36, 34), (35, 44), (27, 54), (22, 66), (14, 74), (17, 62)], [(48, 34), (53, 27), (53, 38), (47, 50), (44, 62), (37, 70), (40, 56)], [(166, 50), (172, 43), (171, 54), (163, 64), (157, 74), (158, 62)], [(2, 62), (8, 56), (6, 70), (-4, 84), (-8, 96), (-7, 78)], [(56, 66), (60, 58), (60, 72), (52, 86), (50, 74)], [(176, 74), (181, 66), (181, 80), (172, 94), (170, 82)]): fill(rough(q + [q[0]], .9), D1, body)
    for q in ([(86, 40), (91, 50), (97, 62), (92, 60), (87, 52)], [(116, 40), (122, 50), (131, 62), (124, 60), (117, 51)], [(203, 50), (209, 60), (217, 74), (210, 70), (204, 61)], [(92, 78), (97, 90), (96, 100), (90, 90)], [(142, 82), (149, 94), (150, 104), (142, 94)]): fill(rough(q + [q[0]], .8), L1, body)
    q = A.reshape(H, S, W, S, 4).astype(int); m = (q[..., 3].sum((1, 3)) > 255 * 8); lab = np.stack([((q[..., :3] == np.array(c)).all(-1) & (q[..., 3] > 0)).sum((1, 3)) for c in (L1, D1, F1)], -1); w = lab.argmax(-1); o = np.zeros((H, W, 4), np.uint8); o[..., :3] = np.array((L1, D1, F1))[w]; o[..., 3] = m * 255
    yy, xx = np.mgrid[:H, :W]; near = lambda a: np.stack([np.roll(a, (dy, dx), (0, 1)) for dy, dx in ((0, 2), (0, -2), (2, 0), (-2, 0), (0, 4), (0, -4))]).any(0); lum = m & (w == 0); drk = m & (w == 1); fleck = rng.random((H // 2, W // 2)).repeat(2, 0).repeat(2, 1)      # 명암이 만나는 곳은 원작처럼 점을 흩뿌린다
    o[lum & near(drk) & (fleck < .26)] = (*D1, 255); o[drk & near(lum) & (fleck > .80)] = (*L1, 255)
    top = m & (w < 2) & ~np.roll(m & (w < 2), 1, 0); o[top & (np.gradient(np.argmax(m & (w < 2), 0))[None] > .12) & (yy < 46)] = (*F1, 255); o[top & (np.gradient(np.argmax(m & (w < 2), 0))[None] < -.1) & (yy < 46)] = (112, 178, 142, 255)
    o[~m] = (255, 0, 255, 0); s = np.zeros((H // 2, W // 2, 4), np.uint8); al = m.reshape(H // 2, 2, W // 2, 2).sum((1, 3)) >= 2; b = o.reshape(H // 2, 2, W // 2, 2, 4).transpose(0, 2, 1, 3, 4).reshape(H // 2, W // 2, 4, 4)
    for y in range(H // 2):
        for x in range(W // 2):
            c = [tuple(v) for v in b[y, x] if v[3]]; s[y, x] = max(set(c), key=c.count) if al[y, x] else (255, 0, 255, 0)
    return Image.fromarray(o, 'RGBA'), Image.fromarray(s, 'RGBA')
LET = {'익': '.####....##,##..##...##,##..##...##,##..##...##,##..##...##,.####....##,.........##,...........,.##########,.........##,.........##,.........##,.........##', '산': '...##...##..,...##...##..,...##...##..,..####..####,..#..#..####,.##..##.##..,##....####..,........##..,.##.....##..,.##.........,.##.........,.##########.,.##########.', '타': '########.##..,########.##..,##.......##..,##.......##..,##.......##..,#######..####,#######..####,##.......##..,##.......##..,##.......##..,########.##..,########.##..,.........##..',
    '이': '.#####...##,#######..##,##...##..##,##...##..##,##...##..##,##...##..##,##...##..##,##...##..##,##...##..##,#######..##,.#####...##,.........##,.........##', '쿤': '.##########.,.##########.,.........##.,..#########.,.........##.,........##..,############,############,.....##.....,.....##.....,.##.........,.##.........,.##########.'}
def ship():
    """비행선: 몸통은 다듬고 '익산타이쿤' 은 두 배 해상도로 새로 쓴다"""
    im = load('i1.d'); a = np.asarray(im).copy(); y, x = np.mgrid[:20, :50]; ink = np.isin(a[..., 1], (219, 182, 109, 146)) & (y > 5) & (y < 14) & (x > 2) & (x < 38); ink |= (y > 5) & (y < 14) & (x > 2) & (x < 11) & (a[..., 0] < 219) & (a[..., 0] > 160) & (y < 13); a[ink & (y < 10)] = (255, 36, 0, 255); a[ink & (y >= 10)] = (219, 36, 0, 255)
    b = np.asarray(pixup.up(Image.fromarray(a, 'RGBA'))).copy(); t = np.zeros(b.shape[:2], bool); X = 6
    for c in '익산타이쿤': g = np.array([[q == '#' for q in r] for r in LET[c].split(',')]); t[13:26, X:X + g.shape[1]] |= g; X += g.shape[1] + 2
    b[np.roll(t, (1, 1), (0, 1)) & ~t & (b[..., 3] > 0)] = (150, 20, 0, 255); yy = np.mgrid[:40, :100][0]; b[t] = (255, 228, 184, 255); b[t & (yy > 20)] = (232, 196, 176, 255); return Image.fromarray(b, 'RGBA'), Image.open(io.BytesIO(first('i1.d'))).convert('RGBA')
def first(n): b = open(f'{DST}/{n}', 'rb').read(); b = b[b.find(b'\x89PNG'):]; return b[:b.find(b'IEND') + 8]        # 앞 도구가 고쳐 둔 1배 그림
def hatch(n):
    """빗금무늬 그림자(미용실 알림창 아래): 윤곽만 매끈하게, 빗금은 원작 그대로"""
    im = load(n); a = np.asarray(im); H, W = a.shape[:2]; blue = [y for y in range(H) if (a[y, :, 2] == 85).mean() > .8]; O = np.zeros((H * 2, W * 2, 4), np.uint8); O[..., 0] = O[..., 2] = 255; y0 = 0
    for y1 in blue:
        g = a[y0:y1]; q = g[..., 3] > 0; h = y1 - y0; Y, X = np.mgrid[:h, :W]; e, p, qx, qy, k = min(((np.where((X * i + Y * j + p) % k < k // 2, 65, 56)[q] != g[..., 0][q]).mean(), p, i, j, k) for k in (4, 6, 8) for i in range(1, k) for j in range(1, k) for p in range(k)); f = np.zeros((h + 2, W, 4), np.uint8); f[:h, :, 3] = q * 255; f[h:, :, 3] = 255; f[..., :3] = 60; u = np.asarray(pixup.up(Image.fromarray(f, 'RGBA')))[:h * 2, :, 3] > 127
        t = ((X * qx + Y * qy + p) % k < k // 2).repeat(2, 0).repeat(2, 1); z = O[y0 * 2:y1 * 2]; z[u] = np.where(t[..., None], (65, 65, 76, 255), (56, 56, 66, 255))[u]; O[y1 * 2:y1 * 2 + 2] = (0, 0, 85, 255); y0 = y1 + 1
    return Image.fromarray(O, 'RGBA')
def won():
    """재선 그림(뒤 현수막 글자는 화소 그대로)"""
    im = Image.open(io.BytesIO(first('e_2.d'))).convert('RGBA'); a = np.asarray(im).copy(); B, C = (73, 109, 171, 255), (109, 146, 171, 255); t = (a == C).all(-1) & (np.mgrid[:a.shape[0], :a.shape[1]][0] < 12); a[t] = B; o = np.asarray(pixup.up(Image.fromarray(a, 'RGBA'))).copy(); o[t.repeat(2, 0).repeat(2, 1)] = C; return Image.fromarray(o, 'RGBA'), im
def king_sheet():
    base, fig = king(); a = np.asarray(load('i7.d')); top = Image.new('RGBA', (64, 114), (0, 0, 0, 0)); top.alpha_composite(base); top.alpha_composite(fig, (0, 0)); q = np.asarray(top).astype(np.float32); al = q[..., 3:] / 255; r = (q[..., :3] * al).reshape(57, 2, 32, 2, 3).sum((1, 3)); w = al.reshape(57, 2, 32, 2, 1).sum((1, 3)); o = np.zeros((57, 32, 4), np.uint8); m = w[..., 0] >= 2; o[..., :3] = np.clip(r / np.maximum(w, 1), 0, 255); o[..., 3] = m * 255; o[~m] = 0; return top, Image.fromarray(o, 'RGBA')
def board_font():
    """전광판 글꼴(기울어진 3x6 칸이 A 부터 차례로): N 은 가로줄이 H 보다 한 칸 위일 뿐이라 H 로 읽힌다 → N 한 글자만 새로 찍는다.
    D 와 O 는 원작에서 같은 모양이지만 깎으면 더 알아보기 어려워져 그대로 둔다. 글자 시트라 두 배 그림은 붙이지 않는다"""
    im = load('i5a.d'); none, ink, x = im.getpixel((0, 0)), im.getpixel((2, 0)), (ord('N') - ord('A')) * 3
    for j, r in enumerate(('...', '###', '#.#', '#.#', '#.#', '#..')): [im.putpixel((x + i, j), ink if c == '#' else none) for i, c in enumerate(r)]
    return im
def main():
    n = 0
    for k in list(CELLS) + list(TILE):
        big, one = hd(k), fitted(k) if k in ('i4.d', 'i6.d') else None
        if k == 'i6.d': big, one = behind_hall(big, one)
        write(k, big, one); n += 1
    a, b, e = skyline(); write('v1.d', a, b); a, b = king_sheet(); write('i7.d', a, b); a, b = hills(); write('7.m', a, b); a, b = ship(); write('i1.d', a, b); a, b = won(); write('e_2.d', a, b); write('fbg.d', hatch('fbg.d')); board_font().save(f'{DST}/i5a.d', 'PNG'); print(f'작은 그림 {n + 6}장(두 배 해상도), 전광판 글꼴')
if __name__ == '__main__':
    if len(sys.argv) < 2: main()
    else:
        L = []
        for n in sys.argv[2:]: L.append({'v1.d': lambda: skyline()[0], 'i7.d': lambda: king_sheet()[0], '7.m': lambda: hills()[0], 'i1.d': lambda: ship()[0], 'e_2.d': lambda: won()[0], 'fbg.d': lambda: hatch('fbg.d'), 'i5a.d': board_font}.get(n, lambda: hd(n))())
        Z = int(os.environ.get("Z", 4)); W = Image.new('RGB', (1900, 1500), (110, 120, 104)); x = y = 6; h = 0
        for q in L:
            q = q.resize((q.width * Z, q.height * Z), 0)
            if x + q.width > 1896: x = 6; y += h + 8; h = 0
            W.paste(q, (x, y), q); x += q.width + 12; h = max(h, q.height)
        W.crop((0, 0, 1900, min(1500, y + h + 8))).save(sys.argv[1])
