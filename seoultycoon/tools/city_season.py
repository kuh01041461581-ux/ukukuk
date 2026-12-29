"""계절 덧그림(봄 55.m · 가을 56.m · 겨울 57.m)과 그 자리 표(lx.d·lxs.d)를 새 도시 배경에 맞춘다.
 표 읽는 법(lxs.d = 2바이트 개수 + 짧은정수 S, lx.d = 2바이트 길이 + 바이트 B). 계절 z(1 봄, 2 가을, 3 겨울):
   n = S[z+2], f = S[z-1], x = S[376+f+i], y = S[376+f+n+i] (도시 전체 1배 좌표, 왼쪽 위), 종류 t = B[1222+B[z+873]+i](봄은 늘 0), 그림 칸 = B[1150+B[z+870]+t*4 ..+3]
 지형이 바뀐 자리의 덧그림은 빼고, city_village.tr 로 심은 새 나무를 더한다. 종류 칸은 가을·겨울 합쳐 260개뿐이라 새 나무 구간(둘 다 종류 3)을 함께 쓴다: [가을 원래][새 나무][겨울 원래]"""
import io, os, struct, sys
import numpy as np
from PIL import Image
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here); sys.path.insert(0, here)
import pixup as PU, harmony as HA
from pixel_hd import H
SRC, MOD = root + '/work/st2', root + '/st2android/mod'
PINK, GOLD, MAPLE = [[H(c) for c in s.split()] for s in ('fffafc ffe0ee ffc0da f89cc0 e07ca4 b45c88', 'fff6a8 fce058 f4bc28 d89418 a87014 784c14', 'ffd898 fca84c f47c28 d05420 9c3818 6c2814')]
RED = [H(c) for c in 'f8b89c ec8468 d05848 a83c34 7c2828 501c24'.split()]                                                                       # 붉은 단풍(원작 것은 분홍 불꽃처럼 보였다)
SNOW, GREEN = [H(c) for c in 'ffffff f0faff d4ecfc a8d0f4 78acE4 5888c8'.split()], [H(c) for c in 'b6e64a 86d42a 5cb81c 3a9620 1f7424 12562a'.split()]
BLOBS = [(0, 0, .72), (-.48, .22, .5), (.48, .26, .5), (-.22, -.46, .5), (.3, -.4, .46), (0, .46, .5)]
def ball(w, h, pal, r=10, snow=False):
    """pixel_hd.tree 와 똑같은 잎덩이를 다른 색으로(2배 도트). snow: 덩이마다 위쪽에 눈이 쌓인다"""
    A = np.zeros((h, w, 4), np.uint8); x0, cy = w // 2, h // 2
    for y in range(h):
        for x in range(w):
            best = None
            for bx, by, br in BLOBS:
                dx, dy = (x - x0) / r - bx, (y - cy) / r - by; d = (dx * dx + dy * dy) ** .5 / br
                if d <= 1: best = ((dx + dy * 1.25) / br + ((x - x0) + (y - cy)) / r * .5, dy / br)
            if best is not None:
                k = max(0, min(5, int((best[0] + 1.75) * 1.62 + (.45 if (x + y) & 1 else 0)))); A[y, x] = ((SNOW[max(0, k - 1)] if best[1] < .18 + .16 * ((x // 2 + y) % 3 - 1) else pal[k]) if snow else pal[k]) + (255,)
    return Image.fromarray(A, 'RGBA')
def calm(im, k=1.):
    """새로 찍은 잎덩이도 배경과 같은 밝기로"""
    a = np.asarray(im).copy(); m = a[..., 3] > 0; a[m, :3] = np.clip(HA.tone(HA.soften(a, .7)[m], HA.CURVE, 1.06) * k, 0, 255); return Image.fromarray(a, 'RGBA')
def two(im2, path):
    b = io.BytesIO(); a = np.asarray(im2); Image.fromarray(a[::2, ::2].copy(), 'RGBA').save(b, format='PNG', optimize=True); c = io.BytesIO(); im2.save(c, format='PNG', optimize=True); open(path, 'wb').write(b.getvalue() + c.getvalue())
def read():
    B = open(SRC + '/lx.d', 'rb').read(); b = open(SRC + '/lxs.d', 'rb').read(); return bytearray(B[2:]), list(struct.unpack(f'>{len(b) // 2}h', b)[1:])
sb = lambda v: v - 256 if v > 127 else v
def season(B, S, z):
    n, f = S[z + 2], S[z - 1]; o, t0 = sb(B[z + 870]), sb(B[z + 873]); out = []
    for i in range(n): t = 0 if z == 1 else B[1222 + t0 + i]; out.append((S[376 + f + i], S[376 + f + n + i], t, tuple(B[1150 + o + t * 4:1154 + o + t * 4])))
    return out
def apply(old, new, trees, lim=.35):
    """old/new: 고치기 전·뒤 2배 그림(h,w,4), trees: 새 나무 (X, Y) 1배"""
    B, S = read(); ch = np.abs(old[..., :3].astype(int) - new[..., :3]).sum(-1) > 24; H2, W2 = ch.shape; up = lambda im: np.asarray(PU.up(im)); kept = {}
    sheets = {z: Image.open(f'{SRC}/{54 + z}.m').convert('RGBA') for z in (1, 2, 3)}
    for z in (1, 2, 3):
        al = np.asarray(sheets[z])[..., 3] > 0; L = []
        for x, y, t, (rx, ry, rw, rh) in season(B, S, z):
            tot = hit = 0
            for v, u in zip(*np.nonzero(al[ry:ry + rh, rx:rx + rw])):
                Y, X = 2 * (y + v), 2 * (x + u)
                if 0 <= Y < H2 and 0 <= X < W2: tot += 1; hit += ch[Y, X]
            if hit <= tot * lim: L.append((x, y, t))
        kept[z] = L
    # 새 나무 가운데 잎이 다른 것에 가리지 않은 것만
    ref = np.asarray(ball(24, 22, GREEN)); m = ref[..., 3] > 0; T = []
    for X, Y in dict.fromkeys(map(tuple, trees)):
        if X < 0 or Y < 0 or 2 * X + 24 > W2 or 2 * Y + 22 > H2: continue
        if (np.abs(new[2 * Y:2 * Y + 22, 2 * X:2 * X + 24, :3].astype(int) - ref[..., :3]).sum(-1)[m] < 12).mean() > .9: T.append((X, Y))
    assert not any(t == 0 for _, _, t in kept[3]), '겨울 종류 0 이 아직 쓰인다'
    W_ = [(x, y, 0 if t == 3 else t) for x, y, t in kept[3]]; A_ = [(x, y - 1 if t == 3 else y, t) for x, y, t in kept[2]]; k = len(T)
    room = 260 - len(A_) - len(W_); T = T[:room]; k = len(T); types = [t for *_, t in A_] + [3] * k + [t for *_, t in W_]; assert len(types) <= 260 and len(A_) < 128
    B[1222:1222 + len(types)] = bytes(types); B[873 + 3] = len(A_); B[873 + 2] = 0
    B[1150 + 4 + 12:1150 + 4 + 16] = bytes((0, 25, 12, 11))                                   # 가을 종류 3: 새 잎덩이(12x11)
    o = 1150 + 20; big = bytes(B[o + 12:o + 16]); B[o:o + 4] = big; B[o + 12:o + 16] = bytes((0, 81, 12, 11))      # 겨울 종류 3 ← 새 나무, 원래 종류 3 은 0 으로
    for z, L in ((1, kept[1] + [(x, y, 0) for x, y in T]), (2, A_ + [(x, y, 3) for x, y in T]), (3, [(x, y, 3) for x, y in T] + W_)):
        S[z - 1] = len(S) - 376; S[z + 2] = len(L); S += [a[0] for a in L] + [a[1] for a in L]
    open(MOD + '/lx.d', 'wb').write(struct.pack('>H', len(B)) + bytes(B)); open(MOD + '/lxs.d', 'wb').write(struct.pack(f'>H{len(S)}h', len(S), *S))
    two(calm(ball(24, 22, PINK), 1.04), MOD + '/55.m')
    a = Image.new('RGBA', (58, 72), (0, 0, 0, 0)); [a.paste(Image.fromarray(up(sheets[2].crop((x, y, x + w, y + h)))), (x * 2, y * 2)) for x, y, w, h in ((0, 0, 21, 16), (10, 16, 12, 9))]; a.paste(calm(ball(20, 18, MAPLE, 8.4)), (0, 32)); a.paste(calm(ball(24, 22, GOLD)), (0, 50)); a.paste(calm(ball(16, 21, RED, 7.6)), (42, 0)); two(a, MOD + '/56.m')
    q = np.asarray(sheets[3]).copy(); q[5:9, 69:72] = 0; w = Image.new('RGBA', (184, 184), (0, 0, 0, 0)); w.paste(Image.fromarray(up(Image.fromarray(q, 'RGBA'))), (0, 0));        # 나무 옆에 따로 떨어진 눈 한 방울은 시청 지붕에 얹혀 보여 지운다
    w.paste(calm(ball(24, 22, GREEN, snow=True), 1.06), (0, 162)); two(w, MOD + '/57.m')
    return {z: (len(kept[z]), k) for z in kept}
