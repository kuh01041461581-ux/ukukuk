"""결말 뉴스 스튜디오(eui.d + 조각 표 mx.d). 원작은 앵커가 가리는 곳의 세계지도를 비워 두고, 책상 앞의 앵커 몸통도 이 시트에 따로 그려 두었다.
새 앵커(f10)는 머리가 작고 옷이 달라서 빈 곳과 옛 양복이 드러난다 → 지도를 98x57 칸 전체로 새로 그리고, 몸통은 새 앵커의 양복을 아래로 이어 그린다. 나머지 조각(조명·모니터·마이크)은 원작 그대로 2배 층만 더한다.
시트는 94x136 으로 늘렸다: 지도 가운데 조각 (0,91,26,45), 지도 아래 조각 (26,91,61,12). 자리 표는 mx.d 의 0x7e(x) 0x83(y) 0x88(sx) 0x8d(sy) 0x92(w) 0x97(h), 조각 다섯 개씩(부호 있는 바이트).
땅 모양은 Natural Earth 1:110m(퍼블릭 도메인)을 98x57 칸 메르카토르로 찍은 assets/world_mask.png. 다시 만들려면 python3 -I tools/news_studio.py mask ne_110m_land.geojson"""
import io, json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mayor_sheet as MS, people_sheet as PS, pixup as PU
MASK = MS.root + '/assets/world_mask.png'; W, H = 196, 114; LON = (-170, 190); LAT = (79, -58)
merc = lambda t: np.log(np.tan(np.pi / 4 + np.radians(t) / 2)); X = lambda lon: ((lon - LON[0]) % 360) / 360 * W; Y = lambda lat: (merc(LAT[0]) - merc(lat)) / (merc(LAT[0]) - merc(LAT[1])) * H
def mask(path):
    k = 8; im = Image.new('L', (W * k, H * k), 0); d = ImageDraw.Draw(im)
    for f in json.load(open(path))['features']:
        g = f['geometry']; P = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
        for p in P:
            for sh in (0, 360, -360):
                q = [((lon + sh - LON[0]) / 360 * W * k, float(Y(max(-80, min(84, lat)))) * k) for lon, lat in p[0]]; d.polygon(q, fill=255)
    a = np.asarray(im).reshape(H, k, W, k).mean((1, 3)) > 120; Image.fromarray(a).save(MASK, optimize=True); print('땅', a.mean())
def world():
    """세계지도 196x114 도트: 원작 색(탁한 바다·올리브·초록)으로"""
    m = np.asarray(Image.open(MASK).convert('L')) > 0; yy, xx = np.mgrid[0:H, 0:W]; lon = LON[0] + (xx + .5) / W * 360; t = np.linspace(LAT[0], LAT[1], 400); lat = np.interp(yy + .5, Y(t), t); r = np.random.RandomState(7); n = np.kron(r.rand(H // 3 + 1, W // 3 + 1), np.ones((3, 3)))[:H, :W] * .5 + np.kron(r.rand(H // 6 + 1, W // 6 + 1), np.ones((6, 6)))[:H, :W] * .5 - .5
    def reg(L):
        z = np.zeros((H, W), bool)
        for a, b, c, d in L: z |= ((lon - (a + b) / 2) / ((b - a) / 2)) ** 2 + ((lat - (c + d) / 2) / ((d - c) / 2)) ** 2 < 1.05 + n * .9
        return z
    dry = reg([(-19, 37, 12, 35), (33, 60, 12, 34), (48, 112, 35, 49), (113, 147, -33, -17), (-118, -100, 22, 40), (12, 27, -31, -16), (-73, -65, -48, -20)]); wet = reg([(-80, -44, -17, 8), (7, 33, -9, 8), (92, 155, -11, 24), (28, 142, 49, 71), (-158, -58, 46, 66), (-10, 42, 44, 63), (-98, -70, 28, 48), (103, 146, 22, 46), (-62, -35, -28, -14)])
    o = np.zeros((H, W, 3)); o[:] = (106, 142, 167); g = (np.abs((lon + 180) % 30 - 15) > 15 - .95) | np.isin(yy, [int(Y(v)) for v in (60, 30, 0, -30)]); o[g] = (99, 134, 159); o[m] = (112, 113, 88); o[m & dry] = (146, 143, 92); o[m & wet] = (76, 111, 87)
    p = np.pad(m, 1); near = p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]; o[near & ~m] = (126, 160, 182); up = m & ~p[:-2, 1:-1]; dn = m & ~p[2:, 1:-1]; o[up] = o[up] * .8 + np.array((190, 190, 140)) * .2; o[dn] *= .8
    x, y = int(X(127)), int(Y(36)); o[y - 1:y + 2, x - 1:x + 2] = (240, 236, 224); o[y, x] = (214, 44, 48)                                                                         # 익산 자리의 점
    return o.round().clip(0, 255).astype(np.uint8)
def body():
    """앵커 몸통 156x28 도트(칸 78x14). 새 초상 f10 의 125째 줄부터가 이 조각의 첫 줄이고, 초상의 0째 칸이 이 조각의 15째 칸이다"""
    g = PS.native(f'{PS.SRC}/people_b.png'); h = g.shape[0] // 2; f = PS.dots(PS.cut(g[h:2 * h, h:2 * h], 10)); x0, y0, a = PS.place(f, 10); cut = 126 - y0; o = np.zeros((28, 156, 4), np.uint8); w = f.shape[1]; at = 14 + x0
    last = len(f) - 1; src = f[last, :, :3].astype(float); suit = np.median(src[28:44], 0); dark = suit * .62; edge = lambda r: (15 - .45 * r, 147 + .24 * r)
    calm = np.stack([np.median(src[max(0, i - 7):i + 8][src[max(0, i - 7):i + 8].sum(1) > dark.sum() * 1.15], 0) if 66 > i or i > 89 else suit for i in range(w)])        # 마지막 줄의 천 색에서 주름 선만 뺀 것
    for r in range(28):
        L, R = edge(r); q = cut + r; xs = np.arange(156); on = (xs >= L) & (xs <= R); d = max(0, q - last); t = min(1, d / 14); c = xs[on] - at; base = calm[c.clip(0, w - 1)] * (1 - t) + suit * .96 * t; o[r, on, :3] = base; o[r, on, 3] = 255
        if q <= last: v = f[q]; k = v[:, 3] > 0; o[r, at:at + w][k] = v[k]; continue
        ll, lr = 67 + .5 * d, 88 - .42 * d                                                  # 여밈: 셔츠와 넥타이가 아래로 갈수록 좁아진다
        for x in xs[on]:
            c = x - at
            if ll < c < lr: o[r, x, :3] = src[c]
            elif min(abs(c - ll), abs(c - lr)) <= .9 or (c < ll and abs(c - (46.3 + .82 * d)) < .75) or (c > lr and abs(c - (106 - .55 * d)) < .75) or abs(c - (21 + .18 * d)) < .75 or abs(c - (126 - .12 * d)) < .75: o[r, x, :3] = dark
    for r in range(28):                                                                     # 소매 바깥선
        k = np.nonzero(o[r, :, 3])[0]
        for x in (k[0], k[-1]): o[r, x, :3] = dark
    return o
PIECES = ((0, 69, 7, 20), (79, 35, 6, 4), (76, 11, 11, 5), (72, 0, 22, 10), (69, 45, 23, 26))              # 2배 층을 다듬어 키울 조각. 한 칸 너비로 쓰는 벽 띠는 그대로 두 배
CAPTION = ('대통령 당선', '베이징시장 당선', '익산시장 재선', '익산시장 사망', '익산시장 구속', '익산시장 파면', '前시장 최근 소식')
def captions():
    """결말 자막 시트(e_t.d, 54x91 = 13줄 일곱 칸)의 2배 층: 도트 글자를 매끈한 굵은 글꼴로. 1배 그림은 make_iksan_misc.py 가 만든 그대로 둔다. 前 은 글꼴에 없어서 획으로 그린다"""
    k = 4; o = Image.new('RGB', (108, 182), (0, 33, 82))
    for i, t in enumerate(CAPTION):
        size = 21
        while True:
            f = ImageFont.truetype(MS.root + '/android/assets/pretendard.ttf', size * k); wide = sum(size * k * .92 if c == '前' else size * k * .22 if c == ' ' else f.getlength(c) for c in t)
            if wide <= 100 * k: break
            size -= .5
        m = Image.new('L', (108 * k, 26 * k), 0); d = ImageDraw.Draw(m); x = (108 * k - wide) / 2; top, bot = f.getbbox('시장')[1::2]; y = 13 * k - (top + bot) / 2; u = (bot - top) / 20
        for c in t:
            if c == ' ': x += size * k * .22; continue
            if c == '前':
                w = size * k * .86; q = lambda *p: d.line([(x + a / 20 * w, y + top + b * u) for a, b in p], fill=255, width=max(1, round(2.1 * u)))
                [q(*p) for p in (((5, 0), (7, 4)), ((15, 0), (13, 4)), ((0, 5), (20, 5)), ((2, 9), (2, 20)), ((2, 9), (9.5, 9)), ((9.5, 9), (9.5, 19.2), (7.5, 19.2)), ((2, 12.4), (9.5, 12.4)), ((2, 15.8), (9.5, 15.8)), ((13, 9), (13, 16)), ((18.6, 8), (18.6, 19.2), (16, 19.2)))]; x += size * k * .92; continue
            d.text((x, y), c, font=f, fill=255, stroke_width=1, stroke_fill=255); x += f.getlength(c)
        g = m.filter(ImageFilter.MaxFilter(4 * k + 1)).filter(ImageFilter.GaussianBlur(1)); small = lambda z: z.resize((108, 26), Image.BOX); o.paste((99, 99, 115), (0, 26 * i), small(g)); o.paste((255, 255, 255), (0, 26 * i), small(m))
    p = f'{MS.mod}/e_t.d'; one = MS.first_png(p); f = io.BytesIO(); o.save(f, 'PNG', optimize=True); open(p, 'wb').write(one + f.getvalue()); return o
def main():
    one = Image.open(io.BytesIO(MS.first_png(f'{MS.src}/eui.d'))).convert('RGBA'); S1 = Image.new('RGBA', (94, 136), (0, 0, 0, 0)); S1.paste(one, (0, 0)); S2 = S1.resize((188, 272), 0)
    for x, y, w, h in PIECES: S2.paste(PU.up(one.crop((x, y, x + w, y + h))), (x * 2, y * 2))
    m = Image.fromarray(world()).convert('RGBA'); L = ((102, 49, 0, 0, 37, 45), (139, 49, 0, 91, 26, 45), (165, 49, 37, 0, 35, 45), (102, 94, 26, 91, 61, 12), (163, 94, 0, 57, 37, 12))        # 화면 자리 x, y / 시트 자리 / 크기
    clear = Image.new('RGBA', (72, 69), (0, 0, 0, 0)); keep = one.crop((0, 69, 7, 70)); S1.paste(clear, (0, 0)); S2.paste(clear.resize((144, 138)), (0, 0))
    S1.paste(one.crop((69, 45, 72, 69)), (69, 45)); S2.paste(PU.up(one.crop((69, 45, 92, 71))), (138, 90))                                                                          # 마이크가 지도 칸에 걸친 부분
    for x, y, sx, sy, w, h in L: c = m.crop(((x - 102) * 2, (y - 49) * 2, (x - 102 + w) * 2, (y - 49 + h) * 2)); S2.paste(c, (sx * 2, sy * 2)); S1.paste(c.resize((w, h), Image.BOX), (sx, sy))
    b = Image.fromarray(body()); S2.paste(b, (14, 152)); q = np.asarray(b).reshape(14, 2, 78, 2, 4).astype(float).mean((1, 3)); q[..., 3] = np.where(q[..., 3] > 127, 255, 0); S1.paste(Image.fromarray(q.round().astype(np.uint8)), (7, 76))
    def png(im): f = io.BytesIO(); im.save(f, 'PNG', optimize=True); return f.getvalue()
    open(f'{MS.mod}/eui.d', 'wb').write(png(S1) + png(S2)); T = bytearray(open(f'{MS.src}/mx.d', 'rb').read())
    for i, p in enumerate(L):
        for o, v in zip((0x7e, 0x83, 0x88, 0x8d, 0x92, 0x97), (p[0] - 120, p[1] - 101) + p[2:]): T[2 + o + i] = v & 255
    for o, was, now in ((0xd2, 4, 3), (0xd6, 54, 56), (0xd7, 2, 45)):              # 결말 4·5 의 e_4·e_5: 원작은 두 줄짜리 조각(54x2) 아래에 new1·new2 를 겹쳤다 → 다른 결말처럼 56x45 한 장으로(new1·new2 는 scene_sheet.py 가 끈다)
        assert T[2 + o] == was; T[2 + o] = now
    open(f'{MS.mod}/mx.d', 'wb').write(T); captions(); print('뉴스 스튜디오: 세계지도와 앵커 몸통, 결말 자막'); return S2
if __name__ == '__main__': mask(sys.argv[2]) if sys.argv[1:2] == ['mask'] else main()
