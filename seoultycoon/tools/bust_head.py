"""여자 시장 흉상 원본에서 머리(머리카락+얼굴)만 키우고 내려 목을 줄인다. python3 -I tools/bust_head.py <입력.png> <출력.png> <배율> <내림: 그림 높이의 비율> [턱 y 비율 .562] [가운데 x 비율 .537]"""
import sys, os
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bust_join import skin
def run(src, out, k, drop, chin=.562, cx=.537):
    a = np.asarray(Image.open(src).convert('RGB')).astype(float); H, W = a.shape[:2]; bg = np.median(a[:8].reshape(-1, 3), 0); yy, xx = np.mgrid[0:H, 0:W]; m = np.abs(a - bg).max(-1) > 60; cy = chin * H; X = np.abs(xx - cx * W) / W
    lum = a @ np.array([.3, .59, .11]); red = a[..., 0] - a[..., 2]; hair = m & (lum < 112) & (red < 105) & (a[..., 0] < 180) & (a[..., 0] - a[..., 1] < 95)
    jaw = ((xx - cx * W) / (.135 * W)) ** 2 + ((yy - (cy - .16 * H)) / (.163 * H)) ** 2 < 1; h = (m & (yy < cy - .10 * H)) | (hair & (yy < cy + .11 * H) & (X > .085)) | jaw
    h = ndi.binary_opening(h, iterations=3) | jaw; lb, n = ndi.label(h); z = ndi.sum(h, lb, range(1, n + 1)); h = ndi.binary_fill_holes(lb == 1 + int(np.argmax(z)))
    L = Image.fromarray(np.dstack([a, h * 255]).astype(np.uint8), 'RGBA'); f = 1 / k; T = L.transform((W, H), Image.AFFINE, (f, 0, cx * W * (1 - f), 0, f, cy - (cy + drop * H) * f), Image.NEAREST)
    b = a.copy(); b[h & ~((X < .075) & (yy > cy - .06 * H))] = bg; B = Image.fromarray(b.astype(np.uint8)).convert('RGBA'); B.alpha_composite(T); o = np.asarray(B.convert('RGB')).copy(); y2 = cy + drop * H
    e = (np.abs(o.astype(float) - bg).max(-1) < 60) | ((np.asarray(T)[..., 3] == 0) & (o[..., 0] > 150) & (o[..., 1].astype(int) < o[..., 2].astype(int) + 25) & (yy < y2 + .01 * H))          # 턱과 옆머리 사이 빈틈·삐져나온 깃 → 뒷머리
    e &= (yy > y2 - .16 * H) & (yy < y2 + .035 * H) & (X < .17); o[e] = (40, 20, 22); Image.fromarray(o).save(out)
if __name__ == '__main__': run(sys.argv[1], sys.argv[2], *map(float, sys.argv[3:]))
