"""시청 말풍선(OK:ENTER)과 이동 차량에 나오는 작은 시장 얼굴(13.m)을 새 시장 얼굴로 바꾼다. bust_apply.py 가 만든 흉상을 그대로 줄이므로 대화 창의 시장과 같은 사람, 같은 옷이다.
13.m 은 85x68 시트. 얼굴 네 칸은 y=40: 여자(웃음 0,40,20,26 / 평소 20,40,20,28), 남자(웃음 40,40,18,26 / 평소 60,40,18,28). 게임은 남자 시장 둘에게 같은 남자 칸을 쓴다.
평소 칸이 두 줄 길다(차 안에서 머리가 위아래로 까딱이는 그림이라 위쪽을 맞추고 아래만 더 보인다). 화살표·자동차·글자는 원본 그대로 둔다. 1배 PNG 뒤에 2배 PNG 를 붙이면 GfxLib 이 또렷하게 그린다."""
import io, os
import numpy as np
from PIL import Image
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CELL = {'f': (0, 20, 20), 'm0': (40, 60, 18)}      # 웃음 칸 x, 평소 칸 x, 폭
def head(a):
    """머리(머리카락 포함)의 좌우 끝과 꼭대기. 어깨가 섞이지 않게 위쪽 60줄만 본다"""
    m = a[..., 3] > 0; top = int(m.any(1).nonzero()[0][0]); c = m[top:top + 60].any(0).nonzero()[0]; return int(c[0]), int(c[-1]) + 1, top
def shrink(a, box, w, h, ncol, sharp):
    """넓이 평균으로 줄이고 살짝 또렷하게 한 뒤 색 수를 줄여 도트처럼. 알파는 있거나 없거나"""
    f = a.astype(np.float32); f[..., :3] *= f[..., 3:] / 255; im = [Image.fromarray(f[..., i]).resize((w, h), Image.BOX, box=box) for i in range(4)]; o = np.stack([np.asarray(i) for i in im], -1); k = o[..., 3] >= 128
    c = o[..., :3] / np.maximum(o[..., 3:] / 255, 1e-3)
    if sharp:                                      # 이웃 평균과의 차이를 더한다. 그림 밖 화소는 세지 않는다
        p = np.pad(c * k[..., None], ((1, 1), (1, 1), (0, 0))); q = np.pad(k.astype(float), 1); s = sum(p[1 + dy:h + 1 + dy, 1 + dx:w + 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)); n = sum(q[1 + dy:h + 1 + dy, 1 + dx:w + 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)); c = c + (c - s / np.maximum(n, 1)[..., None]) * sharp
    c = c.clip(0, 255).round().astype(np.uint8); v = c[k]; q = np.asarray(Image.fromarray(v[None]).quantize(ncol, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE).convert('RGB'))[0]; r = np.zeros((h, w, 4), np.uint8); r[k, :3] = q; r[k, 3] = 255; return r
def cell(a, w, k, rows, x0, x1, top):
    """폭 w 칸에 머리가 꽉 차게(양옆 1/2 칸 여유). k 는 배율(1 또는 2), rows 는 원본 줄 수"""
    s = (w - .5) / (x1 - x0); bw = w / s; bh = rows / s; mid = (x0 + x1) / 2; H, W = a.shape[:2]; P = np.zeros((H + 80, W + 80, 4), np.uint8); P[40:40 + H, 40:40 + W] = a; box = (mid - bw / 2 + 40, top + 40 - .25 / s, mid + bw / 2 + 40, top + 40 - .25 / s + bh)
    o = shrink(P, box, w * k, rows * k, 96 if k == 2 else 40, .55 if k == 2 else .35); n = 7 * k // 2; yy, xx = np.mgrid[0:rows * k, 0:w * k]; e = np.minimum(xx, w * k - 1 - xx) + .5          # 양옆에서 잘린 어깨를 둥글게
    cut = (e < n) & (yy >= 20 * k) & (yy < 22.5 * k + n - np.sqrt(np.maximum(n * n - (n - e) ** 2, 0))); hair = o[..., :3].astype(float) @ (.3, .59, .11) < 95; o[cut & ~hair] = 0; return o
def hem(o, k):
    """앱의 드레스: 차 지붕과 말풍선 아래 띠에 옷이 가려 맨 어깨만 남으므로, 어깨를 두른 윗단(구슬 줄 + 분홍 천)을 어깨선까지 올려 그린다. 앞으로 내려온 머리카락은 그대로 앞에 둔다"""
    h, w = o.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]; u = np.abs(xx + .5 - w / 2) / (w / 2); d = np.floor(yy - (25.4 - 2.4 * u ** 1.6) * k).astype(int); on = (o[..., 3] > 0) & (o[..., :3].astype(float) @ (.3, .59, .11) >= 95) & (d >= 0) & (yy >= 22 * k)
    n = k                                          # 구슬 줄의 두께: 1배에서 1줄, 2배에서 2줄
    bead = np.where((xx // k % 2 == 0)[..., None], (226, 238, 250), (222, 60, 128)); cloth = np.where((u > .86)[..., None], (150, 14, 78), np.where((d < n + k)[..., None], (226, 36, 120), (196, 22, 100))); c = np.where((d < n)[..., None], bead, cloth); o = o.copy(); o[on, :3] = c[on]; return o
def png(im): b = io.BytesIO(); im.save(b, 'PNG', optimize=True); return b.getvalue()
def build(faces, dress=False):
    """faces = {'f': (평소 RGBA, 웃음 RGBA), 'm0': (…)} → 13.m 의 바이트. dress 면 여자 옷은 드레스"""
    f = open(root + '/work/st2/13.m', 'rb').read(); src = np.asarray(Image.open(io.BytesIO(f[f.find(b'\x89PNG'):])).convert('RGBA')); out = []
    for k in (1, 2):
        S = src.repeat(k, 0).repeat(k, 1).copy()
        for who, (xo, xc, w) in CELL.items():
            calm, happy = faces[who]; x0, x1, top = head(calm)
            for x, a, rows in ((xo, happy, 26), (xc, calm, 28)): S[40 * k:68 * k, x * k:(x + 20) * k] = 0; c = cell(a, w, k, rows, x0, x1, top); S[40 * k:(40 + rows) * k, x * k:(x + w) * k] = hem(c, k) if dress and who == 'f' else c
        out.append(png(Image.fromarray(S)))
    return b''.join(out)
