"""새로 찍은 도트를 원작 도트처럼 가라앉힌다: ① 밝기 곡선(새 그림 평균 160 → 원작 평균 127, 흰색 → 원작의 가장 밝은 회색) ② 원작 그림에 실제로 쓰인 색으로만 바꾸고, 없는 색은 원작처럼 두 색을 체크무늬로 섞는다.
 pal(이름들): 원작 그림에서 색표를 뽑는다 / fit(그림, 칸, 색표, 곡선): 고른 칸만 바꾼다"""
import glob, io, os
import numpy as np
from PIL import Image
PK = '/tmp/pk'
CURVE = ((0, 0), (40, 34), (85, 68), (128, 104), (171, 141), (200, 170), (225, 194), (245, 212), (255, 222))            # 배경: 원작 95% 198, 99% 218
CURVE_B = ((0, 0), (40, 34), (85, 64), (128, 98), (171, 130), (200, 158), (225, 186), (245, 214), (255, 232))              # 건물: 원작 95% 225, 99% 242
def first(b): return Image.open(io.BytesIO(b[:b.find(b'IEND') + 8])).convert('RGBA')
def pal(pat, least=6):
    """원작 그림들의 색(least 화소보다 많이 쓰인 것)"""
    C = {}
    for f in sorted(glob.glob(f'{PK}/{pat}')):
        a = np.asarray(first(open(f, 'rb').read())); a = a[a[..., 3] > 127][:, :3]; u, n = np.unique(a, axis=0, return_counts=True)
        for c, k in zip(map(tuple, u.tolist()), n): C[c] = C.get(c, 0) + int(k)
    return np.array(sorted(c for c, k in C.items() if k >= least), np.float64)
def lab(c):
    c = np.asarray(c, float) / 255; c = np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92); x = c @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]]) / [.9505, 1, 1.089]
    f = np.where(x > .008856, np.cbrt(x), 7.787 * x + 16 / 116); return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)
def tone(c, curve, sat=1.):
    c = np.asarray(c, float); L = c @ [.299, .587, .114]; k = np.interp(L, *zip(*curve)) / np.maximum(L, 1); g = (L * k)[..., None]; return np.clip(g + (c * k[..., None] - g) * sat, 0, 255)
def table(T, P, mix, step):
    """목표 색(N,3)마다 원작 색 하나, 또는 섞으면 더 가까운 두 색"""
    Lp, Lt = lab(P), lab(T); W = np.array([1., 1.15, 1.15]); out = np.zeros((len(T), 2, 3)); K = min(12, len(P)); iu, iv = np.triu_indices(K, 1)
    for s in range(0, len(T), 4096):
        t = Lt[s:s + 4096]; D = (((t[:, None] - Lp[None]) * W) ** 2).sum(-1); near = np.argsort(D, 1)[:, :K]; best = np.take_along_axis(D, near[:, :1], 1)[:, 0]; a, b = near[:, iu], near[:, iv]
        far = np.sqrt(((Lp[a] - Lp[b]) ** 2).sum(-1)) > step; e = (((lab((P[a] + P[b]) / 2) - t[:, None]) * W) ** 2).sum(-1) + 1.5; e[far] = 1e9; j = e.argmin(1); r = np.arange(len(t)); two = (best > mix ** 2) & (e[r, j] < best * .72)
        out[s:s + 4096, 0] = np.where(two[:, None], P[a[r, j]], P[near[:, 0]]); out[s:s + 4096, 1] = np.where(two[:, None], P[b[r, j]], P[near[:, 0]])
    return out
_LUT = {}
def lut(P, curve, sat, mix, step, n=40):
    key = (P.tobytes(), curve, sat, mix, step, n)
    if key not in _LUT: g = np.linspace(0, 255, n); T = np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).reshape(-1, 3); _LUT[key] = table(tone(T, curve, sat), P, mix, step).reshape(n, n, n, 2, 3)
    return _LUT[key]
def soften(A, g, s=.75):
    """원작을 2배로 키운 부분과 같은 부드러움이 되게 한 화소짜리 대비를 줄인다(투명한 곳과는 섞지 않는다)"""
    from scipy import ndimage as ND
    al = (A[..., 3] > 127).astype(float); w = ND.gaussian_filter(al, s); f = A[..., :3].astype(float); b = np.stack([ND.gaussian_filter(f[..., c] * al, s) for c in range(3)], -1) / np.maximum(w, 1e-3)[..., None]; return b + (f - b) * (g[..., None] if isinstance(g, np.ndarray) else g)
def fit(A, m, P, curve=CURVE, sat=1., mix=4., step=22., g=.5, tex=.32, s=.75, n=40, keep=None):
    """A(h,w,4) 의 m 칸을 원작 색으로 바꾼 새 그림. tex: 체크무늬 세기(pixup 이 원작의 체크를 풀 때 남기는 만큼), keep: 흐리지 않을 칸(글씨)"""
    q = soften(A, g if keep is None else np.where(keep, 1.15, g), s) if g < 1 else A[..., :3].astype(float); L = lut(P, curve, sat, mix, step, n); i = np.clip(np.rint(q[m] / 255 * (n - 1)), 0, n - 1).astype(int); ab = L[i[:, 0], i[:, 1], i[:, 2]]; ys, xs = np.nonzero(m); k = np.where((xs + ys) & 1, 1., -1.)[:, None] * tex
    r = A.copy(); r[ys, xs, :3] = np.clip(ab.mean(1) + (ab[:, 0] - ab[:, 1]) / 2 * k, 0, 255); return r
def building(im, keep=None):
    """새 건물 그림(2배)을 원작 건물의 색·명암으로"""
    a = np.asarray(im.convert('RGBA')); return Image.fromarray(fit(a, a[..., 3] > 127, pal('b*.d', 30), CURVE_B, 1.06, g=.6, keep=keep), 'RGBA')
