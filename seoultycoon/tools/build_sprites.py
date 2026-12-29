"""익산 모드 도트 전체를 한 번에 만든다(빌드 스크립트가 이것만 부른다). 앱과 PC 가 같은 그림을 쓴다.
 1) 화면 그림·배경·초상: 도구마다 st2android/mod 나 work/pak_mod 에 쓴다(서로 기다릴 필요가 없는 세 줄로 나눠 함께 돌린다)
 2) 익산 고유 건물: 192폭으로 바로 찍고(pixel_hd*) → 원작 색·명암에 맞춘 뒤(harmony) → 게임의 조각 규칙(strips)에 맞춰 시트로 나눈다
 3) 원작 건물: 모양과 색은 그대로 두고 2배 도트 층만 새로 만든다(pixup)
모든 그림은 [1배 PNG][2배 PNG] 두 층이다. 사용: python3 -I tools/build_sprites.py [전시그림.png]"""
import glob, io, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here); sys.path.insert(0, here)
out, mod = root + '/work/pak_mod', root + '/st2android/mod'; os.makedirs(out, exist_ok=True)
import dotify as DT, harmony as HA, pixel_style as PS, pixup as PU, strips as ST, yx_table as YT          # strips 가 원본 그림(/tmp/pk)을 먼저 풀어 둔다
import pixel_hd as PHD, pixel_hd2 as PH2, pixel_hd3 as PH3, pixel_hd4 as PH4, pixel_hd5 as PH5, pixel_hd6 as PH6
LINES = (('make_iksan_quarry3d.py', 'make_iksan_palace.py', 'city_hd.py', 'inside_hd.py'),                                                    # 도시 배경(뒤 도구가 앞 도구의 조각을 쓴다)
         ('sign_hd.py', 'make_iksan_minimap.py', 'make_iksan_logo.py', 'make_iksan_misc.py', 'make_iksan_secnames.py', 'horse_race.py', 'make_maryong.py', 'sprites_hd.py', 'scene_sheet.py', 'news_studio.py', 'walk_hd.py'),
         ('make_iksan_faces.py', 'gpt_import.py', 'mayor_sheet.py', 'portrait_sheet.py', 'bust_apply.py', 'people_sheet.py'))
LAST = (('people_sheet.py', 'tables'), ('scene_sheet.py', 'photo'), ('event_names.py',))          # 여러 줄이 만든 파일을 이어서 고치는 것: 세 줄이 모두 끝난 뒤에
def line(tools):
    for t in tools: subprocess.run([sys.executable, '-I', f'{here}/{t}'], check=True, stdout=subprocess.DEVNULL)
def on_tile(F, yc, s=2):
    """바닥 마름모의 아래쪽 변보다 밑(바닥 두께·그림자)은 지운다 → 원본처럼 타일에 딱 붙는다."""
    a = np.asarray(F).copy(); y, x = np.mgrid[:a.shape[0], :a.shape[1]]; a[(y >= yc * s) & (y / s > yc + 24 - np.abs(x / s - 48) * 24 / 47.)] = 0; return Image.fromarray(a, 'RGBA')
def png(im): b = io.BytesIO(); im.save(b, format='PNG', optimize=True); return b.getvalue()
half = lambda im: Image.fromarray(np.asarray(im)[::2, ::2].copy(), 'RGBA')
# 건물 번호는 게임이 붙이는 이름 기준(docs/GAME_STATE.md)
ITEMS = {2: PH3.mireuk, 3: PHD.costco, 9: PH2.horse, 13: PH2.church, 15: PH6.tesla, 20: PH2.arts, 21: PH2.chunpo, 30: PHD.palace, 33: PH3.ballpark, 38: PHD.buyoung, 42: PH2.library, 43: PH2.jeonsu, 44: PHD.harim, 45: PHD.maryong, 62: PH4.museum}
WIDE = {59: PH5.cheon, 60: PH5.seodong, 61: PH5.mireuksan}                                                                          # 부지 밖 배경(저수지·산)까지 이어지는 곳
def wide(k, yx):
    C, M, parts, rep = WIDE[k](); F2 = HA.building(C, M); S, S2 = ST.custom(k, F2, parts, rep, yx); open(f'{out}/b{k}.png', 'wb').write(png(S) + png(S2))
def building(k, yx):
    Hc, yc = ST.canvas(k); two = k in (9, 62); ITEMS[k](); raw, keep = DT.LAST_HD, DT.LAST_M; cut = lambda im, m=None: on_tile(HA.building(im, m), yc)
    F2 = cut(raw, keep); v2 = []
    if two: ITEMS[k](1); v2 = [cut(DT.LAST_HD, DT.LAST_M)]                                                                       # 커서가 올라갔을 때의 둘째 동작: 따로 그린 그림, 없으면 창문 불빛
    else: v2 = [cut(PS.twinkle(raw, i, 2, 23, True) if k in (20, 21) else PS.twinkle(raw, i, 2), keep) for i in (0, 1)]
    S, rects, pos = ST.to_sheet(k, half(F2), [half(v) for v in v2]); ST.patch_yx(yx, k, rects, pos); open(f'{out}/b{k}.png', 'wb').write(png(S) + png(ST.hd_sheet(k, F2, v2, rects, pos, 2))); return F2
def main():
    for f in glob.glob(out + '/*.png*'): os.remove(f)
    with ThreadPoolExecutor(3) as ex:
        jobs = [ex.submit(line, t) for t in LINES]; yx = bytearray(open(root + '/work/st2/yx.d', 'rb').read()); show = [(k, building(k, yx)) for k in sorted(ITEMS)]; [wide(k, yx) for k in WIDE]; open(mod + '/yx.d', 'wb').write(yx); [j.result() for j in jobs]
    for t in LAST: subprocess.run([sys.executable, '-I', f'{here}/{t[0]}', *t[1:]], check=True, stdout=subprocess.DEVNULL)
    T, _ = YT.load(); n = 0
    for f in sorted(glob.glob('/tmp/pk/b*.d'), key=lambda f: int(os.path.basename(f)[1:-2])):
        k = int(os.path.basename(f)[1:-2]); p = f'{out}/b{k}.png'
        if k in ITEMS or k in WIDE: continue
        im = Image.open(p if os.path.exists(p) else f).convert('RGBA'); hd = p + '.hd'                                               # 간판을 고친 원본은 그 그림을, 2배 층을 따로 손본 것은 그 층을 쓴다
        open(p, 'wb').write(png(im) + (open(hd, 'rb').read() if os.path.exists(hd) else png(PU.sheet(im, T[k]['rects'])))); n += 1
        if os.path.exists(hd): os.remove(hd)
    left = [os.path.basename(f) for f in glob.glob('/tmp/pk/*.d') if not os.path.exists(f"{out}/{os.path.basename(f)[:-2]}.png")]; assert not left, left
    print('새 건물', len(show) + len(WIDE), '채, 원작 건물 2배 층', n, '채')
    if len(sys.argv) > 1:
        W = Image.new('RGBA', (7 * 196, -(-len(show) // 7) * 230), (112, 118, 120, 255))
        for i, (k, f) in enumerate(show): W.alpha_composite(f.crop((0, max(0, f.height - 226), 192, f.height)), (i % 7 * 196, (i // 7 + 1) * 230 - min(226, f.height) - 2))
        W.convert('RGB').save(sys.argv[1])
if __name__ == '__main__': main()
