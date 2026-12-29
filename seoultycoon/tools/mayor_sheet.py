"""시장 3명을 사용자 통머리 시트(work/gpt/whole.png, 2줄 x 9칸)로 새로 만든다. 게임은 상체(fb)·바탕 얼굴(fd)·머리카락(fh)·표정(ff)을 따로 얹으므로
같은 크기·같은 자리로 놓은 머리 한 장을 세 조각(바탕 / 앞머리 / 얼굴 면)으로 나눠 넣는다 → 이음새가 없고, 머리 모양이 바뀌는 이벤트(fh3~fh6)도 그대로 동작한다.
좌표는 모두 'fd 왼쪽 위' 기준 HD(2배) 화소. 상체는 원본을 고해상도화(hd_portrait), 여자 시장만 BODY=c(앱) 이면 드레스(body_c).   → st2android/mod/{fb,fd,fh}{0,1,2}.d ff{0..17}.d"""
import io, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scale2x as PH
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); src = root + '/work/st2'; mod = root + '/st2android/mod'; gp = root + '/work/gpt'
#        표정 x, 상체 (dx,dy), 시트 칸, 머리 폭, 턱이 머리 높이의 몇 할인지   (원본 화소 단위: 원본 조각을 색으로 맞춰 찾은 값)
CFG = {0: dict(ffx=5, fb=(-27, 24), idx=0, w=65, h=82, chin=1.0), 1: dict(ffx=9, fb=(-15, 27), idx=9, w=69, h=86, chin=0.955), 2: dict(ffx=5, fb=(-22, 27), idx=6, w=64, h=82, chin=1.0)}
OWNER = {i: 1 for i in (3, 4, 5, 9, 10, 11, 12, 13, 14)}; OWNER.update({i: 0 for i in (0, 1, 2, 15, 16, 17)}); OWNER.update({i: 2 for i in (6, 7, 8)})
def first_png(p):
    b = open(p, 'rb').read(); i = b.find(b'\x89PNG'); return b[i:b.find(b'IEND', i) + 8]
def orig(n): return Image.open(io.BytesIO(first_png(f'{src}/{n}.d'))).convert('RGBA')
TONE_MODE = os.environ.get('TONE', 'game')                                                  # game: 원본 팔레트로 맞춤 / mid: 원본 팔레트와 반반 / free: 색 제한 없음(예전)
CUR = []                                                                                   # 지금 그리는 인물의 원본 색(use_palette 로 정한다)
def use_palette(names, extra=()):
    """그 인물의 원본 조각에 실제로 쓰인 색 + 서로 가까운 두 색의 중간색(2배 층의 부드러운 이음용)"""
    c = np.unique(np.concatenate([np.asarray(orig(n)).reshape(-1, 4) for n in names]), axis=0); c = c[c[:, 3] > 0][:, :3].astype(float); c = np.unique(np.concatenate([c, np.array(extra, float).reshape(-1, 3)]), axis=0)
    mid = [(c[i] + c[j]) / 2 for i in range(len(c)) for j in range(i) if 20 < np.abs(c[i] - c[j]).sum() < 150]; CUR[:] = [c, np.unique(np.concatenate([c, np.array(mid).reshape(-1, 3)]), axis=0)]
def _near(c, P):
    d = c[:, None].astype(np.float32) - P[None].astype(np.float32); y = d @ np.array([.3, .59, .11], np.float32); rg = d[..., 0] - d[..., 1]; yb = d[..., 2] - (d[..., 0] + d[..., 1]) / 2
    return (2.0 * y * y + 0.9 * rg * rg + 0.35 * yb * yb).argmin(1)
def quant(rgb, n):
    if TONE_MODE == 'free' or not CUR: return quant_free(rgb, n)
    c = quant_free(rgb, 96).astype(float); u, inv = np.unique(c, axis=0, return_inverse=True); inv = inv.ravel(); P = CUR[1]; k = _near(u, P); w = np.bincount(inv)
    use = np.bincount(k, weights=w, minlength=len(P)); base = {tuple(x) for x in CUR[0]}; ok = np.array([use[i] > 0 and (use[i] >= 0.004 * w.sum() or tuple(P[i]) in base) for i in range(len(P))]); Q = P[ok]; g = Q[_near(u, Q)]
    if TONE_MODE == 'mid':
        h = g.copy()
        for q in np.unique(g, axis=0): m = (g == q).all(1); h[m] = (np.average(u[m], axis=0, weights=w[m]) + q) / 2       # 묶음마다 한 색: 원본 색과 새 그림 색의 중간
        g = h
    return np.clip(g[inv], 0, 255).astype(np.uint8)
def quant_free(rgb, n): return np.asarray(Image.fromarray(rgb.astype(np.uint8)[None]).quantize(n, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE).convert('RGB'))[0]
def hd_portrait(im, ncol=48, sig=1.25, sharp=1.5):
    """원본 도트 → 2배 도트: EPX 4배로 계단을 곡선으로 편 뒤 반으로 줄이고, 또렷하게 한 다음 색 수를 줄인다."""
    a = np.asarray(im).copy(); al = a[..., 3] > 0; idx = ndi.distance_transform_edt(~al, return_distances=False, return_indices=True); a[..., :3] = a[..., :3][tuple(idx)]
    f = a.copy(); f[..., 3] = 255; x = PH.scale2x(PH.scale2x(f)); m = PH.scale2x(PH.scale2x(a))[..., 3] > 0; h, w = al.shape
    g = np.stack([ndi.gaussian_filter(x[..., i].astype(float), sig) for i in range(3)], -1); d = g.reshape(h * 2, 2, w * 2, 2, 3).mean((1, 3))
    bl = np.stack([ndi.gaussian_filter(d[..., i], 1.1) for i in range(3)], -1); d = np.clip(d + (d - bl) * sharp, 0, 255); mm = ndi.gaussian_filter(m.astype(float), 1.0).reshape(h * 2, 2, w * 2, 2).mean((1, 3)) > 0.5
    o = np.zeros((h * 2, w * 2, 4), np.uint8); o[mm, :3] = quant(d[mm], ncol); o[mm, 3] = 255; return Image.fromarray(o, 'RGBA')
def heads():
    im = np.asarray(Image.open(gp + '/whole.png').convert('RGB')).astype(int); out = []
    for y0, y1 in ((90, 380), (455, 745)):
        a = im[y0:y1]; m = np.abs(a - a[2, 2]).sum(-1) > 90; cw = a.shape[1] / 9; cu = [0]
        for q in range(1, 9): x0 = int(q * cw) - 22; col = m[:, x0:x0 + 44].sum(0); z = np.flatnonzero(col == col.min()); cu.append(x0 + int(z[len(z) // 2]))       # 이웃 머리 사이 가장 빈 열에서 자른다
        cu.append(a.shape[1])
        for c in range(9):
            s = a[:, cu[c]:cu[c + 1]]; k = ndi.binary_fill_holes(m[:, cu[c]:cu[c + 1]]); lab, n = ndi.label(k); k = lab == 1 + int(np.argmax(ndi.sum(k, lab, range(1, n + 1))))
            blue = s[..., 2] > s[..., 0] + 25; e = ndi.binary_dilation(~k, iterations=3); k = k & ~(blue & e); ys, xs = np.nonzero(k); s = np.dstack([s, k * 255]).astype(np.uint8); out.append(s[ys.min():ys.max() + 1, xs.min():xs.max() + 1])
    return out
def shrink(a, w, h):
    a = a.astype(np.float32); al = a[..., 3] / 255; f = lambda v: np.asarray(Image.fromarray(np.ascontiguousarray(v.astype(np.float32))).resize((w, h), Image.BOX)); A = f(al)
    return np.dstack([f(a[..., c] * al) / np.maximum(A, 1e-3) for c in range(3)]), A > 0.5
def is_skin(c): return (c[..., 0] > 140) & (c[..., 0] > c[..., 2] + 30) & (c[..., 1] > 80)
CW, CH, OX, OY = 220, 190, 70, 60                                                          # 작업판(fd 왼쪽 위 = (OX,OY))
HREF = {}                                                                                  # 시장별 기준 머리의 세로/가로 비율(원본 머리 높이에 맞춰 눌러 준 비율을 모든 표정에 똑같이 쓴다)
def place(a, k, w, chin_y=52):
    c = CFG[k]; ref = HREF.setdefault(k, a.shape[0] / a.shape[1]); h = round(c['h'] * w / c['w'] * (a.shape[0] / a.shape[1]) / ref); rgb, m = shrink(a, w, h); P = np.zeros((CH, CW, 4)); x = OX + (c['ffx'] + 12) * 2 - w // 2; y = OY + chin_y - round(h * c['chin'])
    P[y:y + h, x:x + w, :3] = np.where(m[..., None], rgb, 0); P[y:y + h, x:x + w, 3] = m * 255; return P
def face_mask(P):
    sk = is_skin(P) & (P[..., 3] > 0); lab, n = ndi.label(sk); sk = lab == 1 + int(np.argmax(ndi.sum(sk, lab, range(1, n + 1)))); return ndi.binary_fill_holes(ndi.binary_closing(sk, iterations=4))
def save(n, arr, ax, ay):
    """arr(작업판 RGBA)를 BIGH 통그림으로 붙인다. (ax,ay) = 그 조각이 게임에서 그려지는 자리(작업판 좌표)"""
    a = np.clip(arr, 0, 255).astype(np.uint8); ys, xs = np.nonzero(a[..., 3]); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1; b = io.BytesIO(); Image.fromarray(a[y0:y1, x0:x1].copy(), 'RGBA').save(b, format='PNG', optimize=True)
    open(f'{mod}/{n}.d', 'wb').write(first_png(f'{src}/{n}.d') + b'BIGH' + int(x0 - ax).to_bytes(2, 'big', signed=True) + int(y0 - ay).to_bytes(2, 'big', signed=True) + b.getvalue())
def paste(P, im, x, y):
    a = np.asarray(im).astype(float); h, w = a.shape[:2]; t = P[y:y + h, x:x + w]; a = a[:t.shape[0], :t.shape[1]]; al = a[..., 3:] / 255; t[..., :3] = t[..., :3] * (1 - al) + a[..., :3] * al; t[..., 3] = np.maximum(t[..., 3], a[..., 3])
def body(k, head_hair):
    c = CFG[k]; P = np.zeros((CH, CW, 4)); bx, by = c['fb']
    if k == 1 and os.environ.get('BODY', 'c') == 'c':                                     # 앱: 드레스. 목 중심(그림 폭의 53%)을 얼굴 중심 아래로
        im = np.asarray(Image.open(gp + '/body_c.png').convert('RGB')).astype(int); bg = np.median(im[:6, :6].reshape(-1, 3), axis=0); m = np.abs(im - bg).sum(2) > 50; lab, n = ndi.label(ndi.binary_closing(m)); m = ndi.binary_fill_holes(lab == 1 + int(np.argmax(ndi.sum(m, lab, range(1, n + 1)))))
        m[:, :2] = False; lum = im.mean(2); hr = m & (lum < 135) & (np.arange(im.shape[0])[:, None] < 26) & (im[..., 0] < 190) & (im[..., 2] < 110); hr = ndi.binary_dilation(hr, iterations=2) & (np.arange(im.shape[0])[:, None] < 26); m &= ~hr   # 그림에 딸린 갈색 머리 끝은 뺀다(새 머리가 덮는다)
        W = int(os.environ.get('DRESS_W', '134')); H = round(im.shape[0] * W / im.shape[1]); rgb, mm = shrink(np.dstack([im, m * 255]).astype(np.uint8), W, H)
        DY = int(os.environ.get('DRESS_DY', '2')); up = 14; cx = round(W * 0.557); x = OX + (c['ffx'] + 12) * 2 - cx + int(os.environ.get('DRESS_DX', '0')); y = OY + 94 - H + DY
        E = np.zeros((H + up, W, 3)); M = np.zeros((H + up, W), bool); E[up:] = rgb; M[up:] = mm; r0 = up + 7; nw = 14; nc = cx - 6                                          # 목: 그림 위쪽(머리에 가려 있던 곳)을 턱 밑까지 이어 올린다
        for r in range(r0): M[r] = False; q = slice(nc - nw, nc + nw + 1); E[r, q] = np.clip(np.median(rgb[7:12, cx - 5:cx + 6].reshape(-1, 3), axis=0) * (1 - 0.16 * np.linspace(-1, 1, 2 * nw + 1)[:, None] ** 2) * (1 - np.array([.10, .20, .30]) * (1 if r < r0 - 4 else (r0 - r) / 5)), 0, 255); M[r, q] = True
        sk = M & (E[..., 0] > 190) & (E[..., 1] > 118) & (E[..., 0] - E[..., 1] < 118) & (E[..., 1] - E[..., 2] > -4) & (E[..., 1] - E[..., 2] < 90)       # 살: 얼굴과 같은 살색 단계(원본 여자 시장 색)로 밝기만 살려 옮긴다
        sk = ndi.binary_opening(sk) | (sk & (np.arange(H + up)[:, None] < r0)); L = E @ np.array([.3, .59, .11]); lo, hi = np.percentile(L[sk], (2, 96)); t = np.clip((L - lo) / (hi - lo), 0, 1.15)
        R = np.array([(182, 109, 85), (219, 146, 85), (237, 164, 98), (255, 200, 128), (255, 219, 170), (255, 236, 212)], float); st = np.array([-0.01, .12, .28, .52, .82, 1.15])
        for q in range(3): E[..., q] = np.where(sk, np.interp(t, st, R[:, q]), E[..., q])
        o = np.zeros((H + up, W, 4), np.uint8); o[M, :3] = quant(np.clip(E[M], 0, 255), 56); o[M, 3] = 255; o = o[:H + up - DY]; paste(P, Image.fromarray(o, 'RGBA'), x, y - up); return __import__('fem_whole').neck(sys.modules[__name__], P, False)
    L = Image.new('RGBA', (110, 95)); fd = np.asarray(orig(f'fd{k}')).copy(); fb = orig(f'fb{k}'); L.alpha_composite(fb, (35 + bx, 30 + by)); fd[:17] = 0
    if k == 0: q = fd[:24, :8].astype(int); fd[:24, :8][q[..., 0] > q[..., 2] + 15] = 0                                                              # 원본 귀·목 옆선이 새 머리 밖으로 튀어나오지 않게
    if k == 1: fd[fd[..., :3].astype(int).sum(-1) < 230] = 0
    L.alpha_composite(Image.fromarray(fd, 'RGBA'), (35, 30)); a = np.asarray(L).copy()
    if k == 1: d = (a[..., 3] > 0) & (a[..., :3].astype(int).sum(-1) < 60) & (np.arange(95)[:, None] < 30 + by + 8); a[d] = 0
    hole = ndi.binary_fill_holes(a[..., 3] > 0) & (a[..., 3] == 0); al = (a[..., 3] > 0); lb, nn = ndi.label(al, np.ones((3, 3))); a[al & (lb != 1 + int(np.argmax(ndi.sum(al, lb, range(1, nn + 1)))))] = 0; al = a[..., 3] > 0; near = ndi.distance_transform_edt(~al, return_distances=False, return_indices=True); a[hole] = a[tuple(near)][hole]   # 줄무늬 사이 뚫린 화소는 옆 색으로
    paste(P, hd_portrait(Image.fromarray(a, 'RGBA')), 0, 0); return __import__('fem_whole').neck(sys.modules[__name__], P, True) if k == 1 else P
HAIR = [(36, 28, 32), (60, 48, 52), (88, 72, 76)]                                               # 원본 머리는 검정 한 색이라 결 표현용 짙은 갈색 셋을 더한다
FACES = {0: ['ff0', 'ff1', 'ff2'], 1: ['ff3', 'ff4', 'ff5'], 2: ['ff6', 'ff7', 'ff8']}
def build():
    if not os.path.exists(gp + '/whole.png'): print('whole.png 없음 — 건너뜀'); return
    import fem_whole; Hs = heads(); FEM = fem_whole.heads(sys.modules[__name__]); base = {}; TONE = {}
    for k, c in CFG.items():
        use_palette(FACES[k] + [f'fd{k}', f'fh{k}'], HAIR)
        P = FEM[3].copy() if k == 1 else place(Hs[c['idx']], k, c['w']); m = P[..., 3] > 0
        if k != 1: P[m, :3] = quant(np.clip(P[m][:, :3], 0, 255), 48)
        F = face_mask(P); hair = m & ~F
        yy = np.arange(CH)[:, None]; cx = OX + (c['ffx'] + 12) * 2; xs = np.arange(CW)[None]; front = hair & ((yy < OY) | ((yy < OY + 18) & (np.abs(xs - cx) < 25)))      # 앞머리·정수리 = 머리카락 조각
        D = P.copy(); D[front & (yy < OY)] = 0; fill = front & (yy >= OY) & ((k != 1) | (((xs - cx) / 24.0) ** 2 + ((yy - OY - 18) / 30.0) ** 2 < 1)); tone = np.median(P[F & is_skin(P) & (yy > OY) & (yy < OY + 26) & (np.abs(xs - cx) < 16)][:, :3], axis=0); D[fill, :3] = tone; TONE[k] = tone
        D[:OY][np.broadcast_to(yy < OY, (CH, CW))[:OY]] = 0
        T = np.where((front | (m & (yy < OY)))[..., None], P, 0); fx = OX + c['ffx'] * 2; bx, by = c['fb']; base[k] = (P, F, front)
        save(f'fd{k}', D, OX, OY); fh = orig(f'fh{k}'); hx = {0: 0, 1: 3, 2: 0}[k]; save(f'fh{k}', T, OX + hx * 2, OY - fh.height * 2); use_palette([f'fb{k}', f'fd{k}'] + (['ff3'] if k == 1 else []), ([(255, 236, 212), (240, 182, 113), (240, 128, 176), (214, 48, 128), (150, 20, 84), (206, 222, 240), (150, 170, 200)] if k == 1 else ())); save(f'fb{k}', body(k, None), OX + bx * 2, OY + by * 2)
    for n, k in (('fh3', 0), ('fh4', 1), ('fh5', 2)):                                      # 머리숱이 적은 모양: 원본을 고해상도화하고 이마 살색을 새 얼굴에 맞춘다
        im = orig(n); a = np.asarray(hd_portrait(im)).astype(float); sk = is_skin(a) & (a[..., 3] > 0); med = np.median(a[sk][:, :3], axis=0); a[sk, :3] = np.clip(TONE[k] + (a[sk][:, :3] - med) * 0.5, 0, 255)
        P = np.zeros((CH, CW, 4))
        if k == 1:                                                                            # 여자: 남은 머리도 새 갈색으로, 귀 위 옆머리는 둥글게 이어 층이 지지 않게
            h = (a[..., 3] > 0) & (a[..., :3].max(-1) < 90); a[h, :3] = a[h][:, :3] * 0.5 + np.array([44, 24, 26]); B = base[1][0]; yy, xx = np.mgrid[0:CH, 0:CW]; cx = OX + (CFG[1]['ffx'] + 12) * 2
            q = (B[..., 3] > 0) & ~base[1][1] & (yy >= OY - 22) & (yy < OY + 1) & (np.abs(xx - cx) > 20) & (np.abs(xx - cx) < 44 - ((OY - yy) / 22.0) ** 2 * 26); P[q] = B[q]; P = np.roll(P, (im.height * 2, -6), axis=(0, 1))          # 이 조각은 바탕 얼굴 위에 '제 높이만큼' 올려 그려진다
        paste(P, Image.fromarray(a.astype(np.uint8), 'RGBA'), OX, OY); save(n, P, OX, OY)
    for i in range(18):
        k = OWNER[i]; c = CFG[k]; use_palette(FACES[k] + [f'ff{i}', f'fd{k}'], [(255, 255, 255)]); BP, BF, front = base[k]; w = c['w']
        if k == 1:                                                                            # 여자 시장: 모든 표정이 이미 같은 자리에 있다
            P = FEM[i].copy(); F = face_mask(P) & BF & ~front; P[..., 3] = np.where(F, np.clip(ndi.distance_transform_edt(F) / 3.0, 0, 1) * 255, 0); save(f'ff{i}', P, OX + c['ffx'] * 2, OY); continue
        def fw(P): f = face_mask(P)[OY + 14:OY + 34]; return np.median(f.sum(1))
        P = place(Hs[i], k, w); r = fw(BP) / max(1, fw(P)); w2 = round(w * float(np.clip(r, 0.85, 1.2)))
        if abs(w2 - w) > 1: P = place(Hs[i], k, w2)
        ys = np.nonzero(face_mask(P).any(1))[0]; by = np.nonzero(BF.any(1))[0]; sh = int(by.max() - ys.max()); P = np.roll(P, sh, axis=0)                               # 턱 끝을 바탕 얼굴에 맞춘다
        F = face_mask(P); xc = lambda f: np.nonzero(f[OY + 14:OY + 34])[1].mean(); P = np.roll(P, int(round(xc(BF) - xc(F))), axis=1); F = face_mask(P) & BF & ~front
        s1, s2 = is_skin(P) & F, is_skin(BP) & F; both = s1 & s2; g = ndi.gaussian_filter(both.astype(float), 7) + 1e-3
        for q in range(3): P[..., q] += s1 * np.clip(ndi.gaussian_filter(np.where(both, BP[..., q] - P[..., q], 0), 7) / g, -45, 45) * 0.8                                 # 살색 톤을 바탕에 맞춘다
        A = np.clip(ndi.distance_transform_edt(F) / 4.0, 0, 1) * 255; P[F, :3] = quant(np.clip(P[F][:, :3], 0, 255), 48); P[..., 3] = np.where(F, A, 0); save(f'ff{i}', P, OX + c['ffx'] * 2, OY)
    print('시장 새 그림: 3명, 표정 18장, 상체', os.environ.get('BODY', 'c'))
if __name__ == '__main__': build()
