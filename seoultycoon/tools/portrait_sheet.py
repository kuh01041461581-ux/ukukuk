"""인물 16명(f0~f15): 사용자가 준 초상 시트(work/gpt/portraits.png)에서 한 명씩 잘라 원본 조각의 정확히 2배 크기 도트로 넣는다(첫 PNG=원본, 둘째 PNG=고해상도 층).
STYLE: soft 면적 평균만 / crisp 또렷하게+색 정리 / rich crisp + 명암·색감 보강 / fine 살결 고르게·부드러운 외곽선(기본)   → st2android/mod/f{0..15}.d"""
import io, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mayor_sheet as MS
SHEET = MS.gp + '/portraits.png'
ROWS = [(0, 215, [0, 194, 396, 607, 799, 992, 1160, 1358], range(0, 7)), (217, 429, [0, 184, 376, 598, 803, 990, 1168, 1358], range(7, 14)), (432, 635, [0, 194, 391], range(14, 16))]      # 아래 끝은 배경과 섞인 줄(429·635)을 뺀다
RIGHT = {3: 797, 13: 1354}                                                                  # 오른쪽 끝: 옆 칸이 비친 줄(3), 시트 끝의 분홍 띠(13)를 뺀다
LOW = {7: 427}                                                                              # 아래 끝: 7번만 두 줄 더 섞여 있다
near = lambda ok: tuple(ndi.distance_transform_edt(~ok, return_distances=False, return_indices=True))
deep = lambda m: ndi.distance_transform_edt(np.pad(m, ((1, 0), (1, 1)), constant_values=False))[1:, 1:-1]                      # 바깥까지의 거리(아래 끝은 바깥이 아니다)
def big(m, part):
    """가장 큰 덩어리의 part 배보다 작은 부스러기를 버린다"""
    lab, n = ndi.label(m, np.ones((3, 3))); sz = ndi.sum(m, lab, range(1, n + 1)); return np.isin(lab, [i + 1 for i in range(n) if sz[i] > part * sz.max()])
def specks(m, most=14):
    """안쪽에 뚫린 바늘구멍"""
    q, n = ndi.label(ndi.binary_fill_holes(m) & ~m); return np.isin(q, [i for i in range(1, n + 1) if (q == i).sum() < most])
def cut(im, x0, x1, y0, y1, blue=False, who=None):
    x1, y1 = RIGHT.get(who, x1), LOW.get(who, y1); a = im[y0:y1, x0:x1].astype(int); bg = np.median(im[218:228, 330:420].reshape(-1, 3), axis=0); m = np.abs(a - bg).sum(-1) > 62; H, W = m.shape; yy, xx = np.mgrid[:H, :W]
    lab, n = ndi.label(m, np.ones((3, 3))); sz = ndi.sum(m, lab, range(1, n + 1)); keep = [i + 1 for i in range(n) if sz[i] > 0.012 * sz.max() and (blue or not np.nonzero(lab == i + 1)[0].max() < 30)]    # 왼쪽 위 번호 글자는 버린다
    m = np.isin(lab, keep); h = ndi.binary_fill_holes(np.vstack([m, np.ones((1, W), bool)]))[:-1] & ~m; hl, hn = ndi.label(h)                  # 아래 끝으로 트인 구멍까지(하늘색 셔츠가 배경색과 비슷하다)
    for i in range(1, hn + 1):
        q = hl == i; low = q[-1].any(); area = q.sum()
        if area < 40 or (not blue and who not in (8, 9, 13) and area < 420 and np.nonzero(q)[0].min() > .6 * H): m |= q                                # 옷·눈의 작은 구멍만 메운다(지팡이·머리끈·빗 사이 빈 곳은 그대로)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]; s = r + g + b
    if who == 12:                                                                               # 단발머리 왼쪽 끝: 겉선과 머리 사이에 비친 밝은 띠를 머리색으로 메운다
        gap = m & (deep(m) <= 14) & (b > r - 5) & (s > 150) & (yy < 0.7 * H) & (xx < 0.22 * W); gap = ndi.binary_dilation(gap, iterations=1) & m & (xx < 0.22 * W); a[gap] = a[near(m & ~gap & (deep(m) > 5) & (s < 130))][gap]; r, g, b = a[..., 0], a[..., 1], a[..., 2]; s = r + g + b
    if not blue: m &= ~((deep(m) <= 5) & (b > r + 22) & (b > g + 8) & (s > 230) & (yy < 0.55 * H))      # 머리카락 끝에 섞인 파란 배경 점을 지운다
    if who == 3: m &= ~((deep(m) <= 14) & (b > r - 5) & (s > 210) & (yy < 0.7 * H) & (xx < 0.22 * W))     # 붉은 머리 왼쪽 끝 사이로 비친 밝은 배경
    if not blue:
        m = big(m, 0.012); m |= specks(m); L = a @ np.array([.3, .59, .11]); w = np.where(m, L, 999.); k = ndi.minimum_filter(w, 5); d = deep(m); o = a.astype(float)                                # 테두리에 섞인 하늘색을 걷어 낸다: 둘레의 가장 짙은 색과 배경색 사이에 있는 점은 짙은 색으로
        ii = near(m & (np.abs(w - k) < 1)); dark = o[ii]; v = bg - dark; t = ((o - dark) * v).sum(-1) / np.maximum((v * v).sum(-1), 1); off = np.abs(o - (dark + t[..., None] * v)).sum(-1); e = m & (d <= 2.3) & (t > .1) & (t < 1.1) & (off < 40); a[e] = dark[e]
        m = big(m & ~((d <= 2.3) & ~e & (b > r + 8) & (L - dark @ np.array([.3, .59, .11]) > 60)), 0.012)                       # 짙은 외곽선 바깥에 남은 밝은 하늘색 점은 버린다
        q = specks(m); a[q] = dark[q]; m |= q
        if who in CLEAN: a = CLEAN[who](a, m)
    ys, xs = np.nonzero(m); return np.dstack([a, m * 255]).astype(np.uint8)[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def hue_even(a, zone, size, most=1., good=None):
    """얼룩 빼기: zone 안에서 밝기는 두고 색기만 넓게 고른다(good: 색기를 떠 올 깨끗한 곳)"""
    f = a.astype(float); L = f @ np.array([.3, .59, .11]); c = f - L[..., None]; k = zone.astype(float); g = k if good is None else (zone & good).astype(float); bl = lambda x: ndi.gaussian_filter(x * g, size) / np.maximum(ndi.gaussian_filter(g, size), 1e-3)
    c2 = np.stack([bl(c[..., i]) for i in range(3)], -1); z = (ndi.gaussian_filter(k, .8) * k * most)[..., None]; return np.clip(L[..., None] + c * (1 - z) + c2 * z, 0, 255).round().astype(int)
def suit0(a, m):
    """회색 양복에 번진 붉은 얼룩: 어둡고 색이 옅은 천만 골라 색기를 고른다(셔츠·넥타이·살은 그대로)"""
    H, W = m.shape; yy, xx = np.mgrid[:H, :W]; f = a.astype(float); s = f.sum(-1); sat = f.max(-1) - f.min(-1); z = m & (yy > .56 * H) & (s < 440) & (s > 150) & (sat < 62); z = big(ndi.binary_opening(z, iterations=1), .1); return hue_even(a, z, 9, good=(f[..., 0] <= f[..., 1] + 3) & (sat < 30))
def face14(a, m):
    """이마·볼의 각진 분홍 조각을 둘레 살색과 잇는다"""
    f = a.astype(float); s = f.sum(-1); z = m & (s > 520) & (f[..., 0] > 215) & (f[..., 0] - f[..., 2] > 25) & (np.mgrid[:m.shape[0], :m.shape[1]][0] < .62 * m.shape[0]); return hue_even(a, z, 8, .85)
def face12(a, m):
    """볼의 잿빛 점: 둘레 살보다 어두운 작은 점만 둘레 살색으로(코·눈·입은 그대로)"""
    H, W = m.shape; yy, xx = np.mgrid[:H, :W]; f = a.astype(float); z = m & (yy > .43 * H) & (yy < .60 * H) & (xx > .475 * W) & (xx < .575 * W); md = np.stack([ndi.percentile_filter(f[..., i], 70, 11) for i in range(3)], -1); w = np.array([.3, .59, .11]); q = z & (md @ w > 150) & (md @ w - f @ w > 5) & (md @ w - f @ w < 75); f[q] = md[q]; return f.round().astype(int)
CLEAN = {0: suit0, 12: face12, 14: face14}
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
    im = np.asarray(Image.open(SHEET).convert('RGB')); return {i: cut(im, cu[q], cu[q + 1], y0, y1, who=i) for y0, y1, cu, ids in ROWS for q, i in enumerate(ids)}
def fit(a, W, H, style, tol=0.97, right=False):
    """원본 칸(W x H, 아래·가운데 맞춤. right=오른쪽 맞춤)에 넣되 가로세로 비율은 3% 넘게 바꾸지 않는다."""
    r = (a.shape[1] / a.shape[0]) / (W / H); w, h = (round(W * r / tol), H) if r < tol else ((W, round(H / r / tol)) if r > 1 / tol else (W, H)); w, h = min(w, W), min(h, H)
    o = Image.new('RGBA', (W, H)); o.paste(dot(a, w, h, style), (W - w if right else (W - w) // 2, H - h)); return o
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
        MS.use_palette([n], [(255, 255, 255)] if n[1:].isdigit() else []); o = MS.orig(n); b = io.BytesIO(); fit(a, o.width * 2, o.height * 2, style if n[1:].isdigit() or style != 'fine' else 'crisp', 0.97 if n[1:].isdigit() else 0.5, n == 'f13').save(b, format='PNG', optimize=True); open(f'{MS.mod}/{n}.d', 'wb').write(MS.first_png(f'{MS.src}/{n}.d') + b.getvalue())
    print('인물 초상 16명·장식', style)
def mascot():
    """7번 마룡이는 시트의 사람 얼굴 대신 익산 마스코트로(사용자 결정 12-28). MARYONG=0 이면 사람 얼굴 그대로"""
    if os.environ.get('MARYONG', '1') == '1': import subprocess; subprocess.run([sys.executable, '-I', os.path.dirname(os.path.abspath(__file__)) + '/maryong_secretary.py', f'{MS.mod}/f7.d'], check=True); print('마룡이 → 마스코트')
if __name__ == '__main__': build(os.environ.get('PORTRAIT', 'fine')); mascot()
