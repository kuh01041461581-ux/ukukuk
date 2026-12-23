"""시장 3명을 사용자 통머리 시트(work/gpt/whole.png, 2줄 x 9칸)로 새로 만든다. 게임은 상체(fb)·바탕 얼굴(fd)·머리카락(fh)·표정(ff)을 따로 얹으므로
같은 크기·같은 자리로 놓은 머리 한 장을 세 조각(바탕 / 앞머리 / 얼굴 면)으로 나눠 넣는다 → 이음새가 없고, 머리 모양이 바뀌는 이벤트(fh3~fh6)도 그대로 동작한다.
좌표는 모두 'fd 왼쪽 위' 기준 HD(2배) 화소. 상체는 원본을 고해상도화(hd_portrait), 여자 시장만 BODY=c(앱) 이면 드레스(body_c).   → st2android/mod/{fb,fd,fh}{0,1,2}.d ff{0..17}.d"""
import io, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pc_hd as PH
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); src = root + '/work/st2'; mod = root + '/st2android/mod'; gp = root + '/work/gpt'
#        표정 x, 상체 (dx,dy), 시트 칸, 머리 폭, 턱이 머리 높이의 몇 할인지   (원본 화소 단위: 원본 조각을 색으로 맞춰 찾은 값)
CFG = {0: dict(ffx=5, fb=(-27, 24), idx=0, w=66, chin=1.0), 1: dict(ffx=9, fb=(-15, 27), idx=9, w=74, chin=0.955), 2: dict(ffx=5, fb=(-22, 27), idx=6, w=66, chin=1.0)}
OWNER = {i: 1 for i in (3, 4, 5, 9, 10, 11, 12, 13, 14)}; OWNER.update({i: 0 for i in (0, 1, 2, 15, 16, 17)}); OWNER.update({i: 2 for i in (6, 7, 8)})
def first_png(p):
    b = open(p, 'rb').read(); i = b.find(b'\x89PNG'); return b[i:b.find(b'IEND', i) + 8]
def orig(n): return Image.open(io.BytesIO(first_png(f'{src}/{n}.d'))).convert('RGBA')
def quant(rgb, n): return np.asarray(Image.fromarray(rgb.astype(np.uint8)[None]).quantize(n, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE).convert('RGB'))[0]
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
def place(a, k, w, chin_y=52):
    c = CFG[k]; h = round(a.shape[0] * w / a.shape[1]); rgb, m = shrink(a, w, h); P = np.zeros((CH, CW, 4)); x = OX + (c['ffx'] + 12) * 2 - w // 2; y = OY + chin_y - round(h * c['chin'])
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
        W = int(os.environ.get('DRESS_W', '125')); H = round(im.shape[0] * W / im.shape[1]); rgb, mm = shrink(np.dstack([im, m * 255]).astype(np.uint8), W, H); o = np.zeros((H, W, 4), np.uint8); o[mm, :3] = quant(np.clip(rgb[mm], 0, 255), 56); o[mm, 3] = 255
        x = OX + (c['ffx'] + 12) * 2 - round(W * 0.53) + int(os.environ.get('DRESS_DX', '0')); y = OY + 94 - H; paste(P, Image.fromarray(o, 'RGBA'), x, y); return P
    L = Image.new('RGBA', (110, 95)); fd = np.asarray(orig(f'fd{k}')).copy(); fb = orig(f'fb{k}'); L.alpha_composite(fb, (35 + bx, 30 + by)); fd[:17] = 0
    if k == 0: q = fd[:24, :8].astype(int); fd[:24, :8][q[..., 0] > q[..., 2] + 15] = 0                                                              # 원본 귀·목 옆선이 새 머리 밖으로 튀어나오지 않게
    if k == 1: fd[fd[..., :3].astype(int).sum(-1) < 230] = 0
    L.alpha_composite(Image.fromarray(fd, 'RGBA'), (35, 30)); a = np.asarray(L).copy()
    if k == 1: d = (a[..., 3] > 0) & (a[..., :3].astype(int).sum(-1) < 60) & (np.arange(95)[:, None] < 30 + by + 8); a[d] = 0
    hole = ndi.binary_fill_holes(a[..., 3] > 0) & (a[..., 3] == 0); al = (a[..., 3] > 0); near = ndi.distance_transform_edt(~al, return_distances=False, return_indices=True); a[hole] = a[tuple(near)][hole]   # 줄무늬 사이 뚫린 화소는 옆 색으로
    paste(P, hd_portrait(Image.fromarray(a, 'RGBA')), 0, 0); return P
def build():
    if not os.path.exists(gp + '/whole.png'): print('whole.png 없음 — 건너뜀'); return
    Hs = heads(); base = {}; TONE = {}
    for k, c in CFG.items():
        P = place(Hs[c['idx']], k, c['w']); m = P[..., 3] > 0; P[m, :3] = quant(np.clip(P[m][:, :3], 0, 255), 48); F = face_mask(P); hair = m & ~F
        yy = np.arange(CH)[:, None]; cx = OX + (c['ffx'] + 12) * 2; xs = np.arange(CW)[None]; front = hair & ((yy < OY) | ((yy < OY + 18) & (np.abs(xs - cx) < 25)))      # 앞머리·정수리 = 머리카락 조각
        D = P.copy(); D[front & (yy < OY)] = 0; fill = front & (yy >= OY); tone = np.median(P[F & is_skin(P) & (yy > OY) & (yy < OY + 26) & (np.abs(xs - cx) < 16)][:, :3], axis=0); D[fill, :3] = tone; TONE[k] = tone
        D[:OY][np.broadcast_to(yy < OY, (CH, CW))[:OY]] = 0
        T = np.where((front | (m & (yy < OY)))[..., None], P, 0); fx = OX + c['ffx'] * 2; bx, by = c['fb']; base[k] = (P, F, front)
        save(f'fd{k}', D, OX, OY); fh = orig(f'fh{k}'); hx = {0: 0, 1: 3, 2: 0}[k]; save(f'fh{k}', T, OX + hx * 2, OY - fh.height * 2); save(f'fb{k}', body(k, None), OX + bx * 2, OY + by * 2)
    for n, k in (('fh3', 0), ('fh4', 1), ('fh5', 2)):                                      # 머리숱이 적은 모양: 원본을 고해상도화하고 이마 살색을 새 얼굴에 맞춘다
        im = orig(n); a = np.asarray(hd_portrait(im)).astype(float); sk = is_skin(a) & (a[..., 3] > 0); med = np.median(a[sk][:, :3], axis=0); a[sk, :3] = np.clip(TONE[k] + (a[sk][:, :3] - med) * 0.5, 0, 255)
        P = np.zeros((CH, CW, 4)); paste(P, Image.fromarray(a.astype(np.uint8), 'RGBA'), OX, OY); save(n, P, OX, OY)
    for i in range(18):
        k = OWNER[i]; c = CFG[k]; BP, BF, front = base[k]; w = c['w']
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
