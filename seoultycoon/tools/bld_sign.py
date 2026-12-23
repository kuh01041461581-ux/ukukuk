"""새 건물 간판을 읽히는 도트 글씨로 다시 찍는다(2배 층). 벽이 2:1 로 내려가므로 글자도 두 칸마다 한 칸씩 내려 벽과 같은 각도로 놓는다.
좌표는 조립 그림 2배 화소. 조립한 그림에 찍은 뒤, 바뀐 화소를 yx.d 의 조각 배치표대로 시트에 되돌려 넣는다."""
import io, os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import yx_table
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FONT = ImageFont.truetype(root + '/android/assets/galmuri11.ttf', 12)
# 건물: 글자, 판 왼쪽 x, 판 왼쪽 위 y, 판 폭, 판 높이, 판 색(None=벽 색으로 메움), 테두리, 글자 색, 글자 간격
SIGNS = {20: ('예술의전당', 93, 41, 54, 14, None, None, (20, 48, 132), 10.4),
         42: ('도서관', 59, 30, 39, 15, (16, 32, 84), (6, 12, 40), (255, 246, 200), 12),
         43: ('전수관', 102, 75, 43, 14, (250, 244, 226), (120, 84, 48), (84, 48, 20), 12)}
def glyphs(t, adv):
    W = np.zeros((16, int(adv * len(t)) + 6), bool)
    for i, c in enumerate(t):
        im = Image.new('L', (16, 20)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((1, 2), c, fill=255, font=FONT); g = np.asarray(im) > 127; ys, xs = np.nonzero(g); g = g[2:18, xs.min():xs.max() + 1]; x = max(0, round(i * adv + (adv - g.shape[1]) / 2)); W[:, x:x + g.shape[1]] |= g
    ys, xs = np.nonzero(W); return W[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def draw(a, k):
    t, x0, y0, w, h, bg, edge, fg, adv = SIGNS[k]; wall = np.median(np.array([a[y0 + x // 2 + h + 1, x0 + x, :3] for x in range(3, w - 3)]), axis=0) if bg is None else bg      # 판이 없으면 바로 아래 벽 색으로 옛 글씨를 지운다
    for x in range(w):
        for j in range(h):
            a[y0 + x // 2 + j, x0 + x, :3] = edge if edge and (j in (0, h - 1) or x in (0, w - 1)) else wall
    g = glyphs(t, adv); gx = (w - g.shape[1]) // 2; gy = (h - g.shape[0]) // 2
    for yy, xx in zip(*np.nonzero(g)): a[y0 + (gx + xx) // 2 + gy + yy, x0 + gx + xx, :3] = fg
def on_sheet(im, k, T):
    """시트 → 조립(모든 프레임에 나오는 조각만) → 간판 → 바뀐 화소를 시트로"""
    r = T[k]; S = np.asarray(im).copy(); C = np.zeros((400, 220, 4), np.uint8); src = np.full((400, 220, 2), -1)
    for e in r['frames'][-1]:
        i, x, y = e; q = r['rects'][i]
        if q[2] <= 1 or not all(any(z[0] == i for z in f) for f in r['frames']): continue
        for yy in range(q[3] * 2):
            for xx in range(q[2] * 2):
                sy, sx = q[1] * 2 + yy, q[0] * 2 + xx
                if sy < S.shape[0] and sx < S.shape[1] and S[sy, sx, 3]: C[y * 2 + yy, x * 2 + xx] = S[sy, sx]; src[y * 2 + yy, x * 2 + xx] = (sy, sx)
    B = C.copy(); draw(C, k); miss = 0
    for yy, xx in zip(*np.nonzero((B != C).any(-1))):
        sy, sx = src[yy, xx]
        if sy < 0: miss += 1
        else: S[sy, sx, :3] = C[yy, xx, :3]
    if miss: print('간판이 그림 밖으로 나감', k, miss)
    return Image.fromarray(S, 'RGBA')
def apply(out):
    T = yx_table.load(root + '/st2android/mod/yx.d')[0]
    for k in SIGNS:
        p = f'{out}/b{k}.png'; r = open(p, 'rb').read(); e1 = r.find(b'IEND') + 8; e2 = r.find(b'IEND', e1) + 8; b = io.BytesIO(); on_sheet(Image.open(io.BytesIO(r[e1:e2])).convert('RGBA'), k, T).save(b, format='PNG'); open(p, 'wb').write(r[:e1] + b.getvalue() + r[e2:])
    print('간판 글씨', len(SIGNS), '곳')
