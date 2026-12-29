"""도시 전체 배경을 한 장(1824x1248, 2배 해상도)으로 이어 놓고 익산 풍경으로 고친 뒤 다시 조각(d##)으로 나눈다.
 1) 원본 조각을 1배로 잇고(시청·석산·왕궁리·간판은 앞 단계 도구가 고친 화소만 가져온다) 색을 전체에 고르게 살린다 → 조각 이음새가 없다
 2) pixup 으로 2배 확대  3) 빈터·마을·하천·공장 단지·저수지를 2배 도트로 새로 찍는다  4) 조각으로 잘라 1배+2배 PNG 로 저장  5) 나무 자리에 맞춰 계절 덧그림 표(lx.d·lxs.d)를 고친다
사용: python3 -I tools/city_hd.py [전체그림.png]"""
import glob, io, os, struct, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ND
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here); sys.path.insert(0, here)
import pixup as PU, harmony as HA
from city_kit import *
import city_lots as LO, city_village as VI, city_river as RI, city_blocks as BL, city_hall as CH
from pixel_hd import tree, text
from pixel_hd2 import person
PK, OUT, MOD = '/tmp/pk', root + '/work/pak_mod', root + '/st2android/mod'
def first(b): return Image.open(io.BytesIO(b[:b.find(b'IEND') + 8])).convert('RGBA')
def place():
    Q = {}
    for f in glob.glob(PK + '/d*.d'):
        n = os.path.basename(f)[1:-2]; w, h = first(open(f, 'rb').read()).size; X = 0 if len(n) == 1 else int(n[0], 16); Y = int(n[-1]); x = 0 if X == 0 else 16 + (X - 1) * 64; y = 0 if Y == 0 else 48 + (Y - 1) * 64
        if X == 5 and w < 64: x += 64 - w
        if Y == 1 and h < 64: y += 64 - h
        Q[n] = (x, y, w, h)
    return Q
def stitch(Q, src):
    W, H_ = max(x + w for x, y, w, h in Q.values()), max(y + h for x, y, w, h in Q.values()); C = Image.new('RGBA', (W, H_), (0, 0, 0, 0))
    for n, (x, y, w, h) in Q.items():
        f = src(n)
        if f: im = first(open(f, 'rb').read()); C.paste(im, (x, y), im)
    return np.asarray(C).copy()
CUSTOM = '5 6 15 16 25 26 50 51 60 70 84 93 94 95 a4'.split()                                    # 앞 단계 도구(석산·왕궁리)가 고친 조각만 가져온다. 나머지는 원본에서 시작한다
ROADS = [('b', 470, 463, 478, 344, 372), ('a', 263, 257, 270, 515, 565), ('b', 758, 752, 766, 426, 494), ('b', 470, 463, 478, 589, 607), ('b', 470, 463, 478, 607, 612, 0), ('a', -136, -142, -130, 604, 613, 0), ('a', -136, -142, -130, 613, 634)]                 # 헐어 낸 옛 건물에 가렸던 길: (방향, 가운데 줄, 띠 처음, 끝, x 처음, 끝[, 0 이면 점선 없음]) — 1배
def reroad(o):
    """길바닥과 노란 점선을 다시 깐다(원본과 같은 색·간격)"""
    h, w = o.shape[:2]; yy, xx = np.mgrid[:h, :w]; hit = np.zeros((h, w), bool)
    for d, c, k0, k1, x0, x1, *nd in ROADS:
        q = yy - xx / 2 if d == 'a' else yy + xx / 2; m = (q >= k0) & (q <= k1) & (xx >= x0) & (xx < x1); dash = m & (not nd) & ((xx % 8) < 4) & (yy == np.floor(c + (xx // 2 * 2) / 2 * (1 if d == 'a' else -1)))
        o[m, :3] = (128, 128, 135); o[dash, :3] = (152, 152, 135); hit |= m
    return hit
def base(Q):
    """(원본 1배, 고친 1배)"""
    o = stitch(Q, lambda n: f'{PK}/d{n}.d'); c = stitch(Q, lambda n: f'{OUT}/d{n}.png' if n in CUSTOM and os.path.exists(f'{OUT}/d{n}.png') else f'{PK}/d{n}.d'); chg = (o[..., :3] != c[..., :3]).any(-1)
    o0 = o.copy(); chg &= ~reroad(o); rgb = o[..., :3].astype(np.float32); g = rgb.mean(-1, keepdims=True); e = np.clip(g + (rgb - g) * 1.03, 0, 255); r = o.copy(); r[..., :3] = e; r[chg, :3] = c[chg][:, :3]
    # 왕궁리: 옆 조각에 남은 청록 기와·붉은 담과 초록 줄눈까지 같은 회청색·황토색으로
    import make_iksan_palace as MP
    y0, y1, x0, x1 = 176, 332, 436, 660; q, z = o0[y0:y1, x0:x1, :3].astype(int), r[y0:y1, x0:x1]; key = q[..., 0] << 16 | q[..., 1] << 8 | q[..., 2]; roof_ = np.isin(key, [c[0] << 16 | c[1] << 8 | c[2] for c in list(MP.MAP)[:10]])
    if x1 > x0:
        for c, t in MP.MAP.items(): m = (q == c).all(-1) & (np.mgrid[y0:y1, x0:x1][1] < 512) & (np.mgrid[y0:y1, x0:x1][0] > 224); z[m, :3] = t
        m = (q == (21, 154, 70)).all(-1) & (ND.convolve(roof_.astype(int), np.ones((3, 3), int)) >= 2) & (np.mgrid[y0:y1, x0:x1][0] > 224) & ~chg[y0:y1, x0:x1]; z[m, :3] = (134, 140, 156)
    # 석산: 바위와 숲의 경계를 매끈하게 하고 외톨이 화소를 지운다
    qm = np.zeros(chg.shape, bool)
    for n in '5 6 15 16 25 26 50 51 60 70'.split(): x, y, w, h = Q[n]; qm[y:y + h, x:x + w] = True
    near = ND.binary_dilation(chg & qm, iterations=2) & qm; q = r[..., :3].astype(int); rock = (np.abs(q[..., 0] - q[..., 1]) < 26) & (np.abs(q[..., 1] - q[..., 2]) < 30) & (q.sum(-1) > 260) & near; want = ND.gaussian_filter(rock.astype(float), 1.0) > .5; want = ND.binary_opening(want, iterations=1) | (want & rock & ND.binary_opening(rock, iterations=1))
    lab, k = ND.label(want); big = np.isin(lab, 1 + np.flatnonzero(ND.sum(want, lab, range(1, k + 1)) >= 14)); want &= big; hole, k = ND.label(near & ~want); small = np.isin(hole, 1 + np.flatnonzero(ND.sum(np.ones_like(hole), hole, range(1, k + 1)) < 9)); want |= small & near
    src = r[..., :3].astype(np.float32)
    for cls, bad in ((rock & want, want & ~rock), (~rock & ~want, rock & ~want)):
        if bad.any(): j = ND.distance_transform_edt(~cls, return_distances=False, return_indices=True); r[bad, :3] = src[j[0][bad], j[1][bad]]
    src = r[..., :3].astype(np.float32); L = src.mean(-1); med = np.stack([ND.median_filter(src[..., c], 3) for c in range(3)], -1); out = want & (np.abs(L - med.mean(-1)) > 26); r[out, :3] = med[out]
    return o0, r
def ground(p, x, y, a, b, fn, high=True, keep=None):
    """(x, y) 가 꼭대기인 a x b 구역. 바닥은 마름모 안에만, high 면 높은 것은 위쪽으로 넘칠 수 있다(아래 두 변은 넘지 않는다). keep: 원래 있던 나무를 남길 타원들 (가운데 x, y, 반지름 x, y)"""
    H_, W_ = p.A.shape[:2]; yy, xx = np.mgrid[:H_, :W_]; u, v = xx + .5 - x, (yy + .5 - y) * 2; A_, B_ = (u + v) / 2, (v - u) / 2; m = (A_ <= a) & (B_ <= b) & (u >= -b) & (u <= a)
    if not high: m &= (A_ >= 0) & (B_ >= 0)
    for cx, cy, rx, ry in keep or (): m &= ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 > 1
    old = p.clip; p.clip = m if old is None else (m & old); p.at(x, y); fn(p); p.clip = old
LOTS = dict(gold=[(766, 430), (926, 254), (672, 1120), (862, 1022), (128, 494), (286, 416), (1566, 574), (1438, 766)], stone=[(734, 318), (1086, 334), (670, 990), (722, 824), (798, 1182), (126, 366), (446, 462), (1618, 422), (1366, 602)],
            yam=[(894, 366), (926, 126), (1086, 174), (898, 878), (1054, 798), (254, 590), (414, 670), (1342, 462), (1664, 750)])
def lots(p):
    for i, (x, y) in enumerate(LOTS['gold']): LO.lot(p, x, y, LO.gold, i)
    for i, (x, y) in enumerate(LOTS['stone']): LO.lot(p, x, y, LO.stone, i)
    for i, (x, y) in enumerate(LOTS['yam']): LO.lot(p, x, y, LO.yam, i)
def cell(p, x, y, ks, sd, high=False, keep=None):
    """집터 네 칸짜리 구역(94x94). (x, y) 꼭대기"""
    q = p.A[..., :3].astype(int); walk = (q.min(-1) > 140) & (q.sum(-1) > 500); old = p.clip; p.clip = ~walk if old is None else (old & ~walk)          # 둘레 보도는 그대로 두고 옛 집 조각만 풀로 덮는다
    ground(p, x, y - 4, 102, 102, lambda p: VI.grass(p, -1, 103, -1, 103, sd), False, keep); p.clip = old
    for k, u, v in zip(ks, (0, 47, 0, 47), (0, 0, 47, 47)): ground(p, x, y, 94, 94, lambda p: VI.plot(p, u, v, k, sd + u + v * 2), high, keep)
def foot(p):
    """미륵산 자락: 옛 달동네 조각을 한옥 몇 채와 소나무 숲으로"""
    h, w = p.A.shape[:2]; yy, xx = np.mgrid[:h, :w]; old = p.clip; p.clip = ~((xx < 26) & (yy > 587 + xx * .6)); cell(p, -28, 528, ('han', 'hang', 'han', 'farmtree'), 6, True); p.clip = old
    q = p.A[..., :3].astype(int); m = (yy > 584 + (xx - 84) * .5) & (yy < 612 + (xx - 84) * .5) & (xx > 84) & (xx < 190); brown = (q[..., 0] > q[..., 1] + 14) & (q[..., 1] < 150) | (q.sum(-1) > 400) & (q[..., 0] > q[..., 2] + 24) & (yy > 592 + (xx - 90) * .5); m &= ND.binary_dilation(brown, iterations=1) & (yy > 590 + (xx - 90) * .5)
    G_ = P('58b024', '449418', '2c7814'); ys, xs = np.nonzero(m)
    for y, x in zip(ys, xs): p.A[y, x, :3] = G_[max(0, min(2, int(noise(x // 2, y, 5) * 2.2 + ((x + y) & 1) * .5)))]
    for i, (x, y) in enumerate(((101, 604), (113, 611), (127, 617), (141, 625), (153, 630), (167, 638), (180, 644))): p.at(x, y); VI.pine(p, 0, 0, 15 + i % 3 * 2, .72)
def life(p):
    """강과 둑: 웅포 황포돛배, 백로, 용안 바람개비길. (598..692, 674..746) 은 유람선(아이템 i4)이 서는 자리라 비워 둔다"""
    for x, y in ((806, 800), (1122, 730), (1346, 838)): RI.sailboat(p, x, y)
    for x, y in ((604, 714), (612, 720), (1086, 672), (776, 772)): RI.heron(p, x, y)
    for i, (x, y) in enumerate(((556, 688), (572, 680), (588, 672), (604, 664), (896, 746), (912, 738), (928, 730), (944, 722), (960, 714))): RI.pinwheel(p, x, y, RI.WIN[i % 3], 13)
def villages(p):
    ground(p, 596, 163, 147, 197, lambda p: VI.village(p, 596, 163, [['pines', 'han', 'hang'], ['farm', 'hantree', 'han'], ['gold', 'jeong', 'farmtree'], ['stub', 'farm2', 'house']]), True, [(404, 259, 13, 15)])
    cell(p, 420, 301, ('han', 'hang', 'jeong', 'farm'), 1); cell(p, 766, 127, ('hang', 'hantree', 'farmtree', 'house'), 5); cell(p, 1090, -41, ('pines', 'han', 'hang', 'farm2'), 2, True)
    for x, y in ((1794, 413), (1894, 363)): ground(p, x, y, 98, 104, lambda p: VI.lane(p, 0, 98, 88, 104), False)
    cell(p, 1894, 363, ('han', 'farm', 'gold', 'house'), 4, True); cell(p, 1794, 413, ('han', 'jeong', 'hang', 'farm'), 3, True); cell(p, 1694, 463, ('farm', 'han', 'farm2', 'hantree'), 8)
    cell(p, 1820, 527, ('green', 'gold', 'house', 'farmtree'), 7, True, [(1729, 568, 13, 13)])
def lake(p):
    """동부의 둥근 호수를 한반도 모양 금마저수지(지도연못)로"""
    h, w = p.A.shape[:2]; yy, xx = np.mgrid[:h, :w]; s, d = yy + .5 + (xx + .5) / 2, yy + .5 - (xx + .5) / 2; q = p.A.astype(int); jag = np.array([[noise(x // 3, y // 2, 4) for x in range(w)] for y in range(224, 400)]) * 9
    J = np.zeros((h, w)); J[224:400] = jag; old = ((xx - 1593) / 138.) ** 2 + ((yy - 266) / 56.) ** 2 <= 1; low = (yy > 290) & (xx > 1462 + J) & (xx < 1660); park = (yy >= 224) & (s < 1149) & (old | low) & (d < -399 - J * .5) & (q[..., 3] > 0)
    box_ = np.zeros((h, w), bool); box_[250:296, 1698:1742] = True; green = (q[..., 1] > q[..., 0] + 20) & (q[..., 1] > q[..., 2] + 20); park &= ~(box_ & green)
    W2 = BL.jido(p, 1512, 231, 1618, 351, park, 3); T = lambda x, y: (p.at(x, y), VI.tr(p, 0, 0)); q = p.A[..., :3].astype(int); left = (q[..., 2] > q[..., 1] - 6) & (q[..., 2] > q[..., 0] + 24) & ~W2; edge = np.zeros((h, w), bool); edge[226:320, 1452:1480] = edge[236:300, 1688:1732] = True; teal = (q[..., 2] > q[..., 1] * .72) & (q[..., 0] < 90) & ~W2; p.A[left & edge, :3] = H('189400')[:3]; p.A[teal & edge, :3] = H('0c6410')[:3]
    for x, y in ((1484, 262), (1478, 292), (1504, 330), (1664, 246), (1688, 262), (1652, 300), (1672, 290), (1536, 352), (1630, 322)): T(x, y)
    p.at(1500, 296); VI.pavilion(p, 0, 0, 9); BL.willow(p, 1634, 292); BL.willow(p, 1652, 268, 27); BL.lotus(p, 1556, 262, 8, 1); BL.lotus(p, 1572, 330, 9, 2)
    for x, y, f in ((1539, 262, 1), (1547, 266, 1), (1592, 245, -1), (1577, 312, -1), (1586, 316, -1)): BL.duck(p, x, y, f)
    for x, y, c in ((1510, 270, 'e85860'), (1513, 272, '3878d8'), (1602, 336, 'f8c840'), (1536, 341, 'f8f8fc'), (1578, 278, '9058c8')): p.at(x, y); person(p, 0, 0, c)
if __name__ == '__main__':
    Q = place(); o, r = base(Q); U = np.asarray(PU.up(Image.fromarray(r, 'RGBA'))).copy(); p = Iso(U); full = U[..., 3] > 0; old = U.copy()
    keep = np.zeros(o.shape[:2], bool); keep[90:180, 720:880] = True; q = o[386:414, 420:456, :3].astype(int); keep[386:414, 420:456] = ~((q[..., 2] > 214) & (q[..., 0] < 100)); RI.river(p, o[..., :3], keep)
    lake(p); villages(p); ground(p, 1215, 347, 122, 104, BL.gukhwa, True, [(1332, 409, 13, 13)]); ground(p, 992, 1034, 228, 170, BL.foodpolis); lots(p); foot(p); p.at(832, 535); CH.hall(p); life(p)
    U[~full] = 0; raw = U.copy(); drawn = (np.abs(old[..., :3].astype(int) - U[..., :3]).sum(-1) > 0) & full; U = HA.fit(U, drawn, HA.pal('d*.d'), sat=1.08, g=.6)          # 새로 찍은 곳만 원작 색·명암으로
    # 조각으로 자르기: 1배(2x2 칸의 가운데에 가장 가까운 색) + 2배
    n_ = 0
    for n, (x, y, w, h) in Q.items():
        A = U[2 * y:2 * (y + h), 2 * x:2 * (x + w)]; c = A.reshape(h, 2, w, 2, 4).transpose(0, 2, 1, 3, 4).reshape(h, w, 4, 4).astype(int); j = np.abs(c - c.mean(2, keepdims=True)).sum(-1).argmin(-1); one = np.take_along_axis(c, j[..., None, None], 2)[:, :, 0].astype(np.uint8)
        data = b''
        for im in (one, A): b = io.BytesIO(); Image.fromarray(im.copy(), 'RGBA').save(b, format='PNG', optimize=True); data += b.getvalue()
        open(f'{OUT}/d{n}.png', 'wb').write(data); n_ += len(data)
    import city_season as SE
    print('도시 배경 조각', len(Q), '장', n_ // 1024, 'KB / 계절 덧그림(원래, 새 나무)', SE.apply(old, raw, VI.TREES))
    if len(sys.argv) > 1: Image.fromarray(U, 'RGBA').save(sys.argv[1])
