# -*- coding: utf-8 -*-
"""골라 둔 글의 표를 양식 틀에 들어 있는 같은 표로 옮긴다.

칸 수가 같고 이름 칸('사업명 | 예산액 | 비고')의 글이 같은 자리에 있으면 같은 표로 본다. 양식의 칸 모양은 그대로 두고 글만 넣으며,
고른 표에 줄이 더 있거나 모자라면 양식의 빈 줄을 본떠 더하거나 뺀다."""
import collections
import functools
import os
import re

from . import boxes
from . import package as P
from .hwpml import grid_of, lines
from .package import HP, Package, clone, own_text

_KEY = re.compile(r"\{\{(\w+)\}\}")


class Tables:
    """골라 둔 글에서 읽은 표들. own: 양식 틀의 같은 표로 옮길 것 [(틀의 표 번호, 고른 줄마다 틀의 줄 번호, Grid)] · body: 본문에 넣을 Grid 들 ·
    moved: 문서를 만들 때 양식의 표에 글을 넣은 칸 수"""
    def __init__(self):
        self.own, self.body, self.moved = [], [], 0


def tight(s):
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s or "")


def _names(g):
    """이름 칸들 {(줄, 칸): 글}. 숫자만 있는 칸(연번)이나 입력 자리({{…}})는 이름이 아니다"""
    out = {}
    for x in g.cells:
        text = "".join(x.own)
        if not _KEY.search(text) and re.search(r"[A-Za-z가-힣]", text):
            out[x.r, x.c] = tight(text)
    return out


# ------------------------------------------------------------------ 양식 틀의 표
@functools.lru_cache(maxsize=64)
def _frames(path, _mtime, heading):
    """양식 틀의 표 → [(차례 번호, Grid, 바로 위의 고정 줄들('□ 총괄표' · '(단위 : 천원)'), 바로 앞에 놓인 한 칸짜리 입력 상자의 칸 이름)].
    본문 자리가 든 틀, 따로 읽는 추진방향 표, 이름 칸이 없는 표는 뺀다"""
    sec = Package.load(path).section(0)
    apart = boxes.find(sec, heading) if heading else None
    out, above, box, k, body = [], [], "", -1, False
    for el in sec.iter(HP + "p", HP + "tbl"):
        inside = next(el.iterancestors(HP + "tc"), None) is not None
        if el.tag == HP + "p":
            text = own_text(el)
            body = body or text == "{{BODY}}"
            if text.strip() and not inside:
                above, box = [] if _KEY.search(text) else above + [text], ""
            continue
        k += 1
        g = grid_of(el)
        if _names(g) and "{{BODY}}" not in lines([g]) and not (apart and el is apart[2]):
            out.append((k, g, above, box))
        if not inside:
            above, box = [], next(iter(_KEY.findall("".join(lines([g]))) if body and len(g.cells) == 1 else ()), "")
    return out


def frames(form):
    path = os.path.join(form.folder, "template.hwpx")
    field = next((f for f in form.fields if f.get("type") == "boxes"), None)
    return _frames(path, os.path.getmtime(path), field and field["heading"])


Hit = collections.namedtuple("Hit", "k rows grid above box")               # 양식의 표 번호, 줄 맞추기, 양식의 표, 그 위의 고정 줄들, 앞의 입력 상자


def find(form, g, above, taken):
    """고른 표 g(바로 위의 글 above)와 같은 양식의 표 → Hit / 없으면 None. 같은 표가 여럿이면 위의 글이 같은 것, 이름이 더 맞는 것, 앞의 것부터"""
    best, hit = None, None
    for k, t, heads, box in frames(form):
        got = align(t, g) if k not in taken else None
        rank = got and (bool(heads) and tight(heads[-1]) == tight(above), got[0])
        if got and (best is None or rank > best):
            best, hit = rank, Hit(k, got[1], t, heads, box)
    return hit


def align(t, g):
    """양식의 표 t 와 고른 표 g 를 줄끼리 맞춘다 → (맞은 이름 칸의 비율, [g 의 줄마다 t 의 줄 번호]) / 같은 표가 아니면 None"""
    names = _names(t)
    if t.cols != g.cols or not names:
        return None
    have = {(x.r, x.c): tight("".join(x.own)) for x in g.cells}
    best = None
    for rows in ([list(range(t.rows))] if t.rows == g.rows else []) + [_by_names(t, g, names, have)]:
        right = sum(any(r == r0 and have.get((i, c)) == name for i, r in enumerate(rows)) for (r0, c), name in names.items())
        if best is None or right > best[0]:
            best = (right, rows)
    right, rows = best
    if right * 5 < len(names) * 3 or right < 2 and (len(names) > 1 or t.rows != g.rows or len(next(iter(names.values()))) < 2):
        return None
    return right / len(names), rows


def _by_names(t, g, names, have):
    """이름 줄('합 계' …)끼리 먼저 맞추고 그 사이의 줄은 양식의 빈 줄에 차례로. 모자라면 끝에서 두 번째 줄을 되풀이한다(마지막 줄은 테두리가 다르다)"""
    rows, i = [None] * g.rows, 0
    for r in sorted({r for r, _c in names}):
        want = [(c, v) for (r1, c), v in names.items() if r1 == r]
        j = next((j for j in range(i, g.rows) if sum(have.get((j, c)) == v for c, v in want) * 2 > len(want)), None)
        if j is not None:
            rows[j], i = r, j + 1
    k = 0
    while k < g.rows:
        if rows[k] is None:
            end = next((j for j in range(k, g.rows) if rows[j] is not None), g.rows)
            between = range(rows[k - 1] + 1 if k else 0, rows[end] if end < g.rows else t.rows)
            free = [r for r in between if not any(r == r1 for r1, _c in names)] or list(between) or [rows[k - 1] if k else 0]
            for n in range(end - k):
                rows[k + n] = free[-1] if n == end - k - 1 else free[n] if n < len(free) - 1 else free[max(0, len(free) - 2)]
            k = end
        k += 1
    return rows


def values(t, rows, g):
    """양식의 표에서 입력 자리({{key}})가 든 칸에 고른 표가 적은 값 → {key: 값}"""
    at, out = {(x.r, x.c): x for x in t.cells}, {}
    for x in g.cells:
        y = at.get((rows[x.r], x.c))
        want = "\n".join(y.own) if y and rows.index(rows[x.r]) == x.r else ""
        if not _KEY.search(want):
            continue
        parts = [r"\s*".join(map(re.escape, "".join(s.split()))) for s in _KEY.split(want)[::2]]
        m = re.fullmatch(r"\s*" + r"\s*(.*?)\s*".join(parts) + r"\s*", "\n".join(x.own), re.S)
        for key, value in zip(_KEY.findall(want), m.groups() if m else ()):
            if value.strip():
                out.setdefault(key, value.strip())
    return out


# ------------------------------------------------------------------ 양식의 표에 넣기
def put(tbl, rows, g, idgen):
    """양식의 표 tbl 에 고른 표 g 의 글을 넣는다 → 글을 넣은 칸 수. 줄 수나 합친 칸이 다르면 양식의 칸을 본떠 줄을 다시 만든다"""
    t = grid_of(tbl)
    if rows == list(range(t.rows)) and [(x.r, x.c, x.rs, x.cs) for x in t.cells] == [(x.r, x.c, x.rs, x.cs) for x in g.cells]:
        return sum(_write(y.el, x.own) for x, y in zip(g.cells, t.cells))
    cover = {(r, c): y for y in t.cells for r in range(y.r, y.r + y.rs) for c in range(y.c, y.c + y.cs)}
    widths = t.widths()
    old = tbl.findall(HP + "tr")
    at, made, n = tbl.index(old[0]), [], 0
    for i, row in enumerate(g.by_row()):
        tr = clone(old[rows[i]])
        for tc in tr.findall(HP + "tc"):
            tr.remove(tc)
        for x in row:
            y = cover[rows[i], x.c]
            tc = clone(y.el)
            size = tc.find(HP + "cellSz")
            if (x.c, x.cs) != (y.c, y.cs):
                size.set("width", str(sum(widths[x.c:x.c + x.cs])))
            size.set("height", str(int(size.get("height")) // y.rs * x.rs))
            for tag, vals in (("cellAddr", {"rowAddr": i, "colAddr": x.c}), ("cellSpan", {"rowSpan": x.rs, "colSpan": x.cs})):
                for key, v in vals.items():
                    tc.find(HP + tag).set(key, str(v))
            n += _write(tc, x.own, again=rows.index(rows[i]) != i)
            tr.append(tc)
        made.append(tr)
    for tr in old:
        tbl.remove(tr)
    for i, tr in enumerate(made):
        tbl.insert(at + i, tr)
    for zone in tbl.iter(HP + "cellzone"):                                # 바탕색 구역도 옮긴 줄에 맞춘다
        for key, pick in (("startRowAddr", min), ("endRowAddr", max)):
            zone.set(key, str(pick([i for i, r in enumerate(rows) if r == int(zone.get(key))] or [min(int(zone.get(key)), g.rows - 1)])))
    tbl.set("rowCnt", str(g.rows))
    tbl.find(HP + "sz").set("height", str(sum(min(int(y.el.find(HP + "cellSz").get("height")) // y.rs for y in t.cells if y.r <= r < y.r + y.rs) for r in rows)))
    idgen.renew(tbl)
    return n


def _write(tc, texts, again=False):
    """칸의 글을 바꾼다 → 바꿨으면 1. 같은 글이거나 입력 자리({{…}})가 있는 칸은 그대로 둔다. again: 되풀이해 만든 줄(입력 자리에도 글을 적는다)"""
    sub = tc.find(HP + "subList")
    ps = [p for p in sub.findall(HP + "p") if not any(True for _ in p.iter(HP + "tbl", HP + "pic", HP + "container"))]
    old = [own_text(p) for p in ps]
    if not ps or any(map(_KEY.search, old)) and not again or [tight(x) or x.strip() for x in old if x.strip()] == [tight(x) or x.strip() for x in texts if x.strip()]:
        return 0
    if len(ps) < len(sub.findall(HP + "p")):                              # 그림·표가 든 칸: 글 줄이 하나씩 맞을 때만
        texts = [x for x in texts if x.strip()]
        ps = [p for p, x in zip(ps, old) if x.strip()]
        if len(ps) != len(texts):
            return 0
    texts = texts or [""]
    for p in ps[len(texts):]:
        sub.remove(p)
    while len(ps) < len(texts):
        ps.append(clone(ps[-1]))
        ps[-2].addnext(ps[-1])
    for p, text in zip(ps, texts):
        if own_text(p) != text:
            runs = p.findall(HP + "run")
            cp = next((r.get("charPrIDRef") for r in runs if P.run_text(r).strip()), runs[0].get("charPrIDRef") if runs else "0")
            P.set_par_runs(p, [(cp, text)])
    return 1
