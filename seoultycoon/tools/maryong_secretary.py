"""만능비서 '마룡이'(7번) 초상: 익산 마스코트 얼굴. portrait_sheet.py 가 사람 초상을 다 쓴 뒤 st2android/mod/f7.d 를 이 그림으로 바꾼다.
사용자가 준 마룡이 그림(assets/iksan_ref/maryong_full.png)에서 치켜든 팔을 내린 상반신을 만들어 62x64(원본 크기) + 124x128(고화질) 두 장으로 줄인다.
사용: python3 -I tools/maryong_secretary.py 나올파일.d [미리보기.png]"""
import io, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.interpolate import PchipInterpolator
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = np.asarray(Image.open(root + '/assets/iksan_ref/maryong_full.png').convert('RGBA')).astype(float); H, W = src.shape[:2]; yy, xx = np.mgrid[0:H, 0:W]; y = np.arange(H)
def curve(*p): p = np.array(sorted(p), float); return PchipInterpolator(p[:, 0], p[:, 1])            # 세로 y → 가로 x
def along(f, a, b): return f(np.clip(y, a, b))[:, None]
AX = 620.                                                       # 몸통 가운데 x
# 1) 머리: 주먹에 가린 오른쪽 볼 끝은 곡선으로 마저 그리고 바로 옆 살색으로 채운다
fist = curve((507, 884), (523, 882), (560, 875), (590, 872), (620, 874), (650, 880), (687, 893))                                                        # 주먹의 왼쪽 윤곽
cheek = curve((500, 872), (507, 874), (545, 890), (590, 900), (640, 902), (687, 893), (714, 878), (740, 860), (764, 835), (781, 800), (790, 770))        # 볼의 윤곽
ear = curve((380, 868), (388, 878), (400, 884), (420, 891), (440, 894), (470, 889), (490, 881), (507, 873))
right = np.where((y >= 507) & (y <= 781), along(cheek, 507, 781)[:, 0], W); right = np.where((y >= 380) & (y < 507), along(ear, 380, 507)[:, 0] + 1, right); right = np.where(y > 781, np.interp(y, [781, 790, 803, 822], [800, 778, 750, 700]), right)
jaw = np.interp(np.arange(W), [340, 370, 420, 460, 500, 560, 620, 660, 700, 750, 787, 800], [745, 770, 793, 805, 812, 819, 822, 821, 816, 803, 785, 781]); jaw = np.where(np.arange(W) <= 800, jaw, 1e9)
hm = (src[..., 3] > 128) & (yy < 815) & (xx < right[:, None]) & (yy < jaw[None]) & ~((yy > 505) & (xx > 905)) & ~((yy <= 380) & (xx > 880))
col = src[..., :3].copy(); f0 = along(fist, 507, 687); hid = (yy >= 507) & (yy <= 690) & (xx >= f0 - 3) & hm; sx = (f0 - 6 - (xx - f0) * .6).clip(0, W - 1).astype(int); col[hid] = col[yy, sx][hid]; head = np.dstack([col, hm * 255.])
# 2) 왼팔과 왼날개를 떼어 거울에 비춘 것을 오른쪽에도 쓴다
tl = curve((800, 480), (806, 478), (870, 466), (935, 456), (975, 456), (1010, 461), (1062, 463)); L = np.where(y[:, None] >= 800, along(tl, 800, 1062), 480)
arm = np.zeros((H, W, 4)); side = (src[..., 3] > 128) & (yy > 775) & (yy < 1064) & (xx < L + 4) & ~hm; arm[side] = src[side]; arm[side, 3] = 255
mir = np.zeros_like(arm); X = (2 * AX - xx).round().astype(int); ok = (X >= 0) & (X < W); mir[ok] = arm[yy[ok], X[ok]]
# 3) 몸통과 다리: 든 팔이 덮고 있던 오른쪽 어깨는 아래쪽 살색을 위로 이어 채운다
R = 2 * AX - along(tl, 800, 1062); bm = (src[..., 3] > 128) & (yy > 780) & (xx >= L) & (xx <= np.where(y[:, None] < 1000, R, 2000)) & ~((yy > 1185) & (np.ptp(src[..., :3], -1) < 12)) & ~((yy > 1080) & (src[..., :3].min(-1) > 200)) & ~((xx > 768) & (yy < 1030) & (src[..., 2] > 185) & (src[..., 0] > 90))
c = src[..., :3].copy(); k = np.clip((936 - yy) / 140., 0, 1)[..., None] * .25; tone = np.broadcast_to(src[936:976, :, :3].mean(0)[None], c.shape) * (1 - k) + np.array([0, 160, 142.]) * k; fill = (yy > 770) & (yy < 936) & (xx > 696) & (xx <= R); c[fill] = tone[fill]; body = np.dstack([c, (bm | fill) * 255.])
def over(a, b): al = b[..., 3:] / 255; return np.dstack([a[..., :3] * (1 - al) + b[..., :3] * al, np.maximum(a[..., 3], b[..., 3])])
full = over(over(over(arm, mir), body), head); sh = (yy > 800) & (yy < 860) & (full[..., 3] > 0) & ~hm & (xx > 470) & (xx < 775); full[sh, :3] *= (.86 + .14 * np.clip((yy[sh] - 815) / 45., 0, 1))[:, None]      # 턱 아래 그늘
def shrink(w, h, s, x0, y0, n, ink=(8, 44, 52), k=6):
    """그림의 (x0, y0) 이 왼쪽 위에 오게 배율 s 로 줄여 n색 도트로. 바깥에 한 줄 윤곽선"""
    g = Image.fromarray(np.dstack([full[..., :3] * (full[..., 3:] / 255), full[..., 3]]).clip(0, 255).astype(np.uint8), 'RGBA').transform((w * k, h * k), Image.AFFINE, (1 / (s * k), 0, x0, 0, 1 / (s * k), y0), Image.BICUBIC)
    a = np.asarray(g).astype(float).reshape(h, k, w, k, 4).mean((1, 3)); al = a[..., 3] / 255; rgb = a[..., :3] / np.maximum(al, .02)[..., None]; M = al > .5; ring = ndi.binary_dilation(M) & ~M; inn = M & ~ndi.binary_erosion(M, border_value=1); rgb[inn] = rgb[inn] * .8 + np.array(ink) * .2
    o = np.zeros((h, w, 4), np.uint8); o[M, :3] = np.asarray(Image.fromarray(rgb.clip(0, 255).astype(np.uint8)[M][None]).quantize(n, Image.MEDIANCUT, kmeans=3, dither=0).convert('RGB'))[0]; o[M, 3] = 255; o[ring] = (*ink, 255); return Image.fromarray(o)
if __name__ == '__main__':
    s = .142; at = 606 - 56 / s, 287 - 7 / s; hd = shrink(124, 128, s, *at, 56); lo = shrink(62, 64, s / 2, *at, 24)
    with open(sys.argv[1], 'wb') as f:
        for im in (lo, hd): b = io.BytesIO(); im.save(b, 'PNG'); f.write(b.getvalue())
    if len(sys.argv) > 2: hd.resize((620, 640), 0).save(sys.argv[2])
