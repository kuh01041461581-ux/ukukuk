"""원작 건물의 간판만 익산 것으로 바꾼다(건물은 원작 그대로). 조립된 화면의 2배 좌표에서 간판을 그리고, 그 화소를 게임 조각 시트로 되돌려 쓴다 → 글자가 조각 경계에서 끊기지 않고 2배로 또렷하다.
결과: work/pak_mod/b{번호}.png (1배) 와 b{번호}.png.hd (2배 층, build_sprites 가 붙인다)."""
import io, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pixup as PU, strips as ST
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); out = root + '/work/pak_mod'
H = lambda s: tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
class Asm:
    """조립된 건물 하나: get/put 은 2배 화면 좌표, 실제로는 시트의 그 화소를 읽고 쓴다"""
    def __init__(s, k, only=None):
        s.k = k; r, main, MY = ST.info(k); s.one = ST.orig(k); s.S = np.asarray(PU.sheet(s.one, r['rects'])).copy(); s.map = {}; hh = s.one.height; mh = main[3]; s.touch = set()
        parts = [(16, MY + mh, (0, hh - 8, 64, 8)), (32, MY + mh + 8, (64, hh - 8, 32, 8))] + [(x, y, r['rects'][i]) for (i, x, y) in r['frames'][-1] if only is None or i in only]
        for (x, y, (rx, ry, rw, rh)) in parts:
            for j in range(rh * 2):
                for i in range(rw * 2):
                    if s.S[ry * 2 + j, rx * 2 + i, 3]: s.map[(x * 2 + i, y * 2 + j)] = (rx * 2 + i, ry * 2 + j)
        s.Hc = (MY + mh + 16) * 2
    def get(s, x, y): q = s.map.get((x, y)); return tuple(int(v) for v in s.S[q[1], q[0], :3]) if q else None
    def put(s, x, y, c):
        q = s.map.get((x, y))
        if q and c is not None: s.S[q[1], q[0]] = tuple(c[:3]) + (255,); s.touch.add(q)
    def view(s):
        A = np.zeros((s.Hc, 192, 4), np.uint8)
        for (x, y), (u, v) in s.map.items():
            if x < 192 and y < s.Hc: A[y, x] = s.S[v, u]
        return Image.fromarray(A, 'RGBA')
    def save(s):
        a = np.asarray(s.one).copy()
        for (u, v) in s.touch: a[v // 2, u // 2] = s.S[v // 2 * 2, u // 2 * 2]
        b = io.BytesIO(); Image.fromarray(s.S, 'RGBA').save(b, format='PNG', optimize=True); open(f'{out}/b{s.k}.png.hd', 'wb').write(b.getvalue()); Image.fromarray(a, 'RGBA').save(f'{out}/b{s.k}.png')
# ---- 글자(2배 화소, 획 두께 2~3): 줄 수가 같아야 한 간판에 쓴다
G = {'익': """
..####.....##
.##..##....##
.##..##....##
.##..##....##
.##..##....##
..####.....##
...........##
.............
..###########
..........##.
..........##.
..........##.
..........##.""", '산': """
....##....##.
....##....##.
....##....##.
...####...###
...#..#...###
..##..##..##.
.##....##.##.
.............
...##........
...##........
...##........
...#########.
...#########.""", '방': """
.##...##..##.
.##...##..##.
.#######..###
.##...##..###
.##...##..##.
.#######..##.
.............
....######...
...##....##..
...##....##..
...##....##..
...##....##..
....######...""", '송': """
......##.....
......##.....
.....####....
....##..##...
..###....###.
......##.....
......##.....
.############
.............
....######...
...##....##..
...##....##..
....######...""",
'L': """
###.....
###.....
###.....
###.....
###.....
###.....
###.....
###.....
###.....
########
########""", 'O': """
..######..
.########.
####..####
###....###
###....###
###....###
###....###
###....###
####..####
.########.
..######..""", 'T': """
##########
##########
...####...
...####...
...####...
...####...
...####...
...####...
...####...
...####...
...####...""", 'E': """
########
########
###.....
###.....
#######.
#######.
###.....
###.....
###.....
########
########"""}
M = {'C': '.###,#...,#...,#...,.###', 'I': '#,#,#,#,#', 'N': '#...#,##..#,#.#.#,#..##,#...#', 'E': '####,#...,###.,#...,####', 'M': '#...#,##.##,#.#.#,#...#,#...#', 'A': '.##.,#..#,####,#..#,#..#'}                        # 작은 5줄 글자
B = {'H': '##..##,##..##,##..##,######,######,##..##,##..##,##..##', 'O': '.####.,######,##..##,##..##,##..##,##..##,######,.####.', 'T': '######,######,..##..,..##..,..##..,..##..,..##..,..##..', 'E': '######,######,##....,#####.,#####.,##....,######,######', 'L': '##....,##....,##....,##....,##....,##....,######,######',
     'I': '##,##,##,##,##,##,##,##', 'K': '##..##,##.##.,####..,###...,###...,####..,##.##.,##..##', 'S': '.#####,######,##....,#####.,.#####,....##,######,#####.', 'A': '.####.,######,##..##,##..##,######,######,##..##,##..##', 'N': '##..##,###.##,###.##,######,######,##.###,##.###,##..##'}     # 8줄 굵은 글자
def rows(t): return [q for q in t.replace(',', '\n').strip('\n').split('\n')]
def write(a, s, src, x, y, sl, ink, gap=1, edge=None):
    """(x,y)=첫 글자의 왼쪽 아래. sl: 오른쪽으로 갈 때 y 가 변하는 기울기. ink: 색 또는 (줄, 줄수) → 색. edge: 글자 둘레 색"""
    P = []; X = 0
    for ch in s:
        R = rows(src[ch]); n = len(R)
        for v, row in enumerate(R):
            for u, c in enumerate(row):
                if c == '#': P.append((x + X + u, y + int(np.floor((X + u) * sl)) - (n - 1 - v), v, n))
        X += max(map(len, R)) + gap
    if edge:
        for (px, py, v, n) in P: [a.put(px + dx, py + dy, edge) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
    for (px, py, v, n) in P: a.put(px, py, ink(v, n) if callable(ink) else ink)
    return X - gap
def b4():                                                                    # 호텔: 흰 간판의 뭉개진 글자를 또렷하게
    a = Asm(4)
    for y in range(50, 60):
        for x in range(119, 148): a.put(x, y, H('f0f0ff') if y < 52 else H('dcdcfa') if y < 58 else H('c4c4ec'))
    N = {'H': '##.##,##.##,##.##,#####,#####,##.##,##.##,##.##', 'O': '.###.,##.##,##.##,##.##,##.##,##.##,##.##,.###.', 'T': '####,####,.##.,.##.,.##.,.##.,.##.,.##.', 'E': '####,##..,##..,###.,###.,##..,##..,####', 'L': '##..,##..,##..,##..,##..,##..,##..,####'}
    write(a, 'HOTEL', N, 120, 58, 0, lambda v, n: H('24246c') if v < 5 else H('181848'), 1); return a
def b8():                                                                    # 방송국: 초록 띠 간판에 익산방송
    a = Asm(8); sl = -.485; x0, x1 = 46, 119; yb = lambda x: 118 + (x - x0) * sl
    for x in range(x0, x1 + 1):
        t, b = int(np.floor(yb(x))) - 18, int(np.floor(yb(x)))
        for y in range(t, b + 1): a.put(x, y, H('92db55') if y in (t, b) or x in (x0, x1) else H('b6ff92') if y == t + 1 else H('006d24') if y < t + 7 else H('005a1c') if y < b - 4 else H('00491a'))
    write(a, '익산방송', G, 53, int(np.floor(yb(53))) - 3, sl, lambda v, n: H('ffffff') if v < n * .6 else H('dbffc8'), 3); return a
def b19():                                                                   # 메가박스 → 롯데시네마(원본 건물 그대로, 간판 글자만)
    a = Asm(19); sl = -.47; yb = lambda x: 56 + (x - 62) * sl; CR, C2 = H('fff6d6'), H('f2e6b4')
    for x in range(63, 123):
        for y in range(int(yb(x)) - 13, int(yb(x)) + 1):
            c = a.get(x, y)
            if c and (c[2] > c[0] + 12 or sum(c) < 420) : a.put(x, y, CR if y < yb(x) - 5 else C2)
    write(a, 'LOTTE', G, 66, int(yb(66)) - 1, sl, lambda v, n: H('e81c24') if v < 7 else H('b80c18'), 2)
    for x in range(77, 115):                                                 # 아래 보라 띠: CINEMA
        y0 = int(np.floor(60 - (x - 76) * .5)); [a.put(x, y0 - v, H('3a2480') if v in (0, 8) else H('4c309c')) for v in range(9)]
    write(a, 'CINEMA', M, 80, 56, -.5, H('ffffff'), 1); return a
def b32():                                                                   # 공설운동장: 커서를 올리면 관중석에 뜨는 붉은 글자 COREA → IKSAN
    a = Asm(32, {2}); [a.S.__setitem__((slice(0, 8), slice(0, 38)), 0)]; a.map = {(x, y): (x, y) for x in range(38) for y in range(8)}
    write(a, 'IKSAN', B, 3, 7, 0, lambda v, n: H('ff3030') if v < 4 else H('db0000'), 1); return a
def b35():                                                                   # 남성고: 종탑 앞면에 교표(사용자가 준 그림)
    a = Asm(35); ref = root + '/assets/iksan_ref/namsung_logo.jpg'; L = np.asarray(Image.open(ref).convert('RGB')).astype(float); R = 9.5; cx, cy = 88, 65; N = L.shape[0]
    for dx in range(-10, 11):
        for dy in range(-10, 11):
            q = (dx * dx + dy * dy) ** .5
            if q > R + .3: continue
            u0, v0 = (dx - .5) / R, (dy - .5) / R; k = .76; box = lambda t0, t1: (int((t0 * k + 1) / 2 * N), max(int((t0 * k + 1) / 2 * N) + 1, int((t1 * k + 1) / 2 * N)))
            (ua, ub), (va, vb) = box(u0, u0 + 1 / R), box(v0, v0 + 1 / R); w = L[va:vb, ua:ub].mean() / 255 if q < R - 1.6 else 0
            c = H('f4f4ff') if q > R - 1 else H('181c78') if w < .42 else H('8c94d8') if w < .62 else H('ffffff'); a.put(cx + dx, cy + dy + int(np.floor(-dx * .5)), c)
    return a
SIGNS = {4: b4, 8: b8, 19: b19, 32: b32, 35: b35}
if __name__ == '__main__' and len(sys.argv) > 3 and sys.argv[1] == 'view':
    z = int(sys.argv[3]); L = [(SIGNS[int(k)]() if int(k) in SIGNS else Asm(int(k))).view() for k in sys.argv[4:]]; W = Image.new('RGB', (sum(i.width for i in L) * z, max(i.height for i in L) * z), (110, 140, 110)); x = 0
    for i in L: q = i.resize((i.width * z, i.height * z), 0); W.paste(q, (x, 0), q); x += q.width
    W.save(sys.argv[2]); sys.exit()
if __name__ == '__main__':
    for k, f in SIGNS.items(): f().save()
