"""지피티 없이 코드로 그린 결말 그림과 찜질방 장면(남자 시장). 결과는 assets/pixel/ending/*.png(도트 하나 = 화소 하나)이고 앱에는 tools/scene_sheet.py 가 넣는다
e_9 백수    배산체육공원 벤치에서 하품하는 시장(초록 추리닝, 구인 신문, 비둘기)          e_10 과로사  제단(영정 사진은 scene_sheet.py photo 가 채운다)
e_11 구속   쇠창살 앞의 수갑          e_12 파면   현수막을 든 시민들          e_4 테마파크 사장  마룡이와 악수          e_5 환경부 장관  만경강에서 묘목을 든 시장
e9          찜질방 장면: 남자 시장은 맨어깨, 여자 시장은 어깨가 드러나는 민소매 찜질복에 수건을 두른 모습
시장의 얼굴과 몸은 앞서 만든 장면(tools/scene_sheet.py 의 도트)에서 오려 쓰므로 다른 결말과 같은 사람이다. 배경·옷·소품은 전부 여기서 그린다
python3 tools/ending_draw.py [이름 …]     그림을 새로 그린다(이름을 안 주면 전부. 시민 얼굴을 줄이는 e_12 만 10초쯤 걸린다)
python3 tools/ending_draw.py preview 파일   그려 둔 그림을 한 장에 모아 본다"""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import scene_sheet as SS; from pixelkit import *
OUT = root + '/assets/pixel/ending'
# ── 함께 쓰는 색(어두운 것부터) ──
SKY = HS('86b4fa 95befb a7cbfc bcd9fc d3e7fb'); CLOUD = HS('c3cdf4 dfe4fb f7f8ff'); GREEN = HS('1c5148 2a6d50 418a52 6aa655 9cc45e cfdd7a'); FAR = HS('4c8a92 5a9a9c 6faaa4 86baa9')
# ── 시장 오려 내기: 앞서 만든 장면의 도트에서 대강의 윤곽(점들)을 주면 나머지는 색 경계를 따라 가른다 ──
CUT = {('악수', 0): (-3, 2, ((125, 17), (127, 11), (132, 6), (140, 2), (146, 0), (152, 1), (155, 5), (162, 5), (167, 9), (170, 15), (170, 23), (168, 31), (168, 43), (172, 47), (180, 51), (188, 54), (196, 55), (196, 87), (97, 87), (97, 71), (110, 69), (115, 64), (117, 60), (125, 56), (135, 53), (142, 51), (137, 46), (133, 40), (131, 31), (130, 25), (126, 21))),
       ('악수', 1): (-3, 2, ((124, 30), (127, 22), (131, 14), (138, 7), (147, 3), (154, 1), (161, 3), (168, 8), (174, 17), (178, 27), (180, 38), (178, 47), (180, 53), (178, 59), (190, 61), (196, 62), (196, 87), (94, 87), (97, 72), (110, 71), (117, 67), (121, 62), (128, 57), (138, 58), (133, 55), (128, 53), (127, 46), (126, 38))),
       ('안내', 0): (-4, 3, ((11, 16), (14, 9), (19, 4), (27, 1), (37, 1), (44, 4), (49, 9), (51, 15), (51, 24), (49, 30), (49, 40), (47, 47), (47, 51), (50, 54), (55, 52), (59, 53), (60, 58), (60, 62), (64, 63), (68, 68), (72, 76), (76, 87), (-1, 87), (-1, 73), (4, 66), (6, 61), (12, 57), (17, 55), (21, 51), (24, 47), (21, 44), (18, 38), (16, 30), (12, 23))),
       ('안내', 1): (-4, 3, ((9, 31), (13, 21), (18, 13), (24, 7), (31, 3), (38, 3), (43, 7), (49, 13), (52, 22), (55, 31), (55, 42), (53, 50), (55, 57), (59, 57), (61, 61), (61, 66), (66, 69), (72, 77), (76, 87), (-1, 87), (-1, 76), (5, 68), (9, 64), (4, 57), (6, 50), (9, 40))),
       ('병실', 0): (-4, 3, ((8, 24), (13, 17), (14, 9), (20, 5), (29, 1), (40, 1), (50, 4), (57, 9), (62, 18), (62, 26), (62, 35), (61, 48), (59, 57), (60, 62), (72, 64), (88, 68), (96, 74), (102, 82), (104, 87), (-1, 87), (-1, 72), (8, 66), (20, 62), (30, 60), (31, 54), (24, 48), (17, 40), (12, 34))),
       ('병실', 1): (-4, 3, ((4, 24), (10, 15), (16, 8), (26, 3), (38, 1), (50, 4), (60, 9), (68, 20), (70, 36), (68, 48), (71, 58), (70, 64), (80, 66), (92, 70), (98, 78), (103, 87), (-1, 87), (-1, 72), (8, 66), (13, 64), (12, 54), (6, 40)))}
def figure(what, w):
    """오려 낸 시장(색, 자리). w = 0 남자, 1 여자"""
    a = SS.scene(0)[w] if what == '악수' else SS.scene(7)[w][:, :112] if what == '병실' else SS.strip('more', 1, 24 + 512 * w, 108, 86); a = a.copy(); i, o, p = CUT[what, w]; q = inside(a.shape, p); bg = ~grown(q, o)
    if what == '악수': bg[:, -1] &= ~q[:, -1]
    return a, ndi.binary_fill_holes(biggest(walk(a, grown(q, i), bg)))
def grid(a): h, w = a.shape[:2]; yy, xx = np.mgrid[:h, :w]; q = a.astype(int); return yy, xx, q[..., 0], q[..., 1], q[..., 2], q @ LUM
# ── e_9 백수 ──
SKIN = HS('8a4630 b5673f d68a58 eda673 f9bd8d fed2a8'); SUIT = HS('0d3a34 14524a 1c6e5c 278a6c 3fa67e 72c79c'); WOOD = HS('5a3324 7d4a2e a3683c c4854c dea266')
PIGEON = ('....ggg.........', '...ggglg........', '...gogggg.......', '.kkggggnn.......', '....nnnnnn......', '....ppnnnggg....', '....gpppgglggg..', '....gggglllgddg.', '.....ggglllddgdd', '.....wgggglddddd', '......wggggg.ddd', '.........r..r...', '........rr.rr...')
PIGEON_C = dict(zip('gdlnpokrw', HS('8a92aa 5c627c b8bed0 408c78 80609a f07a32 3c3c46 d66054 eceef6')))
def bench():
    """한낮의 배산체육공원: 배산, 나무, 철봉, 달리기 길과 나무 벤치 등받이. 등받이에 구인 신문과 비둘기"""
    c = Cv(112, 90); c.sky(HS('86b4fa 93bdfb a1c7fc b0d1fc c0dbfc d2e6fb'), 0, 46); c.cloud(86, 14, 30, CLOUD, 1); c.cloud(108, 27, 18, CLOUD, 2); c.cloud(6, 17, 18, CLOUD, 3); r = np.random.default_rng(3)
    c.leaves(c.poly([(0, 48), (0, 37), (10, 33), (22, 30), (34, 33), (44, 36), (56, 31), (68, 26), (80, 24), (90, 28), (100, 34), (112, 37), (112, 52), (0, 52)]), FAR, [(x, 31 + abs(x - 78) * .12 + r.uniform(0, 10), r.uniform(5, 8)) for x in range(0, 113, 6)], 4, 1.2, 1.3)
    cl = [(x, 47 + r.uniform(-2, 3), r.uniform(5, 8)) for x in range(-2, 116, 8)]; tr = c.box(0, 48, 112, 55)
    for a, b, q in cl: tr = tr | c.ell(a, b, q, q * .9)
    c.leaves(tr & (c.Y < 55), GREEN[:5], cl, 9, 1.25, 1.4); c.fill(c.box(0, 55, 112, 90), HS('6fa053 83b35c 99c468 b2d57a'), np.clip(c.noise(.9, 5) * .75 + .12, 0, .99))
    c.fill(c.poly([(0, 62), (112, 58), (112, 63), (0, 68)]), HS('b8674c c97a58 d78e68'), np.clip(c.noise(.8, 8), 0, .99)); c.fill(c.line([(0, 65), (112, 60.5)], .8), H('f1d9c4')); P = HS('4d5a78 7483a6 a9b8d6 dbe5f6')
    for x0, x1, y0, y1 in ((72, 88, 31, 60), (88, 106, 26, 61)):
        for x in (x0, x1): c.fill(c.box(x - 1, y0, x + 1, y1), P, np.clip((x + 1 - c.X) / 2, 0, .99))
        c.fill(c.box(x0, y0, x1, y0 + 1.6), P, np.clip((y0 + 1.6 - c.Y) / 1.6, 0, .99))
    for y0, y1 in ((58, 64), (67, 73), (76, 82)): c.fill(c.box(0, y0, 112, y1), WOOD, np.clip(.95 - (c.Y - y0) / (y1 - y0) * .75 + (c.grainy(y0) - .5) * .28, 0, .99)); c.fill(c.box(0, y1 - .9, 112, y1), WOOD[0])
    c.fill(c.box(103, 56, 107, 90), HS('32384c 4c566e 78849c'), np.clip((107 - c.X) / 4, 0, .99)); a = c.out()
    c = Cv(112, 90); c.fill(c.poly([(74, 55), (100, 54), (101, 72), (75, 73.5)]), HS('b9bccb d6d8e2 eceef2 fbfaf5'), np.clip(.98 - (c.Y - 54) / 22 - (c.X > 95) * .12, 0, .99)); c.fill(c.poly([(74, 55), (100, 54), (100.4, 56.4), (74.2, 57.4)]), H('ffffff')); c.fill(c.line([(77, 70.8), (98, 70)], .9), H('9aa0b4')); flat(c, a); SS.write(a, word('구인'), 87.5, 63.5, (178, 44, 52))
    for j, row in enumerate(PIGEON):
        for i, ch in enumerate(row):
            if ch != '.' and 88 + i < 112: a[42 + j, 88 + i] = PIGEON_C[ch]
    return a
def idle(w, bg):
    a, m = figure('병실', w); yy, xx, R, G, B, lum = grid(a); face = (xx > 29) & (xx < 61) & (yy > 14)
    m &= ~((B > R - 10) & (lum > 98) & (yy < 58) & ~face); m &= ~((B > R - 10) & (lum > 98) & (yy < 64) & (xx > 66)); m = fillsmall(biggest(m, True), 4)                                       # 머리카락 사이로 보이던 병실 벽과 베개
    a = rim(a, m, lambda z: (z[..., 2] > z[..., 0] + 4) & (z[..., 2] > 84) & (yy < 58)); near(a, (t := m & (yy < 66) & ~face & (B > R - 12) & (lum > 84) & (xx > 8)), m & ~t & (lum < 110))
    # 얼굴: 눈 밑 그늘을 지우고 눈을 감긴 뒤 하품하는 입으로
    yy, xx, R, G, B, lum = grid(a); z = np.zeros(m.shape, bool)
    for x, y, p, r, top in (((40.6, 34.2, 7.2, 4.2, 30.9), (55.4, 32.2, 5.8, 3.8, 29.0)) if w else ((40.4, 34.6, 7.4, 3.7, 31.2), (55.2, 32.3, 5.6, 4.2, 28.4))): z |= (((xx - x) / p) ** 2 + ((yy - y) / r) ** 2 <= 1) & (yy >= top)
    a = heal(a, z & ~((lum < 60) & (xx < 34)), (R > G + 30) & (lum > 150)); c = Cv(112, 86); LASH = H('4a2020' if w else '3a1c1c')
    for p in (([(35.0, 33.0), (37.4, 34.3), (40.4, 34.7), (43.4, 34.1), (45.4, 33.0)], [(51.8, 31.9), (53.6, 32.8), (55.6, 32.8), (57.6, 31.8), (59.0, 30.4)]) if w else ([(35.0, 33.0), (37.4, 34.1), (40.4, 34.5), (43.4, 34.0), (45.4, 33.0)], [(51.4, 31.6), (53.2, 32.4), (55.2, 32.4), (57.2, 31.6), (58.8, 30.2)])): c.fill(c.line([(x, y - 2.1) for x, y in p[1:-1]], .9), H('e2996c')); c.fill(c.line(p, 1.1), LASH)
    if w: c.fill(c.line([(35.2, 32.6), (33.9, 32.2)], .9), LASH); c.fill(c.line([(36.6, 34.4), (35.4, 35.2)], .8), LASH)
    c.fill(c.box(34, 35, 36, 38), H('8cc2f2')); c.fill(c.box(34, 35, 35, 36), H('e4f4ff')); c.fill(c.box(35, 34, 36, 35), H('b8dcf8')); flat(c, a)
    cx, cy, rx, ry = (51.6, 48.4, 4.5, 5.2) if w else (51.4, 49.2, 4.9, 5.6); t = .12; c = Cv(112, 86); old = (xx >= 43) & (xx <= 59) & (yy >= 43) & (yy <= 52); a[old] = np.median(a[old & (lum > 165) & (R > G + 30)], 0)
    c.fill(c.ell(cx, cy + .3, rx + 1.5, ry + 1.5, t), SKIN[3]); c.fill(c.ell(cx, cy, rx + .9, ry + .9, t), H('d85f62' if w else 'c0685a')); c.fill(c.ell(cx, cy, rx, ry, t), H('4a1620')); c.fill(c.ell(cx, cy, rx, ry, t) & c.ell(cx - .2, cy + ry * .78, rx * .86, ry * .62), HS('b04a52 d8707a'), np.clip((c.X - cx + 3) / 6, 0, .99)); c.fill(c.ell(cx, cy, rx * .86, ry, t) & (c.Y < cy - ry + 2.2), H('f6eeea')); flat(c, a)
    # 옷: 환자복의 주름은 살리고 색을 초록으로, 깃·지퍼·흰 줄을 얹는다
    yy, xx, R, G, B, lum = grid(a); cloth = m & (((yy > 56) & (B > R + 12)) | ((yy > 70) & (a.min(-1) > 150))); a = ramp(a, cloth, SUIT, 70, 222); skin = m & ~cloth & (yy >= 70) & (xx > 30) & (xx < 76) & (R > B + 20); c = Cv(112, 86); V = (56.4, 77.5 if w else 77)
    c.fill(c.poly([(46, 77), (68, 75), (71, 87), (45, 87)]), SUIT, np.clip(.62 + (c.noise(1.6, 4) - .5) * .5, 0, .99))
    L = [(30, 64.5), (36, 64.5), (46, 70.5), V, (52, 82.5), (38, 77), (27, 69)] if w else [(27, 60.5), (32.5, 61), (45, 69), V, (52, 82), (38, 76), (25, 67)]; Q = [(65, 65.5), (71, 66), (70, 74), (59, 83), V, (63, 70.5)] if w else [(66, 62.5), (72, 65), (70, 73), (59, 83), V, (63.5, 70)]
    for p, b in ((L, 0), (Q, .12)): c.fill(c.poly(p), SUIT, np.clip(.74 - b - (c.Y - 60) / 60 + (c.noise(1.2, 6) - .5) * .2, 0, .99))
    for p in (L[3:], Q[1:5]): c.fill(c.line(p, 1.3), H('e8f3ee'))
    c.fill(c.line([V, (58.2, 87)], 1.5), H('c8d0d6')); c.fill(c.line([V, (58.2, 87)], .5), H('6a7480')); c.fill(c.box(V[0] - 1, V[1] - .2, V[0] + 1.2, V[1] + 3), H('f2f4f6'))
    for s, p in zip((1, -1), ([(24, 67), (14, 69), (7, 74), (2.5, 81), (1.5, 88)], [(72, 66.5), (82, 68.2), (91, 73.5), (96.5, 81), (99, 88)]) if w else ([(22, 65), (12, 67.8), (5, 72.5), (1, 79), (0, 87)], [(73, 65.8), (84, 67.8), (93, 73), (99, 81), (102, 88)])):
        for d in (0, 2.9): c.fill(c.line([(x + s * d * .62, y + d * .95) for x, y in p], 1.25), H('e8f3ee'))
    l, n = layer(c); put(a, l, n & m); t = skin & ~n; a = ramp(a, t, HS('b9bdd6 d9dcec f3f3fb ffffff'), *np.percentile(a[t].astype(float) @ LUM, (1, 99))); return put(bg.copy(), a, m, 0, 4)
# ── e9 찜질방(남자 시장) ──
BODY = HS('8c4a32 bd7048 df9365 f2a878 fcbb8d fec59a')
def shoulder(a, rows, L, Q, edge, skin, on, n):
    """소매가 있던 턱을 깎아 어깨에서 팔까지 한 줄로 잇는다(L, Q = 줄마다 왼쪽·오른쪽 끝). 깎인 자리는 같은 줄의 벽 나무색으로 메운다"""
    for y, l, r in zip(rows, L, Q):
        l, r, o = int(round(l)), int(round(r)), a[y].copy(); wood = lambda lo, hi: [i for i in range(lo, hi) if o[i, 2] < 96 and o[i, 1] < 150] or [min(range(lo, hi), key=lambda i: o[i, 2])]; wl, wr = wood(9, l - 3), wood(r + 4, 186)
        for x in range(l - n, l): a[y, x] = o[wl[-1 - x % min(4, len(wl))]] if on(o[x]) else o[x]
        for x in range(r + 1, r + n): a[y, x] = o[wr[x % min(4, len(wr))]] if on(o[x]) else o[x]
        a[y, l] = a[y, r] = edge; a[y, l + 1:l + 4] = skin; a[y, r - 3:r] = skin
    return a
def sauna():
    """티셔츠를 맨어깨로. 색은 얼굴과 팔에서 뽑은 여섯 단계, 빛은 위에서"""
    a = SS.scene(9)[0].copy(); h, w = a.shape[:2]; yy, xx, R, G, B, lum = grid(a); k = 6; T = BODY; c = Cv(w, h, k); cover = lambda z: z.reshape(h, k, w, k).mean((1, 3)) > .5
    P = cover(c.poly([(18, 70), (30, 62), (38, 58), (48, 52), (56, 49), (64, 50), (74, 54), (81, 53), (84, 60), (92, 67), (97, 69), (104, 67), (110, 60), (112, 54), (120, 54), (130, 50), (140, 51), (152, 59), (170, 69), (170, 74), (150, 87), (40, 87)]))
    shirt = ((G - B < 34) & (R - G > 38) & (R > 120)) | ((R < 150) & (R - G > 30) & (G - B < 22)); m = ndi.binary_fill_holes(P & (shirt | ndi.binary_closing(shirt & P, iterations=2)))
    for x0, x1 in ((14, 44), (148, 176)): m |= ndi.binary_dilation(m & P, iterations=3) & (xx >= x0) & (xx <= x1) & (yy > 64) & ((G - B < 40) | (R < 215) | ((yy > 70) & (xx > 30) & (xx < 166)))
    m |= (yy > 77) & (xx > 32) & (xx < 159); f = lambda s, p: [(96.5 + s * (x - 96.5), y) for x, y in p]; trap = np.zeros(c.X.shape, bool)
    for s in (-1, 1): trap |= c.poly(f(s, [(85, 50), (85, 68), (58, 68), (56, 50.5), (62, 51.6), (70, 53.2), (78, 52.4)]))
    m |= cover(trap) & ~((yy < 56) & (xx >= 82) & (xx <= 110)); collar = (xx >= 80) & (xx <= 114) & (yy >= 57) & (yy <= 72) & ((G - B < 36) | (lum < 150)) & (yy >= 66 - np.abs(xx - 96.5) * .62); m |= ndi.binary_dilation(collar) & (yy >= 60); m |= (xx >= 109) & (xx <= 113) & (yy >= 52) & (yy <= 70); m |= (yy >= 68) & (xx > 60) & (xx < 130)
    F = np.kron(m, np.ones((k, k), bool)); c.fill(F, T[4]); g = lambda z: z & F
    for s in (-1, 1):
        for p, q in (([(86, 48), (86, 69), (79, 66), (72, 60), (68, 53), (77, 50)], 3), ([(86, 48), (86, 66), (81.5, 63), (79, 57), (79.5, 50)], 2), ([(60, 68), (63.4, 75), (64, 87), (47, 87), (50, 80), (56, 76)], 3), ([(61, 72), (63.2, 78), (63.2, 87), (57, 87), (59, 80)], 2)): c.fill(g(c.poly(f(s, p))), T[q])                    # 목덜미와 겨드랑이 그늘
        c.fill(g(c.line(f(s, [(61.8, 76), (62.8, 81), (62.8, 87)]), 1.1)), T[1]); c.fill(g(c.poly(f(s, [(54, 51.6), (60, 52.2), (56, 57.5), (47, 62.5), (38, 66), (33, 67), (38, 61), (47, 55)]))), T[5])                                          # 어깨 위 빛
        c.fill(g(c.line(f(s, [(91, 71.4), (84, 69.8), (76, 68.0), (69, 66.8)]), 2.0)), T[3]); c.fill(g(c.line(f(s, [(91.5, 70.0), (84, 68.2), (76, 66.4), (68, 65.2)]), 1.1)), T[5]); c.fill(g(c.poly(f(s, [(66, 81), (74, 84.4), (84, 85.4), (92, 84.6), (92, 87), (65, 87)]))), T[3])      # 쇄골과 가슴
    c.fill(g(c.ell(96.5, 71.8, 2.6, 1.7)), T[3]); c.fill(g(c.line([(96.5, 78), (96.5, 87)], 1.6)), T[3]); b = c.out(); a[m] = b[m]; yy, xx, R, G, B, lum = grid(a); a[(yy > 60) & (yy < 76) & ((xx < 46) | (xx > 146)) & (G - B < 34) & (R - G > 52) & (R > 200) & P] = T[4]
    shoulder(a, range(58, 73), (37, 35.5, 34, 32.5, 31, 29.5, 28, 26.6, 25.2, 23.8, 22.4, 21, 19.6, 18, 16.6), (148, 149.5, 151, 152.6, 154.2, 155.8, 157.4, 159, 160.6, 162.2, 163.8, 165.4, 167, 168.6, 170.2), T[3], T[4], lambda v: v[0] > 232 and v[1] > 150, 10)
    yy, xx, R, G, B, lum = grid(a); z = (yy >= 69) & (yy <= 81) & (((xx >= 20) & (xx <= 34)) | ((xx >= 157) & (xx <= 167))) & (G < 182) & (R - B > 70); return heal(a, ndi.binary_dilation(z), G > 184)
BODY_F = HS('a05a3c cf855c eca67a f8bb90 fdc79e fed2ae'); TOWEL = HS('9d93b8 bfb5d4 dad1e8 eee7f4 fcf7fc'); HEM = HS('d9706c ffb4a6')
def sauna_f():
    """여자 시장: 반팔 찜질복을 민소매로 바꾸고 흰 수건을 목에 둘러 앞으로 늘어뜨린다. 옷의 앞판과 목둘레는 원래 그림 그대로"""
    a = SS.scene(9)[1].copy(); h, w = a.shape[:2]; yy, xx, R, G, B, lum = grid(a); k = 6; T = BODY_F; c = Cv(w, h, k); cover = lambda z: z.reshape(h, k, w, k).mean((1, 3)) > .5; f = lambda s, p: [(97 + s * (x - 97), y) for x, y in p]
    hair = ((lum < 74) | ((R < 212) & (B < 104) & (R - G > 62) & (G - B > 8))) & (yy < 64) & (xx > 62) & (xx < 124); ARM = [(63.8, 54.6), (64.8, 60), (64.4, 67), (62.4, 75), (59.4, 87)]
    m = cover(c.poly(ARM + [(33, 87), (33, 79), (29, 72.5), (24, 70.4), (20.6, 69.8), (24, 66.2), (36, 60.8), (45, 57), (52, 54.6), (57, 53.8)])) | cover(c.poly(f(-1, ARM) + [(153, 87), (153, 81), (154, 75), (157, 70.4), (164, 70), (160.4, 66.4), (153, 63.4), (145.6, 59), (137, 54.8), (133, 54)])); m &= ~hair
    F = np.kron(m, np.ones((k, k), bool)); c.fill(F, T[4]); g = lambda z: z & F
    for s in (-1, 1):
        for p, q in (([(64, 58), (65, 68), (61, 87), (47, 87), (51, 79), (57, 69)], 3), ([(64.6, 64), (63.6, 74), (60, 87), (54, 87), (57.6, 78), (61, 69)], 2), ([(53, 54), (60, 55), (54, 60), (45, 65.5), (36, 70), (29, 71), (34, 65.5), (43, 59.5)], 5)): c.fill(g(c.poly(f(s, p))), T[q])
    b = c.out(); a[m] = b[m]
    for y in range(51, 57):                                                       # 어깨 위에 남은 소매 윗단
        for x in (*range(46, 64), *range(130, 150)):
            if not m[y, x] and a[y, x, 0] > 228 and a[y, x, 2] > 110: a[y, x] = a[y, 40 - x % 4] if x < 100 else a[y, 156 + x % 4]
    Y = range(55, 74); X = lambda p: np.interp(Y, [v[1] for v in p], [v[0] for v in p]); L, Q = X([(52, 55), (43.5, 59), (34, 63.5), (25, 68), (19.4, 71), (15.2, 73.4)]), X([(137, 55), (143, 58.4), (152, 63.5), (160.6, 68), (166.2, 71), (170.6, 73.4)]); shoulder(a, Y, L, Q, T[3], T[4], lambda v: v[0] > 228 and v[1] > 120 and v[2] > 92, 13)
    yy, xx, R, G, B, lum = grid(a); inn = (xx > np.interp(yy, Y, L) + 1) & (xx < np.interp(yy, Y, Q) - 1); z = (yy >= 70) & (yy <= 84) & (((xx >= 18) & (xx <= 40)) | ((xx >= 148) & (xx <= 168))) & (R - B > 78) & (G < 186) & inn; a = heal(a, ndi.binary_dilation(z) & (yy >= 70) & inn, (G > 186) & (R > 240)); c = Cv(w, h, k)
    for s in (-1, 1): c.fill(c.line(f(s, ARM), 1.5), HEM[0]); c.fill(c.line(f(s, [(x + 1.5, y) for x, y in ARM]), 1.2), HEM[1])              # 진동 둘레 단
    l, n = layer(c); put(a, l, n & ~hair & (yy > 54)); c = Cv(w, h, k)
    for s, inner, outer, x0, x1 in ((1, [(83.5, 59), (85.4, 66), (84.6, 75), (83.4, 87)], [(66.4, 87), (66.6, 76), (67.2, 67), (68, 59)], 66.5, 85), (-1, [(111.4, 87), (110.2, 75), (109, 66), (108.6, 58)], [(121, 56.5), (126, 66), (127.6, 76), (128.4, 87)], 110, 128)):
        q = c.poly(inner + outer); t = (c.X - x0) / (x1 - x0); c.fill(q, TOWEL, np.clip(.80 - .20 * np.abs(t - .36) * 2 - (c.Y - 60) / 110 + .13 * np.sin(t * 9.4 + c.Y * .05) + (c.noise(.9, 7 + s) - .5) * .14, 0, .99)); c.fill(c.line(inner, 1.2) & q, TOWEL[1]); c.fill(c.line(outer, 1.2) & q, TOWEL[1] if s < 0 else TOWEL[4]); [c.fill(q & (c.Y >= y) & (c.Y < y + 1.1), H('8fb4d8')) for y in (80.5, 83)]
    l, n = layer(c); n &= ~hair & (yy > 57); d = np.zeros_like(n); d[1:, 1:] = n[:-1, :-1]; d &= ~n & (yy > 60) & ~hair & (xx > 64) & (xx < 131); a[d] = (a[d] * .80).astype(np.uint8); return put(a, l, n)
# ── e_4 테마파크 사장 ──
def maryong(h):
    """마룡이 원본(assets/iksan_ref/maryong_full.png)을 좌우로 뒤집어 도트 h 줄 높이로"""
    im = Image.open(root + '/assets/iksan_ref/maryong_full.png').convert('RGBA'); im = im.crop(im.getchannel('A').getbbox()).transpose(0); w = round(im.width * h / im.height); k = 8; a = np.asarray(im.resize((w * k, h * k), Image.LANCZOS)).astype(int); q = Image.fromarray(a[..., :3].astype(np.uint8)).quantize(22, kmeans=3, dither=0); P = np.array(q.getpalette()[:66]).reshape(-1, 3)
    B = np.where(a[..., 3] > 128, np.asarray(q), 255).reshape(h, k, w, k).transpose(0, 2, 1, 3).reshape(h * w, k * k); o = np.zeros((h * w, 3), np.uint8); m = np.zeros(h * w, bool)
    for j, v in enumerate(B):
        s = v[v != 255]
        if len(s) >= k * k * .5: m[j] = True; u, n = np.unique(s, return_counts=True); z = np.argsort(-n)[:2]; o[j] = P[u[z[0]]] if n[z[0]] / len(s) >= .6 or len(z) < 2 else (P[u[z]] * n[z][:, None]).sum(0) / n[z].sum()
    return o.reshape(h, w, 3), m.reshape(h, w)
WALL = HS('9a93c8 bdb6e0 d9d3f0 efeafb'); ROOF = HS('45509e 5f70c8 8496e8 b0c0fb'); PINK = HS('b0487c d86a98 f294b6 fcc2d6')
def funpark():
    """동화 속 성, 대관람차, 풍선. 마룡이 머리 위와 두 사람 사이로 보이게 놓는다"""
    c = Cv(112, 90); c.sky(HS('7fb0f8 8cb8fa 9bc3fc acd0fd c0ddfd d6e9fc'), 0, 70)
    for x, y, q, s in ((76, 9, 20, 2), (106, 30, 24, 1), (50, 44, 22, 3), (4, 50, 24, 6)): c.cloud(x, y, q, CLOUD, s)
    cx, cy, R, t0 = 5, 25, 21, .13; Wt, Wd, Rd = H('f4f2fc'), H('a9aed6'), H('f08a9a'); d = np.hypot(c.X - cx, c.Y - cy); on = lambda i: (cx + R * np.cos(i * np.pi / 6 + t0), cy + R * np.sin(i * np.pi / 6 + t0))
    for a, b in ((cx - 3, -8), (cx + 3, 20)): c.fill(c.line([(cx, cy), (b, 90)], 2.0), Wd)
    for i in range(12): c.fill(c.line([(cx, cy), on(i)], .8), Wd)
    c.fill((d >= R - 1) & (d <= R + .9), H('ee7f92')); c.fill((d >= R - 5) & (d <= R - 4), Wt); c.fill(c.ell(cx, cy, 3), Rd); c.fill(c.ell(cx - .6, cy - .6, 1.4), Wt)
    for i in range(12): x, y = on(i); g = c.ell(x, y + 2.4, 2.9, 2.7); c.fill(g, HS(('c04a5e ee6a74 fbb0ac', 'c98a2c f4bc48 fde08e', '2f7fae 56b2de a8e0f6', '3f8c5a 66bc74 b2e29a', '8a56b0 b482da dcbaf4')[i % 5]), np.clip((x + 3 - c.X) / 6, 0, .99)); c.fill(c.box(x - 2, y + 1.0, x + 2, y + 2.8) & g, H('e8f6fd')); c.fill(c.box(x - .4, y - .6, x + .4, y + .8), Wd)
    def tower(x0, x1, y0, ry, cap, o=1.6): c.fill(c.box(x0, y0, x1, 74), WALL, np.clip((x1 - c.X) / (x1 - x0) * 1.02 - .02, 0, .99)); c.fill(c.poly([(x0 - o, y0 + .6), (x1 + o, y0 + .6), ((x0 + x1) / 2, ry)]), cap, np.clip((x1 + o - c.X) / (x1 - x0 + 2 * o) * 1.05 - .1, 0, .99)); c.fill(c.box(x0 - o, y0 - .2, x1 + o, y0 + 1), cap[0])
    def win(x, y, w=1.8, h=3.6): c.fill(c.box(x - w / 2, y, x + w / 2, y + h) | c.ell(x, y, w / 2, w / 2), H('4a4f8c')); c.fill(c.box(x - w / 2 + .3, y + h - 1.5, x + w / 2 - .3, y + h - .2), H('ffd98a'))
    def pennant(x, y, col): c.fill(c.line([(x, y), (x, y - 5)], .7), H('8f86b8')); c.fill(c.poly([(x, y - 5.2), (x + 5, y - 3.7), (x, y - 2.2)]), H(col))
    tower(43, 53, 19, 6, PINK); tower(34, 41, 27, 14, ROOF); tower(54.5, 62, 33, 20, ROOF); c.fill(c.box(35, 44, 61, 74), WALL, np.clip((62 - c.X) / 26 * .8 + .18, 0, .99))
    for x in np.arange(35, 61, 4): c.fill(c.box(x, 42, x + 2.2, 44.2), WALL[2])
    c.fill(c.box(35, 44.2, 61, 45.4), WALL[1]); win(48, 24, 2.2, 4.4); win(48, 34, 2.2, 4.4); win(37.5, 32); win(58.2, 38); pennant(48, 7, 'f05a64'); pennant(37.5, 15, 'ffc94a'); pennant(58.2, 21, 'ffc94a')
    cl = [(x, 74 + ((i * 7) % 5) - 2, 6 + ((i * 3) % 3)) for i, x in enumerate(range(-2, 118, 9))]; tr = c.box(0, 76, 112, 90)
    for a, b, q in cl: tr = tr | c.ell(a, b, q, q * .85)
    c.leaves(tr, GREEN[:5], cl, 9, 1.3, 1.4); return c.out()
def boss(w, bg):
    """마룡이와 악수하는 시장. 시장의 팔이 마룡이 배 앞을 지나고, 마룡이는 벙어리장갑 같은 손으로 시장 손을 감싼다(팔뚝은 시장 소매 뒤)"""
    D = -70; d = put(bg.copy(), *maryong(92), -37, 11); TE = HS('00606c 00808a 009488 00a894 3cc4aa'); K = HS('d08a64 f4b088 fdcba6 fee0c2' if w else 'c0744a ee9f6e fcbc8e fed3a8'); c = Cv(112, 90); hy = 80.4 if w else 79.4; hx, kx = 87.6 + D, 96.5 + D
    c.fill(c.ell(kx, hy, 6.6, 6.9), K, np.clip(1.0 - (c.Y - hy + 7) / 14.5 - (c.X - kx) * .02, 0, .99))
    for t in (-1.6, 1.4, 4.2): c.fill(c.line([(kx - 5.5, hy + t), (kx - .9, hy + t - .5)], .9), K[0])
    c.fill(c.ell(hx - .3, hy + .5, 8.7, 8.5), TE[0]); c.fill(c.ell(hx, hy, 7.7, 7.6), TE, np.clip(1.06 - np.hypot(c.X - hx + 3, c.Y - hy + 4) / 10.8, 0, .99)); c.fill(c.line([(hx + 3.4, hy - 5.6), (hx + 7.9, hy - 4.9)], 4.6), TE, np.clip(1.02 - (c.Y - hy + 8) / 6.2, 0, .99)); c.fill(c.line([(hx + 2.8, hy - 3.0), (hx + 9, hy - 2.3)], .9), TE[1]); c.fill(c.ell(hx - 2.4, hy - 4.4, 1.9, 1.1, -.5), H('a6ecdf'))
    a, m = figure('악수', w); return put(flat(c, d), a, m, D, 4)
# ── e_5 환경부 장관 ──
WATER = HS('3f79b4 5291c8 6ba9d9 8cc3e8 b4dcf4'); REED = HS('6e5a34 94793f bd9c54 dfc27a f6e2ac'); VEST = HS('1f3f30 2c5a3e 3f764a 5a9355 80b066')
def reed(s, x, y, h, bend, w=1.1, head=3.0, stem=None):
    """갈대 한 포기: 가는 줄기와 한쪽으로 숙인 이삭"""
    p = [(x + bend * (t ** 2) * h * .12, y - h * t) for t in np.linspace(0, 1, 7)]; s.fill(s.line(p, w), stem or REED[1]); tx, ty = p[-1]; d = 1 if bend >= 0 else -1; s.fill(s.line([(tx - d * .2, ty + head * .6), (tx + d * head * .35, ty - head * .5), (tx + d * head * 1.05, ty - head * .7)], head * .62), REED[1:], np.clip((tx + d * 1.5 - s.X) * d / head * .45 + .55 + (s.noise(.8, int(abs(x * 7)) % 97) - .5) * .3, 0, .99))
def heron(c, x, y, k=1.0):
    """물가에 선 왜가리(x, y = 몸통 가운데, k = 크기)"""
    G = HS('56657f 7888a6 9fb0cb c6d3e6'); W = HS('c4cde0 e6ebf6 fcfdff'); K = H('2c3448'); f = lambda *p: [(x + u * k, y + v * k) for u, v in p]; q = lambda u, v, a, b, r=0: c.ell(x + u * k, y + v * k, a * k, b * k, r); X, Y = (c.X - x) / k, (c.Y - y) / k
    for a, b in ((-1, -1.6), (2.6, 3.4)): c.fill(c.line(f((a, 4), (a - .4, 11), (b, 19)), 1.2), H('8a7448'))
    c.fill(c.poly(f((4, -1), (14, 6.4), (9, 6.4), (0, 4))), G[0]); c.fill(q(0, 0, 8.4, 4.9, .38), G, np.clip(.85 - (Y + 4) / 10 + (c.noise(1, 4) - .5) * .3, 0, .99)); c.fill(q(-4.6, .6, 4, 3.6, .3), W, np.clip(.95 - (Y + 2) / 7, 0, .99)); c.fill(c.line(f((1, 1.2), (6, 3.6), (10, 5.4)), 1.2), K)
    c.fill(c.line(f((-6, -1.4), (-8.4, -5.4), (-6.8, -9.6), (-5.6, -13), (-7.4, -16)), 3.0 * k), W, np.clip((-3.6 - X) / 6, 0, .99)); c.fill(c.line(f((-7.6, -2.4), (-9.2, -5.6), (-7.8, -9.4)), .7), K)
    c.fill(q(-8.6, -17.4, 3.3, 2.3), W, np.clip(.9 - (Y + 19) / 5, 0, .99)); c.fill(c.line(f((-9.6, -18.4), (-5.6, -18.2), (-1.8, -16)), 1.1), K); c.fill(c.poly(f((-11.2, -18.4), (-19, -15.7), (-11.2, -15.8))), HS('d08a2c f2b444'), np.clip((-16.2 - Y) / 2 + .5, 0, .99)); c.fill(q(-9.8, -17.2, .8, .8), K)
def river():
    """만경강: 먼 산, 물비늘, 갈대밭, 왜가리"""
    c = Cv(112, 90); c.sky(HS('86b4fa 95befb a7cbfc bcd9fc d3e7fb ecf2f4'), 0, 50)
    for x, y, q, s in ((96, 13, 30, 1), (62, 22, 18, 5), (112, 33, 20, 3), (2, 12, 18, 2)): c.cloud(x, y, q, CLOUD, s)
    for x, y, q in ((66, 9, 1), (73, 6, .8), (79, 10.5, .8)): c.fill(c.line([(x - 3 * q, y - 1.6 * q), (x, y), (x + 3 * q, y - 1.8 * q)], .8), H('5b6c94'))
    c.fill(c.poly([(0, 52), (0, 41), (16, 37), (34, 42), (56, 45), (76, 38), (90, 41), (104, 37), (112, 39), (112, 52)]), HS('7ba7d2 8cb6da 9ec4e0'), np.clip(c.noise(1.6, 3) * .8 + .1, 0, .99)); r = np.random.default_rng(5)
    c.leaves(c.poly([(0, 54), (0, 46), (20, 44), (44, 48), (64, 48), (84, 45), (100, 47), (112, 45), (112, 54)]), HS('3f8080 4f9488 66aa90 86bf96'), [(x, 47 + r.uniform(-1, 2), r.uniform(4, 6)) for x in range(0, 116, 7)], 6, 1.1, 1.3)
    c.fill(c.box(0, 52.5, 112, 90), WATER, np.clip(.95 - (c.Y - 52.5) / 37.5 * .75 + (np.kron(np.random.default_rng(12).random((c.h, 23)).repeat(5, 1)[:, :c.w], np.ones((c.k, c.k))) - .5) * .34, 0, .99)); r = np.random.default_rng(8)
    for _ in range(30): x, y = r.uniform(50, 112), r.uniform(54, 89); c.fill(c.box(x, y, x + r.uniform(3, 9) * (.5 + (y - 52) / 38), y + .95), H('e4f4fc') if r.random() < .6 else WATER[0])
    c.leaves(c.poly([(80, 56), (96, 54), (112, 53), (112, 61), (98, 60), (86, 58.6)]), GREEN[1:], [(x, 56, 4) for x in range(80, 116, 6)], 3, 1.0, 1.4)
    for x in range(84, 113, 4): reed(c, x + r.uniform(-1, 1), 57 + r.uniform(-1, 1), r.uniform(5, 8), r.uniform(-1, 1.4), .7, 1.5)
    heron(c, 98, 61.5, .95); r = np.random.default_rng(21)
    for k in range(4): c.fill(c.box(94 - k * .6 + (k % 2) * 2, 80.4 + k * 1.9, 102 + (k % 2) * 1.5 - k, 81.3 + k * 1.9), HS('9fb0cb dfe8f4')[k % 2])
    for x0, x1, n, h0, h1 in ((106, 115, 14, 26, 46), (70, 92, 15, 9, 19)):
        for i in range(n): x = r.uniform(x0, x1); h = r.uniform(h0, h1) * (1 if x0 > 100 else 1 - .4 * (x - x0) / (x1 - x0)); c.fill(c.line([(x, 92), (x + r.uniform(-4, 3), 92 - h * .62)], 1.1), GREEN[int(r.integers(1, 5))]); reed(c, x, 92, h, r.uniform(.4, 1.6) * -1, .9, r.uniform(2.8, 4.4), REED[int(r.integers(0, 3))])
    return c.out()
def minister(w, bg):
    """안내원 차림의 시장(tools/scene_sheet.py 결말 3)에서 깃발을 어린나무로, 조끼를 초록으로. 나무줄기는 주먹 뒤로 지나고 뿌리는 마대로 쌌다"""
    a, m = figure('안내', w); yy, xx, R, G, B, lum = grid(a); m = m & ~((G > R + 4) & (G > B - 8) & (yy < 62) & (xx < 57)); a = rim(a, m, lambda z: (z[..., 1] > z[..., 0] + 6) & (z[..., 1] > z[..., 2] - 8) & (yy < 60)); yy, xx, R, G, B, lum = grid(a)
    v = m & (yy > (58 if w else 50)) & (lum > (84 if w else 0)) & (R - B > 18) & (R - B < 96) & (G - B > 8) & (R - G < 56) & ~((xx >= 39) & (xx <= 61) & (yy >= 52) & (yy <= 81) & (R - G > 40)) & ~((xx > 20) & (xx < 48) & (yy < 66) & (R - G > 42)); v = ~fillsmall(~v, 3); a = ramp(a, v, VEST, 90, 222); fist = m & (yy >= (56 if w else 52)) & (xx >= 38) & (xx <= 62) & (a[..., 0].astype(int) - a[..., 1] > 36) & ~v
    d = put(bg.copy(), a, m, 0, 4); f = (56.6, 67) if w else (54.5, 63.5); tx, ty = f[0] + 9, f[1] - 27; BK = H('8a5c38'); c = Cv(112, 90); c.fill(c.line([(f[0] + .6, f[1] + 14), f, (f[0] + 5, f[1] - 15), (tx, ty)], 1.9), HS('5a3a26 8a5c38 b07c4c'), np.clip(.5 + (f[0] + 2 - c.X) / 8, 0, .99))
    for p, q in ((-6, -4), (5, -6), (-4, 2)): c.fill(c.line([(tx - 3, ty + 7), (tx + p, ty + q)], 1.0), BK)
    cl = [(tx + p, ty + q, r) for p, q, r in ((-6, 1.5, 4.6), (5.5, -1.5, 5.0), (-.5, -6.5, 4.8), (1, 2.5, 4.4), (8.5, 4, 3.2), (-3, -3, 4.4), (3, -9, 3.2), (-8, -2.5, 2.8))]; t = np.zeros(c.X.shape, bool)
    for p, q, r in cl: t |= c.ell(p, q, r, r * .9)
    c.leaves(t, HS('1f5a44 2f7d4c 519f50 80bf58 b6db72'), cl, 31, 1.15, 1.25)
    for p, q, r in ((f[0] + 6.4, f[1] - 12, .5), (f[0] + 1.6, f[1] - 14, -.7)): c.fill(c.ell(p, q, 2.6, 1.3, r), HS('2f7d4c 80bf58'), np.clip((q + 1 - c.Y) / 2, 0, .99))
    flat(c, d); c = Cv(112, 90); x, y = (57.4, 84.4) if w else (55.0, 82.2); BU = HS('6a4a2c 936a3e b98c56 dcb47c'); c.fill(c.ell(x, y, 7.6, 7.2) | c.poly([(x - 3, y - 9), (x + 3.4, y - 9), (x + 5, y - 3), (x - 5, y - 3)]), BU, np.clip(1.0 - np.hypot(c.X - x + 2.6, c.Y - y + 3) / 11.5 + (c.noise(.9, 9) - .5) * .3, 0, .99)); c.fill(c.line([(x - 4, y - 5.6), (x + 4.2, y - 5.4)], 1.1), H('f0e2c0')); c.fill(c.line([(x - 6.4, y + 1.5), (x - 1, y + 4), (x + 6, y + 2)], .7), BU[0]); return put(flat(c, d), a, fist, 0, 4)
# ── e_12 파면 ──
FACE = {'a0': (19.2, 12.7, 26.2, 12.7, 23.1, 20.9), 'a1': (17.2, 12.4, 23.9, 12.4, 21.1, 19.6), 'a2': (22.1, 12.4, 28.2, 13.3, 24.9, 20.1), 'b0': (16.9, 15.3, 23.9, 14.3, 21.9, 22.3), 'b1': (17.3, 14.2, 24.8, 13.3, 22, 20.8), 'b2': (18, 14.2, 25.4, 13.6, 22.4, 21.7), 'b3': (18.2, 13.6, 25.2, 13.6, 21.8, 21.7), 'c0': (18.9, 12.6, 25.7, 12.6, 22.3, 20), 'c2': (19.9, 13.4, 26.6, 12.3, 25.2, 19.3), 'c3': (17, 12.3, 23.8, 12.3, 20.7, 20.4), 'd2': (17.3, 15.1, 24.6, 15.1, 20.9, 22.1), 'd3': (17.4, 15.4, 24.1, 15.4, 20.8, 22.1)}      # 인물 시트(assets/gpt/people)의 칸 → 왼눈·오른눈·입의 자리(도트 하나 = 14.2 화소일 때)
WEAR = {k: HS(v) for k, v in {'파랑': '1f3f7a 2f5fa8 4c82cc 7aaae4', '초록': '1f4a3c 2f6f54 479470 78bc92', '빨강': '7a2434 a83a46 cc5a5c e88a80', '노랑': '8a6424 bc8c34 dfb44e f4d880', '회색': '343a50 4c556e 6c7690 98a2b8', '보라': '43306c 624a94 866cba b09ada', '흰색': '8a92b0 b8c0d8 dfe4f0 fafbff', '갈색': '4a2e20 724830 996a48 c49468'}.items()}
_people = {}
def bust(n, px):
    """인물 시트의 한 사람을 px 화소가 도트 하나가 되게 줄인다"""
    if n[0] not in _people: _people[n[0]] = np.asarray(Image.open(f'{root}/assets/gpt/people/people_{n[0]}.png').convert('RGB'))
    i, H0 = int(n[1]), 627; a = _people[n[0]][i // 2 * H0:(i // 2 + 1) * H0, i % 2 * H0:(i % 2 + 1) * H0]; q = a.astype(int); bg = (q[..., 2] > 150) & (q[..., 0] < 96) & (q[..., 1] < 120) & (q[..., 2] - q[..., 0] > 90); ys, xs = np.nonzero(~ndi.binary_opening(bg, iterations=2) & ~bg); w = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1)); return small(a[w], bg[w], px, 40)
def citizen(n, px, cloth, mouth=1.0, tint=None):
    """시민 한 사람: 줄인 얼굴에 치켜뜬 눈썹과 외치는 입을 새로 찍고, 옷은 한 가지 색의 평상복으로. tint = 뒷줄(흐리게)"""
    a, m = bust(n, px); k = 14.2 / px; e = [v * k for v in FACE[n]]; h, w = m.shape; yy, xx, R, G, B, _ = grid(a); yy = yy + .5; xx = xx + .5; low = a.min(-1); skin = (R > 196) & (R - B > 44) & (G > 120); z = np.zeros((h, w), bool); mid = np.abs(xx - e[4])
    for x, y in ((e[0], e[1]), (e[2], e[3])): z |= ((xx - x) / (3.9 * k)) ** 2 + ((yy - y + .6) / (3.5 * k)) ** 2 <= 1
    z |= ((xx - e[4]) / 3.6) ** 2 + ((yy - e[5]) / 2.6) ** 2 <= 1; z &= (R - B > 34) | (mid < 6.6 * k); a = heal(a, z & m, skin & m); yellow = m & (R > 190) & (G > 120) & (B < 96) & (yy > e[5] + 3); chin = e[5] + 4.6 * k
    body = m & (yy > chin + 1.2) & ~(skin & (mid < 4.2) & (yy < chin + 3.6)); hair = (yy < chin + 5.5) & (np.stack((R, G, B)).max(0) < 96) & (mid > 4.4) & (mid < 11.5) & (n in ('b0', 'b1', 'b2', 'c2', 'c3')); body = body & ~hair | yellow | (m & (yy > e[5] + 1) & (mid > 8.2 * k) & (R > 150) & (n == 'c0')) | (m & (yy > chin + .6) & (low > 168) & (n == 'c0'))
    t = np.clip(.96 - (yy - chin) / (h - chin + 4) * .62 - np.abs(xx - w * .42) / w * .5 + (np.random.default_rng(len(cloth) + w).random((h, w)) - .5) * .16, 0, .99); a[body] = np.array(WEAR[cloth], np.uint8)[(t * 4).astype(int)][body]; a[body & (np.abs(yy - chin - 1.9 - (4.4 - mid) * .42) < .6) & (mid < 4.6)] = WEAR[cloth][0]
    f = Cv(w, h); D = H('2a1a22')
    for s, x, y in ((1, e[0], e[1]), (-1, e[2], e[3])): f.fill(f.line([(x - 2.3 * s, y - 2.7), (x + 1.9 * s, y - 1.1)], 1.25), D); ex, ey = np.floor(x - 1.0), np.floor(y + .1); f.fill(f.box(ex, ey, ex + 3, ey + 1), H('f3e6da')); f.fill(f.box(ex + 1 if s > 0 else ex, ey, ex + 3 if s > 0 else ex + 2, ey + 1), D)
    cx, cy = e[4], e[5] + .5; r = 2.7 * k ** .5; v = r * mouth; f.fill(f.ell(cx, cy, r, r * 1.02 * mouth), H('b04a48')); f.fill(f.ell(cx, cy, r - .7, r * 1.02 * mouth - .7), H('5a141e')); f.fill(f.box(cx - r + 1, cy - v + .5, cx + r - 1, cy - v + 1.6), H('fbf6f0')); f.fill(f.ell(cx, cy + v * .62, r * .55, r * .32), H('d8646a'))
    if n == 'c0': f.fill(f.poly([(cx - 4.6, chin + .4), (cx + 4.6, chin + .4), (cx + 3.8, chin + 3), (cx, chin + 4.6), (cx - 3.8, chin + 3)]), HS('b8744e d8925f eca873'), np.clip((f.Y - chin) / 4.6, 0, .99)); f.fill(f.line([(cx - 4.6, chin + 1.6), (cx, chin + 5.2), (cx + 4.6, chin + 1.6)], 1.0), H('8a92b0'))
    l, g = layer(f); put(a, l, g & m)
    if tint: a[m] = (a[m] * tint[0] + np.array(tint[1]) * (1 - tint[0])).round().astype(np.uint8)
    return a, m
def fist(c, x, y, x0, y0, sleeve):
    """치켜든 주먹(x, y)과 소매((x0, y0) 에서 올라온다)"""
    K = HS('b86a44 e69a68 fbbd8e'); C = WEAR[sleeve]; mx, my = x + (x0 - x) * .34, y + (y0 - y) * .34; c.fill(c.line([(x, y + 2), (mx, my)], 4.4), K[1]); c.fill(c.line([(mx, my), (x0, y0)], 7.0), C, np.clip(.8 - (c.X - (mx + x0) / 2) / 9, 0, .99)); c.fill(c.line([(mx - 3.2, my), (mx + 3.2, my + .6)], 1.3), C[0]); c.fill(c.ell(x, y, 4.1, 3.9) | c.box(x - 3.6, y - 2.6, x + 3.6, y + 3), K, np.clip(.95 - (c.Y - y + 4) / 11 - (c.X - x) * .03, 0, .99))
    for d in (-1.6, .3, 2.2): c.fill(c.line([(x + d, y - 3.4), (x + d, y - .6)], .7), K[0])
    c.fill(c.line([(x - 3, y + .7), (x + 1.6, y + 1.2)], 1.9), K[2]); c.fill(c.line([(x - 2.6, y + 2), (x + 2, y + 2.4)], .6), K[0])
def picket(c, x, y, w, h, ang):
    q = lambda u, v: (x + u * np.cos(ang) - v * np.sin(ang), y + u * np.sin(ang) + v * np.cos(ang)); c.fill(c.line([q(0, h / 2), q(0, h / 2 + 22)], 1.8), HS('8a5c38 b98a56'), np.clip((q(0, h / 2 + 10)[0] - c.X) / 2 + .5, 0, .99)); c.fill(c.poly([q(-w / 2, -h / 2), q(w / 2, -h / 2), q(w / 2, h / 2), q(-w / 2, h / 2)]), HS('c0c6da e2e6f2 fbfbff'), np.clip(1.1 - (c.Y - y + h / 2) / h * .5, 0, .99)); c.fill(c.line([q(-w / 2, h / 2), q(w / 2, h / 2)], 1.0), H('9aa2be'))
def rally():
    """시장 물러나라는 시민들. 현수막 글은 원작과 같다"""
    c = Cv(112, 90); c.sky(SKY, 0, 34); c.cloud(18, 9, 24, CLOUD, 2); c.cloud(90, 8, 28, CLOUD, 4); cl = [(x, 24 + ((i * 5) % 4), 6.5) for i, x in enumerate(range(-2, 118, 9))]; m = c.box(0, 27, 112, 60)
    for a, b, q in cl: m |= c.ell(a, b, q, q * .9)
    c.leaves(m, GREEN[:5], cl, 3, 1.3, 1.3); d = c.out(); c = Cv(112, 90); picket(c, 20, 9.5, 28, 15, -.04); picket(c, 91, 9.5, 28, 15, .04); flat(c, d); [SS.write(d, word('사퇴'), x, 9.5, (196, 44, 52)) for x in (20, 91)]
    for n, x, y, cl in (('b3', -9, 15, '회색'), ('c2', 9, 15, '빨강'), ('a1', 28, 15, '갈색'), ('b1', 48, 13, '노랑'), ('a2', 64, 15, '초록'), ('b2', 85, 15, '파랑')): put(d, *citizen(n, 17.2, cl, .9, (.86, (92, 110, 150))), x, y)
    c = Cv(112, 90); fist(c, 41.5, 11, 44, 40, '파랑'); fist(c, 69, 9, 66, 40, '빨강'); fist(c, 107, 20, 110, 42, '초록'); flat(c, d)
    for n, x, y, cl, o in (('d2', -12, 24, '파랑', 1.15), ('b0', 10, 23, '보라', .95), ('d3', 29, 25, '초록', 1.05), ('c3', 47, 24, '빨강', 1.2), ('c0', 65, 26, '흰색', .9), ('a0', 82, 24, '갈색', 1.1)): put(d, *citizen(n, 15.4, cl, o), x, y)
    c = Cv(112, 90); top = lambda x: 55.6 + 1.2 * np.sin(x * .105 + .6) + .8 * np.sin(x * .27); T = top(c.X); low = 86.6 + .9 * np.sin(c.X * .12); c.fill(c.Y >= low, HS('3a3f58 565d78 6c7492'), np.clip((c.Y - 85) / 6, 0, .99))
    c.fill((c.Y >= T) & (c.Y < low), HS('b9c0dc d6dbee ebeef9 fbfcff'), np.clip(.86 + .17 * np.sin(c.X * .27 + 1.2) - (c.Y - 60) / 62 + (c.Y < T + 1.6) * .3, 0, .99)); c.fill((c.Y >= low - 1.2) & (c.Y < low), H('98a0c4'))
    for x, sk in ((9, 0), (27, 1), (45, 0), (64, 1), (82, 0), (101, 1)):              # 현수막 윗단을 움켜쥔 손
        y = float(top(x)); K = HS(('b86a44 f0a676 fdc698', 'a85c3c e2935f f6b684')[sk]); c.fill(c.ell(x, y + 1.4, 4.6, 2.9), K[1]); c.fill(c.ell(x - .4, y + .6, 3.9, 1.7), K[2]); [c.fill(c.line([(x + u, y + .6), (x + u, y + 3.6)], .7), K[0]) for u in (-2.2, 0, 2.2)]
    flat(c, d); t = '시민 죽이는 시장'; G = thick(t, 15); x = (112 - sum(4 if g is None else g.shape[1] + 1 for g in G) + 1) / 2
    for g, ch in zip(G, t):
        if g is None: x += 4; continue
        SS.write(d, g, x + g.shape[1] / 2, 72.8, (204, 40, 48) if ch in '죽이는' else (44, 46, 84)); x += g.shape[1] + 1
    return d
# ── e_10 과로사 ──
WD = HS('4a2418 6e3a24 94542f b8743f d89a58 f0c284'); GD = HS('7a4e20 b07c30 dca848 f6d684 fdf0c0')
def mum(c, x, y, r, seed): g = np.random.default_rng(seed); a = np.arctan2(c.Y - y, c.X - x); d = np.hypot(c.X - x, (c.Y - y) * 1.12); m = d <= r * (1 + .10 * np.cos(a * 9 + g.uniform(0, 6))); c.fill(m, HS('a9aecb cdd2e6 eceef8 ffffff'), np.clip(.98 - d / r * .34 - (c.Y - y + (c.X - x) * .4) / r * .20 + .16 * np.cos(a * 9 + g.uniform(0, 6)) * (d / r), 0, .99)); c.fill(d <= r * .30, HS('dca848 f6dc7c'), np.clip((y - c.Y) / r + .6, 0, .99))      # 흰 국화 한 송이
def candle(c, x, y0, y1):
    c.fill(c.box(x - 3.1, y0, x + 3.1, y1), HS('b7a98c e4d9bc fbf4de'), np.clip((x + 3.4 - c.X) / 6.2, 0, .99)); c.fill(c.ell(x, y0, 3.1, 1.0), H('fff8e2')); c.fill(c.box(x + 1.4, y0, x + 3.1, y0 + 5) | c.ell(x + 2.2, y0 + 5, .9, 1.2), H('fff6de')); c.fill(c.line([(x, y0), (x, y0 - 2)], .7), H('4a3a34'))
    for k, h, col in ((2.4, 7.5, 'f39a3c'), (1.6, 5.6, 'fcd05a'), (.85, 3.2, 'fff6cc')): c.fill(c.poly([(x - k, y0 - 3.2), (x - k * .6, y0 - 3.2 - h * .42), (x + .2, y0 - 3.2 - h), (x + k * .75, y0 - 3.2 - h * .36), (x + k, y0 - 3.0), (x + k * .5, y0 - 1.6), (x - k * .5, y0 - 1.6)]), H(col))
    c.fill(c.poly([(x - 5.2, y1), (x + 5.2, y1), (x + 3.6, y1 + 2.4), (x - 3.6, y1 + 2.4)]), GD, np.clip((x + 5 - c.X) / 10, 0, .99)); c.fill(c.box(x - 1.1, y1 + 2.2, x + 1.1, y1 + 8), GD, np.clip((x + 1.1 - c.X) / 2.2, 0, .99)); c.fill(c.poly([(x - 3, y1 + 7.4), (x + 3, y1 + 7.4), (x + 4.8, y1 + 10.2), (x - 4.8, y1 + 10.2)]), GD, np.clip((x + 5 - c.X) / 10, 0, .99))
def altar():
    """장막, 국화, 촛불, 향로가 있는 제단. 액자 안(열 42~66, 줄 10~40)은 비워 둔다"""
    c = Cv(112, 90); fold = .5 + .5 * np.sin(c.X * .62 + .6 * np.sin(c.X * .11)); c.fill(np.ones(c.X.shape, bool), HS('3c4266 4b5279 5d668f 727ca6 8a95bd'), np.clip(.86 - np.abs(c.X - 54) / 58 * .58 - (c.Y / 90) * .22 + (fold - .5) * .24, 0, .99)); g = np.hypot((c.X - 54) / 34, (c.Y - 24) / 30); c.fill(g < 1, HS('727ca6 8490b6 9aa6ca b0bbd8'), np.clip((1 - g) * 1.35 + (fold - .5) * .12, 0, .99))
    for s in (-1, 1): f = lambda p: [(54 + s * (x - 54), y) for x, y in p]; c.fill(c.poly(f([(56, 24), (74, 22), (80, 26), (86, 34), (90, 46), (90, 70), (56, 70)])), WD, np.clip(.52 - ((c.X - 54) * s - 20) / 60 - (c.Y - 22) / 130 + (c.noise(1.1, 3) - .5) * .16, 0, .99)); c.fill(c.line(f([(74, 22), (80, 26), (86, 34), (90, 46), (90, 66)]), 1.8), WD[3]); c.fill(c.line(f([(74, 25), (79, 28.6), (83.4, 35.4), (86.8, 47), (86.8, 66)]), .8), WD[0])
    r = np.random.default_rng(11)
    for s, x0, x1 in ((-1, -4, 21), (1, 91, 116)):
        lm = np.zeros(c.X.shape, bool); cl = [(r.uniform(x0 + 3, x1 - 3), y, r.uniform(5, 7.5)) for y in np.arange(24, 80, 5)]; P = []
        for a, b, q in cl: lm |= c.ell(a, b, q, q)
        c.leaves(lm | c.box(max(x0, 0), 48, min(x1, 112), 84), HS('173f36 24594a 37775a 57985f 86b86a'), cl, 5 + s, 1.5, 1.3)
        for k in range(420):
            x, y, q = r.uniform(x0 + 2, x1 - 2), r.uniform(22, 80), r.uniform(3.3, 4.7)
            if (y >= 34 or abs(x - (x0 if s < 0 else x1)) <= 13) and all(np.hypot(x - a, y - b) > (q + u) * .86 for a, b, u in P): P.append((x, y, q))
        for i, (x, y, q) in enumerate(sorted(P, key=lambda v: v[1])): mum(c, x, y, q, i)
    c.fill(c.box(35, 3.5, 73, 46.5), H('4a2c1c')); c.fill(c.box(36, 4.5, 72, 45.5), GD[1:], np.clip(.95 - (c.X - 36) / 60 - (c.Y - 4) / 70, 0, .99)); c.fill(c.box(38, 6.5, 70, 43.5), GD[0]); c.fill(c.box(38.8, 7.3, 69.2, 42.7), HS('d8dcea f6f7fc'), np.clip(1.2 - (c.Y - 7) / 40, 0, .99)); c.fill(c.box(41, 9, 67, 41), H('8a9ab8'))
    def slab(x0, x1, y0, y1, h=2.4): c.fill(c.box(x0, y0, x1, y0 + h), WD[3:], np.clip(1 - (c.Y - y0) / h * .9, 0, .99)); c.fill(c.box(x0 + 1.4, y0 + h, x1 - 1.4, y1), WD, np.clip(.50 - (c.Y - y0 - h) / (y1 - y0) * .26 + (c.grainy(y0) - .5) * .10, 0, .99)); c.fill(c.box(x0 + 1.4, y0 + h, x1 - 1.4, y0 + h + 1.2), WD[0])
    slab(28, 80, 45, 74)
    for a, b in ((32, 45.5), (62.5, 76)): c.fill(c.box(a, 51, b, 70), WD[1]); c.fill(c.box(a + .9, 51.9, b - .9, 69.1), WD, np.clip(.55 - (c.Y - 52) / 60, 0, .99))
    c.fill(c.box(48.5, 49.5, 59.5, 70), HS('cfd3e4 eff1f8 ffffff'), np.clip(1.1 - (c.X - 48) / 14, 0, .99)); [c.fill(c.box(53, y, 55, y + 2.1), H('3a3e58')) for y in (53.2, 56.6, 60, 63.4)]
    slab(2, 106, 73, 90, 3.0); c.fill(c.box(4, 79.5, 104, 81), WD[4]); c.fill(c.box(4, 81, 104, 82), WD[0]); candle(c, 19, 45, 63.4); candle(c, 89, 45, 63.4); hx, hy = 38.5, 67.5
    for d in (-2.2, 0, 2.2): c.fill(c.line([(hx + d * .5, hy - 4), (hx + d * 1.2, hy - 14)], .8), H('7a4a3c')); c.fill(c.ell(hx + d * 1.2, hy - 14.4, .8, .9), H('ff7a4a'))
    c.fill(c.ell(hx, hy + 1, 6.4, 5.2), GD, np.clip(1.02 - np.hypot(c.X - hx + 2.4, c.Y - hy + 1.4) / 8.6, 0, .99)); c.fill(c.box(hx - 5.4, hy - 4.6, hx + 5.4, hy - 2.6), GD[1:], np.clip((hx + 5.6 - c.X) / 11, 0, .99)); c.fill(c.ell(hx, hy - 4.4, 4.6, .9), GD[0]); [c.fill(c.box(hx + d - .9, hy + 4.6, hx + d + .9, hy + 7), GD[1]) for d in (-4, 4)]
    for x, p in ((38, (0, 2.2, .6, -1.6, -.2)), (41, (0, -1.2, 1.4, .2, 2.2))): c.fill(c.line([(x + v, 52 - i * 3.2) for i, v in enumerate(p)], .8) & (c.Y > 41) & ((c.X < 35) | (c.Y > 46.8)), H('d8dcec'))
    for x, col in ((69, 'a83232 d8503c f08a5c'), (76.4, 'b87a24 e6a83c f8d878')):
        for a, b in ((-2.5, 0), (2.5, 0), (0, -3.2)): c.fill(c.ell(x + a, 69.4 + b, 2.6, 2.5), HS(col), np.clip(1 - np.hypot(c.X - x - a + 1, c.Y - 69.4 - b + 1) / 3.6, 0, .99))
        c.fill(c.poly([(x - 5.4, 71.4), (x + 5.4, 71.4), (x + 3, 73.4), (x - 3, 73.4)]), HS('b9bfd8 eef0fa'), np.clip((x + 4 - c.X) / 9, 0, .99))
    return c.out()
# ── e_11 구속 ──
ST = HS('2a3048 47506e 6f7a9a a0abc6 ced6e6 f1f4fa ffffff'); BAR = HS('12151f 232838 3a4258 566079 79849c 9ca6ba')
def ring(c, cx, cy, R, w, h):
    """강철 고리: 자물쇠 쪽 반은 두 겹 판(가운데 홈), 반대쪽 반은 바깥에 톱니가 난 한 겹 걸쇠. 빛은 왼쪽 위에서"""
    d = np.hypot(c.X - cx, c.Y - cy); an = np.arctan2(c.Y - cy, c.X - cx); rel = (an - h + np.pi) % (2 * np.pi) - np.pi; two = (rel > -2.0) & (rel < .55); t = (np.where(two, R, R - .7) - d) / np.where(two, w, w - 1.5); v = .60 + np.cos(an + 2.2) * (1 - 2 * np.clip(t, 0, 1)) * .30; v = np.where(t < .17, v + .16, v); v = np.where(t > .83, v - .32, v); v = np.where(two & (np.abs(t - .52) < .10), v - .42, v); c.fill((t >= 0) & (t <= 1), ST, np.clip(v, .02, .99))
    for k in np.arange(.75, 2.35, .105): c.fill(c.ell(cx + np.cos(h + k) * (R - .6), cy + np.sin(h + k) * (R - .6), .62), ST[1])
def lock(c, cx, cy, R, ang, L=19, W=13.5):
    """자물쇠 몸통: 고리를 따라 휜 둥근 상자, 열쇠 구멍과 못 둘 → 사슬이 걸리는 자리"""
    nx, ny = np.cos(ang), np.sin(ang); tx, ty = -ny, nx; mx, my = cx + nx * (R + 4.4 - W / 2), cy + ny * (R + 4.4 - W / 2); u = (c.X - mx) * tx + (c.Y - my) * ty; v = (c.X - mx) * nx + (c.Y - my) * ny + u * u * .016; rr = 4.2; q = np.hypot(np.maximum(np.abs(u) - L / 2 + rr, 0), np.maximum(np.abs(v) - W / 2 + rr, 0))
    gx, gy = (c.X - mx) / (L * .5), (c.Y - my) / (L * .5); edge = q > rr - 1.15; inner = (q > rr - 2.3) & ~edge; up = (gx * .6 + gy * .8) < -.1; c.fill(q <= rr, ST, np.clip(np.where(edge, np.where(up, .90, .06), np.where(inner, np.where(up, .70, .27), .49 - (gx * .55 + gy * .75) * .30)), .02, .99))
    k = lambda a, b: (mx + tx * a + nx * (b - a * a * .016), my + ty * a + ny * (b - a * a * .016)); x, y = k(-.4, .6); c.fill(c.ell(x - .35, y - .35, 2.5), ST[5]); c.fill(c.ell(x, y, 2.0), ST[0]); c.fill(c.line([k(-.4, .6), k(3.2, .9)], 1.5), ST[0])
    for a in (-6.2, 6.4): x, y = k(a, -.6); c.fill(c.ell(x, y, 1.35), ST[1]); c.fill(c.ell(x - .35, y - .35, .8), ST[5])
    return mx + nx * 7, my + ny * 7
def link(c, x, y, rx, ry, ang, w): u, v = c.X - x, c.Y - y; p, q = u * np.cos(ang) + v * np.sin(ang), -u * np.sin(ang) + v * np.cos(ang); c.fill((np.hypot(p / rx, q / ry) <= 1) & (np.hypot(p / (rx - w), q / (ry - w)) >= 1), ST, np.clip(.72 - (u * .6 + v * .8) / (max(rx, ry) * 1.5), .05, .99))
def cuffs():
    """유치장 쇠창살 앞의 수갑"""
    c = Cv(112, 90); beam = np.clip(1 - np.abs((c.X + c.Y * .55) - 84) / 40, 0, 1) * np.clip(1.15 - c.Y / 92, 0, 1); c.fill(np.ones(c.X.shape, bool), HS('1a2030 28304a 3a4664 50607f 6d8098 90a6ac b8cbb8'), np.clip(.10 + beam * .72 + (c.noise(2.2, 3) - .5) * .16 - (c.Y > 70) * .12, 0, .99))
    for y in range(8, 70, 12):
        for x in range(-6 + (y // 12 % 2) * 9, 112, 18): c.fill(c.box(x, y, x + 17.2, y + .8) | c.box(x + 17, y - 11, x + 17.8, y), H('1f2740'))
    c.fill(c.box(0, 71, 112, 90), HS('141926 202840 34405a'), np.clip(.75 - (c.Y - 71) / 30 - np.abs(c.X - 60) / 110, 0, .99)); c.fill(c.box(8, 58, 60, 62), HS('2a2230 5a4a52'), np.clip((62 - c.Y) / 4, 0, .99)); c.fill(c.box(8, 62, 60, 73), H('171b2a')); XS = (-2, 15, 32, 49, 66, 83, 100)
    for y in (30.5, 70.5): t = (c.Y - y) / 6.4; c.fill((t >= 0) & (t < 1), BAR, np.clip(.10 + .80 * np.exp(-((t - .26) / .20) ** 2) - (t > .8) * .1, 0, .99))
    for x in XS: t = (c.X - x) / 7.4; c.fill((t >= 0) & (t < 1), BAR, np.clip(.06 + .96 * np.exp(-((t - .32) / .20) ** 2) + .22 * np.exp(-((t - .86) / .10) ** 2) - (c.Y / 90) * .16 + beam * .10, 0, .99))
    for y in (30.5, 70.5):
        for x in XS: c.fill(c.ell(x + 3.7, y + 3.2, 2.1), BAR[1]); c.fill(c.ell(x + 3.2, y + 2.7, 1.4), BAR[5])
    PAIR = ((33.0, 64.6, 20.8, 5.6, -.86), (84.6, 39.6, 20.0, 5.4, -2.42))
    def steel(): [ring(c, *p) for p in PAIR]; return [lock(c, x, y, R, h) for x, y, R, w, h in PAIR]
    base = c.i.copy(); a, b = steel(); m = c.i != base; c.i = base; k = c.k; o = np.zeros_like(m); o[3 * k:, 2 * k:] = m[:-3 * k, :-2 * k]; dark = {v: c.c(tuple(int(z * .42) for z in c.pal[v])) for v in np.unique(c.i[o])}; c.i[o] = np.vectorize(dark.get)(c.i[o])                          # 창살에 지는 그림자
    th = np.arctan2(b[1] - a[1], b[0] - a[0]); q = lambda f: (a[0] + (b[0] - a[0]) * f + np.sin(th) * .3, a[1] + (b[1] - a[1]) * f - np.cos(th) * .3); link(c, *q(.20), 5.6, 4.0, th, 1.7); link(c, *q(.80), 5.6, 4.0, th, 1.7); s, e = q(.34), q(.66); c.fill(c.line([s, e], 3.3), ST[1]); c.fill(c.line([s, e], 2.0), ST[4]); c.fill(c.line([(s[0] - .4, s[1] - .4), (e[0] - .4, e[1] - .4)], .8), ST[6]); steel(); return c.out()
def both(back, fn): bg = back(); return {'m': fn(0, bg), 'f': fn(1, bg)}
ALL = {'e_9': lambda: both(bench, idle), 'e_10': lambda: {'': altar()}, 'e_11': lambda: {'': cuffs()}, 'e_12': lambda: {'': rally()}, 'e_4': lambda: both(funpark, boss), 'e_5': lambda: both(river, minister), 'e9': lambda: {'m': sauna(), 'f': sauna_f()}}
def main(names):
    os.makedirs(OUT, exist_ok=True)
    for n in names or ALL:
        for k, a in ALL[n]().items(): Image.fromarray(a).save(f'{OUT}/{n}{"_" + k if k else ""}.png', optimize=True); print(n + ('_' + k if k else ''), a.shape[1::-1], '색', len(np.unique(a.reshape(-1, 3), axis=0)))
def preview(out):
    z = 4; W = Image.new('RGB', (112 * z * 4 + 36, 90 * z * 3 + 86 * z + 28), (40, 40, 60)); L = ('e_4_m', 'e_4_f', 'e_5_m', 'e_5_f', 'e_9_m', 'e_9_f', 'e_12', '', 'e_10', 'e_11')
    for i, n in enumerate(L):
        if n: a = Image.open(f'{OUT}/{n}.png'); W.paste(a.resize((a.width * z, a.height * z), 0), (4 + i % 4 * (112 * z + 8), 4 + i // 4 * (90 * z + 8)))
    for i, n in enumerate(('e9_m', 'e9_f')): a = Image.open(f'{OUT}/{n}.png'); W.paste(a.resize((a.width * z, a.height * z), 0), (4 + i * (196 * z + 8), 4 + 3 * (90 * z + 8)))
    W.save(out)
if __name__ == '__main__': preview(sys.argv[2]) if sys.argv[1:2] == ['preview'] else main(sys.argv[1:])
