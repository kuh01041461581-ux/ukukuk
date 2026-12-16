"""여자 시장 고정 베이스: 바탕 얼굴 조각(fd1) 자리에 사용자가 준 기본 머리·얼굴 그림(work/gpt/fhead.png: 머리카락·이마·귀·귀걸이·얼굴)을
한 장(BIGH)으로 그리고, 머리 조각(fh1)은 그리지 않는다(SKIP). 표정 조각(ff)은 그 위에 얹히며 가장자리가 흐려져 베이스 얼굴과 이어진다.
베이스는 표정 조각의 눈 높이·얼굴 중심·얼굴 폭에 맞춰 크기와 위치를 정한다.  → st2android/mod/fd1.d, fh1.d"""
import os, io
import numpy as np
from PIL import Image, ImageFilter, ImageDraw
from scipy import ndimage as ndi
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); mod = root + '/st2android/mod'; gp = root + '/work/gpt/fhead.png'
if not os.path.exists(gp): print('fhead.png 없음 — 건너뜀'); raise SystemExit(0)
FEM = (3, 4, 5, 9, 10, 11, 12, 13, 14); FF_DX, FF_DY = 18, 0                # 표정 조각은 바탕 얼굴보다 HD 18칸 오른쪽에 그려진다
def hd_of(n):
    raw = open(f'{mod}/{n}.d', 'rb').read(); e1 = raw.find(b'IEND') + 8; e2 = raw.find(b'IEND', e1) + 8
    return np.asarray(Image.open(io.BytesIO(raw[e1:e2])).convert('RGBA')).astype(int)
def skin(a): return (a[..., 3] > 200) & (a[..., 0] > 170) & (a[..., 1] > 110) & (a[..., 0] > a[..., 2] + 35)
def eyes(a, sk):                                                               # 눈 줄: 얼굴 위 20~50% 띠에서 가장 어두운 줄
    ys = np.where(sk.any(1))[0]; y0, y1 = ys.min(), ys.max(); lum = a[..., :3].mean(2); best = None
    for y in range(int(y0 + (y1 - y0) * 0.2), int(y0 + (y1 - y0) * 0.5)):
        xs = np.where(sk[y] | (lum[y] < 90) & (a[y, :, 3] > 200))[0]
        if len(xs) == 0: continue
        v = (lum[y, xs.min():xs.max() + 1] < 90).sum()
        if best is None or v > best[0]: best = (v, y)
    return best[1]
def eye_pts(a, sk, ey):                                                        # 눈 줄 ±3 안에서 왼/오른쪽 어두운 화소 무게중심
    lum = a[..., :3].mean(2); xs = np.where(sk.any(0))[0]; cx = (xs.min() + xs.max()) / 2; out = []
    for lo, hi in ((xs.min(), cx), (cx, xs.max() + 1)):
        sub = (lum[ey - 3:ey + 4, int(lo):int(hi)] < 95) & (a[ey - 3:ey + 4, int(lo):int(hi), 3] > 200); yy, xx = np.nonzero(sub)
        out.append((lo + xx.mean(), ey - 3 + yy.mean()) if len(xx) else (lo + (hi - lo) / 2, ey))
    return out
# 표정 조각들(HD)의 평균 눈 높이·얼굴 중심·얼굴 폭
E_y, C_x, F_w, EL, ER = [], [], [], [], []
for i in FEM:
    a = hd_of(f'ff{i}'); sk = skin(a); E_y.append(eyes(a, sk)); ey = E_y[-1]; xs = np.where(sk[ey + 4])[0]; C_x.append((xs.min() + xs.max()) / 2); F_w.append(xs.max() - xs.min() + 1); l, r = eye_pts(a, sk, ey); EL.append(l); ER.append(r)
ey_ff, cx_ff, fw_ff = np.median(E_y), np.median(C_x), np.median(F_w); el = np.median(EL, axis=0); er = np.median(ER, axis=0)
# 기본 머리 그림: 배경 제거 → 같은 기준으로 눈 높이·얼굴 중심·폭 측정 → 크기 맞춤
im = Image.open(gp).convert('RGB'); a = np.asarray(im).astype(int)
# 베이스 얼굴의 눈·눈썹·코·입을 지우고 매끈한 살색으로 메운다(표정 조각 가장자리 흐림 밑으로 베이스 이목구비가 비치지 않게)
_H, _W = a.shape[:2]; _yy, _xx = np.mgrid[0:_H, 0:_W]; _reg = (((_xx - 825) / 320.0) ** 2 + ((_yy - 560) / 420.0) ** 2) < 1.0
_sk0 = (a[..., 0] > 190) & (a[..., 1] > 130) & (a[..., 2] > 80) & (a[..., 0] > a[..., 2] + 40)
_lab, _n = ndi.label(ndi.binary_closing(_sk0, iterations=3)); _face = _lab == 1 + int(np.argmax(ndi.sum(_sk0, _lab, range(1, _n + 1))))
_reg = _reg & ndi.binary_dilation(ndi.binary_fill_holes(ndi.binary_closing(_face, iterations=25)), iterations=3)   # 얼굴 살색 덩어리 안쪽만(머리카락·귀는 손대지 않음)
_lum = a.mean(2); _good = _reg & _sk0 & (_lum > 178) & ~((a[..., 0] - a[..., 1] > 90))
_w = ndi.gaussian_filter(_good.astype(float), 40); _fill = np.dstack([ndi.gaussian_filter(np.where(_good, a[..., c], 0).astype(float), 40) for c in range(3)]) / np.maximum(_w, 1e-3)[..., None]
_brow = (_yy > 250) & (_yy < 370) & (_xx > 470) & (_xx < 1180) & ~ndi.binary_dilation(~ndi.binary_fill_holes(ndi.binary_closing(_face, iterations=25)), iterations=2)   # 눈썹 띠는 얼굴 안쪽이면 전부 메운다(머리카락 경계 제외)
_reg = _reg | _brow
_soft = ndi.gaussian_filter(_reg.astype(float), 6)[..., None]; a = (a * (1 - _soft) + _fill * _soft).astype(int); im = Image.fromarray(a.astype(np.uint8))
bg = np.median(a[:6, :6].reshape(-1, 3), axis=0)
m = ndi.binary_closing(np.abs(a - bg).sum(2) > 60, iterations=2); lab, n = ndi.label(m); m = ndi.binary_fill_holes(lab == 1 + int(np.argmax(ndi.sum(m, lab, range(1, n + 1)))))
W0, H0 = im.size; mk = Image.new('L', (W0, H0), 255); d = ImageDraw.Draw(mk); R = 230; xl, xr = 236, 1232          # 원본 머리 꼭대기가 잘려 있어 윗 모서리를 둥글게
d.rectangle([xl, 0, xl + R, R], fill=0); d.ellipse([xl, 0, xl + 2 * R, 2 * R], fill=255); d.rectangle([xr - R, 0, xr, R], fill=0); d.ellipse([xr - 2 * R, 0, xr, 2 * R], fill=255)
d.rectangle([0, 0, xl - 1, R], fill=0); d.rectangle([xr + 1, 0, W0, R], fill=0)
al = (m * 255).astype(np.uint8) & np.asarray(mk)
PADT = int(os.environ.get('CROWN', '150'))                                             # 원본 그림은 정수리가 잘려 있다: 위에 둥근 정수리 머리를 덧붙인다(맨 위 머리 띠를 반사해 결을 이음)
if PADT:
    al = (m * 255).astype(np.uint8)                                                  # 정수리를 붙이면 모서리 깎기는 필요 없다
    cxm = (xl + xr) / 2.0; HW = (xr - xl) / 2.0 - 4; S = int(os.environ.get('CROWN_SRC', '60'))
    # 정수리: 원래 그림 맨 위 머리 띠(S줄, 실제 머리결)를 위로 길게 늘여 PADT+S 줄로 — 합성 무늬 대신 진짜 머리결이 위로 이어진다
    _top = Image.fromarray(a[1:S + 1].astype(np.uint8)).resize((W0, PADT + S), Image.BICUBIC); _top = np.asarray(_top).astype(float)
    _u = (np.arange(PADT + S) / float(PADT + S))[:, None, None]; _top = np.clip(_top * (0.80 + 0.20 * _u), 0, 255)
    if os.environ.get('CROWN_MODE', 'stretch') == 'paint':                            # 늘리지 않고 여자 머리 모양으로 그린다: 가르마에서 퍼져 내려오는 머리결 + 둥근 윤기 띠 + 가장자리 그늘
        Hh = PADT + S; yy, xx = np.mgrid[0:Hh, 0:W0].astype(float)
        hp = a[:S + 120][(m[:S + 120]) & (a[:S + 120].mean(2) < 150)].astype(float); lum = hp.mean(1)
        DK = hp[lum <= np.percentile(lum, 15)].mean(0); MD = hp[(lum > np.percentile(lum, 40)) & (lum < np.percentile(lum, 60))].mean(0); LT = hp[lum >= np.percentile(lum, 92)].mean(0)
        CYp = 300 + PADT; TOPp = PADT - 98 - int(os.environ.get('HAIR_TH', '50')); RYp = CYp - max(0, TOPp)
        px = cxm + float(os.environ.get('PART_X', '-0.2')) * HW; py = max(0, TOPp) + 0.10 * RYp
        th = np.arctan2(yy - py, xx - px); rng = np.random.RandomState(3)
        nz = ndi.gaussian_filter(rng.randn(Hh, W0), 18) * 30.0
        st = np.sin(th * 46 + nz) * 0.6 + np.sin(th * 97 + nz * 1.7) * 0.4                       # 굵은 결 + 가는 결
        e = np.sqrt(((xx - cxm) / HW) ** 2 + ((yy - CYp) / RYp) ** 2)
        sheen = np.exp(-((e - 0.80) / 0.06) ** 2) * np.clip(1.2 - (xx - cxm + 0.3 * HW) / (1.6 * HW), 0, 1)   # 왼쪽 위에서 빛
        edge = np.clip((e - 0.90) / 0.10, 0, 1)
        k = np.clip(0.5 + 0.5 * st, 0, 1)[..., None]
        col = MD * (1 - k) + DK * k * 0.95 + MD * k * 0.05
        col = col + (LT - col) * (sheen[..., None] * (0.55 + 0.45 * (1 - k)))
        col = col * (1 - 0.35 * edge[..., None])
        # 원래 머리카락 결을 가져와 입힌다: 원래 윗머리 띠를 가르마 중심 방사 방향으로 펴서(각도→가로, 가장자리까지 거리→세로) 그 세부 명암만 더한다
        _src = a[1:S + 1].astype(float).mean(2); _det = _src - ndi.gaussian_filter(_src, 6)
        _t0, _t1 = np.percentile(th[e < 1], 2), np.percentile(th[e < 1], 98)
        _sx = np.clip((th - _t0) / max(1e-3, _t1 - _t0), 0, 1) * (xr - xl) + xl; _sy = np.clip((1.0 - e) / 0.35, 0, 1) * (S - 1)
        _dw = ndi.map_coordinates(_det, [_sy, _sx], order=1)
        col = col + _dw[..., None] * float(os.environ.get('CROWN_DETAIL', '0.9'))
        # 이마: 원래 그림 맨 윗줄에서 이마 살색이 끝나지 않고 위로 이어진다 → 이마를 둥근 헤어라인(아치)까지 위로 이어 그리고, 그 바깥만 머리카락
        _r = a[S + 1].astype(float); _sk = (m[S + 1]) & (_r[:, 0] > 190) & (_r[:, 0] > _r[:, 2] + 40) & (_r.mean(1) > 150)
        _xs = np.where(_sk)[0]
        if len(_xs) > 10:
            L0, R0 = _xs.min(), _xs.max(); c0 = (L0 + R0) / 2.0; hw0 = (R0 - L0) / 2.0; HL = hw0 * float(os.environ.get('HAIRLINE_H', '0.42'))
            dyv = Hh - yy; inside = (dyv < HL) & (np.abs(xx - c0) < hw0 * np.sqrt(np.clip(1 - (dyv / HL) ** 2, 0, 1)))
            fore = a[S + 2:S + 14].astype(float).mean(0)                                                    # 열별 이마 색(바로 아래 원래 이마)
            _skc = np.broadcast_to(fore[None], col.shape).copy()
            dist = ndi.distance_transform_edt(inside); shade_ = np.clip(1.0 - dist / 10.0, 0, 1)[..., None]   # 헤어라인 가까이는 살짝 어둡게(머리 그림자)
            _skc = _skc * (1 - 0.18 * shade_)
            soft = ndi.gaussian_filter(inside.astype(float), 1.5)[..., None]
            col = col * (1 - soft) + _skc * soft
        _top = np.clip(col, 0, 255)   # 위로 갈수록 살짝 어둡게(둥근 입체감)
    if os.environ.get('CROWN_MODE', 'stretch') == 'paint' and int(os.environ.get('HL_D', '40')) > 0:   # 헤어라인을 아치로: 가운데는 그대로, 관자놀이 쪽으로 갈수록 머리카락이 이마를 덮어 내려온다(위 머리를 거울로 이어 결 유지)
        _ao = a.copy(); D = float(os.environ.get('HL_D', '40'))
        _sk0 = (_ao[..., 0] > 190) & (_ao[..., 0] > _ao[..., 2] + 40) & (_ao.mean(2) > 150) & m
        _cols = np.where(_sk0[:200].any(0))[0]
        if len(_cols) > 20:
            _fr = np.array([np.argmax(_sk0[:200, x]) if _sk0[:200, x].any() else 10 ** 6 for x in range(W0)])
            c0 = (_cols.min() + _cols.max()) / 2.0; hw0 = (_cols.max() - _cols.min()) / 2.0; y0 = int(np.median(_fr[int(c0 - hw0 * 0.3):int(c0 + hw0 * 0.3)]))
            _rx = np.where(_sk0[y0 + 15])[0]; _rx = _rx[np.abs(_rx - c0) < hw0]
            if len(_rx) > 10: c0 = (_rx.min() + _rx.max()) / 2.0; hw0 = (_rx.max() - _rx.min()) / 2.0 + 6
            for x in range(int(c0 - hw0), int(c0 + hw0) + 1):
                yh = int(y0 + D * ((x - c0) / hw0) ** 2)
                for y in range(y0 - 1, min(yh, a.shape[0] - 1)):
                    ys = 2 * (y0 - 2) - y
                    if ys >= 0: a[y, x] = _ao[ys, x]
                for k_ in range(1, 7):                                                     # 새 헤어라인 아래 이마에 옅은 머리 그림자
                    yy_ = yh + k_ - 1
                    if 0 <= yy_ < a.shape[0] and _sk0[yy_, x]: a[yy_, x] = (a[yy_, x] * (0.86 + 0.14 * k_ / 6.0)).astype(int)
    a = np.concatenate([_top.astype(int), a[S + 1:]], axis=0); al = np.concatenate([np.full((PADT + S, W0), 255, np.uint8), al[S + 1:]], axis=0)
    _B = int(os.environ.get('CROWN_BLEND', '20')); _y0, _y1 = PADT + S - _B, PADT + S + _B; _seg = a[_y0:_y1].astype(float); _bl = ndi.gaussian_filter(_seg, (8, 0, 0))
    _w = np.exp(-((np.arange(_y1 - _y0) - _B) / (_B * 0.45)) ** 2)[:, None, None]; a[_y0:_y1] = (_seg * (1 - _w) + _bl * _w).astype(int)
    PADT = PADT - 1                                                                    # 맨 윗줄 하나를 버렸으므로 좌표 보정
    # 머리 윤곽(인체 비율): 눈(원본 y=431)은 두개골 꼭대기와 턱(960) 사이 한가운데 → 두개골 꼭대기 = 431-(960-431) = -98.
    # 머리카락 두께(머리 높이의 약 5%)를 더한 곳이 머리 윗선. 윤곽은 눈썹 높이(300)를 중심으로 한 타원(가로 반지름 = 머리 폭 절반)으로 둥글게.
    CY = 300 + PADT; TOP = PADT + (-98 - int(os.environ.get('HAIR_TH', '50')))          # 패드를 붙인 좌표계
    RY = float(CY - max(0, TOP))
    for y in range(0, CY):
        if y < TOP: al[y, :] = 0; continue
        d = (CY - y) / RY; hw = HW * np.sqrt(max(0.0, 1 - d * d)); x0, x1 = int(cxm - hw), int(cxm + hw)
        al[y, :max(0, x0)] = 0; al[y, min(W0, x1):] = 0
if PADT and os.environ.get('SIL', '') == 'orig':                                       # 게임 원래 여자 시장 머리(fd1+ff3+fh1) 실루엣을 눈·턱 기준으로 맞춰 머리 윤곽과 헤어라인(아치)을 그대로 따른다
    _o = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'orighead.npy')).astype(float)
    _op = (_o[..., 3] > 0).astype(float); _osk = ((_o[..., 3] > 0) & (_o[..., 0] > 180) & (_o[..., 0] > _o[..., 2] + 40)).astype(float)
    OE, OC, OX = 28.5, 47.0, 46.0; sc = (960 - 431) / (OC - OE) * float(os.environ.get('SIL_SCALE', '1.0'))
    yy_, xx_ = np.mgrid[0:a.shape[0], 0:W0].astype(float); oy = (yy_ - PADT - 431) / sc + OE; ox = (xx_ - cxm) / sc + OX
    _sil = ndi.map_coordinates(ndi.gaussian_filter(_op, 0.6), [oy, ox], order=1) > 0.5
    _hsk = ndi.map_coordinates(ndi.gaussian_filter(_osk, 0.6), [oy, ox], order=1) > 0.5
    LIM = PADT + 300                                                                  # 눈썹 위쪽만 원래 실루엣을 따른다(옆머리·귀·턱은 새 그림 그대로)
    up = yy_ < LIM
    _ours = (al > 100) & (yy_ >= PADT)                                                  # 원래 그림에 있는 머리는 지우지 않는다(옆머리가 잘려 보이던 원인) → 실루엣과 합치고 둥글게 다듬는다
    _u = _sil | _ours; _u = ndi.binary_closing(_u, iterations=10); _u = ndi.binary_fill_holes(_u)
    _u = ndi.gaussian_filter(_u.astype(float), 6) > 0.5
    _cv = np.zeros_like(_u)                                                            # 정수리 윗부분은 줄마다 좌우 끝을 둥근 곡선으로(원래 도트의 계단·평평한 윗면 제거)
    _rows = np.where(_u.any(1))[0]
    if len(_rows):
        t0 = _rows.min(); ys_ = np.arange(t0, min(PADT + int(os.environ.get('DOME_TO', '260')), _u.shape[0]))
        Ls = np.array([np.where(_u[y])[0].min() for y in ys_]); Rs = np.array([np.where(_u[y])[0].max() for y in ys_])
        Hc = float(len(ys_)); cxr = (Ls[-1] + Rs[-1]) / 2.0; hwr = (Rs[-1] - Ls[-1]) / 2.0
        for i, y in enumerate(ys_):
            d = (Hc - i) / Hc; hw = hwr * max(0.0, 1 - d ** float(os.environ.get('DOME_P', '1.7'))) ** 0.5; _cv[y, int(cxr - hw):int(cxr + hw) + 1] = True
        _u[t0:t0 + len(ys_)] = _cv[t0:t0 + len(ys_)]
    _sil = _u
    al = np.where(up & ~_sil, 0, al).astype(np.uint8)
    _ours_skin = (a[..., 0] > 170) & (a[..., 0] > a[..., 2] + 35) & (a.mean(2) > 140)
    need_hair = up & _sil & ~_hsk & (_ours_skin | (al == 0))
    need_hair |= up & _sil & (yy_ < PADT)                                             # 정수리 패드 영역은 전부 머리
    al = np.where(up & _sil, 255, al).astype(np.uint8)
    # 머리 질감: 가르마에서 퍼지는 결 + 원래 머리 결 세부 + 윤기(위의 정수리 그림과 같은 방식)
    hp = a[PADT:PADT + 200][(a[PADT:PADT + 200].mean(2) < 150) & (al[PADT:PADT + 200] > 0)].astype(float); lum = hp.mean(1)
    DK = hp[lum <= np.percentile(lum, 15)].mean(0); MD = hp[(lum > np.percentile(lum, 40)) & (lum < np.percentile(lum, 60))].mean(0); LT = hp[lum >= np.percentile(lum, 92)].mean(0)
    _ys = np.where(_sil.any(1))[0]; topy = _ys.min() if len(_ys) else 0
    px = cxm + float(os.environ.get('PART_X', '-0.25')) * HW; py = topy + 0.12 * (LIM - topy)
    th = np.arctan2(yy_ - py, xx_ - px); rng = np.random.RandomState(3); nz = ndi.gaussian_filter(rng.randn(*th.shape), 18) * 30.0
    st = np.sin(th * 46 + nz) * 0.6 + np.sin(th * 97 + nz * 1.7) * 0.4; k = np.clip(0.5 + 0.5 * st, 0, 1)[..., None]
    dist_in = ndi.distance_transform_edt(_sil); dmax = max(1.0, np.percentile(dist_in[_sil], 95))
    e = 1.0 - np.clip(dist_in / dmax, 0, 1)
    sheen = np.exp(-((e - 0.55) / 0.12) ** 2) * np.clip(1.2 - (xx_ - cxm + 0.3 * HW) / (1.6 * HW), 0, 1)
    col = MD * (1 - k) + DK * k * 0.95 + MD * k * 0.05; col = col + (LT - col) * (sheen[..., None] * (0.55 + 0.45 * (1 - k))); col = col * (1 - 0.35 * np.clip((e - 0.85) / 0.15, 0, 1)[..., None])
    hl = ndi.distance_transform_edt(~need_hair) ; soft = np.clip(hl / 3.0, 0, 1)[..., None]           # 헤어라인 가장자리는 살짝 섞어 계단 줄임
    a = np.where(need_hair[..., None], (col * soft + a * (1 - soft)), a).astype(int)
    _fh = ndi.binary_dilation(need_hair, iterations=8) & ~need_hair & _ours_skin & up        # 헤어라인 아래 이마에 옅은 그림자
    a = np.where(_fh[..., None], (a * 0.9).astype(int), a)
rgba = Image.fromarray(np.dstack([a.astype(np.uint8), al]), 'RGBA'); BB = rgba.getbbox(); rgba = rgba.crop(BB); BB = (BB[0], BB[1] - PADT, BB[2], BB[3] - PADT)
b = np.asarray(rgba).astype(int); skb = skin(b); ey_b = eyes(b, skb); xs = np.where(skb[ey_b + int(rgba.height * 0.04)])[0]
cx_b = (xs.min() + xs.max()) / 2; fw_b = xs.max() - xs.min() + 1
# 크기: 표정 조각의 눈~턱 길이(HD) = 베이스 그림의 눈(431)~턱(960) 길이. 위치: 두 눈 가운데(825,431)를 표정 조각의 두 눈 가운데에 맞춘다(원본 좌표, 이목구비를 지우기 전 측정)
CUT = int(os.environ.get('FF_CUT', '0')); ch_ff = np.median([np.where(skin(hd_of(f'ff{i}')).any(1))[0].max() for i in FEM]) - 2 * CUT;   # 아래 CUT 줄을 잘라 낸 턱 끝에 베이스 턱을 붙인다
f = (ch_ff - ey_ff) / (960 - 431) * float(os.environ.get('BASE_SCALE', '1.0'))
cx_ff = (el[0] + er[0]) / 2; ey_ff = (el[1] + er[1]) / 2; cx_b = 825 - BB[0]; ey_b = 431 - BB[1]
big = rgba.resize((max(1, round(rgba.width * f)), max(1, round(rgba.height * f))), Image.LANCZOS)
WX = float(os.environ.get('HAIR_WX', '1.0')); PADX = int(np.ceil(big.width * (WX - 1) / 2)) + 1
G = np.asarray(big).astype(float); gh, gw = G.shape[:2]; out = np.zeros((gh, gw + 2 * PADX, 4)); ccx = cx_b * f
eyb = ey_b * f; mob = (775 - BB[1]) * f                                               # 눈 높이까지는 WX, 입 높이에서 1.0
for y in range(gh):
    t = 1.0 if y <= eyb else max(0.0, 1.0 - (y - eyb) / max(1.0, mob - eyb)); sx = 1.0 + (WX - 1.0) * t
    xs = (np.arange(gw + 2 * PADX) - PADX - ccx) / sx + ccx; x0 = np.floor(xs).astype(int); fr = xs - x0
    ok = (x0 >= 0) & (x0 + 1 < gw)
    for c in range(4): out[y, ok, c] = G[y, x0[ok], c] * (1 - fr[ok]) + G[y, x0[ok] + 1, c] * fr[ok]
CUTB = int(os.environ.get('BASE_CHIN_CUT', '0')) * 2; chb = int(round((960 - BB[1]) * f))
if CUTB: out = np.concatenate([out[:chb - CUTB], out[chb:]], axis=0)                 # 베이스 얼굴 턱 바로 위 CUTB 줄 삭제 → 턱이 1줄 올라간다
_rgb = out[..., :3]; _l = _rgb.mean(2); _med = np.dstack([ndi.median_filter(_rgb[..., c], size=7) for c in range(3)]); _ml = _med.mean(2)
_sk = (out[..., 3] > 200) & (_med[..., 0] > 190) & (_med[..., 0] > _med[..., 2] + 40); _spot = _sk & ((_l < _ml - 18) | ((_rgb[..., 0] - _rgb[..., 2] < 70) & (_rgb[..., 0] > 140)))      # 회색 띤 화소(귀 안쪽 선 등)도 살색으로
out[..., :3] = np.where(_spot[..., None], _med, _rgb)                                  # 얼굴 살색 안의 작은 어두운 점(지우고 남은 눈썹 끝 등) 제거
SPREAD = float(os.environ.get('HAIR_SPREAD', '0'))                                 # 머리카락만 좌우로 벌린다: 얼굴 가운데(반폭 HW0)는 그대로, 그 바깥은 SPREAD 칸 바깥으로 — 모든 줄에 같은 매끈한 변환(줄무늬 없음)
if SPREAD:
    oh, ow = out.shape[:2]; P = int(np.ceil(SPREAD)) + 1; Wn = ow + 2 * P; o2 = np.zeros((oh, Wn, 4)); c0 = ccx + PADX + P
    HW0 = fw_ff * 0.70; RAMP = 3.0
    _fs = (out[..., 3] > 200) & (((out[..., 0] > 185) & (out[..., 1] > 120) & (out[..., 0] > out[..., 2] + 40)) | ((out[..., 2] > out[..., 0] + 30) & (out[..., 2] > 140)))   # 얼굴·귀 살색 + 귀걸이(밝은 푸른색)
    _cols = np.where(_fs[int(oh * 0.2):int(oh * 0.85)].sum(0) > 2)[0]; Lb, Rb = _cols.min() + P - 4, _cols.max() + P + 4             # 이 둘레 바깥만 머리카락
    X = np.arange(Wn).astype(float); d = np.where(X < c0, (c0 - X) - (c0 - Lb), (X - c0) - (Rb - c0)); t = np.clip((d + 1.0) / RAMP, 0, 1); t = t * t * (3 - 2 * t)
    src = X - P - np.sign(X - c0) * SPREAD * t; x0 = np.floor(src).astype(int); fr = src - x0; ok = (x0 >= 0) & (x0 + 1 < ow)
    for c in range(4): o2[:, ok, c] = out[:, x0[ok], c] * (1 - fr[ok]) + out[:, x0[ok] + 1, c] * fr[ok]
    out = o2; PADX += P
NECKW = float(os.environ.get('NECK_W', '1.5'))                                     # 목을 굵게: 턱 아래 줄의 목(살색) 폭을 목 중심에서 NECKW 배로(옆 머리카락 위를 덮는다)
_fsk = (out[..., 3] > 200) & (out[..., 0] > 200) & (out[..., 1] > 150) & (out[..., 0] > out[..., 2] + 40); FACE_SKIN = np.median(out[_fsk][:, :3], axis=0) if _fsk.any() else np.array([245., 200., 160.])
if NECKW > 1.0:
    oh = out.shape[0]; chy = int(round((960 - BB[1]) * f)) - 2
    for y in range(chy + 3, oh):
        r = out[y]; skr = (r[:, 3] > 120) & (r[:, 0] > 120) & (r[:, 0] > r[:, 1]) & (r[:, 1] > r[:, 2]) & (r[:, 0] > r[:, 2] + 30) & (r[:, :3].mean(1) > 110); xs_ = np.where(skr)[0]
        if len(xs_) < 3: continue
        # 목 중심 근처의 연속 구간만(어깨 쪽 살 제외)
        cxn = int(round(ccx + PADX)); seg = xs_[np.abs(xs_ - cxn) < out.shape[1] * 0.25]
        if len(seg) < 3: continue
        L, R = seg.min(), seg.max(); half = (R - L) / 2.0; cm = (L + R) / 2.0; t = min(1.0, (y - chy - 2) / 5.0)
        nh = half * (1 + (NECKW - 1) * t); xs2 = np.arange(int(np.floor(cm - nh)), int(np.ceil(cm + nh)) + 1)
        xs2 = xs2[(xs2 >= 0) & (xs2 < out.shape[1])]; src = cm + (xs2 - cm) / (nh / max(half, 0.5)); s0 = np.clip(np.round(src).astype(int), L, R)
        hair_r = (r[xs2, 3] > 120) & (r[xs2, :3].mean(1) < 110) & ~((xs2 >= L) & (xs2 <= R))   # 원래 머리카락 화소는 덮지 않는다(머리 끝과 목이 계단처럼 어긋나던 문제)
        xs2 = xs2[~hair_r]; s0 = s0[~hair_r]
        newr = r.copy(); newr[xs2] = r[s0]
        newr[xs2, :3] = newr[xs2, :3] * 0.78 + FACE_SKIN * 0.22 * (0.92 + 0.08 * t)             # 턱 밑 그늘을 얼굴 살색 쪽으로 밝혀 상체 살색과 이어지게
        out[y] = newr
if os.environ.get('NECK_CUT', '0') == '1':                                           # 목은 상체 그림 것을 쓴다: 턱 아래 살색은 3줄에 걸쳐 투명하게(머리카락은 유지)
    _chy = int(round((960 - BB[1]) * f)); _oh = out.shape[0]
    for _y in range(max(0, _chy - 1), _oh):
        _r = out[_y]; _sk = (_r[:, 3] > 60) & (_r[:, 0] > 120) & (_r[:, 0] > _r[:, 2] + 30) & (_r[:, :3].mean(1) > 105)
        _a = max(0.0, 1.0 - (_y - _chy + 2) / 3.0); out[_y, _sk, 3] = out[_y, _sk, 3] * _a
BOT = int(os.environ.get('BASE_BOTTOM_CUT', '1')) * 2
if BOT: out = out[:-BOT]                                                              # 베이스 그림 맨 아래 1줄(저해상도) 잘라 냄 — 목 끝의 경계 줄
EXT = int(os.environ.get('NECK_EXT', '8'))                                         # 목을 아래로 EXT 줄 늘려 상체 윗부분(어두운 목 그늘·머리끝)을 덮는다, 마지막 5줄만 서서히 투명
_last = out[-1].copy(); _sk1 = (_last[:, 3] > 120) & (_last[:, 0] > 120) & (_last[:, 0] > _last[:, 2] + 30) & (_last[:, :3].mean(1) > 110)
_wk = _sk1.astype(float); _den = ndi.uniform_filter1d(_wk, 7) + 1e-6
for _c in range(3): _last[:, _c] = np.where(_sk1, ndi.uniform_filter1d(_last[:, _c] * _wk, 7) / _den, _last[:, _c])   # 살색 화소끼리만 가로로 부드럽게(배경 회색이 섞이지 않게)
_last[_sk1, 3] = 255
_ext = np.zeros((EXT, out.shape[1], 4))
for _i in range(EXT):
    _fl = _i // 2 + max(0, _i - EXT // 2)                                              # 아래쪽 절반은 어깨 쪽으로 더 빨리 벌어진다(목→어깨 곡선)
    _mk = ndi.binary_dilation(_sk1, iterations=_fl) if _fl >= 1 else _sk1          # 아래로 갈수록 어깨 쪽으로 조금씩 넓어지는 목(직사각형 방지)
    _xs0 = np.where(_sk1)[0]; _row = _last.copy()
    if len(_xs0):
        for _x in np.where(_mk & ~_sk1)[0]: _row[_x] = _last[_xs0.min()] if _x < _xs0.min() else _last[_xs0.max()]
        _cx = (_xs0.min() + _xs0.max()) / 2.0; _hw = max(1.0, (_xs0.max() - _xs0.min()) / 2.0 + _i // 2)
        _row[:, :3] = _row[:, :3] * (1.0 - (0.38 if os.environ.get('NECK_STYLE') == 'C' else 0.18) * np.clip(np.abs(np.arange(out.shape[1]) - _cx) / _hw, 0, 1) ** 2)[:, None]
        if os.environ.get('NECK_STYLE') == 'B' and EXT - 7 <= _i <= EXT - 5: _row[:, :3] = _row[:, :3] * (0.86 + 0.14 * np.clip(np.abs(np.arange(out.shape[1]) - _cx) / (_hw * 0.9), 0, 1))[:, None]   # 쇄골 위 옅은 그늘선   # 목 양옆 그늘(둥근 입체감)
    _ext[_i] = np.where(_mk[:, None], _row, 0); _a = 1.0 if _i < EXT - 7 else (EXT - _i) / 8.0; _ext[_i, :, 3] *= _a; _dm = ndi.distance_transform_edt(np.pad(_mk, 1))[1:-1]; _ext[_i, :, 3] *= np.clip(_dm / 5.0, 0, 1)   # 목 양옆 가장자리도 4화소에 걸쳐 부드럽게   # 목은 불투명하게 이어지고 마지막 4줄만 상체로 서서히
    _xs = np.where(_sk1)[0]
    if len(_xs): _sd = np.minimum(np.arange(out.shape[1]) - _xs.min(), _xs.max() - np.arange(out.shape[1])); _ext[_i, :, 3] *= np.clip((_sd + 1) / 3.0, 0, 1)   # 목 양옆도 부드럽게
_H0 = out.shape[0]; _NXS = np.where(_sk1)[0]
out = np.concatenate([out, _ext], axis=0)
big = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA')
bx = round(FF_DX + cx_ff - ccx - PADX); by = round(FF_DY + ey_ff - ey_b * f)
buf = io.BytesIO(); big.save(buf, format='PNG', optimize=True)
p = f'{mod}/fd1.d'; raw = open(p, 'rb').read(); j = raw.find(b'BIGH'); raw = raw[:j] if j > 0 else raw
if raw.endswith(b'SKIP'): raw = raw[:-4]
open(p, 'wb').write(raw + b'BIGH' + int(bx).to_bytes(2, 'big', signed=True) + int(by).to_bytes(2, 'big', signed=True) + buf.getvalue())
p = f'{mod}/fh1.d'; raw = open(p, 'rb').read()
if not raw.endswith(b'SKIP'): open(p, 'wb').write(raw + b'SKIP')
# 표정 조각을 베이스에 맞춘다: (1) 살색 톤을 아래 베이스의 같은 자리 색으로 저주파 보정(이마·볼 톤 연결) (2) 바깥 윤곽에서 안쪽으로 거리 기반 알파 흐림(얼굴 라인 이음새 제거)
B = np.asarray(big).astype(float); BW, BH = big.size; CUT = int(os.environ.get('FF_CUT', '1'))
def fit_ff(name):
    p = f'{mod}/{name}.d'; raw = open(p, 'rb').read(); e1 = raw.find(b'IEND') + 8; e2 = raw.find(b'IEND', e1) + 8
    lo = np.asarray(Image.open(io.BytesIO(raw[:e1])).convert('RGBA')).astype(float); hd = np.asarray(Image.open(io.BytesIO(raw[e1:e2])).convert('RGBA')).astype(float)
    def fit(a, k):
        a = a.copy(); a[a.shape[0] - CUT * (2 // k):, :, 3] = 0                       # 표정 조각 맨 아래 CUT 줄(저해상도 기준) 제거 — 턱이 베이스 턱선에 맞도록
        _t = 6 // k; _dk = (a[:_t, :, :3].mean(2) < 90) | (a[:_t, :, 2] > a[:_t, :, 0] - 5); _t2 = 12 // k; a[:_t2, :, 3] = np.where(a[:_t2, :, 2] > a[:_t2, :, 0] - 5, 0, a[:_t2, :, 3]); a[:_t, :, 3] = np.where(_dk, 0, a[:_t, :, 3])        # 이마 맨 위 모서리의 어두운 점(머리카락 찌꺼기) 제거
        h, w = a.shape[:2]; under = np.zeros((h, w, 4))
        for y in range(h):                                                   # 이 조각 화소 아래에 깔리는 베이스 색 (표정 조각 위치 = 베이스 기준 FF_DX,FF_DY 에서 bx,by 를 뺀 자리)
            for x in range(w):
                X = int((x * 2 // k + 0.5) if False else (x * (2 // k) + FF_DX - bx)); Y = int(y * (2 // k) + FF_DY - by)
                if 0 <= X < BW and 0 <= Y < BH: under[y, x] = B[Y, X]
        sk = (a[..., 3] > 200) & (a[..., 0] > 150) & (a[..., 0] > a[..., 2] + 30) & (a[..., :3].mean(2) > 120)
        ub = (under[..., 3] > 200) & (under[..., 0] > 150) & (under[..., 0] > under[..., 2] + 30)
        both = sk & ub; sig = 6.0 / k
        if both.sum() > 10:
            wgt = ndi.gaussian_filter(both.astype(float), sig) + 1e-3
            diff = np.dstack([ndi.gaussian_filter(np.where(both, under[..., c] - a[..., c], 0), sig) for c in range(3)]) / wgt[..., None]
            diff = np.clip(diff, -60, 60); a = a.copy(); edge_w = np.clip(1.0 - ndi.distance_transform_edt(np.pad(a[..., 3] > 30, 1))[1:-1, 1:-1] / (14.0 / k), 0, 1)[..., None]   # 가장자리로 갈수록 베이스 색에 완전히 맞춘다
            a[..., :3] = np.clip(a[..., :3] + diff * sk[..., None] * (0.75 + 0.25 * edge_w), 0, 255)
        _d0 = ndi.distance_transform_edt(np.pad(a[..., 3] > 30, 1))[1:-1, 1:-1]; _lum = a[..., :3].mean(2); _med = np.median(_lum[sk]) if sk.any() else 200
        _cont = (_d0 < 15.0 / k) & ((_lum < _med * 0.9) | (a[..., 0] - a[..., 2] < 70)) & ub & (a[..., 3] > 30)            # 표정 조각 바깥 윤곽선(어두운 얼굴선)이 베이스 살색 위에 남으면 베이스 색으로 바꾼다
        _ebw = np.clip(1.0 - (np.abs(np.arange(a.shape[0])[:, None] - (ey_ff - 3.0) * k / 2.0) - 7.0 * k / 2.0) / (3.0 * k / 2.0), 0, 1);   # 눈썹(눈 위 6화소)까지 보호 띠를 넓힌다
        _ebw = np.broadcast_to(_ebw, _cont.shape)   # 눈 줄 보호 가중치(위아래로 서서히)
        _eyeband = _ebw > 0.5
        _cont = _cont & ~_eyeband
        a[..., :3] = np.where(_cont[..., None], under[..., :3], a[..., :3])
        _gry = (_d0 < 15.0 / k) & (a[..., 0] - a[..., 2] < 70) & (_lum > 100) & ~ub & ~_eyeband; a[..., 3] = np.where(_gry, 0, a[..., 3])   # 베이스 살색 밖의 회색 테두리(시트 배경 번짐)는 지운다
        dist = ndi.distance_transform_edt(np.pad(a[..., 3] > 30, 1))[1:-1, 1:-1]; R = 11.0 / k          # 그림 경계도 바깥으로 본다(맨 끝 열이 안 흐려져 세로선이 남던 문제)                # 바깥 윤곽에서 R 화소 안쪽까지 서서히 불투명
        fade = np.clip(dist / R, 0, 1) ** 1.2
        h_ = a.shape[0]; top = np.clip((np.arange(h_)[:, None] - 1.0 / k) / (12.0 / k), 0, 1) ** 1.5   # 이마 쪽은 더 길게(12화소) 흐려 위 경계 띠를 없앤다
        fade = np.minimum(fade, np.broadcast_to(top, fade.shape)); fade = np.maximum(fade, _ebw * np.clip(_d0 / (3.0 / k), 0, 1))   # 눈썹 줄은 이마 흐림에서 빼서 진하게 남긴다(맨 끝 2~3화소만 흐림)
        ubs = ndi.binary_erosion(ub, iterations=1)                                     # 아래가 머리카락(베이스 살색 아님)인 곳은 흐리지 않는다 — 흐리면 머리카락이 비쳐 턱에 검은 얼룩이 생긴다
        hh, ww = a.shape[:2]; yy, xx = np.mgrid[0:hh, 0:ww].astype(float); eyk = ey_ff * k / 2.0
        top = eyk - 15.0 * k / 2.0; bot = hh - 1.0; cyo = (top + bot) / 2 + (bot - top) * 0.08; ryo = (bot - top) / 2 + (bot - top) * 0.08; rxo = ww / 2.0 + 1.0
        rr = (np.abs((xx - (ww - 1) / 2.0) / rxo) ** 3.5 + np.abs((yy - cyo) / ryo) ** 3.5) ** (1 / 3.5)          # 표정 조각을 사각형이 아닌 타원으로: 눈썹 위부터 턱까지, 바깥 띠는 서서히 투명
        oval = np.clip((1.0 - rr) / 0.16, 0, 1) ** 1.2
        _side = np.clip((np.minimum(xx, ww - 1 - xx) + 0.5) / (3.0 * k / 2.0), 0, 1)          # 좌우 끝 몇 화소는 여전히 흐림
        oval = oval * (1 - _ebw) + np.maximum(oval, _side) * _ebw                                  # 눈 줄은 거의 끝까지 살린다(눈꼬리 화장)
        a[..., 3] = a[..., 3] * np.where(yy < eyk + 2 * k / 2.0, oval, np.maximum(oval, (yy >= eyk).astype(float) * fade))
        inside = ndi.binary_dilation(ub, iterations=1); soft_in = ndi.gaussian_filter(inside.astype(float), 0.8 / k + 0.3)
        a[..., 3] = a[..., 3] * (np.where(ubs, fade, 1.0) * (1 - _ebw) + np.where(ubs, np.maximum(fade, _side), 1.0) * _ebw) * np.clip(soft_in * 1.6 - 0.3, 0, 1)   # 얼굴 라인은 베이스 턱선을 따른다: 베이스 살색 밖(머리카락·배경)으로 나간 표정 조각은 잘라 낸다
        return a
    lo2, hd2 = fit(lo, 1), fit(hd, 2); b1, b2 = io.BytesIO(), io.BytesIO()
    Image.fromarray(lo2.astype(np.uint8), 'RGBA').save(b1, format='PNG'); Image.fromarray(hd2.astype(np.uint8), 'RGBA').save(b2, format='PNG')
    open(p, 'wb').write(b1.getvalue() + b2.getvalue() + raw[e2:])
for i in FEM: fit_ff(f'ff{i}')
print('여자 시장 고정 베이스', big.size, '오프셋', bx, by, '표정 눈높이', ey_ff, '얼굴폭', fw_ff)

# 상체(fb1) 목 중심을 얼굴 중심에 맞춘다: 상체 조각은 화면 x=92(HD 184), 표정 조각은 116(HD 232). 앱(드레스)·PC(양복) 어느 상체든 같은 규칙.
p = f'{mod}/fb1.d'; raw = open(p, 'rb').read(); j = raw.find(b'BIGH')
if j > 0 and os.environ.get('ALIGN_BODY', '0') == 'v':                               # 옷깃 V 꼭짓점(목·가슴 살색이 끝나는 곳)을 얼굴 중심 아래로
    oby = int.from_bytes(raw[j + 6:j + 8], 'big', signed=True); bimg = np.asarray(Image.open(io.BytesIO(raw[j + 8:])).convert('RGBA')).astype(int)
    skv = (bimg[..., 3] > 100) & (bimg[..., 0] > 200) & (bimg[..., 1] > 140) & (bimg[..., 2] < 150) & (bimg[..., 2] > 90)
    rows = [y for y in range(bimg.shape[0]) if skv[y].any()]
    if rows:
        ty = max(rows); tipx = np.where(skv[ty])[0].mean(); face_cx = 232 + cx_ff; nbx = int(round(face_cx - 184 - tipx))
        open(p, 'wb').write(raw[:j + 4] + int(nbx).to_bytes(2, 'big', signed=True) + int(oby).to_bytes(2, 'big', signed=True) + raw[j + 8:]); print('상체 V 맞춤 bx', nbx)
if j > 0 and os.environ.get('ALIGN_BODY', '0') == '1':
    oby = int.from_bytes(raw[j + 6:j + 8], 'big', signed=True); bimg = np.asarray(Image.open(io.BytesIO(raw[j + 8:])).convert('RGBA')).astype(int)
    rows = bimg[4:14]; skn = (rows[..., 3] > 150) & (rows[..., 0] > 150) & (rows[..., 0] > rows[..., 2] + 30) & (rows[..., :3].mean(2) > 120)
    cols = np.where(skn.sum(0) > 3)[0]
    if len(cols):
        mid = bimg.shape[1] / 2.0; cols = cols[np.abs(cols - mid) < bimg.shape[1] * 0.3]
        ncx = (cols.min() + cols.max()) / 2.0 if len(cols) else mid
        face_cx = 232 + cx_ff; nbx = int(round(face_cx - 184 - ncx)) - int(os.environ.get('HEAD_DX', '0'))   # HEAD_DX: 머리를 상체 대비 오른쪽으로(상체를 왼쪽으로) 옮김
        open(p, 'wb').write(raw[:j + 4] + int(nbx).to_bytes(2, 'big', signed=True) + int(oby).to_bytes(2, 'big', signed=True) + raw[j + 8:])
        print('상체 목 중심 맞춤: bx', nbx, '(목 중심', ncx, ')')

_ndx = int(os.environ.get('NECK_DX', '0'))                                          # NECK_DX: 목(머리)을 상체 대비 오른쪽(+)/왼쪽(-)으로 — 상체를 반대로 옮김
if _ndx:
    p = f'{mod}/fb1.d'; raw = open(p, 'rb').read(); j = raw.find(b'BIGH')
    if j > 0:
        _bx = int.from_bytes(raw[j + 4:j + 6], 'big', signed=True) - _ndx
        open(p, 'wb').write(raw[:j + 4] + _bx.to_bytes(2, 'big', signed=True) + raw[j + 6:])

# 상체(fb1) 윗부분을 머리에 맞춘다: (1) 예전 쪽진 머리용으로 칠해 둔 위쪽 머리카락 쐐기는 지운다(새 단발과 겹쳐 검은 조각처럼 보임)
# (2) 상체 목 살색을 머리 쪽 목 색에 맞춰(위에서 아래로 서서히) 목 이음새 색 차이를 없앤다.
p = f'{mod}/fb1.d'; raw = open(p, 'rb').read(); j = raw.find(b'BIGH')
if j > 0 and os.environ.get('BODY_TOPFIX', '1') == '1':
    bimg = np.asarray(Image.open(io.BytesIO(raw[j + 8:])).convert('RGBA')).astype(float)
    hb = bimg.shape[0]; lum = bimg[..., :3].mean(2)
    for y in range(min(12, hb)): bimg[y, (bimg[y, :, 3] > 0) & (lum[y] < 95), 3] = 0
    _op = bimg[..., 3] > 0; _lab, _nn = ndi.label(_op[:22])                        # 윗부분 떠다니는 작은 점(지운 머리카락 찌꺼기) 제거
    if _nn:
        _sz = ndi.sum(_op[:22], _lab, range(1, _nn + 1))
        for _ci, _cs in enumerate(_sz):
            if _cs < 40: bimg[:22][_lab == _ci + 1, 3] = 0
    bsk = (bimg[..., 3] > 100) & (bimg[..., 0] > 170) & (bimg[..., 0] > bimg[..., 2] + 40) & (bimg[..., 1] > 110)
    G0 = np.asarray(big).astype(float); gsk = (G0[..., 3] > 200) & (G0[..., 0] > 170) & (G0[..., 0] > G0[..., 2] + 40)
    neck_col = np.median(G0[-14:][gsk[-14:]][:, :3], axis=0) if gsk[-14:].any() else None
    top_rows = bsk[:16]
    if neck_col is not None and top_rows.any():
        bcol = np.median(bimg[:16][top_rows][:, :3], axis=0); dlt = np.clip(neck_col - bcol, -60, 60)
        for y in range(min(30, hb)):
            w = 1.0 if y < 12 else max(0.0, 1.0 - (y - 12) / 18.0); rowc = bimg[y, bsk[y], :3]
            if len(rowc): rowc = rowc.mean(0) + (rowc - rowc.mean(0)) * (1 - 0.5 * w)   # 목 그늘 대비를 줄여 얼굴처럼 매끈하게
            bimg[y, bsk[y], :3] = np.clip(rowc + dlt * w, 0, 255)
    # 상체 전체 살색을 얼굴 살색에 맞춘다(평균·대비를 얼굴 쪽으로): 목·어깨·가슴이 얼굴과 같은 피부로 보이게
    fsk = (G0[..., 3] > 200) & (G0[..., 0] > 190) & (G0[..., 0] > G0[..., 2] + 40) & (G0[..., :3].mean(2) > 160)
    bsk2 = (bimg[..., 3] > 100) & (bimg[..., 0] > 150) & (bimg[..., 0] > bimg[..., 2] + 35) & (bimg[..., 1] > 95) & (bimg[..., 0] - bimg[..., 1] < 110)
    if fsk.sum() > 50 and bsk2.sum() > 50:
        fm, fs = G0[fsk][:, :3].mean(0), G0[fsk][:, :3].std(0) + 1; bm, bs = bimg[bsk2][:, :3].mean(0), bimg[bsk2][:, :3].std(0) + 1
        tr = (bimg[..., :3] - bm) * np.clip(fs / bs, 0.6, 1.3) + fm
        wgt = float(os.environ.get('SKIN_MATCH', '0.85'))
        bimg[..., :3] = np.where(bsk2[..., None], np.clip(bimg[..., :3] * (1 - wgt) + tr * wgt, 0, 255), bimg[..., :3])
    _ext = int(os.environ.get('BODY_DY', '0'))
    if _ext > 0:                                                                     # 아랫단 14줄을 세로로 살짝 늘려 빈 줄을 채운다(반복·거울은 줄무늬가 생김)
        _n = _ext + 1; _k = 14; _tail = Image.fromarray(bimg[-_k:].astype(np.uint8), 'RGBA').resize((bimg.shape[1], _k + _n), Image.BICUBIC)
        bimg = np.concatenate([bimg[:-_k], np.asarray(_tail).astype(float)], axis=0)          # 상체를 올린 만큼 아랫단을 늘려 화면 아래 빈 줄이 안 생기게
    bb = io.BytesIO(); Image.fromarray(bimg.astype(np.uint8), 'RGBA').save(bb, format='PNG', optimize=True)
    open(p, 'wb').write(raw[:j + 8] + bb.getvalue()); print('상체 윗부분 정리(머리 쐐기 제거·목 색 맞춤)')

# NECK_BLEND: 늘린 목(목 끝 EXT 줄)의 색을 아래로 갈수록 그 자리 상체 살색으로 바꾼다 — 머리 맨 아랫줄 색(턱 그늘·회색 기운)이 세로 줄무늬로 늘어나 얼룩처럼 보이는 것 방지
_nb = float(os.environ.get('NECK_BLEND', '0'))
p = f'{mod}/fb1.d'; raw = open(p, 'rb').read(); j = raw.find(b'BIGH')
if _nb > 0 and j > 0 and EXT > 0:
    obx = int.from_bytes(raw[j + 4:j + 6], 'big', signed=True); oby = int.from_bytes(raw[j + 6:j + 8], 'big', signed=True)
    bimg = np.asarray(Image.open(io.BytesIO(raw[j + 8:])).convert('RGBA')).astype(float)
    sk = (bimg[..., 3] > 200) & (bimg[..., 0] > 150) & (bimg[..., 0] > bimg[..., 2] + 30)
    col = np.zeros_like(bimg[..., :3])
    for c in range(3): col[..., c] = ndi.gaussian_filter(np.where(sk, bimg[..., c], 0), 2) / (ndi.gaussian_filter(sk.astype(float), 2) + 1e-6)
    hp = f'{mod}/fd1.d'; hraw = open(hp, 'rb').read(); hj = hraw.find(b'BIGH')
    H = np.asarray(Image.open(io.BytesIO(hraw[hj + 8:])).convert('RGBA')).astype(float)
    dx = 214 + bx - (184 + obx); dy = 270 + by - (324 + oby); K = int(_nb)                  # 머리 좌표 → 상체 좌표
    for r in range(max(0, _H0 - K), H.shape[0]):
        t = np.clip((r - (_H0 - K) + 1) / (H.shape[0] - (_H0 - K)), 0, 1) ** 0.7; Y = r + dy
        if not (0 <= Y < bimg.shape[0]): continue
        for x in range(H.shape[1]):
            X = x + dx
            if H[r, x, 3] > 0 and 0 <= X < bimg.shape[1] and sk[Y, X] and H[r, x, 0] > 120 and H[r, x, 0] > H[r, x, 2] + 25: H[r, x, :3] = H[r, x, :3] * (1 - t) + col[Y, X] * t
    hb = io.BytesIO(); Image.fromarray(np.clip(H, 0, 255).astype(np.uint8), 'RGBA').save(hb, format='PNG', optimize=True)
    open(hp, 'wb').write(hraw[:hj + 8] + hb.getvalue()); print('목 끝 색을 상체 살색으로 이음', K)
