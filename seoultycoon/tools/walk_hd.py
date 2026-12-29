"""공원·박물관 안을 걷는 작은 사람. 머리 한 칸은 1배 15x13(파마 19x16)이고 2배 층(30x26)에 직접 찍는다.
  시장: 머리 a10~a12(남자)·a20~a22(여자) = 보통/대머리/파마, 칸 순서는 앞·뒤·오른쪽·왼쪽. 몸 a30(남색 양복)·a31(여자)·a32(회색 양복)은 원작 모양 그대로 두고 색만 지금 초상의 옷으로 바꾼다.
  시민: a40~a45(오른쪽·왼쪽), a47·a48(앞·뒤), a49+a59(안내원: 머리 위쪽 + 턱이 달린 몸 두 칸), fkid(아이 네 칸).
옛 그림은 입 둘레가 하얗고 여자 시장도 검은 머리였다 → 지금 시장 얼굴(남: 뒤로 넘긴 검은 머리, 여: 어깨 길이의 갈색 웨이브와 진주 귀걸이)에 맞추고, 시민도 같은 방식의 얼굴로 맞춘다.
미리보기: SHOW=a10,a20 python3 -I tools/walk_hd.py preview.png"""
import io, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mayor_sheet as MS, pixup as PU
C = lambda s: np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], float); P = lambda t: [C(c) for c in t.split()]
BLACK, BROWN = P('0c0a10 1a1820 2c2a36 454356 6a6880'), P('2a110a 47200f 6b361c 934f2a bd7a48'); MAN, WOMAN = P('8a4a26 c47c50 e6a274 fcc096 ffdcb8'), P('9c5836 d69068 f2b28a ffd0ac ffe8d0')
AUBURN, VIOLET, WHITE, GREY, STRAW, DARK = P('26090a 3e1410 5c2418 7e3a24 a45c38'), P('100c18 201a2c 342c46 50466a 746a92'), P('7c7c80 a8a8aa cacac8 e6e6e2 fafaf6'), P('3c3c46 5a5a66 7c7c88 a0a0aa c4c4cc'), P('7a4a12 b0741c dca032 f6c858 ffe89c'), P('1c0a08 341610 4e2618 6e3a24 925838')
class Cel:
    """한 칸을 찍는 판. X, Y 는 머리 기준 좌표(머리 30x26 의 왼쪽 위가 0,0), 색은 다섯 단계 색표로만"""
    def __init__(s, w=30, h=26, ox=0, oy=0): s.ox, s.oy = ox, oy; s.a = np.zeros((h, w, 4), np.uint8); y, x = np.mgrid[0:h, 0:w].astype(float); s.x, s.y = x - ox, y - oy
    def put(s, m, pal, v): v = np.broadcast_to(np.asarray(v, float), m.shape); k = np.clip(np.floor(v), 0, len(pal) - 1).astype(int); s.a[m, :3] = np.stack(pal)[k][m]; s.a[m, 3] = 255
    def dot(s, x, y, c, w=1, h=1):
        for j in range(y + s.oy, y + s.oy + h):
            for i in range(x + s.ox, x + s.ox + w):
                if 0 <= j < s.a.shape[0] and 0 <= i < s.a.shape[1]: s.a[j, i] = (*C(c), 255)
    def ell(s, cx, cy, rx, ry): return ((s.x - cx) / rx) ** 2 + ((s.y - cy) / ry) ** 2 <= 1
    def rows(s, T): k = sorted(T); return (s.x >= np.round(np.interp(s.y, k, [T[i][0] for i in k]))) & (s.x <= np.round(np.interp(s.y, k, [T[i][1] for i in k]))) & (s.y >= k[0]) & (s.y <= k[-1])          # {줄: (왼쪽, 오른쪽)} 사이 줄은 직선으로
    def cloud(s, cx, cy, rx, ry, r, a0=0, a1=2 * np.pi, n=18):
        m = s.ell(cx, cy, rx + r * .3, ry + r * .3)
        for a in np.linspace(a0, a1, n): m |= s.ell(cx + rx * np.cos(a), cy - ry * np.sin(a), r, r)
        return m
    def curl(s): X, Y = s.x, s.y; return 1.35 + np.sin(X * 1.25 + np.cos(Y * .9) * 1.6) * np.cos(Y * 1.2 + np.sin(X * .8)) * 1.05 + (8 - Y) * .05
    def strand(s, ox, oy, k, seed): t = np.arctan2(s.y - oy, s.x - ox); return np.random.RandomState(seed).rand(400)[np.floor(t * k).astype(int) % 400] - .5                                                    # 가닥마다 조금씩 다른 밝기
    def arc(s, cx, r, w=.13): return np.exp(-((np.hypot((s.x - cx) / 13, (s.y - 13) / 12.5) - r) / w) ** 2)
def edge(m): p = np.pad(m, 1); return m & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
def under(m): return np.pad(m, ((1, 0), (0, 0)))[:-1]                                         # 한 줄 아래로
TOP = {0: (10, 20), 1: (7, 22), 2: (5, 24), 4: (3, 26)}; LONG = {7: (1, 28), 11: (0, 29), 15: (1, 28), 18: (0, 29), 21: (0, 29), 24: (2, 27), 25: (3, 26)}
def front(H, K, f, style='hair', cell=(30, 26, 0, 0), perm=(14.5, 11.5, 14.2, 12.2, 4.2), young=False):
    c = Cel(*cell); X, Y, D, full = c.x, c.y, c.dot, c.rows; bald, big = style == 'bald', style == 'perm'
    if big: m = c.cloud(*perm, -.35, np.pi + .35, 13) & (Y < 20); c.put(m, H, c.curl() - (X - 14) * .02)
    elif f: m = full({**TOP, **LONG}) if not bald else full({6: (3, 26), 9: (1, 28), **{k: v for k, v in LONG.items() if k > 11}}); c.put(m, H, 1.6 + c.strand(18, 2, 5, 3) * 1.6 + np.where(Y > 15, np.sin((Y + np.abs(X - 14.5) * .5) * .85) * .8, 0) - (X > 22) * .4)
    else: m = full({**TOP, 7: (2, 27), 12: (2, 27), 15: (3, 26)}) if not bald else full({8: (3, 26), 11: (2, 27), 15: (3, 26)}); c.put(m, H, 1.3 + c.strand(19, 14, 6, 5) * 1.2)
    c.put(edge(m) & (Y > f), H, 0)
    if not f:                                                                                 # 귀
        for a, t in (({13: (3, 5), 14: (2, 5), 16: (2, 5), 18: (3, 5), 19: (4, 5)}, 0), ({13: (24, 26), 14: (24, 27), 16: (24, 27), 18: (24, 26), 19: (24, 25)}, .5)): c.put(full(a), K, 3 - t)
        D(3, 15, 'd08a5c', 1, 3); D(26, 15, 'b87248', 1, 3)
    c.put(full({22: (11, 18), 24: (11, 18), 25: (10, 19)}), K, 1.2 + (Y > 24) * .9)
    face = full({4: (10, 19), 5: (8, 21), 7: (6, 23), 10: (5, 24), 16: (5, 24), 19: (6, 23), 21: (7, 22), 23: (9, 20), 24: (11, 18)}) if not f else full({4: (10, 19), 5: (8, 21), 7: (6, 23), 11: (6, 23), 15: (6, 23), 18: (7, 22), 20: (8, 21), 21: (9, 20), 22: (11, 18)})
    if bald: face |= full({0: (11, 18), 1: (8, 21), 2: (6, 23), 4: (4, 25), 7: (4, 25), 9: (5, 24)})
    c.put(face, K, 3.1 - (X > 20) * .7 - (Y > 20) * .7 + (c.ell(10.5, 9 if not bald else 5, 4.5, 3) | c.ell(9.5, 17.5, 2, 1.4)) * 1.0); c.put(edge(face) & ((Y > 17) | bald & (Y < 8)), K, 1); c.put(edge(face) & (X > 22), K, 1.4)
    if not bald:                                                                              # 앞머리
        if f: hl = full({5: (4, 25), 6: (3, 15), 8: (2, 11), 10: (2, 8), 12: (1, 7), 15: (1, 6), 18: (1, 6), 20: (1, 7), 22: (1, 8), 24: (3, 9)}) | full({5: (18, 26), 7: (20, 27), 9: (21, 28), 12: (22, 28), 16: (23, 28), 19: (23, 28), 21: (22, 28), 24: (21, 26)}) | full({1: (8, 21), 3: (5, 24), 5: (3, 26)})
        else: hl = full({1: (8, 21), 3: (4, 25), 6: (3, 26), 7: (3, 26)}) | full({8: (3, 8), 9: (3, 6), 11: (3, 5), 14: (4, 5)}) | full({8: (20, 26), 9: (22, 26), 11: (24, 26), 14: (24, 25)}) | full({8: (13, 20), 9: (18, 21)})
        if big: hl = full({3: (3, 26), 7: (2, 27)}) | full({8: (2, 8), 10: (2, 6), 14: (3, 5)}) | full({8: (20, 27), 10: (23, 27), 14: (24, 26)}) | full({8: (12, 16)}) if not f else hl & (Y < 23); c.put(hl, H, c.curl())
        else:
            c.put(hl, H, 1.25 + c.strand(19.5, 9 if f else 13, 6 if f else 7, 21 if f else 11) * 1.3 + c.arc(15, .72) * (X < 20) * (1.9 if f else 1.7) + np.where((Y > 15) & f, np.sin((Y - np.abs(X - 14.5) * .6) * .9) * .9, 0) - (X > 21) * .5); c.put(hl & ~np.pad(hl, 1)[2:, 1:-1] & (Y < 16), H, .6); c.put(face & ~hl & under(hl), K, 1.9)
            for y in range(1, 6): c.put(hl & (Y == y) & (np.abs(X - (20 + (y > 3))) < .6), H, 0)                                                                                  # 가르마
    elif f: hl = full({9: (1, 4), 12: (1, 5), 16: (1, 6), 20: (1, 7), 22: (1, 8), 24: (3, 9)}) | full({9: (25, 28), 12: (24, 28), 16: (23, 28), 21: (22, 28), 24: (21, 26)}); c.put(hl, H, 1.7 + c.strand(18, 2, 6, 9) * 1.2 + np.sin((Y - np.abs(X - 14.5) * .6) * .9) * .8)
    else:
        for x in (3, 25): c.put(full({9: (x, x + 1), 14: (x, x + 1)}), H, 1.4)
    br = '%02x%02x%02x' % tuple(int(v) for v in H[1 if not f else 2]); w = 3 if f else 4                                                                                             # 눈썹·눈·코·입
    D(9 if f else 8, 11, br, w); D(18, 11, br, w)
    if not f: D(8, 12, br); D(21, 12, br)
    for x in (9, 19):
        D(x, 13, '26120e', 2, 4 if f else 3); D(x, 14 if f else 13, 'fff6ee'); D(x + 1, 16 if f else 15, '7a4630')
        if f: D(x - (x < 14), 13, '26120e', 3)
    D(14, 17, 'eaa07a' if f else 'd68a5e', 2); D(15, 16, 'f8bc98' if f else 'e6a274')
    if f or young: D(7, 17, 'ffac98', 2); D(20 + (not f), 17, 'ffa48e', 2)
    if f: D(12, 19, 'd8485a', 5); D(13, 20, 'f08088', 3)
    else: D(12, 20, 'a4483a', 6); D(11, 19, 'c47c50'); D(18, 19, 'c47c50'); D(13, 21, 'e89880', 4)
    if f and not young: [D(x, y, q) for x in (7, 22) for y, q in ((18, 'fff2f4'), (19, 'e8c4d0'))]                                                                                   # 진주 귀걸이
    return c
def back(H, K, f, style='hair', cell=(30, 26, 0, 0), perm=(14.5, 10.5, 14.2, 11.2, 4.2)):
    c = Cel(*cell); X, Y, full = c.x, c.y, c.rows; bald = style == 'bald'; c.put(full({20: (10, 19), 24: (10, 19), 25: (9, 20)}), K, 2.3 - (X > 16) * .7 - (Y < 23.5) * .6)
    if not f:
        for a in ({13: (3, 6), 14: (2, 6), 17: (2, 6), 19: (4, 6)}, {13: (23, 26), 14: (23, 27), 17: (23, 27), 19: (23, 25)}): e = full(a); c.put(e, K, 2.4); c.put(edge(e), K, 1.4)
    if style == 'perm': m = c.cloud(*perm) & (Y < 24); c.put(m, H, c.curl()); c.put(edge(m), H, 0); return c
    m = full({**TOP, 7: (2, 27), 13: (2, 27), 17: (4, 25), 20: (6, 23), 22: (9, 20)}) if not f else full({**TOP, **LONG}); c.put(m, H, 1.25 + c.strand(17, -4, 9, 31) * 1.4 + c.arc(14.5, .66) * (Y < 14) * 1.6 + (np.sin((Y + np.abs(X - 14.5) * .35) * .85) * .8 * (Y > 14) if f else 0)); c.put(edge(m) & (Y > 0), H, 0)
    if bald: d = full({0: (10, 19), 1: (7, 22), 2: (5, 24), 4: (3, 26), 8: (3, 26), 10: (5, 24), 12: (8, 21)}); c.put(d, K, 3 - (X > 20) * .8 - (Y > 9) * .8 + c.ell(12, 4, 5, 2.4) * 1.1); c.put(edge(d), K, 1)
    return c
def right(H, K, f, style='hair', cell=(30, 26, 0, 0), perm=(12.5, 10, 13.4, 11.6, 4.2), young=False, pearl=True):
    c = Cel(*cell); X, Y, D, full = c.x, c.y, c.dot, c.rows; bald, big = style == 'bald', style == 'perm'; c.put(full({19: (9, 18), 25: (8, 17)}), K, 1.3 + (Y > 24) * .8)
    skull = full({0: (9, 18), 1: (6, 21), 2: (4, 23), 4: (2, 25), 7: (1, 26), 12: (1, 24), 16: (2, 20), 19: (4, 16), 21: (6, 13)}) if not f else full({0: (9, 18), 1: (6, 21), 2: (4, 23), 4: (2, 25), 7: (1, 26), 11: (0, 24), 15: (1, 20), 18: (0, 16), 21: (0, 15), 24: (2, 13), 25: (3, 12)})
    if big: skull = c.cloud(*perm, -.1, 1.32 * np.pi, 14) & (Y < 24)
    face = full({5: (12, 24), 7: (12, 25), 10: (12, 26), 13: (11, 25), 15: (11, 26), 16: (11, 27), 17: (11, 27), 18: (12, 26), 19: (12, 25), 20: (13, 26), 21: (14, 25), 22: (15, 25), 23: (17, 23)})
    if bald: sk = skull & (Y > 7 + (X > 5) * (X - 5) * .35) & (X < 14); c.put(sk, H, 1.3 + c.strand(12, 2, 6, 7) * 1.2 + (np.sin(Y * .85) * .8 if f else 0)); c.put(edge(sk) & (X < 13), H, 0); face |= full({0: (9, 18), 1: (6, 21), 2: (4, 23), 4: (3, 24), 7: (3, 25), 9: (6, 26), 11: (10, 26)})
    else: v = c.curl() if big else 1.25 + c.strand(22, 12, 7, 17) * 1.3 + c.arc(13, .7) * (Y < 15) * 1.7 + (np.sin((Y + (12 - X) * .4) * .85) * .8 * (Y > 14) if f else 0); c.put(skull, H, v); c.put(edge(skull), H, 0)
    c.put(face, K, 3.1 - (X < 14) * .6 - (Y > 20) * .7 + (c.ell(19, 9 if not bald else 5, 4, 2.6) | c.ell(20, 18, 2, 1.3)) * 1.0); c.put(edge(face) & ((X > 23) & (Y > 8) | (Y > 20) | bald & (Y < 8)), K, 1.5)
    if not bald:                                                                              # 이마 선과 옆머리
        hl = full({4: (10, 25), 6: (9, 25), 7: (9, 24), 8: (9, 20), 9: (9, 17), 11: (9, 15), 14: (9, 13), 17: (9, 12)}) if not f else full({4: (10, 25), 6: (8, 25), 7: (8, 24), 8: (8, 21), 10: (8, 18), 13: (7, 16), 16: (6, 15), 19: (5, 15), 21: (4, 15), 23: (4, 14)}); c.put(hl, H, v); c.put(hl & ~np.pad(hl, 1)[2:, 1:-1] & (X > 12) & (Y < 17), H, .6); c.put(face & ~hl & under(hl), K, 1.9)
    if not f: e = full({13: (10, 12), 14: (9, 13), 16: (9, 13), 18: (10, 12), 19: (10, 11)}); c.put(e, K, 2.6); c.put(edge(e) & (X < 11), K, 1.4); D(11, 15, 'c47c50', 1, 3)
    elif bald: hl = full({10: (6, 10), 12: (4, 12), 15: (3, 13), 18: (2, 14), 21: (1, 14), 24: (3, 12)}); c.put(hl, H, 1.7 + np.sin((Y + X * .4) * .85) * .9)
    br = '%02x%02x%02x' % tuple(int(q) for q in H[1 if not f else 2]); D(20, 11, br, 4 if not f else 3); D(21, 13, '26120e', 2, 4 if f else 3); D(22, 14 if f else 13, 'fff6ee'); D(21, 16 if f else 15, '7a4630')
    if f or young: D(18, 18, 'ffa48e', 3)
    if f: D(20, 13, '26120e', 3); D(22, 20, 'd8485a', 4); D(22, 21, 'f08088', 2)
    else: D(21, 20, 'a4483a', 5); D(22, 21, 'e89880', 3)
    if f and pearl: D(15, 19, 'fff2f4'); D(15, 20, 'e8c4d0')
    return c
def cat(*L): return np.concatenate([x.a if isinstance(x, Cel) else x for x in L], 1)
def pair(c): return cat(c, c.a[:, ::-1])
def mayors():
    o = {}
    for k, H, K, f in (('1', BLACK, MAN, False), ('2', BROWN, WOMAN, True)):
        for i, st in enumerate(('hair', 'bald', 'perm')): b = i == 2; r = right(H, K, f, st, (38, 32, 6, 5) if b else (30, 26, 0, 0)); fc = (38, 32, 4, 5) if b else (30, 26, 0, 0); o[f'a{k}{i}'] = cat(front(H, K, f, st, fc), back(H, K, f, st, fc), r, r.a[:, ::-1])
    return o
def orig(n): return np.asarray(PU.up(Image.open(io.BytesIO(MS.first_png(f'{MS.src}/{n}.d'))).convert('RGBA')).convert('RGBA')).copy()
def citizens():
    o = {}; o['a40'] = pair(right(AUBURN, MAN, False)); o['a41'] = pair(right(VIOLET, WOMAN, True, cell=(28, 26, 0, 0))); o['a43'] = pair(right(VIOLET, MAN, False, cell=(28, 24, 0, 0), young=True))
    c = right(BLACK, WOMAN, True, 'perm', (32, 28, 4, 2), (12.5, 9, 11.5, 8.2, 3.6)); [c.dot(9 + i, 2 + i, q, 2) for i, q in enumerate(('3c9a2c', '7ccc3c', '3c9a2c', '2a7820'))]; o['a42'] = pair(c)
    c = right(DARK, MAN, False, cell=(38, 30, 6, 4)); X, Y = c.x, c.y; brim = np.abs(Y - (4.6 + (12 - X) * .13)) <= 2.3 - np.abs(X - 12.5) * .035; crown = c.rows({-4: (7, 17), -3: (5, 20), -1: (3, 22), 3: (2, 24)}) & (X > -5); brim &= (X > -6) & (X < 30)                # 밀짚모자
    c.put(crown, STRAW, 2.3 + (np.floor(X + Y) % 3 == 0) * .8 - (X < 7) * .8 + c.ell(14, -1, 5, 2) * .9); band = crown & (Y >= 1) & (Y <= 2); c.put(band, P('6a1c14 8c2a1c b03c28 c85038 e07858'), 1.6 + (X > 12) * .8); c.put(edge(crown | brim) & crown, STRAW, .4); c.put(brim, STRAW, 2.7 - (Y > 5 + (12 - X) * .13) * 1.2 + (np.floor(X * .5) % 2) * .4); c.put(edge(crown | brim) & brim & (Y > 4 + (12 - X) * .13), STRAW, .5); o['a44'] = pair(c)
    c = right(WHITE, MAN, False, cell=(46, 26, 14, 1)); X, Y = c.x, c.y; bd = c.rows({17: (12, 14), 19: (12, 18), 21: (13, 25), 22: (13, 25), 24: (15, 24)}) & ~((Y < 22) & (X > 20) & (Y < 21)); c.put(bd, WHITE, 2.6 + c.strand(16, 10, 5, 3) * 1.6); c.put(edge(bd) & (Y > 20), WHITE, 1); c.dot(21, 20, 'a4483a', 4); a = orig('a45')[:, :46]; t = c.a[..., 3] > 0; keep = a.copy(); keep[:, 17:] = 0; keep[:9] = 0; keep[t] = c.a[t]; o['a45'] = pair(_wrap(keep))
    f, b = front(DARK, WOMAN, True, cell=(28, 24, -1, 0), young=True), back(DARK, WOMAN, True, cell=(28, 24, -1, 0))                                                                # 아이: 금빛 머리띠와 분홍 꽃
    for q in (f, b): m = (np.abs(q.y - (3.2 + ((q.x - 14.5) / 12) ** 2 * 3)) < 1) & (np.abs(q.x - 14.5) < 11.6) & (q.a[..., 3] > 0); q.put(m, P('8a5414 b87a20 e0a83c f8d070 fff0b0'), 2.4 + (q.y < 4) * .8 - (q.x > 20) * .8)
    [f.dot(x, y, q, w, h) for x, y, q, w, h in ((23, 5, 'f048b4', 3, 3), (22, 6, 'ff8cd4', 5, 1), (24, 4, 'ff8cd4', 1, 5), (24, 6, 'fff0a0', 1, 1))]; o['a47'] = cat(f, b)
    o['a48'] = cat(front(GREY, MAN, False, 'bald'), back(GREY, MAN, False, 'bald'))
    g = front(BLACK, MAN, False).a; o['a49'] = g[:20].copy(); y = orig('a59')
    for k in (0, 32): q = y[k:k + 6, 8:38]; skin = (q[..., 0] > q[..., 2].astype(int) + 20) | (q[..., :3].min(-1) > 170) | (q[..., 0] > 90) & (q[..., 2] < 60); q[skin] = 0; t = g[20:26, :, 3] > 0; q[t] = g[20:26][t]
    o['a59'] = y; k = orig('fkid')
    for i, h in enumerate((f, f, b, b)): k[:24, i * 28:i * 28 + 28] = h.a
    o['fkid'] = k; return o
def _wrap(a): c = Cel(a.shape[1], a.shape[0]); c.a = a; return c
def recolor(a, who):
    """몸: 옷 색만 지금 초상의 옷으로. 살·흰 셔츠·구두는 그대로"""
    r, g, b = (a[..., i].astype(float) for i in range(3)); on = a[..., 3] > 0; hi = np.maximum(np.maximum(r, g), b); out = a[..., :3].astype(float).copy(); tie = on & (r > 150) & (g < 90) & (b < 160); L = hi / 255
    if who == 0: cloth = on & (b > r + 24) & (b >= g + 16); ramp = ((0, '080a1c'), (.35, '141a3c'), (.62, '232c5c'), (.8, '36427e'), (1, '5468a8')); T = 'ec6a2c'
    elif who == 1: cloth = on & (b > g + 30) & (r > g + 30) & (hi > 60); tie &= False; ramp = ((0, '3c0818'), (.38, '7a1232'), (.55, 'ac1c44'), (.7, 'd23454'), (.85, 'ec5c74'), (1, 'fc98a4')); T = 'ffffff'
    else: cloth = on & ~((r > g + 40) & (g > b)) & (hi < 200) & ~((r > 150) & (g < 90)); ramp = ((0, '17141c'), (.33, '3c3843'), (.48, '5a545e'), (.6, '736b74'), (.78, '938a92')); T = '8a4cc8'; L = (r * .3 + g * .59 + b * .11) / 255 * 1.15
    k = [p for p, _ in ramp]; col = np.stack([C(c) for _, c in ramp]); out[cloth] = np.stack([np.interp(L, k, col[:, i]) for i in range(3)], -1)[cloth]; out[tie] = C(T); return np.dstack([out.round().clip(0, 255).astype(np.uint8), a[..., 3]])
def one(a):
    """2배 → 1배: 네 점 가운데 가장 흔한 색"""
    h, w = a.shape[0] // 2, a.shape[1] // 2; q = a.reshape(h, 2, w, 2, 4).transpose(0, 2, 1, 3, 4).reshape(h, w, 4, 4); o = np.zeros((h, w, 4), np.uint8)
    for y in range(h):
        for x in range(w):
            p = [tuple(map(int, t)) for t in q[y, x] if t[3]]
            if len(p) >= 2: o[y, x] = max(p, key=lambda t: (p.count(t), -sum(t[:3])))
    return o
def png(a): f = io.BytesIO(); Image.fromarray(a).save(f, 'PNG', optimize=True); return f.getvalue()
def main():
    A = {**mayors(), **citizens()}
    for n, a in A.items():
        w, h = Image.open(io.BytesIO(MS.first_png(f'{MS.src}/{n}.d'))).size; assert a.shape[:2] == (h * 2, w * 2), (n, a.shape, w, h); open(f'{MS.mod}/{n}.d', 'wb').write(png(one(a)) + png(a))
    for i in range(3): s = recolor(np.asarray(Image.open(io.BytesIO(MS.first_png(f'{MS.src}/a3{i}.d'))).convert('RGBA')), i); A[f'a3{i}'] = up = np.asarray(PU.up(Image.fromarray(s)).convert('RGBA')); open(f'{MS.mod}/a3{i}.d', 'wb').write(png(s) + png(up))
    print(f'걷는 사람: 시장 머리 여섯·몸 셋, 시민 {len(A) - 9}'); return A
if __name__ == '__main__':
    A = main()
    if len(sys.argv) > 1:
        k = 8; W = Image.new('RGB', (1400, 1100), (142, 142, 150)); x = y = 4; h = 0
        for n in os.environ.get('SHOW', 'a10,a20,a11,a21').split(','):
            u = Image.fromarray(A[n]); u = u.resize((u.width * k, u.height * k), 0)
            if x + u.width > 1396: x = 4; y += h + 8; h = 0
            W.paste(u, (x, y), u); x += u.width + 12; h = max(h, u.height)
        W.crop((0, 0, 1400, min(1100, y + h + 4))).save(sys.argv[1])
