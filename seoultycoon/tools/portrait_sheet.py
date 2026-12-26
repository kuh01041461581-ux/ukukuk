"""인물 16명(f0~f15): 사용자가 준 초상 시트(work/gpt/portraits.png)에서 한 명씩 잘라 원본 조각의 정확히 2배 크기 도트로 넣는다(첫 PNG=원본, 둘째 PNG=고해상도 층).
STYLE: soft 면적 평균만 / crisp 또렷하게+색 정리 / rich crisp + 명암·색감 보강 / fine 살결 고르게·부드러운 외곽선(기본)   → st2android/mod/f{0..15}.d"""
import io, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mayor_sheet as MS
SHEET = MS.gp + '/portraits.png'
ROWS = [(0, 215, [0, 194, 396, 607, 799, 992, 1160, 1358], range(0, 7)), (217, 430, [0, 184, 376, 598, 803, 990, 1168, 1358], range(7, 14)), (432, 636, [0, 194, 391], range(14, 16))]
def cut(im, x0, x1, y0, y1, blue=False, dark=False):
    a = im[y0:y1, x0:x1].astype(int); bg = np.median(im[218:228, 330:420].reshape(-1, 3), axis=0); m = np.abs(a - bg).sum(-1) > 62
    lab, n = ndi.label(m, np.ones((3, 3))); sz = ndi.sum(m, lab, range(1, n + 1)); keep = [i + 1 for i in range(n) if sz[i] > 0.012 * sz.max() and (blue or not np.nonzero(lab == i + 1)[0].max() < 30)]    # 왼쪽 위 번호 글자는 버린다
    m = np.isin(lab, keep); h = ndi.binary_fill_holes(m) & ~m; hl, hn = ndi.label(h)
    for i in range(1, hn + 1):
        if (hl == i).sum() < 40: m |= hl == i                                               # 옷·눈의 작은 구멍만 메운다(팔·머리끈 사이 빈 곳은 그대로)
    ring = m & (ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1] <= 5); r, g, b = a[..., 0], a[..., 1], a[..., 2]; yy = np.arange(a.shape[0])[:, None]
    if not blue: m &= ~(ring & (b > r + 22) & (b > g + 8) & (r + g + b > 230) & (yy < 0.55 * a.shape[0]))      # 머리카락 끝에 섞인 파란 배경 점을 지운다
    if dark: far = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1] <= 14; m &= ~(far & (b > r - 5) & (r + g + b > 210) & (yy < 0.7 * a.shape[0]) & (np.arange(a.shape[1])[None] < 0.22 * a.shape[1]))     # 짙은 머리 왼쪽 끝 사이로 비친 밝은 배경
    ys, xs = np.nonzero(m); return np.dstack([a, m * 255]).astype(np.uint8)[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def fine(a, w, h, ncol=56):
    """세련된 도트: 살결은 고르게(중앙값), 눈·입·머릿결은 또렷하게, 주황 기를 던 살색, 외곽선은 검정 대신 같은 색을 조금 어둡게"""
    rgb, m = MS.shrink(a, w, h); near = ndi.distance_transform_edt(~m, return_distances=False, return_indices=True); f = rgb[tuple(near)]; per = lambda g: np.stack([g(f[..., c]) for c in range(3)], -1)
    L = f @ np.array([.3, .59, .11]); sk = MS.is_skin(f) & m; flat = (np.clip(1 - np.abs(L - ndi.gaussian_filter(L, 1.4)) / 9, 0, 1) * ndi.gaussian_filter(sk.astype(float), .7))[..., None]
    out = f + (f - per(lambda x: ndi.gaussian_filter(x, 1.0))) * .7; out = out * (1 - flat) + per(lambda x: ndi.median_filter(x, 3)) * flat + sk[..., None] * np.array([2., 5, 9]); out = np.clip(out, 0, 255)
    o = np.zeros((h, w, 4), np.uint8); o[m, :3] = MS.quant_free(out[m], ncol); o[m, 3] = 255; e = m & ~ndi.binary_erosion(m, border_value=1); o[e, :3] = (o[e, :3] * .86).astype(np.uint8); return Image.fromarray(o, 'RGBA')
def dot(a, w, h, style='crisp', ncol=64):
    if style == 'fine': return fine(a, w, h)
    rgb, m = MS.shrink(a, w, h)
    if style != 'soft':
        near = ndi.distance_transform_edt(~m, return_distances=False, return_indices=True); f = rgb[tuple(near)]; bl = np.stack([ndi.gaussian_filter(f[..., c], 1.0) for c in range(3)], -1); rgb = f + (f - bl) * 0.75
    if style == 'rich':
        L = rgb @ np.array([.3, .59, .11]); L2 = 255 * np.clip(L / 255, 0, 1); L2 = L2 + 14 * np.sin((L2 / 255 - 0.5) * 2 * np.pi) * 0.9; rgb = L2[..., None] + (rgb - L[..., None]) * 1.10
        rgb += np.clip((L2[..., None] - 128) / 128, -1, 1) * np.array([5, 1, -7])             # 밝은 곳은 따뜻하게, 어두운 곳은 차갑게
    rgb = np.clip(rgb, 0, 255); o = np.zeros((h, w, 4), np.uint8); o[m, :3] = MS.quant(rgb[m], ncol); o[m, 3] = 255
    if style != 'soft': e = m & ~ndi.binary_erosion(m, border_value=1); o[e, :3] = (o[e, :3] * 0.62).astype(np.uint8)      # 바깥 윤곽 한 줄은 어둡게(파란 배경 번짐도 가린다)
    return Image.fromarray(o, 'RGBA')
def cuts():
    im = np.asarray(Image.open(SHEET).convert('RGB')); return {i: cut(im, cu[q], cu[q + 1], y0, y1, dark=i in (3, 12)) for y0, y1, cu, ids in ROWS for q, i in enumerate(ids)}
def fit(a, W, H, style, tol=0.97):
    """원본 칸(W x H, 아래·가운데 맞춤)에 넣되 가로세로 비율은 3% 넘게 바꾸지 않는다."""
    r = (a.shape[1] / a.shape[0]) / (W / H); w, h = (round(W * r / tol), H) if r < tol else ((W, round(H / r / tol)) if r > 1 / tol else (W, H)); w, h = min(w, W), min(h, H)
    o = Image.new('RGBA', (W, H)); o.paste(dot(a, w, h, style), ((W - w) // 2, H - h)); return o
EXTRA = {'fa0': (512, 600, 455, 492), 'fa1': (597, 688, 450, 578), 'fa2': (688, 802, 450, 598)}
def extras():
    im = np.asarray(Image.open(SHEET).convert('RGB')); d = {n: cut(im, *b, blue=True) for n, b in EXTRA.items()}
    if os.path.exists(MS.gp + '/wig.png'): w = np.asarray(Image.open(MS.gp + '/wig.png').convert('RGB')); d['fh6'] = cut_plain(w)
    return d
def cut_plain(a):
    a = a.astype(int); bg = np.median(a[:4].reshape(-1, 3), axis=0); m = np.abs(a - bg).sum(-1) > 62; lab, n = ndi.label(m); m = lab == 1 + int(np.argmax(ndi.sum(m, lab, range(1, n + 1)))); ys, xs = np.nonzero(m); return np.dstack([a, m * 255]).astype(np.uint8)[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def build(style):
    if not os.path.exists(SHEET): print('portraits.png 없음 — 인물 초상은 원본'); return
    for n, a in {**{f'f{i}': a for i, a in cuts().items()}, **extras()}.items():
        MS.use_palette([n], [(255, 255, 255)] if n[1:].isdigit() else []); o = MS.orig(n); b = io.BytesIO(); fit(a, o.width * 2, o.height * 2, style if n[1:].isdigit() or style != 'fine' else 'crisp', 0.97 if n[1:].isdigit() else 0.5).save(b, format='PNG', optimize=True); open(f'{MS.mod}/{n}.d', 'wb').write(MS.first_png(f'{MS.src}/{n}.d') + b.getvalue())
    print('인물 초상 16명·장식', style)
if __name__ == '__main__': build(os.environ.get('PORTRAIT', 'fine'))
