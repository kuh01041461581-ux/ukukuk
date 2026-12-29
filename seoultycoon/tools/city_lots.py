"""빈터(부지) 바닥 그림: 황금 들녘 / 황등석 야적장 / 고구마밭. 모두 바닥 마름모(94x94) 안에만 그린다 — 건물을 지으면 완전히 가려져야 하므로 높이가 있는 것은 뒤쪽 모서리에서 떨어뜨린다."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from city_kit import *
from pixel_hd2 import person
N = 94
def lot(p, cx, cy, fn, *a, **k):
    """(cx, cy): 부지 가운데(2배 화소). 마름모 밖은 건드리지 않는다"""
    H_, W_ = p.A.shape[:2]; yy, xx = np.mgrid[:H_, :W_]; m = np.abs(xx + .5 - cx) + 2 * np.abs(yy + .5 - cy) <= N + 1; old = p.clip; p.clip = m if old is None else (m & old); p.at(cx, cy - N / 2); fn(p, *a, **k); p.clip = old
def gold(p, v=0):
    """황금 들녘(만경강 너른 논): 익은 논 + 벤 자리와 흰 볏짚 말이 + 농막"""
    ridge(p, 0, N, 0, N, 3)
    if v % 3 == 0: P4 = (('gold', 4, 52, 4, 44), ('stub', 57, 90, 4, 44), ('gold', 4, 36, 49, 90), ('gold', 41, 90, 49, 90))
    elif v % 3 == 1: P4 = (('stub', 4, 44, 4, 44), ('gold', 49, 90, 4, 58), ('gold', 4, 44, 49, 90), ('green', 49, 90, 63, 90))
    else: P4 = (('gold', 4, 90, 4, 34), ('gold', 4, 48, 39, 90), ('stub', 53, 90, 39, 90))
    for i, (k, a0, a1, b0, b1) in enumerate(P4): paddy(p, a0, a1, b0, b1, k, i + v, 'a' if i % 2 == 0 else 'b')
    W = P('b4e4f8', '6cb4e0', '4890c4'); p.top(0, N, N - 4, N, 0, lambda a, b, x, y: H('b8b0a0') if b > N - 1 else W[int(noise(x // 3, y, 2) * 2.9)])      # 농수로
    if v % 3 == 0:
        for a, b in ((64, 14), (76, 22), (64, 32)): bale(p, a, b)
        farmhouse(p, 22, 22, 22, 15, 8, 'blue'); combine(p, 58, 62); scarecrow(p, 22, 72)
    elif v % 3 == 1:
        for a, b in ((34, 20), (22, 34), (36, 36)): bale(p, a, b)
        farmhouse(p, 60, 24, 20, 14, 8, 'orange'); scarecrow(p, 26, 66); scarecrow(p, 76, 48)
    else:
        for a, b in ((62, 50), (78, 60), (64, 70), (80, 80)): bale(p, a, b)
        combine(p, 26, 54, ('58b0f0', '3080c8', '205894')); farmhouse(p, 56, 14, 20, 12, 7, 'green')
def stone(p, v=0):
    """황등석 야적장: 자갈 마당 + 화강암 원석 + 노란 문형 크레인 + 다 깎은 석탑·석등"""
    G_ = P('d4ccc0', 'c4bab0', 'b4aaa4', 'a49a98')
    def ground(a, b, x, y):
        t = noise(x // 2, y, 5) * 1.6 + np.sin(a * .07) * .5 + .6; r = abs(((b - 58) if a < 200 else 0)); 
        if r in (0,) or 55 < b < 57 or 63 < b < 65: t += .8
        return G_[max(0, min(3, int(t + ((x + y) & 1) * .4)))]
    p.top(0, N, 0, N, 0, ground); F = P('78c090', '48986c', '2c6c50')
    p.wl(3, N - 2, 6, 0, 5, lambda u, v_, n, h: F[2] if u % 9 == 0 else F[0] if v_ == h - 1 else F[1] if (u + v_) & 1 else None); p.wr(6, N - 2, 6, 0, 5, lambda u, v_, n, h: F[2] if u % 9 == 0 else F[1] if v_ == h - 1 or (u + v_) & 1 else None)
    if v % 2 == 0:
        farmhouse(p, 20, 20, 30, 16, 10, 'blue', white=True)
        for i, (a, b, w, d, h, z) in enumerate(((60, 18, 12, 9, 7, 0), (75, 18, 11, 9, 7, 0), (66, 20, 12, 8, 6, 7), (62, 34, 11, 9, 6, 0), (77, 33, 10, 9, 8, 0), (18, 70, 12, 9, 7, 0), (33, 70, 11, 9, 6, 0), (25, 72, 11, 8, 6, 7), (18, 83, 13, 8, 5, 0))): granite(p, a, b, w, d, h, z, i)
        gantry(p, 52, 84, 48, 51, 22); granite(p, 62, 66, 12, 9, 7, 0, 21); truck(p, 60, 78, 'f0a030')
        x, y = p.G(68, 52)
        for q in range(12): p.px(x, y - 8 - q, H('484858'))
    else:
        for i, (a, b, w, d, h, z) in enumerate(((18, 18, 13, 10, 8, 0), (34, 17, 12, 10, 8, 0), (25, 19, 12, 9, 6, 8), (20, 32, 12, 9, 6, 0), (54, 16, 12, 9, 7, 0), (70, 16, 12, 9, 6, 0), (74, 70, 12, 10, 8, 0), (76, 83, 12, 8, 6, 0))): granite(p, a, b, w, d, h, z, i + 9)
        farmhouse(p, 56, 38, 28, 16, 10, 'green', white=True)
        def mini(a, b, n):                                      # 다 깎은 석탑
            z = 0; granite(p, a - 6, b - 6, 12, 12, 2, 0, 3); z = 2
            for i in range(n): r = 5 - i * .9; granite(p, a - r + 1, b - r + 1, 2 * r - 2, 2 * r - 2, 4, z, i); z += 4; box(p, a - r - 1, a + r + 1, b - r - 1, b + r + 1, z, z + 1, H('e0dcd4'), H('a8a0a0'), H('fcfaf4')); z += 1
        mini(26, 64, 3); mini(46, 72, 3); gantry(p, 20, 50, 84, 87, 20); truck(p, 58, 72, '4888e0', 'a')
def yam(p, v=0):
    """황토 고구마밭: 붉은 흙 두둑 + 비닐하우스 + 농가 마당"""
    S = P('dc9468', 'c87c50', 'b0643c'); p.top(0, N, 0, N, 0, lambda a, b, x, y: S[int(noise(x // 2, y, 7) * 2.9)])
    if v % 2 == 0:
        paddy(p, 4, 88, 50, 91, 'yam', v, 'a'); paddy(p, 58, 90, 5, 45, 'yam', v + 3, 'b'); greenhouse(p, 14, 28, 38, 15, 10); farmhouse(p, 24, 14, 20, 11, 7, 'red') if v % 4 else None
        for i in range(6): x, y = p.G(16 + i * 7, 47); [p.px(x + dx, y - dy, P('f0b070', 'c87848', '8c4c2c')[dy]) for dx in range(-2, 3) for dy in range(3)]          # 고구마 상자
        person(p, 60, 48, 'e85860'); person(p, 40, 66, 'f0d048', 'f0e0a0'); truck(p, 22, 13, '58a868') if v % 4 == 0 else None
    else:
        paddy(p, 4, 50, 4, 60, 'yam', v, 'b'); paddy(p, 4, 58, 66, 91, 'yam', v + 5, 'a'); greenhouse(p, 60, 20, 26, 14, 9); greenhouse(p, 60, 38, 26, 14, 9); farmhouse(p, 64, 62, 22, 16, 9, 'orange'); jars(p, 66, 82, 3); person(p, 30, 62, '58a0e8', 'f0e0a0')
