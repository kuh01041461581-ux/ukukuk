"""서울타이쿤2 텍스트 모드 빌더.
assets/st2_text/*.json(원본 추출본) 에 st2android/mod/text_map.json 의 치환표를 적용하고,
게임이 읽는 .d 형식(u8[32] 길이표 + CP949 문자열)으로 다시 묶어 st2android/mod/<이름>.d 에 쓴다.
사용: python3 -I tools/st2_mod_build.py   (출력 파일은 앱/PC검증기가 원본보다 먼저 읽는다)"""
import os, json, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = root + '/assets/st2_text'; mod = root + '/st2android/mod'
tmap = json.load(open(mod + '/text_map.json', encoding='utf-8')); rules = tmap['replace']; fixed = dict(tmap.get('set', {}))   # set: 파일#번호 → 최종 문장
n = 0
for f in sorted(os.listdir(src)):
    if not f.endswith('.json'): continue
    strs = json.load(open(os.path.join(src, f), encoding='utf-8'))
    out = []
    for s in strs:
        for a, b in rules: s = s.replace(a, b)
        out.append(fixed.pop(f'{f[:-5]}#{len(out)}', s))
    if out == strs:
        p = f'{mod}/{f[:-5]}.d'
        if os.path.exists(p): os.remove(p)
        continue
    enc = [s.encode('cp949', 'replace') for s in out]
    if len(enc) != 32 or any(len(e) > 255 for e in enc): sys.exit(f'{f}: 문자열 수/길이 초과')
    data = bytes(len(e) for e in enc) + b''.join(enc)
    open(f'{mod}/{f[:-5]}.d', 'wb').write(data); n += 1
if fixed: sys.exit(f'set 의 자리가 없음: {list(fixed)}')
print(n, '개 .d 생성 →', mod)

# ---- 코드 이미지(client.bin1116) 안의 UTF-16 문자열 패치: 글자 수가 같은 치환만 허용 ----
img = bytearray(open(root + '/work/st2/client.bin1116', 'rb').read()); total = 0
for a, b in json.load(open(mod + '/text_map.json', encoding='utf-8')).get('image_replace', []):
    if len(a) != len(b): sys.exit(f'이미지 치환은 같은 글자 수만: {a} -> {b}')
    ea, eb = a.encode('utf-16le'), b.encode('utf-16le'); c = img.count(ea)
    img = img.replace(ea, eb); total += c; print(f'  {a} -> {b}: {c}곳')

# ---- 게임 코드 고치기: (자리, 원래 바이트, 새 바이트). 원래 바이트가 다르면 멈춘다 ----
# 물건 가게의 유료 전용 물건(7 에픽, 8 크아, 9 푸키 조형물, 10 아이템세트)을 게임 돈으로 살 수 있게 한다.
PAID = 100   # 7~9번 값(억). 세트는 그 네 배(원작의 500원 : 2000원). 값 글자 자리가 세 자리까지라 249 를 넘기지 않는다
if not 1 <= PAID <= 249: sys.exit('PAID 는 1~249')
P7 = f'{PAID:02x}27'   # movs r7,#PAID
CODE = (
    (0x84068, 'd201fbff' * 4, 'd401fbff' * 4),   # 살 수 있는지 따지는 표(ag.F): 7~10번을 "늘 안 됨" 에서 "돈만 있으면 됨" 으로
    # 조건·값 화면(ag.s): 7~10번을 "유료 구입" 에서 "없음 · PAID억" 으로, 10번은 네 배
    (0x311c8, '109a9121c90053181c682a4a2a4b059204932a492d4a2b4b01270791039206937f42dfe710998f22d2008b181c682249204bfa2705930491204a244b21497f00079203930691cde7',
     '109a' + P7 + 'fb2189000a2810d1bf000ee0' + 'c046' * 10 + '109a8f21c900fa277f0053181c6821491f4b05930491204a234b2149079203930691cde7'),
    (0x310ec, 'fa27ff00', P7 + 'bf00'),   # 영구구입 줄이 세트 값을 2000 으로 덮어쓰던 것: 같은 네 배 값으로
    # 물건 하나를 가진 것으로 적는 곳(p.c, 보통 구입): 10번이면 0~10 을 모두 켠다. 효과는 이 뒤의 원작 코드가 새로 켜진 물건마다 한 번씩 준다
    (0x72fee, '1f2333400121994001430b0415481c1487e7', '0124b4400a2e01d16400013c0443144887e7'),
    (0x30d10, '1c3c', '1f3c'),   # 값 글자 자리: "비용 " 을 3칸 왼쪽으로 (숫자와 "억" 이 겹쳐 보이던 것)
    (0x30da8, '013c', '053c'),   # 값 글자 자리: 숫자를 4칸 왼쪽으로
    (0x30de0, '1234', '1334'),   # 값 글자 자리: "억" 을 1칸 오른쪽으로
    # 거실 장면(n.V+z, 그림 e8/ex8): 잔을 든 순간을 팔 조각(37x23, 21칸 오른쪽 20칸 아래) 대신 ex8 의 위 43줄 = 장면 전체로 그린다. 김은 ex8 의 44째 줄부터, 새 그림의 찻잔 위에(tools/scene_sheet.py)
    (0x1d840, '30239944' + '1923', '2a239944' + '1f23'),   # 잔을 내린 동안 김의 자리 (48, 25) → (42, 31)
    (0x1d89a, '1723', '2b23'),
    (0x1d8c6, '17204d46', '2b204d46'), (0x1d8d0, '25221535', '62220035'), (0x1d8de, '1434', '0034'),
    (0x1d8ec, '28239944' + '1423', '23239944' + '1723'),   # 잔을 든 동안 김의 자리 (40, 20) → (35, 23)
    # 글을 줄로 나눌 때(am.a(폭, 낱말)) 낱말 가운데를 끊지 않게: 대사 창은 원래 켜져 있고 끈 네 창만 켠다. 텔레비전 뉴스는 칸이 두 줄이라 제목이 18바이트 두 줄에 들어가야 한다
    (0x50a3e, '0023', '0123'), (0x506d8, '0023', '0123'), (0x696c2, '0023', '0123'), (0x12d1a, '0023', '0123'),   # 행사 설명, 비서 소개, 텔레비전 뉴스, 도움말
)
for at, was, now in CODE:
    was, now = bytes.fromhex(was), bytes.fromhex(now)
    if len(was) != len(now) or img[at:at + len(was)] != was: sys.exit(f'코드 고칠 자리가 다름: {at:#x}')
    img[at:at + len(now)] = now
open(mod + '/client.bin1116', 'wb').write(img); print('글', total, '곳, 코드', len(CODE), '곳 고침 → client.bin1116')
