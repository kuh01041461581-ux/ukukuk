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
# 2차: 1차 기준 그림(<w>_v1.png)을 넣고 얼굴을 더 크게, 목을 짧게, 더 젊고 미형으로 (사용자 요청 12-27)
YOUNG = {
 'f': "She is now in her early 30s and clearly prettier: refined, attractive adult Korean actress-like features, soft oval face with a slim smooth jaw, large clear bright eyes with neat lashes and gentle double eyelids, slim natural eyebrows, small straight nose, soft coral lips, fresh even skin without lines. Still an elegant, intelligent city mayor. Same brown hairstyle, but shiny and full.",
 'm0': "He is now about 40 and clearly more handsome: a dignified leading-actor look, firm defined jaw without a double chin, slimmer cheeks, straight nose, bright confident eyes, neat strong eyebrows, smooth healthy skin with almost no wrinkles, fully black hair without grey, same swept-back hairstyle. Still recognisable as a solid, reliable mayor.",
 'm2': "He is now about 32 and more handsome: a clean, stylish Korean actor look, slim oval face, clear bright eyes, straight nose, neat eyebrows, soft smile, smooth fresh skin. Same black side-parted hairstyle."}
SIZE = {'f': "Proportions: keep exactly the head size, head position and short neck of the attached picture (its head was enlarged and lowered by hand on purpose). Repair the rough places left by that edit around the jaw, the hair tips and the collar so that everything is one natural drawing. Shoulders and clothes stay the same.",
        'm0': "Proportions: keep the head size, neck and shoulders as they are.", 'm2': "Proportions: keep the head size and shoulders as they are; the neck slightly shorter."}
REDO = """The attached picture is the first version of this portrait. Draw an improved version in exactly the same pixel art style, same canvas, same pixel size, same clothes and clothes colours, same light, same flat solid blue background (#3050D0), same calm faint closed-mouth smile.
Changes:
1. {size}
2. Face: {young}
Natural adult proportions, not chibi, not anime, not a doll. Hair, face, neck and clothes are one continuous drawing. NO black outline, no blur, no gradients, no text.
"""
KEEP = "The attached picture is the reference portrait. Reproduce it exactly as an edit: same canvas, same size, same position, same hair, same head outline, same ears, neck, clothes, colours, pixel size and flat blue background. Change ONLY this: "
HAPPY = "bright happy smile, upper teeth showing, cheeks slightly raised, eyes slightly narrowed."; ANGRY = "angry: eyebrows drawn down together, hard stare, clenched teeth showing."
FACE = {'s3': "the facial features (eyebrows, eyes, nose, mouth) become those of an exceptionally graceful, refined, soft-featured person after cosmetic surgery; ", 's4': "the facial features (eyebrows, eyes, nose, mouth) become a comically failed cosmetic surgery: flat thick eyebrows, small round startled eyes, wide flat nose, big lips, harmless and funny; ", 's5': "the facial features (eyebrows, eyes, nose, mouth) become those of a strikingly handsome movie star after cosmetic surgery: sharp straight nose, deep clear eyes, defined eyebrows; "}
EDIT = {'happy': "the expression (eyebrows, eyes, mouth): " + HAPPY, 'angry': "the expression (eyebrows, eyes, mouth): " + ANGRY,
        'perm': "the hair becomes a comically huge round curly perm (afro-like, many small tight curls, same hair colour) that surrounds the head like a ball, at least as large as the present hair on every side so that none of the old hair shape sticks out, and completely inside the canvas; the face from the eyebrows down, the neck and the clothes stay exactly the same.",
        'thin': "the hair on top of the head has mostly fallen out: bald smooth shiny crown and forehead with only a few thin strands left on top. The hair at the sides, below eyebrow level, stays exactly the same."}
for k, t in FACE.items(): EDIT[k + '_calm'] = t + "calm expression, mouth closed."; EDIT[k + '_happy'] = t + HAPPY; EDIT[k + '_angry'] = t + ANGRY
SHEET = """The attached picture is the reference portrait. Make ONE square image that is a sheet of {c} columns x {r} rows: the SAME portrait bust {n} times, one per equal-sized cell. In every cell the bust has exactly the same size, pose, position within the cell, head outline, ears, neck, shoulders, clothes, colours and light as the reference; it is complete, never cropped, and never touches a neighbouring cell: leave a clear strip of plain background around every bust, also below it. Only the listed part changes from cell to cell.
Cells, left to right, top to bottom:
{cells}
Rendering: the same crisp chunky pixel art as the reference, no black outline, no blur, no gradients. Background: one flat solid blue (#3050D0) everywhere. No lines between cells, no text, no numbers, no frame.
"""
def sheets():
    a = [('happy', 'expression: ' + HAPPY), ('angry', 'expression: ' + ANGRY), ('thin', EDIT['thin'] + ' Expression calm as in the reference.'), ('perm', EDIT['perm'].replace('completely inside the canvas', 'completely inside its cell') + ' Expression calm as in the reference.')]
    b = [(k, FACE[k] + x) for k in FACE for x in ('calm, mouth closed.', HAPPY, ANGRY)]
    yield 'face', 2, 2, a, ''
    yield 'surgery', 3, 3, b, 'Hair, head outline and clothes are identical in all nine cells. The three cells of one row are the same new face with three expressions.\n'
if __name__ == '__main__':
    d = sys.argv[1]; os.makedirs(d + '/out', exist_ok=True); n = 0
    from PIL import Image; r = Image.open(os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/assets/gpt/body_j.png').convert('RGB'); r = r.crop((3, 3, r.width - 3, r.height)); r.resize((r.width * 3, r.height * 3), Image.LANCZOS).save(d + '/ref_suit.png')      # f_base 에 -i 로 넣는 정장 참고
    for w, who in WHO.items():
        open(f'{d}/{w}_base.txt', 'w').write(RULE.format(out=w + '_base') + BASE.format(who=who) + (REF if w == 'f' else '')); n += 1
        open(f'{d}/{w}_redo.txt', 'w').write(RULE.format(out=w + '_base') + REDO.format(young=YOUNG[w], size=SIZE[w])); n += 1
        for s, c, r, L, more in sheets(): open(f'{d}/{w}_{s}.txt', 'w').write(RULE.format(out=f'{w}_{s}') + SHEET.format(c=c, r=r, n=c * r, cells='\n'.join(f'{i + 1}. {t}' for i, (_, t) in enumerate(L))) + more); n += 1
        for e, t in EDIT.items(): open(f'{d}/{w}_{e}.txt', 'w').write(RULE.format(out=f'{w}_{e}') + KEEP + t + "\nEverything outside that must stay pixel-for-pixel in place.\n"); n += 1
    print(n, '개')
