"""새 여자 시장의 머리·얼굴·목을 기존 몸(드레스/정장 상체 조각)에 잇는다. 몸 그림은 목 말고는 건드리지 않는다.
join(rgb, mk, chin, cx, body, nx, top) : 새 흉상(작업판), 기존 몸(140x150 RGBA, 같은 작업판), 몸의 목 가운데 x, 몸의 어깨 윗선 y → RGBA 한 장"""
import numpy as np
from scipy import ndimage as ndi
def skin(a): return (a[..., 0] > 150) & (a[..., 0] > a[..., 1] + 12) & (a[..., 1] > a[..., 2]) & (a[..., 0] - a[..., 2] < 170) & (a[..., 1] > 80)
def join(rgb, mk, chin, cx, body, nx, top, half=16, down=3):
    rgb = np.roll(rgb, down, 0); mk = np.roll(mk, down, 0); mk[:down] = False; chin += down                       # 머리를 조금 내려 어깨에 앉힌다
    H, W = mk.shape; yy, xx = np.mgrid[0:H, 0:W]; lum = rgb @ np.array([.3, .59, .11]); red = rgb[..., 0] - rgb[..., 2]
    hair = mk & (lum < 105) & (red < 105) & (rgb[..., 0] < 175) & (rgb[..., 0] - rgb[..., 1] < 85); lo = hair & (yy > chin); lo &= (np.abs(xx - cx) > 11); head = (mk & (yy <= chin)) | lo; lb, n = ndi.label(head); z = ndi.sum(head, lb, range(1, n + 1)); head = lb == 1 + int(np.argmax(z))
    side = np.abs(xx - cx); low = yy > chin - 12; keep = hair | (skin(rgb) & (red < 150) & (side < 18) & (yy <= chin)) | ((side < 13) & (yy <= chin - 2))                          # 턱 근처부터는 머리카락과 얼굴 살만(블라우스 깃·재킷 제외)
    head &= ~low | keep; head = ndi.binary_opening(head, np.ones((2, 2))) | (mk & ~low); lb, n = ndi.label(head); z = ndi.sum(head, lb, range(1, n + 1)); head = ndi.binary_fill_holes(lb == 1 + int(np.argmax(z)))
    dx = int(round(nx - cx)); o = np.zeros((H, W, 4)); b = body.astype(float).copy(); X = xx - nx
    old = (yy < top) & (b[..., 3] > 0) & (np.abs(X) < 24) & ~((b[..., :3].min(-1) > 205)) & ((b[..., 0] - b[..., 2] < 140) | (yy < top - 8)); b[old, 3] = 0; o[:] = b                                 # 예전 목·턱·뒷머리 칸
    sk = skin(rgb) & mk & (np.abs(xx - cx) < half) & (yy > chin - 3) & (yy < chin + 14); near = ndi.distance_transform_edt(~sk, return_distances=False, return_indices=True); f = rgb[tuple(near)]
    f = np.roll(f, dx, 1); w = half - 1 + np.clip((yy - (top - 7)) / 7., 0, 1) ** 2 * 6; neck = (yy > chin - 4) & (yy < top + 6) & (np.abs(X) < w); base = skin(b[..., :3]) & (b[..., 3] > 0) & (yy >= top) & (yy < top + 12) & (np.abs(X) < 16); tone = np.median(b[base][:, :3], 0) if base.any() else np.array([250, 214, 168.])
    t = np.clip((yy - (chin + 5)) / max(top - chin - 3, 4), 0, 1); t = np.round(t * 4)[..., None] / 4; c = f * (1 - t) + tone * t; put = neck & ((o[..., 3] == 0) | (skin(b[..., :3]) & (np.abs(X) < w))); o[put, :3] = c[put]; o[put, 3] = 255
    gap = (o[..., 3] == 0) & (yy > chin - 8) & (yy < top) & (np.abs(X) < 25) & (np.abs(X) >= half - 2); o[gap] = (44, 26, 28, 255)     # 목 양옆으로 보이는 뒷머리
    hd = np.roll(head, dx, 1); hr = np.roll(rgb, dx, 1); o[hd, :3] = hr[hd]; o[hd, 3] = 255; return o.clip(0, 255).astype(np.uint8), hd
def cut(k, base, faces, out, cut_y, chin, ac=(130, 150)):
    """합친 그림(140x150 RGBA) → 게임 조각. faces = {표정 번호: RGBA}. 얼굴 타원 안쪽만 표정 조각으로 쓴다. 다시 겹쳐 차이를 센다."""
    import bust_split as B; from PIL import Image
    w = {0: 'm0', 1: 'f', 2: 'm2'}[k]; _, fd, ff, fh = B.TAB[w]; hh = B.M.orig(f'fh{k}').height; fb = B.M.orig(f'fb{k}').size; H, W = base.shape[:2]; yy, xx = np.mgrid[0:H, 0:W]; m = base[..., 3] > 0; ax, ay = ac
    org = {'fb': (ax - 2 * fb[0], ay - 2 * fb[1]), 'fd': (ax - 2 * fd[0], ay - 2 * fd[1]), 'ff': (ax - 2 * ff[0], ay - 2 * ff[1]), 'fh': (ax - 2 * fh[0], ay - 2 * (fh[1] + hh))}
    d = np.zeros((H, W), bool)
    for a in faces.values(): d |= (a[..., :3] != base[..., :3]).any(-1) & m
    if d.any(): d = ndi.binary_dilation(d, iterations=2) & m
    else: d = m & (np.abs(yy - (cut_y + chin) // 2) < 12) & (np.abs(xx - np.median(np.nonzero(m & (yy < chin))[1])) < 12)
    P = {f'fb{k}': (m & (yy > chin), 'fb', base), f'fd{k}': (m & (yy >= cut_y) & (yy <= chin), 'fd', base), f'fh{k}': (m & (yy < cut_y) & ~d, 'fh', base)}; P.update({f'ff{i}': (d, 'ff', a) for i, a in faces.items()}); Q = {}
    P[f'fd{k}'] = (P[f'fd{k}'][0] | (d & (yy <= chin)), 'fd', base)
    for n, (z, o, a) in P.items(): Q[n] = B.piece(a[..., :3], z, *org[o]); B.write(n, out, Q[n])
    bad = 0
    for i, a in faces.items():
        R = Image.new('RGBA', (W, H))
        for n in (f'fb{k}', f'fd{k}', f'ff{i}', f'fh{k}'): dx, dy, im = Q[n]; o = org[n[:2]]; R.alpha_composite(im, (int(o[0] + dx), int(o[1] + dy)))
        r = np.asarray(R); bad += int(((r[..., 3] > 0) != m).sum() + ((r[..., :3] != a[..., :3]).any(-1) & m).sum())
    print(f'조각 {len(Q)}개, 다시 겹친 차이 {bad}화소'); return bad
