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

# 두 배 해상도 그림을 1배 그림 뒤에 이어 붙인다(GfxLib.decode 가 읽는다)
import io as _io
def _hd(name, im2, im1=None):
    p = f'{root}/st2android/mod/{name}.m'; im1 = im1 or Image.open(p).convert('RGBA'); b, b2 = _io.BytesIO(), _io.BytesIO(); im1.save(b, format='PNG', optimize=True); assert im2.size == (im1.width * 2, im1.height * 2), (name, im1.size, im2.size); im2.save(b2, format='PNG', optimize=True); open(p, 'wb').write(b.getvalue() + b2.getvalue())
def _disc(m, r):                                                  # 둥글게 두껍게
    a = _np.asarray(m) > 127; P = _np.pad(a, 16); o = _np.zeros_like(P)
    for dy in range(-int(r), int(r) + 1):
        for dx in range(-int(r), int(r) + 1):
            if dx * dx + dy * dy <= r * r + .6: o |= _np.roll(P, (dy, dx), (0, 1))
    return o[16:-16, 16:-16]
_big = lambda m: m.resize((W * 2, H * 2), Image.LANCZOS).point(lambda v: 255 if v > 118 else 0)
_w = ImageChops.lighter(_big(text_mask('IKSAN', (6, 8, 118, 40), -1)), _big(text_mask('TYCOON', (14, 44, 110, 62), -1))); _wa = _np.asarray(_w) > 127; _L = _np.zeros((H * 2, W * 2, 4), _np.uint8)
def _on(m, c): _L[m] = (*c, 255)
_o6 = _disc(_w, 6); _on(_np.roll(_o6, (4, 2), (0, 1)), (84, 20, 8)); _on(_o6, (196, 14, 30)); _on(_disc(_w, 4.6), (164, 6, 14)); _on(_disc(_w, 2.4), (0, 0, 0)); _yy2 = _np.mgrid[0:H * 2, 0:W * 2][0]; _on(_wa, (255, 255, 255))
for _d, _c in ((1, (188, 196, 214)), (2, (212, 218, 232)), (3, (232, 236, 246))): _m = _wa & ~_np.roll(_wa, -_d, 0) & (_L[..., 0] == 255); _on(_m, _c)      # 글자 밑변에 옅은 그늘
_hd('0', Image.fromarray(_L, 'RGBA'))
if os.path.exists(_ref + '/maryong_full.png'):
    for _n, _f, _k, _c in (('25', 'maryong_full.png', (336, 360), 96), ('24', 'iksan_logo.jpg', (400, 180), 64)):
        if os.path.exists(f'{_ref}/{_f}'): _i1 = Image.open(f'{root}/st2android/mod/{_n}.m').convert('RGBA'); _i2 = _dot(f'{_ref}/{_f}', *_k, _c); _cv = Image.new('RGBA', (_i1.width * 2, _i1.height * 2), (0, 0, 0, 0)); _cv.paste(_i2.crop((0, 0, min(_i2.width, _cv.width), min(_i2.height, _cv.height))), (0, 0)); _hd(_n, _cv, _i1)
# 말풍선(PRESS ANY KEY)과 이용 등급 표시(3.m): 말풍선 칸 0~56, 등급 칸 57~76. 나머지 숫자 칸은 화소 그대로 두 배
_m1 = Image.open(root + '/st2android/mod/3.m').convert('RGBA'); _b = _m1.resize((_m1.width * 2, _m1.height * 2), Image.NEAREST); _q = 4; _cv = Image.new('RGBA', (57 * 2 * _q, 44 * 2 * _q), (0, 0, 0, 0)); _d = ImageDraw.Draw(_cv); _z = 2 * _q; _pk = (255, 106, 255, 255)
_d.ellipse((.2 * _z, .2 * _z, 42.8 * _z, 42.8 * _z), fill=_pk); _d.polygon([(38 * _z, 10.6 * _z), (56 * _z, 6.6 * _z), (56 * _z, 7.6 * _z), (42 * _z, 21 * _z), (36 * _z, 20 * _z)], fill=_pk)
_f3 = ImageFont.truetype(FONT, int(10.8 * _z)); _tx = Image.new('L', _cv.size, 0); _dt = ImageDraw.Draw(_tx)
for _t, _x, _y in (('PRESS', 21.4, 5.2), ('ANY', 22, 15.6), ('KEY', 22.6, 26)): _dt.text((_x * _z - _dt.textlength(_t, font=_f3) / 2, _y * _z), _t, font=_f3, fill=255)
_tx = _tx.rotate(12, resample=Image.BICUBIC, center=(21.5 * _z, 21.5 * _z)); _sh2 = ImageChops.offset(_tx, int(1.1 * _z), int(1.1 * _z)); _cv.paste((96, 20, 104, 255), (0, 0), _sh2); _cv.paste((168, 60, 176, 255), (0, 0), ImageChops.subtract(ImageChops.offset(_tx, int(.5 * _z), int(.5 * _z)), _tx)); _cv.paste((255, 255, 255, 255), (0, 0), _tx)
_c2 = _cv.resize((114, 88), Image.BOX); _a2 = _np.asarray(_c2).copy(); _a2[..., 3] = _np.where(_a2[..., 3] > 127, 255, 0); _keep = _b.crop((0, 0, 114, 88)); _b.paste(Image.new('RGBA', (113, 88), (0, 0, 0, 0)), (0, 0)); _b.paste(Image.fromarray(_a2, 'RGBA').crop((0, 0, 112, 88)), (0, 0))
_g = Image.new('RGBA', (20 * _z, 20 * _z), (0, 0, 0, 0)); _dg = ImageDraw.Draw(_g)
for _r, _c in ((9.9, (0, 96, 8, 255)), (9., (0, 168, 12, 255)), (8.4, (16, 224, 16, 255))): _dg.ellipse(((10 - _r) * _z, (10 - _r) * _z, (10 + _r) * _z, (10 + _r) * _z), fill=_c)
_dg.ellipse((4 * _z, 2.4 * _z, 14 * _z, 7 * _z), fill=(148, 255, 110, 255)); _kf = root + '/android/assets/galmuri11.ttf'; _ft = ImageFont.truetype(_kf, 18 * _q); _w2 = _dg.textlength('전체', font=_ft); _dg.text(((20 * _z - _w2) / 2, 9.6 * _q), '전체', font=_ft, fill=(0, 52, 8, 255))
_g2 = _np.asarray(_g.resize((40, 40), Image.BOX)).copy(); _g2[..., 3] = _np.where(_g2[..., 3] > 127, 255, 0); _bx = _np.asarray(_m1)[:20, 56:80, 3].any(0).nonzero()[0]; _x0 = 56 + int(_bx.min()); _b.paste(Image.new('RGBA', (40, 40), (0, 0, 0, 0)), (_x0 * 2, 0)); _b.paste(Image.fromarray(_g2, 'RGBA'), (_x0 * 2, 0))
_hd('3', _b)
# 제목 배경(1.m): 익산 명소로 새로 그린 그림(tools/title_hd.py)
import subprocess
subprocess.run([sys.executable, '-I', os.path.join(root, 'tools', 'title_hd.py')], check=True)
