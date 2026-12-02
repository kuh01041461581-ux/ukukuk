# -*- coding: utf-8 -*-
"""넣기 전 미리보기: 만들 양식의 앞쪽을 글자·표 크기대로 대략 그려 보여 준다(한글 화면과 똑같지는 않고 배치·표·글 크기를 가늠하는 용도).
양식 묶음에서 읽은 '만드는 순서'(recipe.extract)를 PIL 로 그린다."""
import io
import os

from . import recipe, registry

PX = 1.25            # 1pt 당 화면 픽셀
MAX_PAGES = 3


def _font(size_px, bold=False):
    from PIL import ImageFont
    d = os.path.join(registry.app_dir(), "assets", "fonts")
    path = os.path.join(d, "NotoSansKR-Bold.otf" if bold else "NotoSansKR-Regular.otf")
    try:
        return ImageFont.truetype(path, max(6, int(size_px)))
    except Exception:                                      # noqa: BLE001
        return ImageFont.load_default()


def _wrap(draw, text, font, width):
    lines = []
    for para in (text or "").split("\n"):
        cur = ""
        for ch in para:
            if draw.textlength(cur + ch, font=font) > width and cur:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
        lines.append(cur)
    return lines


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
        f = _font(self.u(size) * 0.96)
        avail = max(2000, width_hwp - ps.get("left", 0) - ps.get("right", 0))
        n = len(_wrap(self.d, text, f, self.u(avail))) if text else 1
        return int(n * size * ps.get("ls", 160) / 100.0) + ps.get("prev", 0) + ps.get("next", 0)

    def draw_text(self, x, y, width, runs, ps, clip_bottom=None):
        """한 문단 그리기 → 쓴 높이(HWPUNIT)"""
        text = "".join(r.get("text", "") for r in runs)
        size = max([r["cs"].get("h", 1000) for r in runs if r.get("text")] or [1000])
        main = next((r["cs"] for r in runs if r.get("text")), {})
        f = _font(self.u(size) * 0.96, bool(main.get("bold")))
        left = ps.get("left", 0)
        avail = max(2000, width - left - ps.get("right", 0))
        used = ps.get("prev", 0)
        step = int(size * ps.get("ls", 160) / 100.0)
        for ln in (_wrap(self.d, text, f, self.u(avail)) if text else [""]):
            if clip_bottom is not None and y + used > clip_bottom:
                break
            w = self.d.textlength(ln, font=f)
            al = ps.get("align", "JUSTIFY")
            px = self.u(x + left) + {"CENTER": (self.u(avail) - w) / 2, "RIGHT": self.u(avail) - w}.get(al, 0)
            self.d.text((px, self.u(y + used)), ln, font=f, fill=_rgb(main.get("color")))
            used += step
        return used + ps.get("next", 0)

    # ---- 표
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
            ty = y0 + 200
            for p in c["paras"]:
                if p.get("k") == "p":
                    ty += self.draw_text(x0 + 300, ty, max(1000, x1 - x0 - 600), p["runs"], p.get("para") or {}, clip_bottom=y1)
        return sum(rows)


def render_pages(pkg):
    """양식 묶음 → 미리보기 쪽 그림 목록(PIL, 앞쪽 몇 장)"""
    rc, _imgs = recipe.extract(pkg)
    cv = _Canvas(rc.get("page"))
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
            h = sum(s["rowh"])
            if cv.y + h > cv.bottom and cv.y > cv.m["top"] + cv.m["header"] + 500 and not cv.new_page():
                break
            cv.draw_table(s, cv.m["left"], cv.y)
            cv.y += h
        elif s["k"] == "pic":
            h = min(s.get("h") or 4000, 20000)
            if cv.y + h > cv.bottom and not cv.new_page():
                break
            cv.d.rectangle((cv.u(cv.m["left"]), cv.u(cv.y), cv.u(cv.m["left"] + min(s.get("w") or 6000, width)), cv.u(cv.y + h)),
                           outline=(170, 170, 170), fill=(238, 240, 244))
            cv.d.text((cv.u(cv.m["left"]) + 8, cv.u(cv.y) + 8), "그림", font=_font(12), fill=(130, 130, 130))
            cv.y += h
    return cv.pages
