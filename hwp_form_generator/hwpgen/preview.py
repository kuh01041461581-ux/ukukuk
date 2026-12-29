# -*- coding: utf-8 -*-
"""넣기 전 미리보기: 만들 양식의 앞쪽을 글자·표 크기대로 대략 그려 보여 준다(한글 화면과 똑같지는 않고 배치·표·글 크기를 가늠하는 용도).
양식 묶음에서 읽은 '만드는 순서'(recipe.extract)를 PIL 로 그린다."""
import functools
import io
import os
import unicodedata

from . import recipe, registry

PX = 1.25            # 1pt 당 화면 픽셀
MAX_PAGES = 3


# 함께 넣어 둔 글꼴에 없는 글자를 빌려 쓸 글꼴(한글이 깔린 PC 에 있는 것부터)
_WIN_FONTS = (("malgun.ttf", "malgunbd.ttf"), ("HANBatang.ttf", "HANBatangB.ttf"), ("HANDotum.ttf", "HANDotumB.ttf"), ("seguisym.ttf", "seguisym.ttf"),
              ("batang.ttc", "batang.ttc"), ("gulim.ttc", "gulim.ttc"))
# 글꼴에 없어도 모양을 그려서 보여 주는 글자. 한컴 전용 기호: U+F012B 서명란의 (인), U+F02EA 빈 네모, U+F02B1~ 네모 숫자, U+F02CE~ 까만 동그라미 숫자
_SHAPES = {"\U000F012B": ("ring", "인"), "㊞": ("ring", "인"), "\U000F02EA": ("box", ""), "☐": ("box", ""), "☑": ("box", "✓"), "▸": ("tri", ""), "‣": ("tri", ""),
           "►": ("tri", ""), "▹": ("tri", "o"), "∙": ("dot", ""), "․": ("dot", ""), "‧": ("dot", "")}
_SHAPES.update({chr(0xF02CD + n): ("disc", str(n)) for n in range(1, 21)})
_SHAPES.update({chr(0xF02B0 + n): ("box", str(n)) for n in range(1, 21)})
_SHAPES.update({ch: ("disc", str(n)) for n, ch in enumerate("❶❷❸❹❺❻❼❽❾❿", 1)})


def _paths(bold):
    d = os.path.join(registry.app_dir(), "assets", "fonts")
    yield os.path.join(d, "NotoSansKR-Bold.otf" if bold else "NotoSansKR-Regular.otf")
    w = os.path.join(os.environ.get("WINDIR") or r"C:\Windows", "Fonts")
    for pair in _WIN_FONTS:
        yield os.path.join(w, pair[1 if bold else 0])


@functools.lru_cache(maxsize=256)
def _load(path, size):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(path, size)
    except Exception:                                      # noqa: BLE001
        return None


@functools.lru_cache(maxsize=None)
def _drawn(path, ch):
    """글꼴로 그 글자를 그린 모양(없는 글자는 모두 같은 모양으로 나온다)"""
    from PIL import Image, ImageDraw
    im = Image.new("L", (48, 48))
    ImageDraw.Draw(im).text((8, 4), ch, font=_load(path, 28), fill=255)
    return im.tobytes()


@functools.lru_cache(maxsize=None)
def _path_for(ch, bold):
    """그 글자가 들어 있는 글꼴 파일 / 어디에도 없으면 None"""
    for path in _paths(bold):
        if _load(path, 28) is not None and _drawn(path, ch) != _drawn(path, "\U0010FFFD"):
            return path
    return None


class _Pen:
    """한 크기의 글씨: 글자마다 그 글자가 있는 글꼴을 고르고, 글꼴에 없는 기호는 모양을 그린다"""

    def __init__(self, size_px, bold=False):
        from PIL import ImageFont
        self.size, self.bold = max(6, int(size_px)), bold
        self.main = _load(next(_paths(bold)), self.size) or ImageFont.load_default()
        self.widths = {}

    def of(self, ch):
        """(글꼴, None) 또는 (None, 모양)"""
        if ch in _SHAPES:
            return None, _SHAPES[ch]
        if ch.isspace() or unicodedata.category(ch) in ("Zs", "Cf"):
            return self.main, None
        path = _path_for(ch, self.bold)
        f = _load(path, self.size) if path else None
        return (f, None) if f is not None else (self.main, None) if ch.isascii() else (None, ("box", ""))

    def width(self, ch):
        if ch not in self.widths:
            f, shape = self.of(ch)
            self.widths[ch] = f.getlength(ch) if f is not None else self.size * (0.5 if shape[0] in ("dot", "tri") else 1.0)
        return self.widths[ch]

    def length(self, text):
        return sum(map(self.width, text))

    def wrap(self, text, width):
        lines = []
        for para in (text or "").replace("\t", "    ").split("\n"):
            cur, used = "", 0
            for ch in para:
                w = self.width(ch)
                if used + w > width and cur:
                    lines.append(cur)
                    cur, used = "", 0
                cur, used = cur + ch, used + w
            lines.append(cur)
        return lines

    def draw(self, d, x, y, text, fill):
        try:
            base = y + self.main.getmetrics()[0]
        except AttributeError:                             # 글꼴 파일을 못 읽어 기본 글꼴로 그릴 때
            d.text((x, y), text, font=self.main, fill=fill)
            return
        run, font = "", None
        for ch in text + "\0":
            f, shape = (None, None) if ch == "\0" else self.of(ch)
            if run and f is not font:
                d.text((x, base), run, font=font, fill=fill, anchor="ls")
                x += self.length(run)
                run = ""
            font = f
            if f is not None:
                run += ch
            elif shape:
                self.shape(d, x, base, shape, fill)
                x += self.width(ch)

    def shape(self, d, x, base, shape, fill):
        kind, inner = shape
        s, w = self.size, 2 if self.bold and self.size > 14 else 1
        x0, y0, x1, y1 = x + s * 0.06, base - s * 0.82, x + s * 0.94, base + s * 0.06
        if kind == "dot":
            r, cx, cy = max(1, s * 0.07), x + s * 0.25, base - s * 0.36
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)
            return
        if kind == "tri":
            pts = [(x + s * 0.08, base - s * 0.62), (x + s * 0.44, base - s * 0.38), (x + s * 0.08, base - s * 0.14)]
            d.polygon(pts, outline=fill, fill=None if inner else fill)
            return
        if kind == "disc":
            d.ellipse((x0, y0, x1, y1), fill=fill)
        elif kind == "ring":
            d.ellipse((x0, y0, x1, y1), outline=fill, width=w)
        else:
            d.rectangle((x0, y0, x1, y1), outline=fill, width=w)
        if inner == "✓":
            d.line([(x + s * 0.24, base - s * 0.40), (x + s * 0.44, base - s * 0.16), (x + s * 0.78, base - s * 0.64)], fill=fill, width=max(1, int(s * 0.09)))
        elif inner:
            small = _Pen(s * (0.56 if len(inner) == 1 else 0.44), self.bold)
            d.text(((x0 + x1) / 2, (y0 + y1) / 2), inner, font=small.main, anchor="mm", fill=(255, 255, 255) if kind == "disc" else fill)


@functools.lru_cache(maxsize=128)
def _pen(size_px, bold=False):
    return _Pen(size_px, bold)


def _rgb(c, default=(0, 0, 0)):
    try:
        c = (c or "").lstrip("#")
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:                                      # noqa: BLE001
        return default


class _Canvas:
    def __init__(self, page):
        from PIL import Image, ImageDraw
        self.Image, self.ImageDraw = Image, ImageDraw
        self.pw, self.ph = 59528, 84188                    # A4 (HWPUNIT)
        self.m = {"left": 5669, "right": 5669, "top": 5669, "bottom": 4252, "header": 2835, "footer": 2835}
        if page:
            self.pw, self.ph = int(page.get("width", self.pw)), int(page.get("height", self.ph))
            for k in self.m:
                if k in page:
                    self.m[k] = int(page[k])
        self.pages = []
        self.new_page()

    def u(self, v):                                         # HWPUNIT → 픽셀
        return v / 100.0 * PX

    def new_page(self):
        if len(self.pages) >= MAX_PAGES:
            self.im = None
            return False
        self.im = self.Image.new("RGB", (int(self.u(self.pw)), int(self.u(self.ph))), "white")
        self.d = self.ImageDraw.Draw(self.im)
        self.pages.append(self.im)
        self.y = self.m["top"] + self.m["header"]
        self.bottom = self.ph - self.m["bottom"] - self.m["footer"]
        return True

    # ---- 글
    def text_height(self, runs, width_hwp, ps):
        size = max([r["cs"].get("h", 1000) for r in runs if r.get("text")] or [1000])
        text = "".join(r.get("text", "") for r in runs)
        avail = max(2000, width_hwp - ps.get("left", 0) - ps.get("right", 0))
        n = len(_pen(int(self.u(size) * 0.96)).wrap(text, self.u(avail))) if text else 1
        return int(n * size * ps.get("ls", 160) / 100.0) + ps.get("prev", 0) + ps.get("next", 0)

    def draw_text(self, x, y, width, runs, ps, clip_bottom=None):
        """한 문단 그리기 → 쓴 높이(HWPUNIT)"""
        text = "".join(r.get("text", "") for r in runs)
        size = max([r["cs"].get("h", 1000) for r in runs if r.get("text")] or [1000])
        main = next((r["cs"] for r in runs if r.get("text")), {})
        pen = _pen(int(self.u(size) * 0.96), bool(main.get("bold")))
        left = ps.get("left", 0)
        avail = max(2000, width - left - ps.get("right", 0))
        used = ps.get("prev", 0)
        step = int(size * ps.get("ls", 160) / 100.0)
        for ln in (pen.wrap(text, self.u(avail)) if text else [""]):
            if clip_bottom is not None and y + used > clip_bottom:
                break
            w = pen.length(ln)
            al = ps.get("align", "JUSTIFY")
            px = self.u(x + left) + {"CENTER": (self.u(avail) - w) / 2, "RIGHT": self.u(avail) - w}.get(al, 0)
            pen.draw(self.d, px, self.u(y + used), ln, _rgb(main.get("color")))
            used += step
        return used + ps.get("next", 0)

    # ---- 그림
    def draw_pic(self, step, x, y, w, h):
        box = tuple(int(self.u(v)) for v in (x, y, x + w, y + h))
        size = (max(1, box[2] - box[0]), max(1, box[3] - box[1]))
        try:
            pic = self.Image.open(io.BytesIO(self.images[step["img"]])).convert("RGBA").resize(size)
            self.im.paste(pic, box[:2], pic)
        except Exception:                                  # noqa: BLE001  못 읽는 그림 형식은 자리만 보인다
            self.d.rectangle(box, outline=(170, 170, 170), fill=(238, 240, 244))
            _pen(12).draw(self.d, box[0] + 8, box[1] + 8, "그림", (130, 130, 130))

    # ---- 칸 안의 것들(글·그림·표)
    def block(self, p, x, y, width, clip_bottom=None, draw=True):
        """칸 안의 한 덩어리를 그리고(draw) 높이(HWPUNIT)를 돌려준다"""
        if p.get("k") == "tbl":
            if draw:
                self.draw_table(p, x, y)
            return sum(p["rowh"])
        if p.get("k") == "pic":
            w, h = p.get("w") or 4000, p.get("h") or 4000
            k = min(1.0, (width + 400) / float(w))
            if draw:
                al = (p.get("para") or {}).get("align")
                self.draw_pic(p, x + {"CENTER": (width - w * k) / 2, "RIGHT": width - w * k}.get(al, 0), y, w * k, h * k)
            return int(h * k)
        ps = p.get("para") or {}
        return self.draw_text(x, y, width, p["runs"], ps, clip_bottom) if draw else self.text_height(p["runs"], width, ps)

    # ---- 표
    def fit_rows(self, step):
        """칸보다 내용이 크면 한글처럼 줄 높이를 늘린다"""
        colw, rowh = step["colw"], step["rowh"]
        for c in sorted(step["cells"], key=lambda c: c["rs"]):
            inner = max(1000, sum(colw[c["c"]:c["c"] + c["cs"]]) - 600)
            need = 0
            for p in c["paras"]:
                if p.get("k") == "tbl":
                    self.fit_rows(p)
                need += self.block(p, 0, 0, inner, draw=False)
            last = c["paras"][-1] if c["paras"] else {}
            if last.get("k") == "p":                       # 마지막 줄 아래의 줄 간격은 칸 높이에 들지 않는다
                size = max([r["cs"].get("h", 1000) for r in last["runs"] if r.get("text")] or [1000])
                need -= int(size * max(0, (last.get("para") or {}).get("ls", 160) - 100) / 100.0)
            rows = range(c["r"], min(len(rowh), c["r"] + c["rs"]))
            more = need + 200 - sum(rowh[r] for r in rows)
            if more > 0 and len(rows):
                rowh[rows[-1]] += more

    def draw_table(self, step, x, y):
        cols, rows = step["colw"], step["rowh"]
        xs = [x]
        for w in cols:
            xs.append(xs[-1] + w)
        ys = [y]
        for h in rows:
            ys.append(ys[-1] + h)
        for c in step["cells"]:
            x0, x1 = xs[c["c"]], xs[min(len(xs) - 1, c["c"] + c["cs"])]
            y0, y1 = ys[c["r"]], ys[min(len(ys) - 1, c["r"] + c["rs"])]
            box = (self.u(x0), self.u(y0), self.u(x1), self.u(y1))
            if c.get("fill") and c["fill"].lower() != "#ffffff":
                self.d.rectangle(box, fill=_rgb(c["fill"], (255, 255, 255)))
            bd = c.get("bd") or {}
            for side, line in (("l", (box[0], box[1], box[0], box[3])), ("r", (box[2], box[1], box[2], box[3])),
                               ("t", (box[0], box[1], box[2], box[1])), ("b", (box[0], box[3], box[2], box[3]))):
                if bd.get(side, ["SOLID"])[0] != "NONE":
                    self.d.line(line, fill=(90, 90, 90), width=1)
            inner = max(1000, x1 - x0 - 600)
            spare = y1 - y0 - sum(self.block(p, 0, 0, inner, draw=False) for p in c["paras"])
            ty = y0 + {"CENTER": max(100, spare // 2), "BOTTOM": max(100, spare - 200)}.get(c.get("va"), 200)
            for p in c["paras"]:
                ty += self.block(p, x0 + 300, ty, inner, clip_bottom=y1)
        return sum(rows)


def render_pages(pkg):
    """양식 묶음 → 미리보기 쪽 그림 목록(PIL, 앞쪽 몇 장)"""
    rc, images = recipe.extract(pkg, nested=True)
    cv = _Canvas(rc.get("page"))
    cv.images = images
    first = True
    for s in rc.get("steps", []):
        if cv.im is None:
            break
        ps = s.get("para") or {}
        width = cv.pw - cv.m["left"] - cv.m["right"]
        if s.get("pb") and not first:
            if not cv.new_page():
                break
        first = False
        if s["k"] == "p":
            h = cv.text_height(s["runs"], width, ps)
            if cv.y + h > cv.bottom and not cv.new_page():
                break
            cv.draw_text(cv.m["left"], cv.y, width, s["runs"], ps)
            cv.y += h
        elif s["k"] == "tbl":
            cv.fit_rows(s)
            h = sum(s["rowh"])
            if cv.y + h > cv.bottom and cv.y > cv.m["top"] + cv.m["header"] + 500 and not cv.new_page():
                break
            cv.draw_table(s, cv.m["left"], cv.y)
            cv.y += h
        elif s["k"] == "pic":
            w, h = s.get("w") or 6000, s.get("h") or 4000
            k = min(1.0, width / float(w), (cv.bottom - cv.m["top"]) / float(h))
            w, h = int(w * k), int(h * k)
            if cv.y + h > cv.bottom and not cv.new_page():
                break
            cv.draw_pic(s, cv.m["left"] + {"CENTER": (width - w) / 2, "RIGHT": width - w}.get(ps.get("align"), 0), cv.y, w, h)
            cv.y += h
    return cv.pages
