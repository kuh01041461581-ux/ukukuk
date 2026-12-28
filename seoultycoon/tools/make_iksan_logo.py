"""타이틀 로고(0.m, 124x69) 를 'IKSAN TYCOON' 로 새로 그린다 → st2android/mod/0.m (게임은 st2mod 를 먼저 읽는다).
원본과 같은 구성: 흰 이탤릭 글자 + 검은 외곽선 + 빨간 두꺼운 외곽/그림자 + 노란 '2'. 사용: python3 -I tools/make_iksan_logo.py [미리보기.png]"""
import os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, S = 124, 69, 8
FONT = '/usr/share/fonts/truetype/freefont/FreeSansBoldOblique.ttf'

def text_mask(txt, box, tracking=0):
    """글자를 큰 글꼴로 그려 글자 모양 경계 상자를 잘라 box=(x0,y0,x1,y1)(최종 픽셀)에 맞춰 늘려 붙인다."""
    f = ImageFont.truetype(FONT, 200); t = Image.new('L', (200 * len(txt) * 2 + 300, 500), 0); d = ImageDraw.Draw(t); x = 150
    for ch in txt:
        d.text((x, 40), ch, font=f, fill=255); x += d.textlength(ch, font=f) + tracking * 3
    t = t.crop(t.getbbox())
    x0, y0, x1, y1 = box; t = t.resize(((x1 - x0) * S, (y1 - y0) * S), Image.LANCZOS)
    m = Image.new('L', (W * S, H * S), 0); m.paste(t, (x0 * S, y0 * S)); return m
def shrink(m): return m.resize((W, H), Image.LANCZOS).point(lambda v: 255 if v > 110 else 0)
def grow(m, px): return m.filter(ImageFilter.MaxFilter(px * 2 + 1)) if px > 0 else m
def shift(m, dx, dy): return ImageChops.offset(m, dx, dy)

iksan = shrink(text_mask('IKSAN', (6, 8, 118, 40), -1))
tycoon = shrink(text_mask('TYCOON', (14, 44, 110, 62), -1))
two = Image.new('L', (W, H), 0)                                  # 2 는 뺀다
white = ImageChops.lighter(iksan, tycoon)
allm = ImageChops.lighter(white, two)

img = Image.new('RGBA', (W, H), (0, 0, 0, 0)); px = img.load()
def paint(mask, col):
    mk = mask.load()
    for y in range(H):
        for x in range(W):
            if mk[x, y]: px[x, y] = col
RED, DRED, BLK = (184, 8, 24, 255), (84, 20, 8, 255), (0, 0, 0, 255)
paint(shift(grow(allm, 3), 1, 2), DRED)          # 그림자
paint(grow(allm, 3), RED)                        # 빨간 두꺼운 외곽
paint(grow(allm, 2), (168, 8, 8, 255))
paint(grow(white, 1), BLK)                       # 흰 글자 검은 외곽
paint(grow(two, 1), (111, 15, 9, 255))           # 2 의 어두운 테두리
paint(white, (255, 255, 255, 255))
# 흰 글자 아래쪽 은은한 음영
sh = ImageChops.multiply(white, shift(white, 0, -1).point(lambda v: 255 - v)); paint(sh, (200, 205, 215, 255))
# 노란 2: 위 밝은 노랑, 아래 짙은 노랑
mk = two.load()
for y in range(H):
    for x in range(W):
        if mk[x, y]: px[x, y] = (248, 248, 8, 255) if y < 22 else ((248, 232, 8, 255) if y < 45 else (238, 212, 8, 255))
out = root + '/st2android/mod/0.m'; os.makedirs(os.path.dirname(out), exist_ok=True); img.save(out, format='PNG')
if len(sys.argv) > 1:
    bg = Image.new('RGBA', (W, H), (40, 150, 220, 255)); bg.alpha_composite(img); bg.resize((W * 4, H * 4), Image.NEAREST).save(sys.argv[1])
print('logo →', out)

# 타이틀 화면의 통신사·배급사 표기 지우기 (3.m: PRESS ANY KEY 말풍선 옆에 magic / KTF / n / NEXON MOBILE Corporation 이 한 장에 들어 있다)
_m3 = Image.open(root + '/work/st2/3.m').convert('RGBA'); _p = _m3.load()
for (x0, y0, x1, y1) in ((76, 0, 111, 19), (94, 19, 111, 54), (88, 29, 111, 54), (54, 30, 111, 54), (0, 43, 111, 54)):
    for _y in range(y0, min(y1, _m3.height)):
        for _x in range(x0, min(x1, _m3.width)): _p[_x, _y] = (0, 0, 0, 0)
_m3.save(root + '/st2android/mod/3.m', format='PNG')

# 시작 화면의 제작사 로고 두 장(25.m 넥슨모바일, 24.m 치즈케이크) → 마룡이 전신 / 익산시 로고 를 큰 도트로.
# 사용자가 준 그림(assets/iksan_ref/)을 면적 평균으로 줄이고 색 수를 줄여 도트 느낌을 낸다. 흰 바탕은 투명 처리(시작 화면 바탕이 흰색).
import numpy as _np
def _dot(path, tw, th, colors=48):
    im = Image.open(path).convert('RGBA'); bg = Image.new('RGBA', im.size, (255, 255, 255, 255)); bg.alpha_composite(im); im = bg.convert('RGB')
    a = _np.asarray(im).astype(int); ink = (a.sum(-1) < 735); ys, xs = _np.where(ink); im = im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    k = min(tw / im.width, th / im.height); sm = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    q = sm.quantize(colors=colors, method=Image.MEDIANCUT, dither=Image.NONE).convert('RGB'); b = _np.asarray(q).astype(int)
    out = _np.zeros((q.height, q.width, 4), _np.uint8); out[..., :3] = b; out[..., 3] = _np.where(b.sum(-1) >= 738, 0, 255)
    return Image.fromarray(out, 'RGBA')
_ref = root + '/assets/iksan_ref'
if os.path.exists(_ref + '/maryong_full.png'): _dot(_ref + '/maryong_full.png', 168, 180, 56).save(root + '/st2android/mod/25.m', format='PNG')
if os.path.exists(_ref + '/iksan_logo.jpg'): _dot(_ref + '/iksan_logo.jpg', 200, 90, 40).save(root + '/st2android/mod/24.m', format='PNG')

# 타이틀 그림(1.m, 176x178)은 화면(240) 가운데에만 그려져 좌우 32칸이 빈다 → 원본 구름과 같은 식(흰 몸 + 하늘빛 그늘 + 밝은 밑선)으로 구름을 이어 그린다.
# 좌표는 원본 그림 기준(왼쪽 -32~-1, 오른쪽 176~207). 원 여러 개를 겹쳐 뭉게뭉게한 윤곽을 만들고, 이음새 줄(x=0, 175)에서 원본 구름의 높이와 맞춘다.
_T = _np.asarray(Image.open(root + '/work/st2/1.m').convert('RGB')).astype(float).copy(); _TH = 178; _K = 8; _WH = (255, 255, 255); _SH = (181, 224, 249); _BG = _np.array([44, 164, 220.])
_T[174:178, 171:176] = _WH                                          # 오른쪽 아래 귀퉁이의 토막 난 그늘
_SKY = _np.array([[int(h[i:i + 2], 16) for i in (0, 2, 4)] for h, n in (('38a3da', 16), ('3ca4dc', 6), ('44a4dc', 3), ('44acdc', 2), ('4cacdc', 6), ('54acdd', 4), ('5bb4e4', 6), ('6cbbe4', 8), ('7bc4e4', 8), ('8bcbec', 5), ('95ccec', 114)) for _ in range(n)], float)      # 줄마다의 하늘색
_yy, _xx = _np.mgrid[0:_TH * _K, 0:240 * _K]; _yy = (_yy + .5) / _K; _xx = (_xx + .5) / _K - 32
_wide = _np.broadcast_to(_SKY[:, None], (_TH, 240, 3)).copy()
def _put(m, c): a = m.reshape(_TH, _K, 240, _K).mean((1, 3))[..., None]; _wide[:] = _wide * (1 - a) + _np.array(c, float) * a
def _discs(L, dy=0.): return _np.logical_or.reduce([(_xx - x) ** 2 + (_yy - y - dy) ** 2 < r * r for x, y, r in L])
def _below(L, dy=0.): return _yy >= _np.min([_np.where(r * r > (_xx[0] - x) ** 2, y + dy - _np.sqrt(_np.maximum(r * r - (_xx[0] - x) ** 2, 0)), 1e9) for x, y, r in L], 0)[None]
def _cloud(L, sh): _put(_discs(L, sh + 1.1), (222, 241, 251)); _put(_discs(L, sh), _SH); _put(_discs(L), _WH)      # 떠 있는 구름
def _bank(L, rim): _put(_below(L), _WH); _put(_below(L, rim), _SH)                                                  # 뒤쪽 구름 더미: 흰 테 + 그늘
_cloud([(-1, 50, 3.5), (-7.5, 48.2, 6), (-14.5, 50.6, 4.4), (-19.8, 52.6, 2.6), (-4, 51, 3), (-23, 54.2, 1.3)], 4)
_cloud([(176.5, 15, 4.6), (181.5, 13.6, 6.2), (190, 15.6, 5), (196.4, 18.2, 3.2), (186, 17, 4), (200.4, 20.2, 1.7)], 5.2)
_cloud([(176.5, 46, 2), (181, 44.6, 4), (188.5, 42.6, 6), (197, 44.4, 5), (204, 46.4, 3.4), (192, 46, 4), (208.4, 48, 1.8)], 4)
_bank([(-6.5, 72, 9.6), (-19, 69.5, 9), (-31.5, 71.5, 8)], 6.5); _bank([(183, 68.5, 9.8), (196, 66, 9), (208, 69, 9)], 6)
_put(_below([(2, 101, 10), (-11, 98.5, 10.5), (-26, 101, 10)]) | _below([(181, 94, 8), (193, 88.5, 9.5), (206, 92, 9)]), _WH)      # 앞쪽 흰 구름
for _a, _b, _l in ((101.6, 104.6, 2.6), (108.6, 113.6, 3.6), (126.8, 128.6, 1.6)): _put((_xx >= 176) & (((_xx - 176) / _l) ** 2 + ((_yy - (_a + _b) / 2) / ((_b - _a) / 2)) ** 2 < 1), _SH)      # 원본의 하늘빛 홈을 둥글게 끝맺는다
_wide[:, 32:208] = _T
for _y in range(14):                                                # 그림 윗변이 배경 파랑과 선으로 갈라져 보이지 않게: 하늘만 배경색으로 서서히(비행기·탑·먹구름은 또렷하게)
    _k = 1 - _y / 14; _m = _np.abs(_wide[_y] - _SKY[_y]).max(-1) < 12; _wide[_y][_m] = _wide[_y][_m] * (1 - _k) + _BG * _k
Image.fromarray(_wide.round().clip(0, 255).astype(_np.uint8)).convert('RGBA').save(root + '/st2android/mod/1.m', format='PNG')
