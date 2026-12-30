# -*- coding: utf-8 -*-
"""제목 칸과 그 아래 '- 세부' 칸이 옆으로 나란한 표(간부회의 현안업무의 '□ 추 진 방 향' 3칸 표)의 글을 읽고 쓴다.

글로 적을 때는 제목 줄 아래에 '- 세부' 줄을 적는다(칸과 칸 사이에는 빈 줄을 두어도 된다).
양식에 들어 있는 글과 같은 줄은 원본 그대로(글자 모양 조각까지) 두고, 바뀐 줄만 그 칸의 글자 모양으로 다시 쓴다."""
import math
import re

from . import package as P
from .package import HP, clone, own_text

_ITEM = re.compile(r"^[-–—−ㅡ·ㆍ‧•▸‣▷►*]\s*")
_MARK = re.compile(r"^(?:[◦●▪▫ㅇ]|○(?!○))\s*")
_HEADING = re.compile(r"^\s*[□■ㅁ▣]\s*")


def norm(s):
    """제목 견주기: 앞의 □ 와 띄어쓰기를 뺀 글"""
    return re.sub(r"\s", "", _HEADING.sub("", s or ""))


def parse(text):
    """'제목 줄 + - 세부 줄' 글 → [(제목, [세부 …])]"""
    out = []
    for line in (text or "").replace("\r", "").split("\n"):
        s = line.strip()
        m = _ITEM.match(s)
        if m:
            if not out:
                out.append(("", []))
            if s[m.end():]:
                out[-1][1].append(s[m.end():])
        elif s:
            out.append((_MARK.sub("", s), []))
    return out


def to_text(boxes):
    return "\n\n".join("\n".join([h] + ["- " + i for i in items]) for h, items in boxes)


def from_export(text, known=()):
    """한글에서 읽어 온 글 → [(제목, [세부 …])] / 이런 표가 아니면 None.
    ① 제목 칸이 모두 나온 뒤 세부 칸이 차례로 나온 글: 한글은 표를 줄 차례로, 칸마다 줄을 바꿔(또는 탭으로) 내준다. 좁은 빈 칸은 빈 줄이 된다.
    ② 제목마다 세부가 이어진 글. known: 양식에 들어 있는 글 — 칸이 바뀌는 곳을 알 수 없을 때 같은 글이 어느 칸이었는지 찾는다"""
    toks, cut, blank = [], False, 0                        # (세부인지, 글, 앞에서 칸이 바뀌었는지, 앞의 빈 칸 수, 글머리가 있던 제목인지)
    for line in (text or "").replace("\r", "").split("\n"):
        for k, cell in enumerate(line.split("\t")):
            s = cell.strip()
            cut = cut or k > 0
            if not s:
                blank += 1
                continue
            m = _ITEM.match(s)
            body = s[m.end():] if m else _MARK.sub("", s)
            if body:
                toks.append((bool(m), body, cut or blank > 0, blank, not m and body != s))
                cut, blank = False, 0
    kinds = "".join("i" if t[0] else "h" for t in toks)
    heads = [t for t in toks if not t[0]]
    n = len(heads)
    if re.fullmatch(r"(?:hi+){2,5}", kinds):
        out = parse("\n".join(("- " if t[0] else "") + t[1] for t in toks))
        return out if all(len(h) <= 24 and all(len(i) <= 30 for i in items) for h, items in out) else None      # 긴 문장은 칸에 넣을 글이 아니다
    if not re.fullmatch(r"h{2,8}i+", kinds) or any(t[4] for t in heads):
        return None
    items, narrow = toks[n:], all(t[3] for t in heads[1:])                            # narrow: 칸 사이에 좁은 빈 칸이 있는 표
    at, where = items[0][3] // 2 if narrow else 0, []
    for k, t in enumerate(items):
        if k and t[2]:
            at += 1 + max(0, t[3] - 1) // 2 if narrow else 1
        where.append(at)
    if max(where) >= n or len(set(where)) == 1 or not narrow and len(set(where)) != n:
        where = _by_known([t[1] for t in items], [t[1] for t in heads], known) or _evenly(len(items), n)
    return [(h[1], [t[1] for t, w in zip(items, where) if w == k]) for k, h in enumerate(heads)]


def from_grid(g):
    """칸까지 읽은 표(hwpml.Grid) → [(제목, [세부 …])] / 제목 줄과 그 아래 '- 세부' 칸이 나란한 표가 아니면 None. '-' 없이 이어진 줄은 앞 세부에 붙인다"""
    if g.rows != 2 or any(c.rs > 1 for c in g.cells):
        return None
    heads, below = ([(c.c, [x.strip() for x in c.lines if x.strip()]) for c in row] for row in g.by_row())
    heads, below = {c: " ".join(x) for c, x in heads if x}, {c: x for c, x in below if x}
    if not heads or len(heads) > 8 or not set(below) <= set(heads) or not all(_ITEM.match(x[0]) for x in below.values()):
        return None
    out = []
    for c, head in sorted(heads.items()):
        items = []
        for x in below.get(c, ()):
            m = _ITEM.match(x)
            if m:
                items.append(x[m.end():])
            else:
                items[-1] = (items[-1] + " " + x).strip()
        out.append((_MARK.sub("", head), [i for i in items if i]))
    return out


def _by_known(items, heads, known):
    if [norm(h) for h in heads] != [norm(h) for h, _items in known]:
        return None
    box = {norm(i): k for k, (_h, its) in enumerate(known) for i in its}
    out, last = [], 0
    for i in items:
        last = max(last, box.get(norm(i), last))
        out.append(last)
    return out


def _evenly(count, n):
    size, more = divmod(count, n)
    return [k for k in range(n) for _ in range(size + (k < more))]


# ------------------------------------------------------------------ 표에 쓰기
def find(section, heading):
    """제목 줄('□ 추 진 방 향')과 바로 아래 표 → (제목 문단, 표 문단, 표) / 없으면 None"""
    ps = section.findall(HP + "p")
    for a, b in zip(ps, ps[1:]):
        tbl = next(b.iter(HP + "tbl"), None)
        if tbl is not None and norm(own_text(a)) == norm(heading):
            return a, b, tbl
    return None


def fill(pkg, field, value):
    """양식의 표를 value(글)로 채운다. 들어 있던 글 그대로면 손대지 않고, None 이면 제목 줄과 표를 뺀다(본문에 따로 썼을 때)"""
    hit = find(pkg.section(0), field["heading"])
    if hit is None or value is not None and _same(value, field.get("default")):
        return
    if value is None:
        for p in hit[:2]:
            if not list(p.iter(HP + "secPr")):
                p.getparent().remove(p)
        return
    write(pkg, hit[2], parse(value))


def _same(a, b):
    return [(norm(h), [norm(i) for i in items]) for h, items in parse(a)] == [(norm(h), [norm(i) for i in items]) for h, items in parse(b)]


def _paras(tc):
    return tc.find(HP + "subList").findall(HP + "p")


def _columns(tbl, n):
    """칸 묶음을 n 개로: 남으면 뒤에서 빼고, 모자라면 마지막 묶음을 본떠 더한다. 표 전체 너비는 그대로"""
    rows = [tr.findall(HP + "tc") for tr in tbl.findall(HP + "tr")]
    if len(rows[0]) == 2 * n - 1:
        return
    width = [int(tc.find(HP + "cellSz").get("width")) for tc in rows[0]]
    total, gap = sum(width), width[1]
    each = (total - gap * (n - 1)) // n
    for tr, tcs in zip(tbl.findall(HP + "tr"), rows):
        for tc in tcs[2 * n - 1:]:
            tr.remove(tc)
        for _ in range(n - (len(tcs) + 1) // 2):
            tr.append(clone(tcs[1]))
            tr.append(clone(tcs[-1]))
        for c, tc in enumerate(tr.findall(HP + "tc")):
            tc.find(HP + "cellAddr").set("colAddr", str(c))
            tc.find(HP + "cellSz").set("width", str(gap if c % 2 else each if c < 2 * n - 2 else total - (each + gap) * (n - 1)))
    tbl.set("colCnt", str(2 * n - 1))


def write(pkg, tbl, boxes):
    from .pagecheck import Styles
    st = Styles(pkg)
    trs = tbl.findall(HP + "tr")
    shapes = [sorted({r.get("charPrIDRef") for tc in tr.findall(HP + "tc")[::2] for p in _paras(tc) for r in p.findall(HP + "run") if r.findall(HP + "t")},
                     key=lambda c: -st.char[c]["spacing"]) for tr in trs]      # 줄마다 원본이 쓴 글자 모양(자간이 넓은 것부터)
    empty = not boxes
    boxes = boxes or [("", [])] * ((len(trs[0].findall(HP + "tc")) + 1) // 2)
    _columns(tbl, len(boxes))
    for tr, cps, r in zip(trs, shapes, (0, 1)):
        height = 0
        for tc, (head, items) in zip(tr.findall(HP + "tc")[::2], boxes):
            ps = _paras(tc)
            lines = [head] if r == 0 else ["- "] * len(ps) if empty else ["- " + i for i in items] or [""]
            for p in ps[len(lines):]:
                p.getparent().remove(p)
            while len(ps) < len(lines):
                ps.append(clone(ps[-1]))
                ps[-2].addnext(ps[-1])
            mg = tc.find(HP + "cellMargin")
            room = int(tc.find(HP + "cellSz").get("width")) - int(mg.get("left")) - int(mg.get("right"))
            tall = int(mg.get("top")) + int(mg.get("bottom"))
            for p, line in zip(ps, lines):
                if norm(own_text(p)) != norm(line) or not line.strip():
                    P.set_par_runs(p, [(_fit(st, cps, line, room), line)])
                cp = next(x.get("charPrIDRef") for x in p.findall(HP + "run"))
                rows = max(1, math.ceil(_width(st.char[cp], line) / room))
                tall += rows * st.char[cp]["h"] * st.para[p.get("paraPrIDRef")]["ls"] // 100
            height = max(height, tall)
        for tc in tr.findall(HP + "tc"):
            sz = tc.find(HP + "cellSz")
            sz.set("height", str(max(int(sz.get("height")), height)))
    tbl.find(HP + "sz").set("height", str(sum(int(tr.find(HP + "tc").find(HP + "cellSz").get("height")) for tr in trs)))


def _width(c, text):
    return sum(1 if ord(x) >= 0x1100 else 0.5 for x in text) * c["h"] * c["ratio"] / 100 * (100 + c["spacing"]) / 100


def _fit(st, cps, text, room):
    """원본이 이 줄에 쓴 글자 모양 가운데 한 줄에 들어가는 것(자간을 덜 줄인 것부터), 없으면 가장 줄인 것"""
    return next((c for c in cps if _width(st.char[c], text) <= room), cps[-1])
