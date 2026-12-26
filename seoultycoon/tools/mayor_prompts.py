"""시장 새 그림 프롬프트를 만든다: python3 tools/mayor_prompts.py <폴더> → <폴더>/{f,m0,m2}_{base,edit 이름}.txt   (docs/MAYOR_REDRAW_PLAN.md)
base 는 글만으로 그리고, 나머지는 base 그림을 넣고 '그 부분만' 고치게 한다."""
import sys, os
RULE = "Use your built-in image generation tool to create exactly ONE image, then copy the resulting PNG to ./out/{out}.png. Do not write code to draw or alter it. Do not generate more than one image.\n\n"
WHO = {
 'f': "Korean woman in her early 40s, a city mayor: intelligent, elegant, warm. Natural dark-brown medium-length hair, side parting, soft volume at the crown, both sides falling to the collarbones with softly inward-curled tips, natural hairline. Small pearl earrings. Raspberry-red tailored jacket with a wide notched collar over a white blouse with a neat open collar.",
 'm0': "Korean man in his mid 50s, a city mayor: experienced, friendly, solid. Broad face, short neatly combed black hair swept up and back from the forehead with a slightly raised front, a little grey at the temples, light smile lines. Dark navy pinstripe suit, white shirt, orange-red necktie.",
 'm2': "Korean man in his early 40s, a city mayor: calm, slim, sharp. Slightly long oval face, black side-parted hair neatly combed over. Grey-brown suit jacket, dark navy waistcoat, pale blue shirt, violet necktie."}
BASE = """Image: ONE portrait bust as high-quality pixel art in the style of mid-2000s Korean mobile management games. Square canvas. Hair, face, neck and upper body are one single continuous drawing.
Subject: {who}
Framing: head and shoulders, face almost frontal, turned very slightly to the viewer's right, looking at the viewer. The complete hair is visible with a small empty margin above it. The bust is cut off straight by the bottom edge of the canvas at upper-chest height; both shoulders are completely inside the canvas with empty margin at the left and right.
Proportions (realistic adult, no chibi, no anime, no big eyes): from the top of the hair to the chin is about 64% of the canvas height; face width is about 30% of the canvas width; the neck is short and natural and widens smoothly into the collar; shoulder width is about 2.6 times the face width.
Expression: calm, faint closed-mouth smile.
Rendering: crisp chunky square pixels as if drawn on a 140 x 140 pixel grid and enlarged, all pixels the same size and aligned; limited palette of about 40 colours; skin in 5 warm tones; light from the upper left; hair with a few clear highlight strands. NO black outline: edges are only a slightly darker shade of the same colour. No blur, no gradients, no dithering noise.
Background: one flat solid blue (#3050D0). No text, no frame, no shadow.
"""
REF = """The attached picture is a clothing reference (the woman's jacket, cropped at the neck). Draw the clothes to match it: same raspberry-red jacket, same lapel and shoulder shape, same large white-pink blouse collar, same body angle, same colours and light. The blouse collar is open at the neck with the top button undone, an ordinary business look, so the whole neck and the collarbones are visible. Take only the clothes from it: draw new hair, face and neck that belong to this body, ignore its black hair remnant, its dark outline, its blur and its background, and extend the jacket naturally where the reference is cropped.
"""
KEEP = "The attached picture is the reference portrait. Reproduce it exactly as an edit: same canvas, same size, same position, same hair, same head outline, same ears, neck, clothes, colours, pixel size and flat blue background. Change ONLY this: "
HAPPY = "bright happy smile, upper teeth showing, cheeks slightly raised, eyes slightly narrowed."; ANGRY = "angry: eyebrows drawn down together, hard stare, clenched teeth showing."
FACE = {'s3': "the facial features (eyebrows, eyes, nose, mouth) become those of an exceptionally graceful, refined, soft-featured person after cosmetic surgery; ", 's4': "the facial features (eyebrows, eyes, nose, mouth) become a comically failed cosmetic surgery: flat thick eyebrows, small round startled eyes, wide flat nose, big lips, harmless and funny; ", 's5': "the facial features (eyebrows, eyes, nose, mouth) become those of a strikingly handsome movie star after cosmetic surgery: sharp straight nose, deep clear eyes, defined eyebrows; "}
EDIT = {'happy': "the expression (eyebrows, eyes, mouth): " + HAPPY, 'angry': "the expression (eyebrows, eyes, mouth): " + ANGRY,
        'thin': "the hair on top of the head has mostly fallen out: bald smooth shiny crown and forehead with only a few thin strands left on top. The hair at the sides, below eyebrow level, stays exactly the same."}
for k, t in FACE.items(): EDIT[k + '_calm'] = t + "calm expression, mouth closed."; EDIT[k + '_happy'] = t + HAPPY; EDIT[k + '_angry'] = t + ANGRY
if __name__ == '__main__':
    d = sys.argv[1]; os.makedirs(d + '/out', exist_ok=True); n = 0
    from PIL import Image; r = Image.open(os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/assets/gpt/body_j.png').convert('RGB'); r = r.crop((3, 3, r.width - 3, r.height)); r.resize((r.width * 3, r.height * 3), Image.LANCZOS).save(d + '/ref_suit.png')      # f_base 에 -i 로 넣는 정장 참고
    for w, who in WHO.items():
        open(f'{d}/{w}_base.txt', 'w').write(RULE.format(out=w + '_base') + BASE.format(who=who) + (REF if w == 'f' else '')); n += 1
        for e, t in EDIT.items(): open(f'{d}/{w}_{e}.txt', 'w').write(RULE.format(out=f'{w}_{e}') + KEEP + t + "\nEverything outside that must stay pixel-for-pixel in place.\n"); n += 1
    print(n, '개')
