"""여자 시장 머리: 얼굴과 머리카락이 한 장인 시트(work/gpt/fem_faces.png, 110칸씩 표정 9장)를 가발 없이 그대로 쓴다.
시트가 오른쪽·아래에서 반듯하게 잘려 있어 머리끝을 늘여 둥글게 말고 어깨에 얹는다. 머리 폭 78(HD 화소), 턱 y=56 은 상체 두 벌(드레스 body_c, 정장)에 맞춘 값.
heads(M) → {표정 번호: 작업판 RGBA}, neck(M, P, suit) → 상체 작업판에 목과 턱 밑 그늘을 채운다."""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
ORDER = (3, 4, 5, 9, 10, 11, 12, 13, 14); K = 4; PX, PB = 12, 18; WID, TALL, CX, CHIN = 78, 1.06, 41, 56; DARK = (44, 26, 28)
def full(M, a):
    b = np.asarray(Image.fromarray(a, 'RGBA').resize((84 * K, 86 * K), Image.LANCZOS)).astype(float); yy, xx = np.mgrid[0:(86 + PB) * K, 0:(84 + PX) * K] / K; o = np.zeros(yy.shape + (4,))
    t = np.clip((yy - 26) / 64, 0, 1); bul = 7.5 * np.clip(np.sin(np.pi * t ** 1.25), 0, 1) ** .8; sx = np.where(xx < 68, xx, 68 + (xx - 68) * 16 / (16 + bul))                 # 오른쪽 옆머리
    d = np.where(xx < 27, 11 * np.sin(np.pi * np.clip((xx + 3) / 33, 0, 1)) ** .7, 0) + np.where(xx > 60, 10 * np.sin(np.pi * np.clip((xx - 57) / 36, 0, 1)) ** .7, 0); sy = np.where((yy < 66) | (d <= 0), yy, 66 + (yy - 66) * 20 / (20 + np.maximum(d, 1e-6)))      # 머리끝을 아래로
    near = ndi.distance_transform_edt(b[..., 3] <= 200, return_distances=False, return_indices=True); c3 = b[..., :3][tuple(near)]
    for c in range(3): o[..., c] = ndi.map_coordinates(c3[..., c], [sy * K, sx * K], order=1, mode='nearest')
    o[..., 3] = ndi.map_coordinates(b[..., 3], [sy * K, sx * K], order=1, cval=0)
    jaw = ((xx - 47) / 27) ** 2 + ((yy - 56) / 26.5) ** 2 <= 1; low = (yy > 66) & ~jaw & (xx > 24) & (xx < 66) & (M.is_skin(o) | (o[..., :3].sum(-1) > 330)); o[low, 3] = 0      # 턱 밖의 살(목)은 상체 것을 쓴다
    o[(yy > 66) & ~jaw & (np.abs(xx - 46) < 15), 3] = 0
    bad = jaw & (yy > 68) & (xx > 57) & ((o[..., 3] < 200) | ~M.is_skin(o)); ok = jaw & M.is_skin(o) & (o[..., 3] > 200); nr = ndi.distance_transform_edt(~ok, return_distances=False, return_indices=True); o[bad, :3] = o[..., :3][tuple(nr)][bad]; o[bad, 3] = 255      # 턱 선에 낀 머리카락 조각은 살색으로
    for c, r, by in ((16., 14.5, 95.), (77., 15.5, 94.5)): t = (xx - c) / r; o[~jaw & (yy > 76) & (np.abs(xx - c) < r + 3) & (yy > by - 13 * np.clip(np.abs(t), 0, 1.3) ** 2.4), 3] = 0
    g = (o[..., 3] < 128) & ~jaw & (((xx - 47) / 36.) ** 2 + ((yy - 52) / 37.) ** 2 < 1) & (yy > 52) & ~((yy > 66) & (np.abs(xx - 46) < 15)); o[g] = DARK + (255,)      # 턱과 머리카락 사이는 뒷머리
    return np.clip(o, 0, 255).astype(np.uint8)
def heads(M):
    fs = np.asarray(Image.open(M.gp + '/fem_faces.png').convert('RGBA')); s = WID / 84; w, h = round((84 + PX) * s), round((86 + PB) * s * TALL); x = M.OX + CX - round(47 * s); y = M.OY + CHIN - round(82.5 * s * TALL); res = {}; F = []
    for n, i in enumerate(ORDER):
        rgb, m = M.shrink(full(M, fs[:86, n * 110:n * 110 + 84]), w, h); near = ndi.distance_transform_edt(~m, return_distances=False, return_indices=True); f = rgb[tuple(near)]
        f = np.clip(f + (f - np.stack([ndi.gaussian_filter(f[..., c], 1.) for c in range(3)], -1)) * .7, 0, 255); F.append((i, f, m))
    for i, f, m in F: o = np.zeros((M.CH, M.CW, 4)); q = np.zeros((h, w, 4)); q[m, :3] = M.quant_free(f[m], 56); q[m, 3] = 255; o[y:y + h, x:x + w] = q; res[i] = o
    return res
def neck(M, P, suit):
    yy, xx = np.mgrid[0:M.CH, 0:M.CW]; Y = yy - M.OY; nx = M.OX + (39 if suit else 41); X = xx - nx; al = P[..., 3] > 0
    if suit:                                                                               # 정장 목의 진한 주황 → 얼굴과 같은 살색 단계
        sk = al & M.is_skin(P) & (P[..., 1] > P[..., 2] + 18) & (np.abs(X) < 24); t = np.clip((P[..., :3] @ np.array([.3, .59, .11]) - 135) / 90, 0, 1); R = np.array([(214, 150, 114), (242, 190, 148), (255, 219, 178)], float)
        for c in range(3): P[..., c] = np.where(sk, np.interp(t, [0, .5, 1], R[:, c]), P[..., c])
        b = ~al & (X > 8) & (X < 28) & (Y > CHIN - 14) & (Y < CHIN + 12); P[b] = DARK + (255,)                # 목 오른쪽 뒤로 보이는 뒷머리
    n = (np.abs(X) < 17) & (Y > CHIN - 16) & (Y < CHIN + (12 if suit else 5)) & (~al); P[n] = (242, 190, 148, 255)
    sk = (P[..., 3] > 0) & M.is_skin(P) & (np.abs(X) < 17) & (Y > CHIN - 18)
    e = Y - (CHIN + 3 - (X - 2) ** 2 / 26.); P[sk & (e < 0), :3] = (224, 162, 124); P[sk & (e >= 0) & (e < 2), :3] = (236, 180, 140); return P        # 턱 선을 따라 둥근 두 단 그늘
