"""새 시장 흉상(assets/gpt/bust/use/<f|m0|m2>_<base|happy|angry|thin|s3_calm…>.png) → st2android/mod 의 시장 조각. BODY=c 앱 드레스 / BODY=j PC 정장(한 장 그림 그대로).
성형 얼굴 ff9~17 은 누구에게나 나오므로 한 파일에 시장별 그림 셋을 담는다: 'BIGH'(남자1) 뒤에 'BIGK'+시장번호+어긋남+길이+PNG. fd 파일 끝의 'MAYR'+번호로 GfxLib 이 지금 시장을 안다.
성형 그림이 아직 없으면 그 시장의 원래 표정을 쓴다."""
import io, os, sys, struct
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bust_split as B, bust_join as J, mayor_sheet as M
USE = B.M.root + '/assets/gpt/bust/use'; NECK = dict(chin=101, down=4, nx=87, top=113)
def png(im): b = io.BytesIO(); im.save(b, 'PNG', optimize=True); return b.getvalue()
# 드레스 몸의 살 밝기 → 새 얼굴에 쓰인 살색(어두운 쪽부터). 몸이 얼굴보다 밝고 노래서 따로 놀던 것을 맞춘다
TONE = [(60, (96, 40, 34)), (128, (182, 90, 66)), (156, (219, 117, 83)), (177, (240, 150, 107)), (192, (249, 170, 119)), (208, (252, 187, 137)), (224, (253, 203, 159)), (231, (253, 211, 177)), (240, (254, 226, 203)), (255, (255, 244, 232))]
def flesh(D):
    from scipy import ndimage as ndi
    a = D[..., :3].astype(float); r, g, b = a[..., 0], a[..., 1], a[..., 2]; m = (D[..., 3] > 0) & (r > 120) & (r > g + 8) & (g > b + 4) & (g > 70) & (r - g < 95); lb, n = ndi.label(m, np.ones((3, 3))); z = ndi.sum(m, lb, range(1, n + 1)); m &= np.isin(lb, 1 + np.nonzero(z >= 30)[0])
    L = a @ np.array([.3, .59, .11]); o = D.copy()
    for c in range(3): o[..., c] = np.where(m, np.interp(L, [k for k, _ in TONE], [v[c] for _, v in TONE]).round(), a[..., c]).astype(np.uint8)
    return o
# 여자 시장의 살을 하얗게: 지금 살색(어두운 쪽부터)과 하얀 쪽으로 옮기는 비율. FAIR=0 이면 원래 색, 1 이 기본, 1.25 면 아주 하얗다
FAIR = float(os.environ.get('FAIR', '1')); LW = np.array([.3, .59, .11])
SKIN = [(158, 71, 52), (177, 81, 58), (206, 105, 75), (219, 117, 83), (229, 130, 92), (238, 142, 100), (247, 156, 108), (251, 168, 116), (252, 177, 124), (252, 184, 133), (253, 191, 143), (253, 200, 154), (253, 204, 161), (252, 210, 178), (254, 226, 203), (255, 244, 232)]
PALE = [0, .12, .27, .33, .38, .42, .46, .48, .49, .50, .51, .53, .54, .56, .62, .75]; HAIR = [(20, (39, 16, 17)), (33, (55, 22, 22)), (45, (78, 32, 29)), (62, (104, 41, 33)), (85, (138, 57, 42))]
TAIL = ('angry', 's3_angry', 's4_calm', 's4_happy', 's4_angry', 's5_calm', 's5_happy', 's5_angry')   # 눈썹 모양이 평소와 다른 얼굴
def hue(a):
    r, g, b = [a[..., i].astype(float) for i in range(3)]; mx = np.maximum(np.maximum(r, g), b); d = np.maximum(mx - np.minimum(np.minimum(r, g), b), 1e-6); return np.where(mx == r, (g - b) / d * 60, 180.)
def step(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def flesh_zone(a, keep):
    """살 덩어리(이목구비 포함). 머리카락의 밝은 결은 덩어리가 작아 빠진다"""
    from scipy import ndimage as ndi
    h = hue(a); m = keep & (h > 10) & (h < 44) & (a[..., 0] > 228) & (a[..., 1] > 138); lb, n = ndi.label(m); z = ndi.sum(m, lb, range(1, n + 1)); m = np.isin(lb, 1 + np.nonzero(z >= 25)[0]); m |= ndi.binary_closing(m, iterations=3); return ndi.binary_dilation(ndi.binary_fill_holes(m), iterations=2) & keep
def pale(a, zone, k):
    """살색만 밝기별로 하얀 쪽 색표로 옮긴다. 입술(붉은 색상)·눈썹(어두운 색)·옷은 그대로"""
    L = a.astype(float) @ LW; h = hue(a); s = (step(h, 7, 14) * (1 - step(h, 38, 46)) * (L > 95) * zone)[..., None]; c = np.array(SKIN, float); c = np.c_[c @ LW, c + (np.array([255, 250, 247.]) - c) * np.array(PALE)[:, None] * k]
    return (a * (1 - s) + np.stack([np.interp(L, c[:, 0], c[:, i]) for i in (1, 2, 3)], -1) * s).round().clip(0, 255).astype(np.uint8)
def fair(full, keep, oval, dressed, k=None):
    """살을 하얗게. 평소 그림의 살 자리를 모두에게 쓰고 표정(타원)·대머리·폭탄머리는 바뀐 자리에 제 그림의 살 자리를 더한다 → 조각 경계의 화소가 서로 같다. 반환 (그림, 표정 조각 자리)"""
    k = FAIR if k is None else k; yy, xx = np.mgrid[0:B.H, 0:B.W]; x = xx - (NECK['nx'] if dressed else B.MIDX['f']); y = yy - (NECK['down'] if dressed else 0); base = full['base']; box = lambda a, b, c, d: (x >= a) & (x <= b) & (y >= c) & (y <= d)
    ear = box(-30, -20, 72, 86) | box(18, 27, 72, 86); neck = box(-16, 16, 98, 112); own = flesh_zone(base, keep['base']) | ((ear | neck) & keep['base'] & (base[..., 0] > 150)); F = {}   # 귀·목 그늘은 머리카락 결과 색이 같아 자리로 정한다
    for n, a in full.items():
        z = {'thin': B.THIN.get('f'), 'perm': B.PERM.get('f')}.get(n); f = flesh_zone(a, keep[n]); h = hue(a); L = a.astype(float) @ LW
        zone = own | (oval & f) if z is None else np.where(z, f | (ear & (a[..., 0] > 150) & (h > 8) & (h < 32)), own); o = pale(a, zone, k)
        if dressed and k > 0:                              # 드레스에 이은 목: 오른쪽의 짙은 얼룩은 둘레 그늘 색으로, 머리끝의 보랏빛 테두리는 머리색으로
            q = np.ones_like(neck) if z is None else ~z; o[q & box(7, 13, 102, 109) & (a[..., 0] > 150) & (h > 8) & (h < 30) & (L < 142)] = pale(np.array([[[219, 117, 83]]]), np.ones((1, 1), bool), k)[0, 0]
            e = q & box(-34, 34, 94, 124) & (L < 90) & ((a == (44, 26, 28)).all(-1) | ((h < 0) & (a[..., 2] > a[..., 1] + 8) & (a[..., 0] < 125))); o[e] = np.stack([np.interp(L[e], [v for v, _ in HAIR], [c[i] for _, c in HAIR]) for i in range(3)], -1).round()
        F[n] = o
    if k > 0:                                              # 표정 타원 밖에 남던 평소 얼굴의 눈썹 꼬리·속눈썹 끝을, 눈썹이 바뀐 얼굴에서만 살로 덮는다
        at = lambda u, v: (v + (NECK['down'] if dressed else 0), u + (NECK['nx'] if dressed else B.MIDX['f'])); W = F['base']; skin = {(u, v): W[at(u, 60 if v < 62 else 64)] for u in (15, 16, 17) for v in (61, 62, 63)}; skin.update({(u, v): W[at(u, 66)] for u in (16, 17) for v in (67, 68, 69)}); oval = oval.copy()
        for q, c in skin.items():
            if oval[at(*q)]: continue
            for n in F:
                if n in TAIL: F[n][at(*q)] = c
            oval[at(*q)] = True
        for n, Z in (('thin', B.THIN), ('perm', B.PERM)):  # 대머리·폭탄머리: 왼쪽 눈썹 끝에 비치던 평소 앞머리 끝 두 점
            if n in F and 'f' in Z:
                for v in (64, 65): F[n][at(-15, v)] = F[n][at(-16, v)]; Z['f'][at(-15, v)] = True
    return F, oval
def tip(full, cut):
    """남자 시장 둘째(m2): 앞머리 끝 한 줄이 표정 조각의 맨 윗줄에 들어 있어 대머리에서 눈썹 위의 검은 줄로 남던 것 → 대머리 그림의 바로 윗줄 살색으로. 굵은 눈썹(s4)은 그 줄이 눈썹이라 그대로"""
    c = full['thin'][cut - 1, 49:58].copy(); full = {n: a.copy() for n, a in full.items()}; side = full['base'][cut + 1, 48].copy()
    for n, a in full.items():
        if n[:2] != 's4': a[cut, 49:58] = c
        if n not in ('thin', 'perm'): a[cut, 48] = side      # 타원 밖 한 점은 얼굴 바탕(fd)에서 온다
    return full
def dress(full, keep, oval, cut, chin):
    D = flesh(np.asarray(Image.open(M.root + '/assets/gpt/bust/body_dress.png').convert('RGBA'))); dx = NECK['nx'] - B.MIDX['f']; dn = NECK['down']; F, K = {}, {}
    for n in full:
        if n == 'perm': continue
        o, _ = J.join(full[n].astype(float), keep[n], NECK['chin'], B.MIDX['f'], D, NECK['nx'], NECK['top'], down=dn); F[n] = o[..., :3]; K[n] = o[..., 3] > 0
    yy = np.mgrid[0:B.H, 0:B.W][0]
    if 'f' in B.THIN: B.THIN['f'] = np.roll(B.THIN['f'], (dn, dx), (0, 1)) & (yy >= dn) | (yy < cut)
    if 'perm' in full: z = B.PERM['f'] = (yy >= dn) & np.roll(B.PERM['f'], (dn, dx), (0, 1)); F['perm'] = np.where(z[..., None], np.roll(full['perm'], (dn, dx), (0, 1)), F['base']).astype(np.uint8); K['perm'] = z | (K['base'] & (np.mgrid[0:B.H, 0:B.W][0] >= cut + dn))
    for n in F:                                            # 목·몸·옆머리는 모두 평소 그림의 화소로 통일
        if n == 'perm': continue
        z = np.roll(oval, (dn, dx), (0, 1)) if n != 'thin' else B.THIN.get('f', yy < cut + dn) | (yy < cut + dn); F[n] = np.where(z[..., None], F[n], F['base']); K[n] = np.where(z, K[n], K['base'])
    return F, K, np.roll(oval, (dn, dx), (0, 1)), cut + dn, chin + dn
def one(w): r = B.main(w, USE, ''); return w, r, (B.PERM.get(w), B.THIN.get(w))
def main():
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(3) as ex: R = {w: (r, p) for w, r, p in ex.map(one, ('m0', 'f', 'm2'))}
    suit = os.environ.get('BODY', 'c') == 'j'; bad = 0; P = {}; mini = {}
    for w in ('m0', 'f', 'm2'):
        r, pz = R[w]; [t.update({w: z}) for t, z in zip((B.PERM, B.THIN), pz) if z is not None]; full, keep, oval, cut, chin, miss = r; bad += len(miss)
        if w == 'f' and not suit: full, keep, oval, cut, chin = dress(full, keep, oval, cut, chin)
        if w == 'f': full, oval = fair(full, keep, oval, not suit)
        if w == 'm2' and 'thin' in full: full = tip(full, cut)
        if w != 'm2': mini[w] = [np.dstack([full[n], keep[n].astype(np.uint8) * 255]) for n in ('base', 'happy')]
        for t in '345':
            for e, o in (('calm', 'base'), ('happy', 'happy'), ('angry', 'angry')):
                if f's{t}_{e}' not in full: full[f's{t}_{e}'] = full[o]; keep[f's{t}_{e}'] = keep[o]
        p, tot, _ = B.emit(w, full, keep, oval, cut, chin, ''); bad += tot; P.update(p)
    for n, p in P.items():
        if '_' in n: continue
        B.write(n, M.mod, p)
        if n[:2] == 'fd': open(f'{M.mod}/{n}.d', 'ab').write(b'MAYR' + n[2:].encode())
    for i in range(9, 18):
        B.write(f'ff{i}', M.mod, P[f'ff{i}_0'])
        with open(f'{M.mod}/ff{i}.d', 'ab') as f:
            for k in (1, 2): dx, dy, im = P[f'ff{i}_{k}']; b = png(im); f.write(b'BIGK' + bytes([k]) + struct.pack('>hhi', int(dx), int(dy), len(b)) + b)
    if open(f'{M.mod}/fh6.d', 'rb').read().find(b'BIGH') > 0:                                 # 이미 시장별로 바꾼 파일이면 옛 가발부터 되돌린다
        import subprocess; subprocess.run([sys.executable, '-I', os.path.dirname(os.path.abspath(__file__)) + '/portrait_sheet.py'], check=True, stdout=subprocess.DEVNULL)
    f = open(f'{M.mod}/fh6.d', 'rb').read(); i = f.find(b'IEND') + 8; a = np.asarray(Image.open(io.BytesIO(f[i:])).convert('RGBA')).copy()          # 파마 가발에 붙은 이마 살을 떼어 새 얼굴의 이마가 보이게
    if f[i:i + 4] == b'\x89PNG':
        h, w = a.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]; c = a.astype(int); s = (c[..., 3] > 0) & (c[..., 0] > c[..., 2] + 25); box = (yy > h * .3) & (yy < h * .64) & (np.abs(xx - w * .5) < w * .27); from scipy import ndimage as ndi; big = ndi.binary_opening(s, iterations=2); z = ndi.binary_dilation(big, iterations=3) & box & (s | (yy > h * .56)); a[s & ~z, :3] = (74, 72, 84); a[z] = 0; open(f'{M.mod}/fh6.d', 'wb').write(f[:i] + png(Image.fromarray(a)))
        wig = png(Image.fromarray(a))
        if any(f'fh6_{k}' in P for k in range(3)):         # 시장마다 자기 폭탄머리. 아직 없는 시장은 옛 가발
            Q = [P.get(f'fh6_{k}') or (0, 0, Image.fromarray(a)) for k in range(3)]; B.write('fh6', M.mod, Q[0])
            with open(f'{M.mod}/fh6.d', 'ab') as g:
                for k in (1, 2): dx, dy, im = Q[k]; b = png(im); g.write(b'BIGK' + bytes([k]) + struct.pack('>hhi', int(dx), int(dy), len(b)) + b)
    import mini_face; open(f'{M.mod}/13.m', 'wb').write(mini_face.build(mini, not suit))                 # 시청 말풍선·이동 차량의 작은 얼굴
    print('시장 새 흉상 적용:', 'PC 정장' if suit else '앱 드레스', '문제', bad); sys.exit(1 if bad else 0)
if __name__ == '__main__': main()
