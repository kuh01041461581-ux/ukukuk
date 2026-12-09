"""시장 조각(fd·fh·ff·fb·fa)이 mod 에 아직 없으면(예: GPT 바탕 얼굴 시트가 없을 때) 게임 원본 조각 + 2배 확대 층으로 만들어 둔다. 다음 단계(faces_hd 등)가 2배 층을 읽기 때문."""
import os, io
from PIL import Image
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); src = root + '/work/st2'; mod = root + '/st2android/mod'
os.makedirs(mod, exist_ok=True); n = 0
names = ['fd%d' % i for i in range(3)] + ['fh%d' % i for i in range(7)] + ['ff%d' % i for i in range(18)] + ['fb%d' % i for i in range(3)] + ['fa%d' % i for i in range(3)]
for nm in names:
    p = f'{mod}/{nm}.d'
    always = nm[:2] in ('fd', 'fb', 'fa') and not os.path.exists(root + '/work/gpt/sheet.png')   # 바탕 얼굴·상체는 매번 원본에서 다시(뒤 단계가 덧붙이는 것이 쌓이지 않게)
    if (os.path.exists(p) and not always) or not os.path.exists(f'{src}/{nm}.d'): continue
    raw = open(f'{src}/{nm}.d', 'rb').read(); im = Image.open(io.BytesIO(raw)).convert('RGBA')
    b = io.BytesIO(); im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(b, format='PNG')
    open(p, 'wb').write(raw[:raw.find(b'IEND') + 8] + b.getvalue()); n += 1
print('시장 원본 조각 보충', n)
