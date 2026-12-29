"""사건 장면(e#, ex8)과 결말 그림(e_#): 지피티가 지금 시장 얼굴로 뽑은 시트(assets/gpt/scene/scene_*.png)를 게임 크기의 도트로 바꾼다. 프롬프트는 tools/scene_prompts.py. 결말 4·5·9~12 는 코드로 그린 그림(tools/ending_draw.py → assets/pixel/ending)을 넣는다
지피티 그림은 장면마다 도트 크기가 4.0~5.8 화소로 조금씩 달라서 고정 격자로 읽으면 가는 선이 끊긴다 → 그림의 색 경계를 따라 격자선을 놓고(lines) 칸마다 색 하나만 읽는다.
파일 = [1배 PNG]['BIGH' 남자 시장 2배 그림]['BIGK' 1 여자 시장 2배 그림]. 어느 쪽을 그릴지는 GfxLib.mayorNow 가 게임의 시장 번호를 읽어 정한다. 여자 얼굴 덧그림 ef0~ef6 은 안 그린다('SKIP').
python3 -I tools/scene_sheet.py          장면과 결말 그림을 쓴다(원작 그림의 2배 층을 만드는 sprites_hd.py 뒤에)
python3 -I tools/scene_sheet.py photo    과로 결말(e_10)의 영정 사진에 지금 시장의 작은 얼굴을 넣는다(13.m 을 만드는 bust_apply.py 뒤에)
python3 -I tools/scene_sheet.py preview 앞이름"""
import io, os, sys, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mayor_sheet as MS
SRC = MS.root + '/assets/gpt/scene'; _img = {}
def sheet(s):
    if s not in _img: _img[s] = np.asarray(Image.open(f'{SRC}/scene_{s}.png').convert('RGB')).astype(np.float32)
    return _img[s]
def lines(a, n, axis):
    """그림 조각 a 를 axis 방향으로 n 칸으로 나누는 선(n + 1 개). 색이 바뀌는 자리에 선이 놓이도록 고른다(칸 너비는 평균의 0.74~1.28 배)"""
    d = np.minimum(np.abs(np.diff(a, axis=axis)).max(-1), 70).mean(1 - axis); L = a.shape[axis]; e = np.zeros(L + 1); e[1:L] = d; e = e - np.convolve(e, np.ones(11) / 11, 'same'); e /= e.std() + 1e-6; P = L / n
    lo, hi = max(2, int(np.floor(P * .74))), int(np.ceil(P * 1.28)); D = np.full((n + 1, L + 1), -1e18); B = np.zeros((n + 1, L + 1), int); D[0, 0] = 0
    for i in range(1, n + 1):
        c = int(round(i * P)); x = np.arange(max(0, c - 7), min(L, c + 7) + 1); best = np.full(len(x), -1e18); arg = np.zeros(len(x), int)
        for w in range(lo, hi + 1):
            p = x - w; ok = p >= 0; v = np.where(ok, D[i - 1, np.maximum(p, 0)] - .55 * (w - P) ** 2, -1e18); t = v > best; best[t] = v[t]; arg[t] = p[t]
        D[i, x] = best + e[x]; B[i, x] = arg
    r = [L]
    for i in range(n, 0, -1): r.append(B[i, r[-1]])
    return r[::-1]
def dots(a, w, h):
    """그림 조각 → w x h 도트. 칸마다 가장자리(번진 화소)를 뺀 안쪽 화소들의 가운데 값"""
    X, Y = lines(a, w, 1), lines(a, h, 0); o = np.zeros((h, w, 3), np.float32); cut = lambda p, q: (p + 1, q - 1) if q - p >= 4 else (p, q) if q - p < 3 else (p + 1, q)
    for j in range(h):
        y0, y1 = cut(Y[j], Y[j + 1]); row = a[y0:y1]
        for i in range(w): x0, x1 = cut(X[i], X[i + 1]); o[j, i] = np.median(row[:, x0:x1].reshape(-1, 3), 0)
    return o.round().astype(np.uint8)
EDGE = {'more': (0, 383, 767, 1151, 1536)}                                  # 띠의 경계(나머지 시트는 384 화소씩)
def strip(s, i, x, w=196, h=86, px=None):
    """시트 s 의 i 번째 띠에서 왼쪽 x 화소부터 w x h 도트. px 는 너비(화소): 안 주면 가로세로 비율을 지킨다"""
    e = EDGE.get(s, (0, 384, 768, 1152, 1536)); y0, y1 = e[i] + 1, e[i + 1] - 1; W = px or int(round((y1 - y0) * w / h)); return dots(sheet(s)[y0:y1, x:x + W], w, h)
def cellpic(row, col, y, w=112, h=90, ph=None):
    """결말 시트(end)의 한 칸(512 화소 정사각)에서 y 화소부터"""
    x0, y0 = col * 512 + 2, row * 512 + 2; W = 508; H = ph or int(round(W * h / w)); return dots(sheet('end')[y0 + y:y0 + y + H, x0:x0 + W], w, h)
def carve(a, n, keep):
    """가로줄 n 개를 눈에 안 띄게 뺀다(색이 고른 곳을 지나는 줄). keep = 손대지 않을 (위, 아래) 범위들"""
    for _ in range(n):
        f = a.astype(float); g = np.zeros(a.shape[:2]); g[1:-1] = np.abs(f[2:] - f[:-2]).sum(-1); g[1:] += np.abs(f[1:] - f[:-1]).sum(-1) * .5; g[0] = g[-1] = 1e5
        for t, b, l, r in keep: g[t:b, l:r] += 1e5
        c = g.copy(); H, W = g.shape; B = np.zeros((H, W), int)
        for x in range(1, W):
            q = np.stack([np.r_[1e9, c[:-1, x - 1]] + 25, c[:, x - 1], np.r_[c[1:, x - 1], 1e9] + 25]); k = q.argmin(0); B[:, x] = k - 1; c[:, x] += q.min(0)
        y = int(c[:, -1].argmin()); m = np.ones((H, W), bool)
        for x in range(W - 1, -1, -1): m[y, x] = False; y = y + B[y, x] if x else y
        a = np.stack([a[m[:, x], x] for x in range(W)], 1)
    return a
FONT = ImageFont.truetype(MS.root + '/android/assets/galmuri11.ttf', 11); BOLD = MS.root + '/android/assets/pretendard.ttf'
def word(t):
    """갈무리 글꼴의 글자 도트(참/거짓)"""
    im = Image.new('1', (len(t) * 14 + 8, 18)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((2, 2), t, font=FONT, fill=1); m = np.asarray(im); ys, xs = np.nonzero(m); return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def bold(t, size, gap=0):
    """현수막의 굵은 글자: 프리텐다드를 도트 한 칸 크기로 (참/거짓). 획이 도트 두 칸이라 그림의 도트 크기와 맞는다"""
    f = ImageFont.truetype(BOLD, size * 4); f.set_variation_by_axes([700]) if hasattr(f, 'get_variation_axes') and var(f) else None; im = Image.new('L', (len(t) * (size + gap + 2) * 4 + 40, size * 7), 0); d = ImageDraw.Draw(im); x = 12
    for c in t: d.text((x, size), c, font=f, fill=255); x += int(d.textlength(c, font=f)) + gap * 4
    a = np.asarray(im).astype(float); h, w = a.shape[0] // 4, a.shape[1] // 4; m = a[:h * 4, :w * 4].reshape(h, 4, w, 4).mean((1, 3)) > 118; ys, xs = np.nonzero(m); return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def var(f):
    try: return bool(f.get_variation_axes())
    except Exception: return False
def write(a, m, cx, cy, ink, on=None, edge=None):
    """글자를 (cx, cy) 가운데에. on = 글자를 얹어도 되는 자리(간판 바탕색)만"""
    h, w = m.shape; y, x = int(round(cy - h / 2)), int(round(cx - w / 2)); M = np.zeros((a.shape[0] + 80, a.shape[1] + 80), bool); M[40 + y:40 + y + h, 40 + x:40 + x + w] = m; M = M[40:40 + a.shape[0], 40:40 + a.shape[1]]; ok = on(a.astype(int)) if on else np.ones(a.shape[:2], bool)
    if edge is not None: E = np.zeros_like(M); E[1:, 1:] = M[:-1, :-1]; a[E & ok & ~M] = edge
    a[M & ok] = ink; return a
def flag(a, box):
    """태극기: box = (왼쪽, 위, 오른쪽, 아래) 흰 바탕의 자리(27x23 칸 안팎). 괘는 도트 대각선 세 줄(사이 한 칸)로 찍는다. 왼쪽 위부터 건·감 / 리·곤, 태극은 위가 빨강이고 왼쪽 머리가 빨강"""
    l, t, r, b = box; w, h = r - l, b - t; cx, cy = l + (w - 1) / 2, t + (h - 1) / 2; R = 5.2; yy, xx = np.mgrid[t:b, l:r]; u, v = xx - cx, yy - cy; c, q = .832, .555; p, n = u * c + v * q, -u * q + v * c
    a[t:b, l:r] = (248, 248, 250); inn = u * u + v * v <= 29.4; red = n < 0; red |= (p + R / 2) ** 2 + n * n <= (R / 2) ** 2; red &= ~((p - R / 2) ** 2 + n * n <= (R / 2) ** 2); z = a[t:b, l:r]; z[inn & red] = (205, 46, 58); z[inn & ~red] = (24, 80, 160)
    for right, low, bars in ((0, 0, (1, 1, 1)), (1, 0, (0, 1, 0)), (0, 1, (1, 0, 1)), (1, 1, (0, 0, 0))):
        for i, solid in enumerate(bars):                                          # i = 바깥 줄부터. 줄 사이가 두 칸이라야 체크무늬로 뭉치지 않는다
            for g in (0, 1, 2, 3, 4) if solid else (0, 1, 3, 4):
                X, Y = 1 + (0, 1, 3)[i] + g, 1 + (0, 2, 3)[i] + 4 - g; X, Y = (r - 1 - X if right else l + X), (b - 1 - Y if low else t + Y)
                if not inn[Y - t, X - l]: a[Y, X] = (36, 36, 44)
    return a
white = lambda a: a.min(-1) > 196
PLATE = ('.##..#. ..#..#. ...#..# ####.#.', '#..#.#. ..#..## ...#..# .##..#.', '#..#.#. .#.#.#. ..#.#.# #..#.##', '.##..#. #...##. .#...## .....#.', '....... .#..... ......# .###...', '######. .#..... ......# #...#..', '.....#. .#####. ....... .###...')      # 책상 명패의 "익산시장"(일곱 줄 글자)
def deco3(a): ink = (196, 40, 74); write(a, bold('경', 24), 15, 28, ink, white); return write(a, bold('축', 24), 178, 28, ink, white)
def deco5(a): write(a, bold('이웃돕기 성금', 18, 1), 97, 13, (196, 52, 70), lambda c: (c[..., 0] > 225) & (c[..., 2] > 150) & (c[..., 0] - c[..., 2] > 18)); return write(a, word('성금함'), 100, 71, (40, 112, 104), lambda c: c[..., 0] > 225)
def deco6(a):
    """벽의 빈 액자를 화면 안쪽으로 옮기고 태극기를 넣는다(벽은 세로 줄무늬라 아래쪽 벽 색으로 메운다)"""
    x0, x1, y0, y1, d = 169, 212, 3, 43, 15; f = a[y0:y1, x0:x1].copy(); a[y0:y1, x0:x1] = np.median(a[46:54, x0:x1], 0).round(); a[y0:y1, x0 - d:x1 - d] = f; q = a[y0:y1, x0 - d:x1 - d].min(-1) > 218; ys, xs = np.nonzero(q & (np.cumsum(q, 1) > 0)); l, r, t, b = (int(v) for v in (np.percentile(xs, 1), np.percentile(xs, 99), np.percentile(ys, 1), np.percentile(ys, 99)))
    flag(a, (x0 - d + l, y0 + t, x0 - d + r + 1, y0 + b + 1)); m = np.array([[c == '#' for c in r] for r in PLATE]); return write(a, m, 101, 78.5, (250, 214, 132), lambda c: c.max(-1) < 60)[:, :196]
def deco_2(a): return write(a, word('익산시장 재선'), 74, 8, (250, 250, 255), lambda c: (c[..., 2] > 110) & (c[..., 0] < 70), (18, 34, 110))
def deco_8(a, cx=84): return write(a, word('익산치킨'), cx, 17, (255, 232, 150), lambda c: (c[..., 0] > 120) & (c[..., 1] < 70), (96, 14, 24))
SAME = lambda a: a
# 장면: 번호 → (남자 시트, 여자 시트, 띠 번호, 왼쪽 자리, 읽을 폭, 손질)
SCENE = {0: ('ma', 'fa', 0, 62, 196, SAME), 1: ('ma', 'fa', 1, 74, 196, SAME), 3: ('ma', 'fa', 2, 82, 196, deco3), 5: ('mb', None, 3, 70, 196, deco5), 6: ('ma', 'fa', 3, 62, 212, deco6), 7: ('mb', 'fb', 0, 100, 196, SAME), 8: ('mb', 'fb', 1, 100, 196, SAME), 9: None}      # 9(찜질방)는 sauna()
# 찜질방 얼굴의 점: 지피티가 얼굴을 점 격자보다 잘게 그려서 그대로 줄이면 눈과 입이 뭉개진다 → 눈·입만 원본을 보며 직접 찍는다. (시장, 왼쪽, 위, 줄마다 한 점 한 글자)
INK = (dict(K=(30, 20, 22), D=(108, 62, 48), w=(238, 214, 202), v=(224, 166, 140), e=(150, 86, 62), r=(204, 100, 78), R=(228, 124, 98), q=(248, 150, 120), t=(242, 230, 222), u=(214, 190, 182), n=(118, 66, 54), s=(236, 150, 110)),
       dict(K=(44, 20, 20), D=(116, 60, 48), B=(62, 30, 25), b=(118, 62, 42), h=(252, 240, 230), v=(222, 172, 152), s=(244, 178, 142), m=(204, 78, 70), r=(234, 98, 84), R=(246, 120, 102), k=(252, 132, 112), q=(255, 164, 146), c=(214, 138, 108), d=(160, 80, 64)))
FACE = ((0, 88, 24, ('...DKKD..', '.DKwKKeD.')), (0, 102, 23, ('.DKKKKD.', 'DvwKKDs.')), (0, 94, 35, ('..rrrrrrrrnK', 'Knuttttttttn', '..nutttttun.', '..RqqqqRRR..')),
        (1, 88, 28, ('..DKKKKD.', '.KvBhBbsD', '...DbbD..')), (1, 102, 27, ('..DKKKKDD', '.DvBhBbvK', '...DbbD..')), (1, 94, 40, ('...........c', 'cdrrRkRrrrd.', '..rmmmmmmmr.', '..rRqqqqRr..', '...srrrrs...')))
def sauna(dot=5.6, x=178, tops=(2, 545)):
    """찜질방(e9): 시트 sauna(위 = 남자, 아래 = 여자)에서 한 점을 5.6 화소로 읽어 양머리부터 두른 수건까지 담는다"""
    r = [dots(sheet('sauna')[y:int(y + 86 * dot), x:int(x + 196 * dot)], 196, 86) for y in tops]
    for w, x0, y0, rows in FACE:
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != '.': r[w][y0 + j, x0 + i] = INK[w][c]
    t = np.asarray(Image.open(MS.root + '/assets/pixel/ending/e9_f_towel.png').convert('RGBA')); m = t[..., 3] > 127; r[1][m] = t[m, :3]; return r      # 여자 시장의 수건은 ending_draw.towel 이 다시 그린 조각
def scene(k):
    if k == 9: return sauna()
    m, f, i, x, w, fn = SCENE[k]; return [fn(strip(s, i, x, w)) if s else None for s in (m, f)]
def sip():
    """차를 마시는 순간(ex8). 의자 오른쪽(벽·액자·꽃)은 잔을 내린 장면의 도트를 그대로 써서 두 장이 바뀔 때 배경이 흔들리지 않는다"""
    r = [strip('more', 0, 100), strip('fb', 3, 100)]; W = 122
    for a, b in zip(r, scene(8)): a[:, W:] = b[:, W:]
    return r
def ending(k):
    if k == 0: return [cellpic(r, 0, 48) for r in (0, 1)]
    if k == 1: return [carve(cellpic(r, 1, 58, 112, 99, 450), 9, ((0, 50, 0, 112), (77, 99, 34, 62))) for r in (0, 1)]
    if k == 2: return [deco_2(cellpic(r, 2, 16)) for r in (0, 1)]
    i, x = {3: (1, 24), 6: (2, 12), 8: (3, 26)}[k]; r = [strip('more', i, x + d, 112, 90) for d in (0, 512)]; return [deco_8(a) for a in r] if k == 8 else r
def notch(a):
    """사진의 위쪽 두 모서리(원작처럼 흰 점 세 칸씩)"""
    for f in (a, a[:, ::-1]): f[:2, :4] = 255; f[:4, :2] = 255
    return a
def steam(big):
    """찻잔의 김 두 장(9x6 칸): 가는 줄 셋이 번갈아 흔들린다. 아래는 진하고 위로 갈수록 옅다"""
    k = 2 if big else 1; a = np.zeros((6 * k, 18 * k, 4), np.uint8); yy = np.arange(6 * k) / k
    for f in (0, 1):
        for n, x0 in enumerate((1.6, 4.3, 7.0)):
            for j, y in enumerate(yy):
                x = f * 9 + x0 + .95 * np.sin((y / 6 * 2 + n * .37 + f * .5) * np.pi); al = int(70 + 150 * (y + .5) / 6); c = int(np.floor(x * k)); a[j, c] = (250, 248, 255, al)
                if big: a[j, min(c + 1, 35)] = (250, 248, 255, al // 2)
    return a
def png(a, ncol=128):
    """도트 그림 → 색을 줄인 PNG(흩뿌리기 없음). ncol 이 None 이면 색을 그대로 둔다"""
    b = io.BytesIO(); im = Image.fromarray(a)
    if im.mode == 'RGB' and ncol: im = im.quantize(ncol, method=Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE)
    im.save(b, 'PNG', optimize=True); return b.getvalue()
def half(a): h, w = a.shape[:2]; return a.reshape(h // 2, 2, w // 2, 2, 3).astype(float).mean((1, 3)).round().astype(np.uint8)
def save(n, man, woman, first=None, ncol=128):
    """[1배][BIGH 남자][BIGK 1 여자]. 여자 그림이 없으면 둘 다 같은 그림. ncol = 색 수(None = 줄이지 않는다)"""
    m = png(man, ncol); d = (first or png(half(man), 64)) + b'BIGH' + struct.pack('>hh', 0, 0) + m
    if woman is not None: f = png(woman, ncol); d += b'BIGK' + bytes([1]) + struct.pack('>hhi', 0, 0, len(f)) + f
    open(f'{MS.mod}/{n}.d', 'wb').write(d); return len(d)
OWN = ('e_4', 'e_5', 'e_9', 'e_10', 'e_11', 'e_12')
def own(n):
    """코드로 그린 그림(tools/ending_draw.py → assets/pixel/ending) → [남자, 여자]. 시장이 안 나오면 [그림, None]"""
    f = lambda k: notch(np.asarray(Image.open(f'{MS.root}/assets/pixel/ending/{n}{k}.png').convert('RGB')).copy()); return [f(''), None] if os.path.exists(f'{MS.root}/assets/pixel/ending/{n}.png') else [f('_m'), f('_f')]
def main():
    """장면 여덟, 차 마시는 순간(ex8), 결말 열둘(여섯은 지피티 시트, 여섯은 ending_draw.py 의 그림)을 모드 폴더에 쓴다. ex8 은 98x49 로 키웠다: 위 43줄 = 잔을 든 장면 전체, 아래 여섯 줄 = 김 두 장(그리는 자리는 st2_mod_build.py 의 코드 고치기와 짝)"""
    n = 0
    for k in SCENE: n += save(f'e{k}', *scene(k), ncol=256 if k == 9 else 128)
    P = []
    for a in sip(): A = np.zeros((98, 196, 4), np.uint8); q = np.asarray(Image.open(io.BytesIO(png(a))).convert('RGB')); A[:86, :, :3] = q; A[:86, :, 3] = 255; A[86:, :36] = steam(True); P.append(A)
    f = np.zeros((49, 98, 4), np.uint8); f[:43, :, :3] = half(P[0][:86, :, :3]); f[:43, :, 3] = 255; f[43:, :18] = steam(False); n += save('ex8', *P, png(f))
    for k in range(7): open(f'{MS.mod}/ef{k}.d', 'wb').write(MS.first_png(f'{MS.src}/ef{k}.d') + b'SKIP')
    for k in (0, 1, 2, 3, 6, 8): n += save(f'e_{k}', *[notch(a) for a in ending(k)])
    for k in OWN: n += save(k, *own(k), ncol=256)
    for k in ('new1', 'new2'): open(f'{MS.mod}/{k}.d', 'wb').write(png(np.zeros((43, 98, 3), np.uint8)) + b'SKIP')      # 결말 4·5 위에 겹쳐 그리던 그림: 이제 e_4·e_5 한 장으로 다 그린다(자리 표는 news_studio.py)
    print('장면', len(SCENE) + 1, '장, 결말', 6 + len(OWN), '장 →', n // 1024, 'KB')
def portrait(b, x, w):
    """영정 사진 24x30 칸: 13.m 의 1배 그림에 있는 작은 평소 얼굴(x, 40, w, 28)을 도트 그대로 쓴다. 잘린 어깨는 사진 양옆까지 이어 준다"""
    f = np.asarray(Image.open(io.BytesIO(b[:b.find(b'IEND') + 8])).convert('RGBA'))[40:66, x:x + w]; P = np.zeros((30, 24, 3), np.uint8); P[:] = np.round(np.linspace(0, 1, 30)[:, None, None] * np.array((34, 26, 18)) + np.array((158, 180, 204))); x0, y0 = 12 - w // 2, 4; m = f[..., 3] > 127
    for j in range(20, 26):                                                       # 어깨: 바깥으로 갈수록 한 칸씩 낮아진다
        for sx, e in ((-1, 0), (1, w - 1)):
            if not m[j, e]: continue
            for d in range(1, 6):
                X, Y = x0 + e + sx * d, y0 + j + d // 2
                if 0 <= X < 24: P[Y:, X] = f[j, e, :3]
            break
    z = P[y0:y0 + 26, x0:x0 + w]; z[m] = f[m, :3]; return P
def photo():
    """과로 결말(e_10): 제단 그림의 빈 액자에 지금 시장을 넣고 검은 리본을 두른다. 여러 번 돌려도 같은 결과"""
    big = own('e_10')[0]; face = open(f'{MS.mod}/13.m', 'rb').read(); out = []
    for x, w in ((60, 18), (20, 20)):
        a = big.copy(); a[10:40, 42:66] = portrait(face, x, w); yy, xx = np.mgrid[0:90, 0:112]; d = np.abs(xx - 53.5); t = 7 + .74 * d; r = (yy >= t) & (yy < t + 4.2) & (d < 13) & (yy >= 7); a[r] = (38, 36, 48); a[r & (yy < t + 1)] = (84, 82, 104); k = (d < 3) & (yy >= 5) & (yy < 12); a[k] = (46, 44, 58); a[(d < 2) & (yy >= 6) & (yy < 10)] = (108, 106, 130); out.append(a)
    save('e_10', *out, ncol=256); print('영정 사진: 지금 시장')
def preview(out):
    L = [(f'e{k}', scene(k)) for k in SCENE] + [('ex8', sip())] + [(f'e_{k}', [notch(a) for a in ending(k)]) for k in (0, 1, 2, 3, 6, 8)]; z = 4; M = Image.new('RGB', (1590, 9 * 354), (40, 40, 60)); y = 0
    for n, v in L[:9]: [M.paste(Image.fromarray(a).resize((a.shape[1] * z, a.shape[0] * z), 0), (i * 796, y)) for i, a in enumerate(v) if a is not None]; y += 354
    M.crop((0, 0, 1590, 5 * 354)).save(out + '_1.png'); M.crop((0, 5 * 354, 1590, 9 * 354)).save(out + '_2.png'); M = Image.new('RGB', (6 * 460, 2 * 370), (40, 40, 60))
    for j, (n, v) in enumerate(L[9:]): [M.paste(Image.fromarray(a).resize((a.shape[1] * z, a.shape[0] * z), 0), (j * 460, i * 370)) for i, a in enumerate(v)]
    M.save(out + '_3.png')
if __name__ == '__main__': preview(sys.argv[2]) if sys.argv[1:2] == ['preview'] else photo() if sys.argv[1:] == ['photo'] else main()
