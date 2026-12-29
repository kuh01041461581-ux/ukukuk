"""비서·등장인물 초상(f0~f15, 7 마룡이 제외): 지피티가 시장과 같은 그림체로 뽑은 네 장(assets/gpt/people/people_[abcd].png, 한 장에 네 명)을 게임 초상으로 바꾼다.
그림 한 장은 280 x 280 칸의 도트를 1254 화소로 키운 것이다. 칸의 자리를 찾아 칸마다 가운데 색 하나만 읽으므로 줄이면서 뭉개지지 않고, 그 도트가 게임의 2배 층 화소와 1:1 로 맞는다.
python3 -I tools/people_sheet.py [미리보기.png]   프롬프트는 tools/people_prompts.py. PEOPLE=0 이면 예전 시트(portrait_sheet.py) 그대로 둔다."""
import io, os, sys, struct
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mayor_sheet as MS
SRC = MS.root + '/assets/gpt/people'; SHEETS = {'a': (0, 1, 2, 3), 'b': (4, 5, 6, 10), 'c': (8, 9, 11, 12), 'd': (13, 14, 15, 100)}
KIM = int(os.environ.get('KIM', '0'))        # 김비서 그림: 0 첫째(a 장), 100 둘째(d 장)
SHIFT = {15: -3}                             # 초상별 좌우 옮김(2배 화소, 음수 = 왼쪽). 기본은 오른쪽 어깨 끝을 초상 칸 오른쪽 끝에 맞춘다
LIFT = {15: 3}                               # 초상별 위로 올림(2배 화소). 야심만은 게임이 선글라스(fa0)를 칸 안 (40..94, 34..56)에 얹으므로 눈을 그 자리에 맞춘다
NCOL = 160
GRID = {'a': (280, .56, 1.12), 'b': (282, .56, 1.67), 'c': (281, 0., -1.12), 'd': (282, .56, -.56)}     # grid() 가 찾은 (칸 수, 시작 x, 시작 y). 그림을 새로 뽑으면 지운다
BLUE = {5: .5}                               # 배경의 파랑으로 보는 정도(배경 = 1). 마한이는 머리가 푸른 검정이라 높게 잡는다
def grid(a, N0=280):
    """도트 한 칸의 자리: 칸 안쪽 색이 가장 고른 (칸 수, 시작 자리)"""
    H, W = a.shape[:2]; best = None; f = a.astype(np.float32)
    def err(N, px, py):
        P = W / N; x = (np.arange(W) + .5 - px) / P; y = (np.arange(H) + .5 - py) / P; ix = np.floor(x).astype(int); iy = np.floor(y).astype(int); kx = (np.abs(x - ix - .5) < .28) & (ix >= 0) & (ix < N - 1); ky = (np.abs(y - iy - .5) < .28) & (iy >= 0) & (iy < N - 1); s = f[ky][:, kx]
        I = (iy[ky][:, None] * N + ix[kx][None]).ravel(); n = np.maximum(np.bincount(I, minlength=N * N), 1); v = 0
        for c in range(3): q = s[..., c].ravel(); v += ((q - (np.bincount(I, q, N * N) / n)[I]) ** 2).mean()
        return v
    for N in range(N0 - 2, N0 + 3):
        P = W / N
        for px in np.arange(-P / 2, P / 2, P / 8):
            for py in np.arange(-P / 2, P / 2, P / 8):
                e = err(N, px, py)
                if best is None or e < best[0]: best = (e, N, px, py)
    return best
def native(path):
    """그림 → 도트(칸마다 가운데 화소들의 중앙값)"""
    a = np.asarray(Image.open(path).convert('RGB')); N, px, py = GRID.get(path[-5]) or grid(a)[1:]; P = a.shape[1] / N; o = np.zeros((N, N, 3), np.uint8); H, W = a.shape[:2]
    for j in range(N):
        y0, y1 = max(0, int(round(py + (j + .25) * P))), min(H, max(int(round(py + (j + .75) * P)), int(round(py + (j + .25) * P)) + 1))
        for i in range(N):
            x0, x1 = max(0, int(round(px + (i + .25) * P))), min(W, max(int(round(px + (i + .75) * P)), int(round(px + (i + .25) * P)) + 1)); q = a[y0:y1, x0:x1].reshape(-1, 3)
            o[j, i] = np.median(q, 0) if len(q) else a[min(y0, H - 1), min(x0, W - 1)]
    return o
def unblue(f, m, bg, k):
    """머리카락 끝·빗살 사이에 남은 배경의 파랑. 많이 파란 점은 비우고 조금 섞인 점은 둘레 색으로. 옷(턱 아래)과 얼굴 안쪽(파란 눈)은 건드리지 않는다"""
    ys = np.nonzero(m.any(1))[0]; yy, xx = np.mgrid[:m.shape[0], :m.shape[1]]; yy = yy - ys[0]; z = f[..., 2] - (f[..., 0] + f[..., 1]) / 2; t = z / (bg[2] - (bg[0] + bg[1]) / 2); th = BLUE.get(k, .27); comb = (k == 13) & (xx < 42) & (yy > 55) & (yy < 90)
    zone = m & (ndi.distance_transform_edt(m) <= 7) & ((yy < 84) | ((k == 13) & (xx > 88) & (yy < 97)) | (k in (3, 4, 9, 12))); b = zone & (t > np.where(comb, .16, th)) & (f[..., 2] > f[..., 1] + 14)
    if not b.any(): return m
    near = ndi.distance_transform_edt(~m | b, return_distances=False, return_indices=True); lb, n = ndi.label(b, np.ones((3, 3))); size = ndi.sum(b, lb, range(1, n + 1)); edge = ndi.binary_dilation(~m, np.ones((3, 3)))
    for i in range(1, n + 1):
        q = lb == i; clear = q & (t > np.where(comb, .3, .55)) if size[i - 1] > 1 or (q & edge).any() else q & False; m = m & ~clear; r = q & ~clear; f[r] = f[tuple(near)][r]
    return m
def cut(c, k=None):
    """한 칸(140 x 140 도트) → 배경을 뺀 사람. 머리카락·빗살 사이로 보이는 배경도 뺀다. 테두리에 섞인 파랑은 안쪽 색으로 바꾼다"""
    f = c.astype(float); bg = np.median(np.concatenate([f[:3].reshape(-1, 3), f[:, :3].reshape(-1, 3), f[:, -3:].reshape(-1, 3)]), 0); d = np.abs(f - bg).max(-1); m = d > 34
    lb, n = ndi.label(m, np.ones((3, 3))); z = ndi.sum(m, lb, range(1, n + 1)); m = lb == 1 + int(np.argmax(z)); hole = ndi.binary_fill_holes(m) & ~m; lb, n = ndi.label(hole)
    for i in range(1, n + 1):
        q = lb == i
        if np.abs(np.median(f[q], 0) - bg).max() > 16 or q.sum() < 2: m |= q
    for _ in range(2):                                                                                    # 배경의 파랑이 섞인 가장자리 점
        out = ndi.binary_dilation(~m, np.ones((3, 3))) & m; core = m & ~out; near = ndi.distance_transform_edt(~core, return_distances=False, return_indices=True); g = f[tuple(near)]; v = bg - g; t = ((f - g) * v).sum(-1) / np.maximum((v * v).sum(-1), 1); off = np.abs(f - (g + t[..., None] * v)).max(-1)
        mix = out & (t > .12) & (off < 30); f[mix & (t < .55)] = g[mix & (t < .55)]; m &= ~(mix & (t >= .55))
    m = unblue(f, m, bg, k); lb, n = ndi.label(m, np.ones((3, 3))); z = ndi.sum(m, lb, range(1, n + 1)); m = np.isin(lb, 1 + np.nonzero(z > .004 * z.max())[0]); ys, xs = np.nonzero(m); return np.dstack([f.round().astype(np.uint8), m * np.uint8(255)])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def dots(a, ncol=NCOL):
    m = a[..., 3] > 0; o = a.copy(); o[m, :3] = MS.quant_free(a[m][:, :3], ncol); o[~m] = 0; return o
def head(a):
    """머리(머리카락 포함)의 가운데 x: 위쪽 절반에서 가장 넓은 덩어리의 가운데"""
    m = a[:62, :, 3] > 0; r = [np.nonzero(q)[0] for q in m if q.any()]; return float(np.median([(q[0] + q[-1]) / 2 for q in r[14:]]))
def people():
    o = {}
    for s, ids in SHEETS.items():
        g = native(f'{SRC}/people_{s}.png'); h = g.shape[0] // 2
        for i, k in enumerate(ids): o[k] = dots(cut(g[i // 2 * h:(i // 2 + 1) * h, i % 2 * h:(i % 2 + 1) * h], k))
    return o
def place(a, k):
    """초상 칸(원본의 두 배 크기) 왼쪽 위에서 본 (x, y, 그림). 아래 끝을 칸 아래에 맞추고 정수리가 칸 위로 나가면 아래를 자른다"""
    w, h = MS.orig(f'f{k}').size; W, H = w * 2, h * 2; a = a[:min(len(a), H - 1 + LIFT.get(k, 0))]; return W - a.shape[1] + SHIFT.get(k, 0), H - len(a), a
def tables():
    """비서 창(nx.d 0x341+비서, 왼쪽 자리)과 스카우트 창(lx.d 0xa1d+6*(비서+1), 여섯 칸 가운데 셋째·넷째 = 왼쪽·위 자리)이 새 얼굴의 가운데를 보여 주게 고친다. lx.d 는 계절 그림 도구(city_season)가 먼저 쓴 것을 이어서 고친다"""
    f = f'{MS.mod}/lx.d'; L = bytearray(open(f if os.path.exists(f) else MS.src + '/lx.d', 'rb').read()); N = bytearray(open(MS.src + '/nx.d', 'rb').read()); got = {}
    for k in range(7):
        b = open(f'{MS.mod}/f{k}.d', 'rb').read(); i = b.find(b'BIGH')
        if i < 0: continue
        x, y = struct.unpack('>hh', b[i + 4:i + 8]); c = x + head(np.asarray(Image.open(io.BytesIO(b[i + 8:])).convert('RGBA'))); e = 2 + 0xa1d + 6 * (k + 1); w = L[e + 4]; W = MS.orig(f'f{k}').width
        L[e + 2] = min(max(0, round((c - w) / 2)), W - w); L[e + 3] = 0; N[2 + 0x341 + k] = min(max(0, round((c - 42) / 2)), W - 42); got[k] = (round(c, 1), L[e + 2], N[2 + 0x341 + k])
    open(f, 'wb').write(L); open(f'{MS.mod}/nx.d', 'wb').write(N); print('창 자리(얼굴 가운데, 스카우트, 비서 창):', got)
def main(out=None):
    if os.environ.get('PEOPLE', '1') == '0' or not os.path.exists(SRC + '/people_a.png'): print('새 비서 그림 없음 — 예전 초상 그대로'); return
    P = people(); info = {}
    for k in range(16):
        if k == 7: continue
        x, y, a = place(P[KIM if k == 0 else k], k); b = io.BytesIO(); Image.fromarray(a, 'RGBA').save(b, 'PNG', optimize=True); open(f'{MS.mod}/f{k}.d', 'wb').write(MS.first_png(f'{MS.src}/f{k}.d') + b'BIGH' + struct.pack('>hh', x, y) + b.getvalue()); info[k] = (x, y, a.shape[1], a.shape[0], round(x + head(a), 1))
    print('초상 15명:', info)
    if out:
        W = Image.new('RGB', (8 * 150, 2 * 150), (120, 170, 250))
        for k in range(16):
            a = P.get(k, P[100]); im = Image.fromarray(a, 'RGBA'); W.paste(im, (k % 8 * 150 + (150 - im.width) // 2, k // 8 * 150 + 148 - im.height), im)
        W.resize((W.width * 2, W.height * 2), 0).save(out)
if __name__ == '__main__': tables() if sys.argv[1:] == ['tables'] else main(*sys.argv[1:2])
