"""연출·미니게임용 그림에 박힌 '서울' 글자를 '익산'으로: 결말 문구(e_t.d: 서울 시장 재선/사망/구속/파면), 비행선(i1.d: 서울타이쿤), 행사 이름(37.m: 서울축제·청계천복원 → 익산축제·익산천복원), 당선 그림의 뒤 현수막(e_2.d: 서울시장). → st2android/mod/"""
import os
from PIL import Image
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); src = root + '/work/st2'; mod = root + '/st2android/mod'
def stamp(px, x, y, rows, col):
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch == '#': px[x + c, y + r] = col
IK = ['.##..#', '#..#.#', '#..#.#', '#..#.#', '.##..#', '.....#', '######', '.....#', '.....#', '.....#']
SAN = ['.#..#.', '.#..#.', '.#..##', '#.#.#.', '#.#.#.', '....#.', '#.....', '#.....', '#.....', '#####.']
im = Image.open(src + '/e_t.d').convert('RGBA'); px = im.load(); BG, GR, WH = (0, 33, 82, 255), (99, 99, 115, 255), (255, 255, 255, 255)
for r in (2, 3, 4, 5):
    y0 = 13 * r
    for y in range(y0 + 1, y0 + 13):
        for x in range(0, 17): px[x, y] = BG
    stamp(px, 2, y0 + 2, IK, WH); stamp(px, 9, y0 + 2, SAN, WH)
    for y in range(y0 + 1, y0 + 13):                                   # 회색 테두리
        for x in range(0, 17):
            if px[x, y] == BG and any(0 <= x + dx < 54 and px[x + dx, y + dy] == WH for dx in (-1, 0, 1) for dy in (-1, 0, 1)): px[x, y] = GR
im.save(mod + '/e_t.d', format='PNG')
im = Image.open(src + '/i1.d').convert('RGBA'); px = im.load(); RED, CR = (219, 36, 0, 255), (255, 219, 171, 255)
for y in range(5, 14):
    for x in range(3, 17): px[x, y] = RED
stamp(px, 4, 6, ['.#..#', '#.#.#', '.#..#', '....#', '#####', '....#', '....#'], CR); stamp(px, 10, 6, ['.#.#.', '.#.##', '#.##.', '...#.', '#....', '#....', '####.'], CR)
im.save(mod + '/i1.d', format='PNG')
# 행사 이름 그림: 흰 글자와 파란 글자(선택 안 됨) 두 벌. '안'·'임'·'생' 과 같은 획으로 쓴다
IK9 = ['.###...#.', '#...#..#.', '#...#..#.', '#...#..#.', '.###...#.', '.........', '.#######.', '.......#.', '.......#.', '.......#.']
SAN9 = ['..#....#.', '..#....#.', '..#....##', '.#.#...#.', '#...#..#.', '.......#.', '.........', '.#.......', '.#.......', '.#######.']
im = Image.open(src + '/37.m').convert('RGBA'); px = im.load(); NO = (255, 0, 255, 0)
for x0, x1, xi, xs, rows, h in ((22, 40, 22, 31, (0, 10), 10), (171, 190, 171, 181, (20, 31), 11)):          # (지울 칸, 익·산 자리, 흰 줄과 파란 줄의 시작, 줄 높이)
    for y0 in rows:
        c = (255, 255, 255, 255) if y0 in (0, 20) else (73, 146, 255, 255)
        for y in range(y0, y0 + h):
            for x in range(x0, x1): px[x, y] = NO
        stamp(px, xi, y0, IK9, c); stamp(px, xs, y0, SAN9, c)
im.save(mod + '/37.m', format='PNG')
im = Image.open(src + '/e_2.d').convert('RGBA'); px = im.load(); B, C = (73, 109, 171, 255), (109, 146, 171, 255)          # 사람 머리와 손은 앞에 그대로 두고 뒤 글자만
for y in range(0, 12):
    for x in range(4, 23):
        if px[x, y] == C: px[x, y] = B
for x0, G in ((5, IK9), (14, SAN9)):
    for r, line in enumerate(G):
        for c, ch in enumerate(line):
            if ch == '#' and px[x0 + c, r] == B: px[x0 + c, r] = C
im.save(mod + '/e_2.d', format='PNG')
print('e_t.d, i1.d, 37.m, e_2.d 익산화')
