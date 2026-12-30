# -*- coding: utf-8 -*-
"""한글이 내주는 HWPML(GetTextFile 의 "HWPML2X") → 글 줄과 표.

글("TEXT")로만 읽으면 표가 칸마다 줄이 바뀐 글이 되어 어느 칸의 글인지 알 수 없다. HWPML 에는 표의 줄·칸·합친 칸·너비가 그대로 있다
(한컴 공개 문서 '한글문서파일형식 3.0 HWPML': TABLE > ROW > CELL[RowAddr ColAddr RowSpan ColSpan Width] > PARALIST > P > TEXT > CHAR).
읽은 문서 조각은 '줄(str) 또는 표(Grid)'의 목록이다. 양식 파일(hwpx)의 표도 grid_of 로 같은 꼴로 읽어 서로 견준다."""
import collections
import re

from lxml import etree

from .package import HP, own_text

_IN_CHAR = {"TAB": "\t", "LINEBREAK": "\n", "HYPEN": "-", "NBSPACE": " ", "FWSPACE": " "}
_ALIGN = {"Justify": "JUSTIFY", "Left": "LEFT", "Right": "RIGHT", "Center": "CENTER"}


class Cell:
    """표의 칸 하나: 자리(r 줄, c 칸), 합친 수(rs, cs), 너비 w, 안의 글과 표(blocks), 양식 파일의 칸이면 그 요소(el), 글 맞춤(align, 모르면 None)"""
    __slots__ = ("r", "c", "rs", "cs", "w", "blocks", "el", "align")

    def __init__(self, r, c, rs, cs, w, blocks, el=None, align=None):
        self.r, self.c, self.rs, self.cs, self.w, self.blocks, self.el, self.align = r, c, max(1, rs), max(1, cs), w, blocks, el, align

    @property
    def lines(self):
        return lines(self.blocks)

    @property
    def own(self):
        """칸에 바로 적은 줄(칸 안에 든 표의 글은 빼고)"""
        return [b for b in self.blocks if isinstance(b, str)]


class Grid:
    """표 하나. 칸의 자리는 0부터(표의 일부만 골랐어도 첫 칸이 0, 0)"""
    __slots__ = ("cells", "rows", "cols")

    def __init__(self, cells):
        r0, c0 = min(x.r for x in cells), min(x.c for x in cells)
        for x in cells:
            x.r, x.c = x.r - r0, x.c - c0
        self.cells = sorted(cells, key=lambda x: (x.r, x.c))
        self.rows, self.cols = max(x.r + x.rs for x in cells), max(x.c + x.cs for x in cells)

    def by_row(self):
        """줄마다 그 줄에서 시작하는 칸들"""
        out = [[] for _ in range(self.rows)]
        for x in self.cells:
            out[x.r].append(x)
        return out

    def widths(self):
        """칸마다의 너비: 합치지 않은 칸의 너비, 없으면 그 칸이 든 합친 칸을 나눈 것"""
        out = [0] * self.cols
        for x in sorted(self.cells, key=lambda x: x.cs):
            free = [c for c in range(x.c, x.c + x.cs) if not out[c]]
            for c in free:
                out[c] = max(1, (x.w - sum(out[x.c:x.c + x.cs])) // len(free))
                free = free[1:]
        return out


def lines(blocks):
    """표의 칸도 모두 줄로 푼 글(줄 차례로, 칸마다) — 글로만 읽었을 때와 같은 차례"""
    out = []
    for b in blocks:
        out += [x for c in b.cells for x in lines(c.blocks)] if isinstance(b, Grid) else [b]
    return out


# ------------------------------------------------------------------ 한글에서 읽은 HWPML
def _char(el):
    out = [el.text or ""]
    for x in el:
        out += [_IN_CHAR.get(x.tag, "") if isinstance(x.tag, str) else "", x.tail or ""]
    return "".join(out)


_EXTRA = ((), ("box",), ("box", "note"), ("box", "note", "page"))        # 본문 밖의 글: 글상자·개체 설명 / 각주·미주 / 머리말·꼬리말
_NOTE = {"FOOTNOTE": "note", "ENDNOTE": "note", "HEADER": "page", "FOOTER": "page"}


def _paragraph(p, extra):
    """문단 하나 → [줄 …, 표 …]. extra: 본문 밖의 글 가운데 넣을 것(_EXTRA)"""
    text, objects = [], []
    for run in p.findall("TEXT"):
        for x in run:
            if x.tag == "CHAR":
                text.append(_char(x))
            elif x.tag == "TABLE":
                objects += _table(x, extra)
            elif x.tag == "COMPOSE":                                      # 글자 겹치기
                text.append("".join(x.itertext()))
            elif x.tag == "DUTMAL":                                       # 덧말이 붙은 글
                text.append(x.findtext("MAINTEXT") or "")
            elif x.tag in _NOTE:
                objects += _paragraphs(x, extra) if _NOTE[x.tag] in extra else []
            elif "box" in extra and isinstance(x.tag, str):
                objects += [b for box in x.iter("DRAWTEXT", "CAPTION") for b in _paragraphs(box, extra)]
    text = "".join(text)
    return (text.split("\n") if text.strip() or not objects else []) + objects


def _paragraphs(el, extra):
    """요소 바로 아래(또는 그 안의 PARALIST)의 문단들"""
    return [b for q in el.findall("PARALIST/P") + el.findall("P") for b in _paragraph(q, extra)]


def _table(t, extra):
    cells = []
    for r, row in enumerate(t.findall("ROW")):
        for c, x in enumerate(row.findall("CELL")):
            r0, c0, rs, cs, w = (int(x.get(k) or d) for k, d in (("RowAddr", r), ("ColAddr", c), ("RowSpan", 1), ("ColSpan", 1), ("Width", 0)))
            shape = next((p.get("ParaShape") for p in x.findall("PARALIST/P") + x.findall("P") if "".join(p.itertext()).strip()), None)
            cells.append(Cell(r0, c0, rs, cs, w, _paragraphs(x, extra), align=shape))      # 문단 모양 번호 → 맞춤 이름은 from_export 에서
    head = _paragraphs(t.find("SHAPEOBJECT/CAPTION"), extra) if "box" in extra and t.find("SHAPEOBJECT/CAPTION") is not None else []
    return head + ([Grid(cells)] if cells else [])


def _grids(blocks):
    """표와 그 칸 안에 든 표까지 모두"""
    for b in blocks:
        if isinstance(b, Grid):
            yield b
            for c in b.cells:
                yield from _grids(c.blocks)


def _letters(text):
    return collections.Counter(re.sub(r"[^0-9A-Za-z가-힣]", "", text))


_HEADING = re.compile(r"\s*(?:[^\w\s?]|[①-⑳⑴-⒇ⅰ-ⅻⅠ-Ⅻ㉠-㉻ⓐ-ⓩ❶-❿][.)]?|\(?(?:\d{1,3}|[가-힣A-Za-z])[.)]|제\s?\d{1,3}\s?[조장절항관]\.?)\s*")


def _headings(blocks, plain):
    """한글이 만들어 붙이는 문단 번호·글머리표('1.' · '가.' · '◦')는 HWPML 의 글에 없다. 글로 읽은 것(plain)의 같은 줄 앞에 있으면 되살린다"""
    rows, k = [x.rstrip() for x in plain.replace("\r", "").split("\n")], 0

    def walk(parts):
        nonlocal k
        for i, b in enumerate(parts):
            if isinstance(b, Grid):
                for c in b.cells:
                    walk(c.blocks)
                continue
            want = "".join(b.split())
            for j in range(k, min(k + 30, len(rows))) if want else ():
                m = _HEADING.match(rows[j])
                if "".join(rows[j].split()) == want or _letters(rows[j]) == _letters(b) and not m:
                    k = j + 1
                    break
                if m and "".join(rows[j][m.end():].split()) == want:
                    parts[i], k = rows[j], j + 1
                    break
    walk(blocks)
    return blocks


def from_export(xml, plain):
    """GetTextFile("HWPML2X") 로 읽은 글 → [줄 | Grid] / 표가 없으면 None. plain(같은 곳을 글로 읽은 것)의 글자가 하나라도 빠졌거나
    plain 보다 훨씬 많은 글이 읽혔으면 ValueError — 그때는 plain 을 쓴다(글을 잃거나 고르지 않은 글이 섞이지 않게)"""
    body = re.sub("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", re.sub(r"^\ufeff?\s*<\?xml.*?\?>", "", xml or "", flags=re.S))
    try:
        root = etree.fromstring(body.encode("utf-8", "ignore"), etree.XMLParser(huge_tree=True, recover=True, resolve_entities=False, no_network=True))
    except etree.XMLSyntaxError as e:
        raise ValueError("HWPML 을 읽지 못했어요: %s" % e)
    want, gone = _letters(plain), None
    for extra in _EXTRA:
        blocks = _headings([b for sec in (root.iterfind(".//SECTION") if root is not None else ()) for b in _paragraphs(sec, extra)], plain)
        have = _letters("".join(lines(blocks)))
        gone = want - have
        if not gone:
            if sum((have - want).values()) > 20 + sum(want.values()) // 10:
                raise ValueError("고른 곳보다 많은 글이 읽혔어요")
            names = {e.get("Id"): _ALIGN.get(e.get("Align") or "Justify") for e in (root.iter("PARASHAPE") if root is not None else ())}
            for c in (c for g in _grids(blocks) for c in g.cells):
                c.align = names.get(c.align)
            return blocks if any(isinstance(b, Grid) for b in blocks) else None
    raise ValueError("HWPML 에서 빠진 글자가 있어요: %s" % "".join(gone)[:40])


# ------------------------------------------------------------------ 양식 파일(hwpx)의 표
def grid_of(tbl):
    cells = []
    for tr in tbl.findall(HP + "tr"):
        for tc in tr.findall(HP + "tc"):
            ad, sp = tc.find(HP + "cellAddr"), tc.find(HP + "cellSpan")
            blocks = []
            for p in tc.find(HP + "subList").findall(HP + "p"):
                inner = [t for t in p.iter(HP + "tbl") if next(t.iterancestors(HP + "p")) is p]
                blocks += (own_text(p).split("\n") if own_text(p).strip() or not inner else []) + [grid_of(t) for t in inner]
            cells.append(Cell(int(ad.get("rowAddr")), int(ad.get("colAddr")), int(sp.get("rowSpan")), int(sp.get("colSpan")), int(tc.find(HP + "cellSz").get("width")), blocks, tc))
    return Grid(cells)
