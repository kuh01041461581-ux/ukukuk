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
    suit = os.environ.get('BODY', 'c') == 'j'; bad = 0; P = {}
    for w in ('m0', 'f', 'm2'):
        r, pz = R[w]; [t.update({w: z}) for t, z in zip((B.PERM, B.THIN), pz) if z is not None]; full, keep, oval, cut, chin, miss = r; bad += len(miss)
        if w == 'f' and not suit: full, keep, oval, cut, chin = dress(full, keep, oval, cut, chin)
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
    print('시장 새 흉상 적용:', 'PC 정장' if suit else '앱 드레스', '문제', bad); sys.exit(1 if bad else 0)
if __name__ == '__main__': main()
