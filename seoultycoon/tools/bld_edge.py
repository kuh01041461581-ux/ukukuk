"""새 건물의 진한 외곽선을 푼다(2배 층). 가장자리 화소가 바로 안쪽 색보다 많이 어두우면 '안쪽 색을 조금 어둡게 한 색'으로 바꾼다.
원본 건물은 검은 선을 두르지 않고 면 색이 그대로 끝나므로 이렇게 해야 옆 건물과 어울린다. BLD_EDGE = 가장자리 밝기 비율(0 이면 끔)."""
import io, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import yx_table
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); Y = np.array([.3, .59, .11]); NEW = (2, 13, 20, 21, 33, 42, 43)
def assemble(S, r, empty=False):
    """시트(2배) → 조립 그림과 각 화소의 시트 좌표. 바닥 타일 아래쪽(시트 맨 밑 16줄)도 포함한다."""
    H = S.shape[0]; m = r['rects'][0]; MY = [e for e in r['frames'][-1] if e[0] == 0][0][2]; y0 = (MY + m[3]) * 2; C = np.zeros((y0 + 40, 230, 4), np.uint8); src = np.full(C.shape[:2] + (2,), -1)
    parts = [(128, H - 16, 64, 16, 64, y0 + 16), (0, H - 16, 128, 16, 32, y0)] + [(q[0] * 2, q[1] * 2, q[2] * 2, q[3] * 2, x * 2, y * 2) for i, x, y in r['frames'][-1] for q in [r['rects'][i]] if q[2] > 1 and all(any(z[0] == i for z in f) for f in r['frames'])]
    for sx, sy, w, h, x, y in parts:
        p = S[sy:sy + h, sx:sx + w]; h, w = p.shape[:2]; yy, xx = np.nonzero(p[..., 3]); C[y + yy, x + xx] = p[yy, xx]; src[y + yy, x + xx] = np.stack([sy + yy, sx + xx], -1)
        if empty:                                                                                    # 투명한 칸도 좌표를 적어 둔다(간판이 원래 그림보다 클 때)
            yy, xx = np.nonzero(p[..., 3] == 0); q = src[y + yy, x + xx, 0] < 0; yy, xx = yy[q], xx[q]; src[y + yy, x + xx] = np.stack([sy + yy, sx + xx], -1)
    return C, src
def depth(al, n):
    d = np.zeros(al.shape, int); a = np.pad(al, 1)
    for k in range(1, n + 1): d[a[1:-1, 1:-1]] = k; a = a & np.roll(a, 1, 0) & np.roll(a, -1, 0) & np.roll(a, 1, 1) & np.roll(a, -1, 1)
    return d                                                                                          # 1 = 맨 가장자리
def inner(C, d, yy, xx, lo):
    """가까운 안쪽 화소(깊이 lo 이상) 색의 가운데값"""
    out = np.zeros((len(yy), 3)); ok = np.zeros(len(yy), bool)
    for i, (y, x) in enumerate(zip(yy, xx)):
        for R in (2, 3):                                                                # 외곽선은 1~2칸 두께. 더 멀리서 찾으면 가는 기둥이 바닥색으로 물든다
            s = np.s_[max(0, y - R):y + R + 1, max(0, x - R):x + R + 1]; m = d[s] >= lo
            if m.sum() >= 4: q = C[s][m][:, :3].astype(float); l = q @ Y; out[i] = q[np.argsort(l)[int(len(l) * .6)]]; ok[i] = True; break
    return out, ok
def soften(C, f):
    d = depth(C[..., 3] > 0, 4); yy, xx = np.nonzero((d == 1) | (d == 2)); q, ok = inner(C, d, yy, xx, 3); l = C[yy, xx, :3] @ Y; m = ok & (l < (q @ Y) * (f - .08)); D = C.copy(); D[yy[m], xx[m], :3] = np.clip(q[m] * f, 0, 255); return D
def on_sheet(im, r, fn):
    S = np.asarray(im).copy(); C, src = assemble(S, r); D = fn(C); yy, xx = np.nonzero((C != D).any(-1) & (src[..., 0] >= 0)); s = src[yy, xx]; S[s[:, 0], s[:, 1], :3] = D[yy, xx, :3]; return Image.fromarray(S, 'RGBA')
def apply(out, f=None):
    f = float(os.environ.get('BLD_EDGE', '0.93')) if f is None else f
    if not f: return
    T = yx_table.load(root + '/st2android/mod/yx.d')[0]
    for k in NEW:
        p = f'{out}/b{k}.png'; r = open(p, 'rb').read(); e1 = r.find(b'IEND') + 8; e2 = r.find(b'IEND', e1) + 8; b = io.BytesIO(); on_sheet(Image.open(io.BytesIO(r[e1:e2])).convert('RGBA'), T[k], lambda C: soften(C, f)).save(b, format='PNG'); open(p, 'wb').write(r[:e1] + b.getvalue() + r[e2:])
    print('외곽선 완화', len(NEW), '종')
