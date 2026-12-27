"""흉상 한 장 → 게임 조각. python3 -I tools/bust_split.py <f|m0|m2> <그림폴더> <나올폴더>
게임은 상체(fb) → 얼굴 바탕(fd) → 표정(ff) → 앞머리(fh) 순서로 겹친다. 모두 한 장에서 잘라 내므로 다시 겹치면 원래 그림과 같다(끝에서 검사한다).
표정 그림은 얼굴 타원 안쪽만 쓰고 나머지는 base 화소를 쓴다. 얼굴 밖이 base 와 어긋난 그림은 '다시 뽑기'로 알린다."""
import sys, os, io, struct
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mayor_sheet as M
# 게임 기준점(상체 오른쪽 아래)에서 빼는 원본 화소: 상체 크기 / fd / ff / fh(왼쪽 아래)
TAB = {'m0': (0, (42, 47), (37, 47), (42, 47)), 'f': (1, (41, 47), (32, 47), (38, 47)), 'm2': (2, (48, 48), (43, 48), (48, 48))}
W, H, AX = 140, 150, 130                 # 작업판(HD 화소). 기준점 = (AX, H)
TALL = {'m0': 124, 'f': 124, 'm2': 122}  # 머리 꼭대기 ~ 아래 끝(원본과 같은 높이)
MIDX = {'m0': 68, 'f': 80, 'm2': 66}     # 얼굴 가운데 x
WIG = {'m0': (54, 74), 'f': (49, 74), 'm2': (60, 75)}      # 폭탄머리(fh6) 왼쪽 위
THIN = {}                                # 시장별 대머리 조각 자리(눈썹 위 + 드러난 관자놀이)
PERM = {}                                # 시장별 폭탄머리 조각 자리(작업판 마스크)
WORK = 4; TOL = 0.09
def load(p):
    a = np.asarray(Image.open(p).convert('RGB')).astype(float); bg = np.median(np.concatenate([a[:6].reshape(-1, 3), a[:, :6].reshape(-1, 3)[: a.shape[0] * 3]]), 0)
    m = np.abs(a - bg).max(-1) > 60; lb, n = ndi.label(m); s = ndi.sum(m, lb, range(1, n + 1)); return a, ndi.binary_fill_holes(lb == 1 + int(np.argmax(s)))
def skin(a): return (a[..., 0] > 150) & (a[..., 0] > a[..., 1] + 12) & (a[..., 1] > a[..., 2]) & (a[..., 0] - a[..., 2] < 150) & (a[..., 1] > 95)
def soft(a, m, s):
    f = 1 / (s * WORK); im = np.dstack([a * m[..., None], m * 255.]).clip(0, 255)
    if f > 1.2: im = np.dstack([ndi.uniform_filter(im[..., c].astype(np.float32), f) for c in range(4)])
    return Image.fromarray(im.astype(np.uint8), 'RGBA')
def place(a, m, box, s, mx, w, dx=0., dy=0., im=None, r=1., th=.5):
    """box(그림 좌표)와 배율 s 로 작업판(WORK 배)에 얹고, 칸마다 평균 → (rgb, mask)"""
    y0, y1 = box; k = W * WORK, H * WORK; f = 1 / (s * WORK); mat = (f, 0, mx - MIDX[w] / s + dx, 0, f / r, y1 - H / (s * r) + dy)
    if im is None: im = soft(a, m, s)
    b = np.asarray(im.transform(k, Image.AFFINE, mat, Image.BILINEAR)).astype(float).reshape(H, WORK, W, WORK, 4).mean((1, 3)); al = b[..., 3] / 255; return b[..., :3] / np.maximum(al, .02)[..., None], al > th
def face_oval(rgb, m):
    s = ndi.binary_opening(skin(rgb) & m, iterations=2); s[H - 40:] = False; lb, n = ndi.label(s); z = ndi.sum(s, lb, range(1, n + 1)); ys, xs = np.nonzero(lb == 1 + int(np.argmax(z))); return np.median(xs), ys, xs
def piece(rgb, z, x0, y0):
    """작업판 조각 → BIGH 꼬리표에 쓸 (offset, PNG)"""
    ys, xs = np.nonzero(z); a = np.dstack([rgb, z * 255]).astype(np.uint8); a[~z] = 0; y, x = ys.min(), xs.min(); return x - x0, y - y0, Image.fromarray(a[y:ys.max() + 1, x:xs.max() + 1], 'RGBA')
def write(n, out, p):
    dx, dy, im = p; b = io.BytesIO(); im.save(b, 'PNG'); open(f'{out}/{n}.d', 'wb').write(M.first_png(f'{M.src}/{n.split("_")[0]}.d') + b'BIGH' + struct.pack('>hh', int(dx), int(dy)) + b.getvalue())
def main(w, src, out):
    if out: os.makedirs(out, exist_ok=True)
    k, fd, ff, fh = TAB[w]; hh = M.orig(f'fh{k}').height; org = {'fb': (AX - 2 * M.orig(f'fb{k}').width, H - 2 * M.orig(f'fb{k}').height), 'fd': (AX - 2 * fd[0], H - 2 * fd[1]), 'ff': (AX - 2 * ff[0], H - 2 * ff[1]), 'fh': (AX - 2 * fh[0], H - 2 * (fh[1] + hh))}
    a, m = load(f'{src}/{w}_base.png'); ys = np.nonzero(m.any(1))[0]; box = (ys[0], ys[-1] + 1); s = TALL[w] / (box[1] - box[0]); mx = np.nonzero(m)[1].mean()
    for _ in range(3): rgb, mk = place(a, m, box, s, mx, w); cx, fy, fx = face_oval(rgb, mk); mx += (cx - MIDX[w]) / s
    rgb, mk = place(a, m, box, s, mx, w); cx, fy, fx = face_oval(rgb, mk); top = int(np.percentile(fy, 1)); chin = int(np.percentile(fy, 99)); hw = (np.percentile(fx, 98) - np.percentile(fx, 2)) / 2
    yy, xx = np.mgrid[0:H, 0:W]; cy = top + (chin - top) * .56; pw = np.where(yy < cy, 3.2, 2.); oval = (np.abs(xx - cx) / (hw * .9)) ** pw + (np.abs(yy - cy) / ((chin - top) * .46)) ** pw < 1; cut = int(top + (chin - top) * .24) - (4 if w == 'f' else 0); oval &= yy >= cut; ct = cut + (4 if w == 'f' else 0)      # ct: 대머리·폭탄머리 조각은 앞머리 끝이 비치지 않게 여기까지 덮는다
    zone = {'fb': mk & (yy >= chin + 1), 'fh': mk & (yy < cut), 'fd': mk & (yy >= cut) & (yy <= chin)}; ring = mk & ~ndi.binary_dilation(oval, iterations=3)
    names = [f[len(w) + 1:-4] for f in sorted(os.listdir(src)) if f.startswith(w + '_') and f.endswith('.png') and f != f'{w}_base.png']; fr = {'base': rgb}; bad = []
    for n in names:                                    # 표정 그림을 base 에 맞춘다(얼굴 밖으로만 잰다)
        b, bm = load(f'{src}/{w}_{n}.png'); r = a.shape[1] / b.shape[1]; sz = (a.shape[1], round(b.shape[0] * r)); b = np.asarray(Image.fromarray(b.astype(np.uint8)).resize(sz, Image.BILINEAR)).astype(float) if r != 1 else b; bm = np.asarray(Image.fromarray(bm).resize(sz)) if r != 1 else bm; oh = b.shape[0] - a.shape[0]; bx = (box[0] + oh, box[1] + oh)
        # 머리로 맞춘다(시트에서는 어깨 폭이 조금씩 달라진다): 얼굴 밖 머리 윤곽·귀·턱. 대머리는 눈썹 아래만, 폭탄머리는 얼굴만
        hd = yy <= chin + 1; rg = ring & hd & (yy >= cut) if n == 'thin' else mk & ndi.binary_dilation(oval, iterations=4) & (yy >= cut) & hd if n == 'perm' else ring & hd
        rg |= ndi.binary_dilation(mk, iterations=5) & ~mk & hd & (yy >= cut) & (n != 'perm'); py, px = np.nonzero(rg); want = np.where(mk[py, px, None], rgb[py, px], -1.); bi = soft(b, bm, s); ba = np.asarray(bi).astype(np.float32); bh, bw = ba.shape[:2]; sc = np.array([1 / s, 1 / s])
        def err(q):                                    # q = (좌우, 위아래, 배율, 세로/가로)
            k = s * q[2]; X = np.rint(mx + (px + .5 - MIDX[w]) / k + q[0] / s).astype(int).clip(0, bw - 1); Y = np.rint(bx[1] - (H - py - .5) / (k * q[3]) + q[1] / s).astype(int).clip(0, bh - 1); v = ba[Y, X]; on = v[:, 3] > 127; in_ = want[:, 0] >= 0
            return (np.where(on & in_, np.abs(v[:, :3] / np.maximum(v[:, 3:], 1) * 255 - want).mean(1), np.where(on != in_, 90., 0.))).mean() / 255
        best, q = 9, None
        for k in np.arange(.84, 1.13, .02):            # 배율마다 턱 높이를 고정한 채 자리를 훑는다
            y0 = (H - chin) * (1 / k - 1)
            for dx in range(-8, 9, 2):
                for dy in range(-8, 9, 2):
                    e = err((dx, y0 + dy, k, 1.))
                    if e < best: best, q = e, (dx, y0 + dy, k, 1.)
        st = 1.
        while st > .1:
            c = min((err(u), u) for u in [tuple(np.add(q, np.multiply(d, (st, st, st * .01, st * .01)))) for d in ((1, 0, 0, 0), (-1, 0, 0, 0), (0, 1, 0, 0), (0, -1, 0, 0), (0, 0, 1, 0), (0, 0, -1, 0), (0, 0, 0, 1), (0, 0, 0, -1), (0, 1, 1, 0), (0, -1, -1, 0), (0, 1, 0, 1), (0, -1, 0, -1))] if .93 < u[3] < 1.07)
            if c[0] < best - 1e-5: best, q = c
            else: st /= 2
        c, cm = place(b, bm, bx, s * q[2], mx, w, q[0] / s, q[1] / s, None, q[3]); ok = best < TOL; print(f'{w}_{n}: 이동 {q[0]:+.1f},{q[1]:+.1f} 크기 {q[2]:.3f} 세로 {q[3]:.3f} 머리 차이 {best:.3f}', '' if ok else '← 다시 뽑기'); fr[n] = (c, cm)
        if n == 'perm':                                # 높은 머리는 작업판 위로 나가므로, 넘친 만큼 눈썹 위만 세로로 눌러 둥근 꼭대기를 살린다
            U = 40; c2, m2 = place(b, bm, bx, s * q[2], mx, w, q[0] / s, q[1] / s - U / (s * q[2] * q[3]), None, q[3]); tc, tm = np.concatenate([c2[:U], c]), np.concatenate([m2[:U], cm]); t = int(np.nonzero(tm.any(1))[0][0]) - 1
            if t < U + 1: v = np.rint(np.linspace(t, U + cut, cut, endpoint=False)).astype(int); c, cm = np.concatenate([tc[v], c[cut:]]), np.concatenate([tm[v], cm[cut:]]); fr[n] = (c, cm); print(f'{w}_perm: 위로 {U + 1 - t}화소 넘쳐 {cut / (U + cut - t):.2f}배로 누름')
        if n == 'thin':                                # 몇 가닥 남은 머리카락: 끊기지 않게 더 옅은 것까지 살리고, 섞여 든 배경 파랑은 머리색으로
            _, lo = place(b, bm, bx, s * q[2], mx, w, q[0] / s, q[1] / s, None, q[3], .3); hair = rgb[mk & (yy < cut)]; dark = np.median(hair[hair.sum(1) <= np.percentile(hair.sum(1), 35)], 0); cap = ndi.binary_opening(cm, iterations=2); st = lo & ~cap & (yy < cut); blue = (c[..., 2] - c[..., 0] > 30) & (c[..., 2] > 80) & (yy < cut) & ~ndi.binary_erosion(cap, iterations=4); c[st | (blue & cm)] = dark; fr[n] = (c, cm | st)
        if not ok: bad.append(n)
    keep = {'base': mk}; full = {'base': rgb.copy()}
    for n in names:
        if n == 'perm':                                # 폭탄머리: 얼굴 타원 밖에서 기준 그림과 달라진 곳. 턱 근처부터는 머리카락 색만(옷·목 제외)
            c, cm = fr[n]; lum = c @ np.array([.3, .59, .11]); hairy = (lum < 112) & (c[..., 0] - c[..., 2] < 105) & (c[..., 0] < 180) & (c[..., 2] - c[..., 1] < (18 if w == 'f' else 60)); df = (np.abs(c - rgb).mean(-1) > 14) | ~mk; ov = oval & (yy >= ct); z = cm & ~ov & np.where(yy < cut + (chin - cut) * .7, (yy < ct) | df, df & hairy)
            z = ndi.binary_closing(z, iterations=1) & cm & ~ov; z &= (yy < chin - 6) | ndi.binary_opening(z, iterations=2); lb, q = ndi.label(z); z = lb == 1 + int(np.argmax(ndi.sum(z, lb, range(1, q + 1)))); PERM[w] = z; o = rgb.copy(); o[z] = c[z]; full[n] = o; keep[n] = z | (mk & (yy >= cut)); continue
        c, cm = fr[n]; z = oval
        if n == 'thin':                                # 앞머리가 덮던 관자놀이 살까지 넣어야 이마 양옆이 각지지 않는다
            e = (yy >= cut) & (yy < cut + (chin - cut) * .5) & ~oval & mk & cm & skin(c) & ~skin(rgb); e = ndi.binary_dilation(ndi.binary_closing(e | (yy < cut), iterations=3), iterations=2) & (yy >= cut) & ~oval & mk & cm; lb, q = ndi.label(e | (yy < ct)); z = THIN[w] = (lb == lb[0, 0]) & (cm | (yy < cut))
        o = rgb.copy(); z0 = z if n == 'thin' else z & ndi.binary_erosion(cm); o[z0] = c[z0]; full[n] = o; keep[n] = np.where(z, cm if n == 'thin' else mk, mk)
    if 'thin' not in full:                              # 대머리 그림이 아직 없으면: 머리 위쪽 가운데를 이마 살로 바꾼 임시 모양
        o = rgb.copy(); ht = np.nonzero(mk.any(1))[0][0]; hs = np.nonzero(mk[cut])[0]; mid = (hs[0] + hs[-1]) / 2; rw = (hs[-1] - hs[0]) / 2 - 5; ry = cut + 2 - ht - 5; e = (np.abs(xx - mid) / rw) ** 2.5 + (np.maximum(cut + 2 - yy, 0) / ry) ** 2.5 < 1; e &= yy < cut
        fs = skin(rgb) & mk & (yy >= cut + (chin - cut) * .35) & (yy < cut + (chin - cut) * .6) & (np.abs(xx - cx) < hw * .6); tone = np.median(rgb[fs], 0); r = ((xx - mid + rw * .3) / rw) ** 2 + ((yy - cut + ry * .55) / ry) ** 2; o[e] = tone; o[e & (r > .75)] = tone * [.95, .9, .86]; o[e & (r > 1.35)] = tone * [.88, .8, .74]; o[e & (r < .05)] = np.minimum(tone * 1.12 + 8, 255)
        side = np.abs(xx - mid) > rw * (.8 + .5 * np.clip((cut - yy) / ry, 0, 1)); hr = mk & side & (yy >= cut - ry * .5) & (yy < cut) & (rgb.max(-1) < 170); o[hr] = rgb[hr]; full['thin'] = o; keep['thin'] = (mk & (yy >= cut)) | e | hr
    pal = Image.fromarray(np.concatenate([full[n][keep[n]] for n in full]).clip(0, 255).astype(np.uint8)[None]).quantize(160, Image.MEDIANCUT, kmeans=3, dither=0)       # 모든 장이 같은 색표를 쓴다
    for n in full: full[n] = np.asarray(Image.fromarray(full[n].clip(0, 255).astype(np.uint8)).quantize(palette=pal, dither=0).convert('RGB'))
    return emit(w, full, keep, oval, cut, chin, out, bad) if out else (full, keep, oval, cut, chin, bad)
def emit(w, full, keep, oval, cut, chin, out, bad=()):
    """표정별 그림(full)과 윤곽(keep) → 조각 {이름: (dx, dy, 그림)}. out 이 있으면 파일로도 쓴다. 반환 (조각, 차이 화소, 다시 뽑을 것)"""
    k, fd, ff, fh = TAB[w]; hh = M.orig(f'fh{k}').height; mk = keep['base']; yy = np.mgrid[0:H, 0:W][0]
    org = {'fb': (AX - 2 * M.orig(f'fb{k}').width, H - 2 * M.orig(f'fb{k}').height), 'fd': (AX - 2 * fd[0], H - 2 * fd[1]), 'ff': (AX - 2 * ff[0], H - 2 * ff[1]), 'fh': (AX - 2 * fh[0], H - 2 * (fh[1] + hh))}
    zone = {'fb': mk & (yy >= chin + 1), 'fh': mk & (yy < cut), 'fd': mk & (yy >= cut) & (yy <= chin)}
    B = full['base']; P = {f'fb{k}': piece(B, zone['fb'], *org['fb']), f'fh{k}': piece(B, zone['fh'], *org['fh'])}; F = zone['fd'].copy(); D = B.copy()
    if 'thin' in full:                                # 가발·대머리 때 이마가 비지 않게 바탕에도 맨머리를 깐다(평소 머리 밖으로 나가지 않는 만큼만)
        g = keep['thin'] & zone['fh']; D[g] = full['thin'][g]; F |= g; o3 = (org['fh'][0], H - 2 * (fh[1] + M.orig(f'fh{3+k}').height)); P[f'fh{3+k}'] = piece(full['thin'], keep['thin'] & THIN.get(w, yy < cut), *o3)
    P[f'fd{k}'] = piece(D, F, *org['fd']); fid = {'base': k * 3, 'happy': k * 3 + 1, 'angry': k * 3 + 2}
    if 'perm' in full: ow = (AX - 2 * WIG[w][0], H - 2 * WIG[w][1]); P[f'fh6_{k}'] = piece(full['perm'], PERM[w], *ow)
    for t in (3, 4, 5): fid.update({f's{t}_{e}': t * 3 + j for j, e in enumerate(('calm', 'happy', 'angry'))})
    for n in full:
        if n in fid: P[f'ff{fid[n]}' + (f'_{k}' if fid[n] >= 9 else '')] = piece(full[n], oval & mk, *org['ff'])
    if out: [write(n, out, p) for n, p in P.items()]
    tot = 0; sheet = []
    for n in full:                                      # 게임 좌표로 다시 겹쳐 원래 그림과 비교
        R = Image.new('RGBA', (W + 40, H + 40)); q = [f'fb{k}', f'fd{k}', f'ff{fid.get(n, k*3)}' + (f'_{k}' if fid.get(n, 0) >= 9 else ''), f'fh{3+k}' if n == 'thin' else f'fh6_{k}' if n == 'perm' else f'fh{k}']
        for t in q: dx, dy, im = P[t]; o = o3 if t == f'fh{3+k}' else ow if t[:3] == 'fh6' else org[t[:2]]; R.alpha_composite(im, (int(o[0] + dx) + 20, int(o[1] + dy) + 20))
        r = np.asarray(R)[20:20 + H, 20:20 + W]; kp = keep[n] | (F & (yy < cut)) if n == 'perm' else keep[n]; d = ((r[..., 3] > 0) != kp) | ((r[..., :3] != full[n]).any(-1) & keep[n]); tot += int(d.sum()); im = Image.new('RGBA', (W, H), (110, 150, 200, 255)); im.alpha_composite(Image.fromarray(r)); sheet.append(im.resize((W * 3, H * 3), 0))
    S = Image.new('RGB', (len(sheet) * W * 3, H * 3))
    for i, im in enumerate(sheet): S.paste(im.convert('RGB'), (i * W * 3, 0))
    S.save(f'{out}/{w}_check.png') if out else None; xr = np.nonzero(mk.any(0))[0]; print(f'{w}: 다시 겹친 차이 {tot}화소, 가로 {(xr[0]-AX)/2:.0f}~{(xr[-1]+1-AX)/2:+.0f}칸(여유 -63~+3), 다시 뽑을 것 {list(bad)}'); return P, tot, bad
if __name__ == '__main__': main(*sys.argv[1:4])
