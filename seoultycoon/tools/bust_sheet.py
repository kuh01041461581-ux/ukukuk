"""여러 얼굴이 담긴 시트 한 장 → 낱장. python3 -I tools/bust_sheet.py <시트.png> <기준.png> <나올폴더> <f|m0|m2> <face|surgery>
칸을 똑같이 나눈 뒤, 칸마다 어깨(아래쪽 윤곽)의 폭과 자리를 재서 기준 그림과 같은 자리·크기로 옮긴다. 세밀한 맞춤은 bust_split 이 한다."""
import sys, os
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
SHEET = {'face': (2, 2, ('happy', 'angry', 'thin', 'perm')), 'surgery': (3, 3, tuple(f's{t}_{e}' for t in (3, 4, 5) for e in ('calm', 'happy', 'angry')))}
def mask(a):
    b = a.astype(float); bg = np.median(np.concatenate([b[:3].reshape(-1, 3), b[:, :3].reshape(-1, 3), b[:, -3:].reshape(-1, 3)]), 0); m = np.abs(b - bg).max(-1) > 60; lb, n = ndi.label(m); z = ndi.sum(m, lb, range(1, n + 1)); return ndi.binary_fill_holes(lb == 1 + int(np.argmax(z))), bg
def anchor(m):
    ys = np.nonzero(m.any(1))[0]; h = ys[-1] - ys[0] + 1; r = m[ys[-1] - max(3, int(h * .06)):ys[-1] - max(1, int(h * .015))]; L = [np.nonzero(q)[0] for q in r]; return np.median([q[0] for q in L]), np.median([q[-1] + 1 for q in L]), ys[-1] + 1
def main(sheet, base, out, w, kind):
    os.makedirs(out, exist_ok=True); c, r, names = SHEET[kind]; A = np.asarray(Image.open(sheet).convert('RGB')); B = np.asarray(Image.open(base).convert('RGB')); mb, bg = mask(B); bl, br, by = anchor(mb); H, W = B.shape[:2]; ch, cw = A.shape[0] // r, A.shape[1] // c
    for i, n in enumerate(names):
        ex = ch // 10 if n == 'perm' and i >= c else 0     # 높은 머리가 칸 위로 넘어간 만큼 더 읽는다
        a = A[i // c * ch - ex:(i // c + 1) * ch, i % c * cw:(i % c + 1) * cw]; m, _ = mask(a); l, rr, b = anchor(m); s = (rr - l) / (br - bl)
        up = H // 4 if n == 'perm' else 0            # 폭탄머리는 기준 그림보다 높다: 위로 더 넓은 종이에 담는다(bust_split 이 아래를 맞춰 읽는다)
        cell = Image.fromarray(np.dstack([a, m * 255]).astype(np.uint8), 'RGBA').transform((W, H + up), Image.AFFINE, (s, 0, l - bl * s, 0, s, b - (by + up) * s), Image.NEAREST); o = Image.new('RGBA', (W, H + up), tuple(int(v) for v in bg) + (255,)); o.alpha_composite(cell); o.convert('RGB').save(f'{out}/{w}_{n}.png'); print(f'{w}_{n}: 칸 배율 {1/s:.2f}')
if __name__ == '__main__': main(*sys.argv[1:6])
