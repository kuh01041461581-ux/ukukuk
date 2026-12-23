"""새로 만든 익산 건물의 색을 원본 게임 건물에 맞춘다: 명암 폭·채도를 원본 평균 쪽으로 늘리고, 색마다 '원본 건물에 실제로 쓰인 색'과의 중간색으로 바꾼다. (BLD_TONE=0 이면 끔)
석탑(b2)은 돌 색이 물들지 않게 회색·갈색 계열로만 맞춘다. 시트의 1배·2배 그림에 모두 적용한다."""
import io, os, sys
from collections import Counter
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strips as ST, mayor_sheet as MS
NEW = (2, 13, 20, 21, 33, 42, 43); SKIP = (2, 9, 13, 20, 21, 26, 33, 42); Y = np.array([.3, .59, .11])
def reference():
    cnt = Counter(); L = []; C = []
    for k in sorted(ST.TABLE):
        if k >= 59 or k in SKIP: continue
        a = np.asarray(ST.orig(k)); a = a[a[..., 3] > 0][:, :3]; x = a.astype(float); L.append(x @ Y); C.append(x.max(1) - x.min(1))
        for c, n in zip(*np.unique(a, axis=0, return_counts=True)): cnt[tuple(int(v) for v in c)] += int(n)
    return np.array([c for c, _ in cnt.most_common(110)], float), np.percentile(np.concatenate(L), (3, 98)), np.concatenate(C).mean()
def near(u, P, cw):
    d = u[:, None] - P[None]; y = d @ Y; rg = d[..., 0] - d[..., 1]; yb = d[..., 2] - (d[..., 0] + d[..., 1]) / 2; return (1.6 * y * y + cw * (rg * rg + .5 * yb * yb)).argmin(1)
def tone(im, ref, stone=False):
    P, (t0, t1), oc = ref; a = np.asarray(im).copy(); m = a[..., 3] > 0; x = a[m][:, :3].astype(float); l = x @ Y; lo, hi = np.percentile(l, (2, 98))
    s = np.clip((t1 - t0) / max(hi - lo, 1), 1, 1.35); l2 = (l - lo) * s + min(lo, max(t0, lo - 25)); g = 1.25 if stone else np.clip(oc / max((x.max(1) - x.min(1)).mean(), 1), 1, 1.6)
    q = MS.quant_free(np.clip(l2[:, None] + (x - l[:, None]) * g, 0, 255).astype(np.uint8), 40).astype(float); u, inv = np.unique(q, axis=0, return_inverse=True)
    if stone: e = P.max(1) - P.min(1); P = np.concatenate([P[(e < 75) & (P[:, 0] >= P[:, 1]) & (P[:, 1] >= P[:, 2] - 5) | (e < 12) | (e > 150)], np.array([(v, v - 6, v - 22) for v in (60, 88, 112, 136, 160, 184, 208, 232)], float)])
    a[m, :3] = np.clip((P[near(u, P, 2 if stone else 1)] + u) / 2, 0, 255)[inv.ravel()]; return Image.fromarray(a, 'RGBA')
def apply(out):
    if os.environ.get('BLD_TONE', '1') == '0': return
    ref = reference()
    for k in NEW:
        p = f'{out}/b{k}.png'; r = open(p, 'rb').read(); d = b''; i = r.find(b'\x89PNG')
        while i >= 0:
            e = r.find(b'IEND', i) + 8; b = io.BytesIO(); tone(Image.open(io.BytesIO(r[i:e])).convert('RGBA'), ref, k == 2).save(b, format='PNG'); d += b.getvalue(); i = r.find(b'\x89PNG', e)
        open(p, 'wb').write(d)
    print('새 건물 색 맞춤', len(NEW), '종')
