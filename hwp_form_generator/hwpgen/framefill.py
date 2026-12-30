# -*- coding: utf-8 -*-
"""틀만 있는 양식(이월 조서·국가예산 신규사업 등)에 이미 쓴 글을 옮겨 넣는다.

이미 쓴 글(다른 양식으로 쓴 것도 됨)에서 '항목 이름 : 값' 줄과 '□ 제목' 아래의 내용 줄을 읽어,
양식의 같은 항목 칸('◦ 사업기간 :', 'ㅇ (사업내용)')과 같은 제목 아래 빈 줄에 채운다. 항목 이름이 조금 달라도
(사업장소↔사업위치, 사업비↔총사업비, 그간 추진사항↔추진상황 …) 같은 뜻이면 맞춘다.

read_doc 은 골라 둔 글을 양식에 맞게 나눈다: 제목 상자의 값(번호·제목·과), 양식의 같은 표로 옮길 표, 본문에 넣을 글과 표."""
import collections
import copy
import functools
import os
import re

from . import boxes
from . import hwpml
from . import package as P
from . import tablefill
from . import textfmt as T
from .hwpml import Grid
from .package import HP, Package, own_text

_SYN = [
    ("사업명", "사업명", "행사명", "과제명", "제목"),
    ("사업량", "사업량", "사업규모", "규모"),
    ("사업기간", "사업기간", "기간", "추진기간"),
    ("사업내용", "사업내용", "주요내용", "내용"),
    ("사업위치", "사업위치", "위치", "사업장소", "장소"),
    ("총사업비", "총사업비", "사업비", "소요예산", "예산"),
    ("주관시행", "주관시행", "주관", "시행", "시행기관", "주관기관", "주관부서"),
    ("필요성", "필요성", "추진배경", "배경", "추진목적", "목적"),
    ("추진상황", "추진상황", "추진상황및계획", "그간추진사항", "그간추진경과", "추진경과", "추진현황", "그간추진현황"),
    ("향후계획", "향후계획", "금후계획", "추진계획"),
    ("이월사유", "이월사유"),
    ("이월액", "이월액"),
    ("예산편성시점", "예산편성시점"),
    ("일시", "일시", "일자", "날짜"),
]
_BUL = "◦○ㅇ▸‣-·•*※ㆍ□■"


def norm(label):
    s = re.sub(r"\(.*?\)", "", label or "")
    s = re.sub(r"[\s·ㆍ/,.:：\[\]]", "", s)
    for group in _SYN:
        if s in group[1:]:
            return group[0]
    return s


def parse_source(text):
    """→ (항목 사전 {표준이름: 값}, 제목별 내용 {표준이름: [줄…]})"""
    labels, sections, cur = {}, {}, None
    for raw in (text or "").replace("\r", "").split("\n"):
        s = raw.strip()
        if not s:
            continue
        if s[0] in "□■" or re.match(r"^\d+\.\s", s):
            cur = norm(re.sub(r"^(□|■|\d+\.)\s*", "", s))
            sections.setdefault(cur, [])
            m = re.match(r"^(?:□|■)\s*([^:：]{1,14}?)\s*[:：]\s*(.+)$", s)      # □ 이 월 액 : 1,000원 처럼 제목 줄에 값
            if m:
                labels.setdefault(norm(m.group(1)), m.group(2).strip())
            continue
        body = re.sub(r"^[%s\s]+" % re.escape(_BUL), "", s)
        m = re.match(r"^\(?([가-힣][가-힣\s/·]{0,12}?)\)?\s*[:：]\s*(.+)$", body)
        if m:
            labels.setdefault(norm(m.group(1)), m.group(2).strip())
        if cur is not None and body:
            sections[cur].append(body)
    return labels, sections


_own = P.own_text


def _append(p, text):
    runs = [r for r in p.findall(HP + "run") if r.findall(HP + "t")]
    cp = runs[-1].get("charPrIDRef") if runs else (p.find(HP + "run").get("charPrIDRef") if p.find(HP + "run") is not None else "0")
    P.set_par_runs(p, [(r.get("charPrIDRef"), P.run_text(r)) for r in runs] + [(cp, text)])


_LABEL_LINE = re.compile(r"^(\s*[%s]?\s*)\(?([가-힣][가-힣\s/·]{0,12}?)\)?\s*[:：]?\s*$" % re.escape(_BUL))


_BLANK_ITEM = re.compile(r"(\s*[%s]?)\s*[:：]?\s*" % re.escape(_BUL))      # 내용이 아직 없는 글머리 줄


def fill_frame(pkg, text):
    """틀 양식 pkg 에 text 의 값을 채운다 → 채운 칸 수"""
    labels, sections = parse_source(text)
    used_sec = set()
    n = 0
    sec = pkg.section(0)
    in_cell = set()
    for tc in sec.iter(HP + "tc"):
        for q in tc.iter(HP + "p"):
            in_cell.add(q)
    paras = [p for p in sec.iter(HP + "p") if not list(p.iter(HP + "tbl")) and p not in in_cell]
    fixed = {tablefill.tight(_own(p)) for p in paras}                         # 양식에 이미 적혀 있는 줄('<2026년도>' · 'ㅇ 정부정책과의 부합성')은 또 넣지 않는다
    # 표 안 '항목 칸 | 값 칸' 상자: 항목 칸 글이 아는 항목이고 바로 오른쪽 칸이 비었으면 거기에 값
    for tr in sec.iter(HP + "tr"):
        tcs = tr.findall(HP + "tc")
        for a, b in zip(tcs, tcs[1:]):
            key = norm(P.ptext(a))
            if key in labels and not P.ptext(b).strip():
                bp = b.find(".//" + HP + "p")
                if bp is not None:
                    _append(bp, labels[key])
                    n += 1
    for i, p in enumerate(paras):
        own = _own(p)
        s = own.strip()
        if not s:
            continue
        if s[0] in "□■":                                    # 제목: 같은 제목의 내용 줄을 아래 빈 글머리 줄에 채운다
            key = norm(re.sub(r"^(□|■)\s*", "", s).split(":")[0].split("：")[0])
            m = re.match(r"^(?:□|■)\s*([^:：]{1,14}?)\s*[:：]\s*$", s)
            if m and norm(m.group(1)) in labels:              # '□ 이 월 액 :' 처럼 제목 줄에 값 자리
                _append(p, ("" if own.endswith(" ") else " ") + labels[norm(m.group(1))])
                n += 1
                continue
            items = [x for x in sections.get(key, []) if tablefill.tight(x) not in fixed and not re.match(r"^\(?[가-힣][가-힣\s/·]{0,12}?\)?\s*[:：]", x)] if key not in used_sec else []
            if not items and key in labels and not sections.get(key):         # '이월사유 | 설계 변경' 처럼 표나 한 줄로 적은 값
                items = [labels[key]]
            below = []                                        # 제목 아래의 빈 줄들
            for q in paras[i + 1:]:
                if not _BLANK_ITEM.fullmatch(_own(q)):
                    break
                below.append(q)
            slots = [q for q in below if _own(q).strip()] or below[:1]      # 빈 글머리 줄('◦', '◦<탭> : '), 없으면 첫 빈 줄
            if items and slots:
                used_sec.add(key)
                lead = _BLANK_ITEM.match(_own(slots[0])).group(1)          # 글머리('◦')는 첫 줄의 것을 모든 줄에
                for k, item in enumerate(items):
                    if k >= len(slots):                       # 빈 줄보다 내용이 많으면 마지막 줄을 본떠 줄을 더한다
                        q = copy.deepcopy(slots[-1])
                        slots[-1].addnext(q)
                        slots.append(q)
                    q = slots[k]
                    runs = [r for r in q.findall(HP + "run") if r.findall(HP + "t")]
                    cp = runs[0].get("charPrIDRef") if runs else (q.find(HP + "run").get("charPrIDRef") if q.find(HP + "run") is not None else "0")
                    P.set_par_runs(q, [(cp, lead + (" " if lead.strip() else "") + item)])
                n += 1
            continue
        m = _LABEL_LINE.match(own)                            # '◦ 사업기간 :' / 'ㅇ (사업내용)' — 값이 빈 항목 칸
        if m:
            key = norm(m.group(2))
            if key in labels:
                _append(p, (" " if not own.endswith(" ") else "") + labels[key])
                n += 1
    return n


def left_out(pkg, text):
    """채우고 난 양식에 자리가 없어 들어가지 못한 줄들(항목 이름은 빼고 값으로 견준다. 날짜만 있는 줄은 뺀다)"""
    have, out = tablefill.tight("".join(own_text(p) for p in pkg.section(0).iter(HP + "p"))), []
    for line in text.split("\n"):
        value = tablefill.tight(re.split("[:：]", line, maxsplit=1)[-1])
        if value and value not in have and not re.fullmatch(r"[\d.,()~/:\s년월일시분화수목금토]*", line):
            out.append(line.strip())
    return out


# ------------------------------------------------------------------ 골라 둔 글 → 양식 칸의 값 + 본문 개요
_DOTS = "·ㆍ‧∙•・･"
_KNOWN_HEADS = ("meeting_issue", "issue_card", "nbud_meet_list", "meeting_card", "ref_std")      # 다른 양식의 글을 골랐을 때도 알아볼 제목 상자


_OFFICE = re.compile(r"[가-힣](?:과|국|실|단|소|관|팀|센터|사업소)\s*\)?$")
_VALUE = {"no": r"(\d[\d\-]*)?", "kind": r"(?:(?<=\s)(신규|계속|증액|감액))?"}                 # 정해진 꼴의 값만 넣는 칸(그 밖에는 아무 글)


@functools.lru_cache(maxsize=64)
def _frame_rows(path, _mtime):
    """양식 틀의 글 줄(본문 자리 앞, 마지막 입력 칸까지) → [(정규식, 칸 이름들, 고정 글자 수, 글머리가 있는 줄인지)]. 값만 있는 줄은 정규식이 None"""
    rows, last = [], 0
    for p in Package.load(path).section(0).iter(HP + "p"):
        s = own_text(p)
        if s == "{{BODY}}":
            break
        if not s.strip():
            continue
        parts = re.split(r"\{\{(\w+)\}\}", s)
        fixed = ["".join(x.split()) for x in parts[::2]]
        rx = ""
        for k, text in enumerate(fixed):
            rx += r"\s*".join("[%s]?" % _DOTS if c in _DOTS else re.escape(c) for c in text) + r"\s*"
            if k < len(parts) // 2:
                rx += _VALUE.get(parts[2 * k + 1], "(.*?)") + r"\s*"
        letters = len(re.findall(r"[^\W\d_]", "".join(fixed)))
        rows.append([rx if any(fixed) else None, parts[1::2], letters, bool(T.mark_kind(s.strip()))])
        if len(parts) > 1:
            last = len(rows)
    for a, b in zip(rows, rows[1:last]):                                     # '참 고' | '{{no}}' 두 칸을 '참고 1' · '[참고 1]' 한 줄로 적은 글도
        if a[0] and not a[1] and b[:2] == [None, ["no"]]:
            a[:2] = [r"[<\[【(]?\s*" + a[0] + _VALUE["no"] + r"\s*[>\]】)]?", ["no"]]
    return [(re.compile(rx) if rx else None, keys, n, marked) for rx, keys, n, marked in rows[:last]]


def _match_head(rows, pieces, own):
    """틀의 줄 차례대로 글 조각을 맞춰 본다. 고정 글자가 있는 줄('현안업무(5)')을 기준으로 그 사이의 조각을 값만 있는 칸에 넣는다.
    → (값, 쓴 조각 수). 확실한 줄이 맨 앞에 없으면 ({}, 0). 넣을 칸이 없는 조각은 건너뛰지 않는다(글을 잃지 않게).
    own: 누른 양식의 틀인지 — 고정 글자가 괄호뿐인 줄('[담당자]')로도 알아본다"""
    vals, at, held = {}, 0, []

    def put(keys, texts):
        for k, key in enumerate(keys):
            got = " ".join(texts[k:] if k == len(keys) - 1 else texts[k:k + 1]).strip()
            if got:
                vals.setdefault(key, got)
    for rx, keys, letters, marked in rows:
        if rx is None or not at and letters < 2 and not own:                  # 값만 있는 줄, 맨 앞을 정하기에는 모자란 줄('(과)')
            held += keys
            continue
        hits = []
        for i in range(at, min(at + (len(held) + (2 if letters > 1 or at else 1) if held else 1), len(pieces))):      # 두 줄로 나뉜 제목까지
            m = rx.fullmatch(pieces[i])
            if m:
                hits.append((i, m))
                if i > at or not held or letters > 1 or _OFFICE.search(pieces[i]):       # '(쟁점·민원명)' 처럼 괄호로 적은 제목은 과 이름이 아니다
                    break
            elif T.mark_kind(pieces[i]) and not marked:
                break
        if hits:
            i, m = hits[-1]
            put(held, pieces[at:i])
            put(keys, [g or "" for g in m.groups()])
            at, held = i + 1, []
    if at and len(held) == 1 and at < len(pieces) and not T.mark_kind(pieces[at]) and len(pieces[at]) <= 80:       # 과 이름이 없는 제목 상자의 제목
        if held[0] != "no" or re.fullmatch(r"\d[\d\-]*", pieces[at]):
            put(held, pieces[at:at + 1])
            at += 1
    return (vals, at) if at else ({}, 0)


def _head_rows(form):
    path = os.path.join(form.folder, "template.hwpx")
    return _frame_rows(path, os.path.getmtime(path))


Doc = collections.namedtuple("Doc", "vals outline rest tables")
_MARK = "|\ue0f0%d|"                                                       # 본문 개요에서 표가 들어갈 자리(번호는 tables.body 의 차례)


def _read_head(form, lines):
    """맨 앞의 제목 상자를 읽는다 → (값, 본문이 시작하는 줄 번호, 그 앞줄에 탭으로 이어진 나머지 글). 누른 양식의 틀을 먼저, 아니면 간부회의 자료들의 틀로 알아본다"""
    from . import registry
    where = _pieces(lines)[:60]
    for fid in (form.id,) + tuple(x for x in _KNOWN_HEADS if x != form.id):
        try:
            f = form if fid == form.id else registry.load_form(fid)
        except (KeyError, OSError, ValueError):
            continue
        vals, used = _match_head(_head_rows(f), [c for _n, c in where], f is form)
        if used:
            if f is not form and _number_row(f) != _number_row(form):             # '현안업무(5)' 의 5 는 '참고 5' 가 아니다
                vals.pop("no", None)
            end = where[used - 1][0]
            return vals, end + 1, "\t".join(c for n, c in where[used:] if n == end)
    return {}, 0, ""


def _number_row(form):
    """번호 칸이 든 줄의 고정 글('현안업무({{no}})')"""
    return next((rx.pattern for rx, keys, _n, _m in _head_rows(form) if rx and "no" in keys), None)


def _pieces(lines):
    """줄 목록 → [(줄 번호, 조각)] (표의 칸은 줄이 바뀌거나 탭으로 나뉘어 온다)"""
    return [(n, c.strip()) for n, line in enumerate(lines) for c in line.split("\t") if c.strip()]


def read_doc(form, text, blocks=None):
    """골라 둔 글(다른 서식으로 쓴 것도 됨) → Doc(vals: 양식 칸의 값, outline: 본문 개요 글, rest: 틀만 있는 양식에 채울 글, tables: 옮길 표들).
    text: 글로 읽은 것 · blocks: 같은 곳을 표의 칸까지 읽은 것(hwpml.from_export). 없으면 글만으로 읽는다"""
    blocks = blocks or (text or "").replace("\r", "").split("\n")
    lines, tables = hwpml.lines(blocks), tablefill.Tables()
    items, cells = _arrange(form, blocks, tables)
    if form.meta.get("has_body", True):
        vals, body = _read_report(form, lines, items, cells, tables)
        return Doc(vals, T.normalize_outline(body), "", tables)
    known = _known_labels(form) if any(isinstance(x, Grid) for _n, x in items) else ()
    rest = [y for _n, x in items for y in (_as_lines(x, known) if isinstance(x, Grid) else [x])]
    vals = {**_read_frame(form, lines, rest), **cells}
    keys = {f["key"] for f in form.fields if f.get("type") != "date"}         # 날짜 칸은 새로 만드는 날짜를 쓴다
    return Doc({k: v for k, v in vals.items() if v and k in keys}, "", "\n".join(rest), tables)


def _arrange(form, blocks, tables):
    """문서 조각 → ([(글로 읽었을 때의 줄 번호, 줄 또는 Grid)], 양식 표의 입력 칸 값). 양식에 있는 표는 tables.own 으로 빼고,
    본문이 시작되기 전의 한 줄·한 칸짜리 상자와 글을 담은 큰 틀은 줄로 푼다"""
    out, vals = [], {}
    at, above, started = 0, "", False

    def drop_above(hit):
        """양식의 표 위에 이미 있는 줄('□ 총괄표' · '(단위 : 천원)')과 입력 상자는 본문에 또 넣지 않는다"""
        for head in reversed(hit.above):
            k = next((k for k in range(len(out) - 1, -1, -1) if isinstance(out[k][1], Grid) or out[k][1].strip()), None)
            if k is None or isinstance(out[k][1], Grid) or tablefill.tight(out[k][1]) != tablefill.tight(head):
                return
            del out[k:]
        k = next((k for k in range(len(out) - 1, -1, -1) if isinstance(out[k][1], Grid) or out[k][1].strip()), None)
        if hit.box and k is not None and isinstance(out[k][1], Grid) and len(out[k][1].cells) == 1:
            vals.setdefault(hit.box, "\n".join(out[k][1].cells[0].lines).strip())
            del out[k:]

    def walk(parts, inside):
        nonlocal at, above, started
        for b in parts:
            if not isinstance(b, Grid):
                out.append((at, b))
                at += 1
                if b.strip():
                    above, started = b, started or not inside
                continue
            mine = hwpml.lines([b])
            hit, end = tablefill.find(form, b, above, {k for k, _r, _g in tables.own}), at + len(mine)
            if hit:
                tables.own.append((hit.k, hit.rows, b))
                for key, v in tablefill.values(hit.grid, hit.rows, b).items():
                    vals.setdefault(key, v)
                if form.meta.get("has_body", True):
                    drop_above(hit)
                for x in (x for c in b.cells for x in c.blocks):          # 칸 안에 든 표는 따로 맞춰 본다
                    if isinstance(x, Grid):
                        walk([x], True)
                    else:
                        at += 1
            elif _is_frame(b, started):
                for c in b.cells:
                    walk(c.blocks, True)
            else:
                out.append((at, b))
            at, above = end, next((x for x in reversed(mine) if x.strip()), above)
    walk(blocks, False)
    return out, vals


def _is_frame(g, started):
    """자료를 적은 표가 아니라 글을 담은 상자인지: 칸 안에 표나 여러 줄의 본문이 있거나, 본문 앞에 놓인 한 줄·한 칸짜리(제목 상자)"""
    if not started and (g.rows == 1 or g.cols == 1):
        return True
    for c in g.cells:
        own = [x.strip() for x in c.lines if x.strip()]
        if len(own) > 14 or len(own) > 3 and any(T.mark_kind(x) == "h" for x in own) or any(isinstance(b, Grid) for b in c.blocks):
            return True
    return False


# ---- 틀만 있는 양식
def _read_frame(form, lines, rest):
    """입력 칸의 값: 제목 상자, '사업명 : …' 처럼 이름이 붙은 줄(어디에 있든). rest: 양식에 있는 표를 빼고 나머지 표를 '이름 : 값' 으로 푼 줄들"""
    vals, at, _left = _read_head(form, lines)
    pieces = [c for _n, c in _pieces(rest) + _pieces(lines)]
    for rx, names, letters, _marked in _head_rows(form):
        m = next(filter(None, map(rx.fullmatch, pieces)), None) if rx and names and letters > 1 else None
        for k, v in zip(names, m.groups() if m else ()):
            vals.setdefault(k, v)
    if not vals.get("title"):                                                # '◦ 사업명 : …' 줄, 없으면 맨 앞의 제목 줄
        vals["title"] = parse_source("\n".join(rest))[0].get("사업명") or ("" if at else T.split_title("\n".join(rest))[0])
    return vals


def _known_labels(form):
    """양식 틀에 적힌 항목 이름들(표준이름)"""
    sec = Package.load(os.path.join(form.folder, "template.hwpx")).section(0)
    names = {norm(re.sub(r"^[%s\s]+" % re.escape(_BUL), "", re.split("[:：]", own_text(p))[0])) for p in sec.iter(HP + "p")}
    return {n for n in names if n and "{{" not in n} | {g[0] for g in _SYN}


def _as_lines(g, known):
    """양식에 같은 표가 없는 표 → 줄. 이름 칸 옆(또는 두 줄짜리 표의 아래)에 값이 있으면 '이름 : 값', 아니면 한 줄의 칸들을 이어서"""
    rows = [[" ".join(x.strip() for x in c.lines if x.strip()) for c in row] for row in g.by_row()]
    if len(rows) == 2 and len(rows[0]) == len(rows[1]) > 2 and sum(norm(x) in known for x in rows[0]) * 2 > len(rows[0]):
        return ["%s : %s" % x for x in zip(*rows) if x[0] and x[1]]
    out = []
    for row in rows:
        row = [x for x in row if x]
        if len(row) % 2 == 0 and all(norm(x) in known for x in row[::2]):
            out += ["%s : %s" % x for x in zip(row[::2], row[1::2])]
        elif row:
            out.append(" / ".join(row))
    return out


# ---- 본문이 있는 보고 양식
def _read_report(form, lines, items, cells, tables):
    """→ (양식 칸의 값, 본문 글). 본문에 넣을 표는 tables.body 에 모으고 글에는 자리만 적는다"""
    from . import registry
    vals, at, shapes = T.report_head(lines)
    known, left = bool(vals), ""
    if not known:
        vals, at, left = _read_head(form, lines)
        vals.setdefault("title", vals.get("issue"))                          # 사업 카드의 '현안 제목'
    keys = {f["key"] for f in form.fields}
    body = [x for x in ("title" not in keys and vals.get("title") and "□ " + vals["title"], left) if x]      # 제목 칸이 없는 양식이면 본문의 첫 줄로
    for n, x in items:
        end = n + (len(hwpml.lines([x])) if isinstance(x, Grid) else 1)
        if n >= at and isinstance(x, Grid):
            body.append(_MARK % len(tables.body))
            tables.body.append(x)
        elif end > at:
            body += lines[max(n, at):end]                                 # 머리로 읽다 만 표의 나머지는 줄로
    body = "\n".join(T.with_heads(body) if shapes else body)
    field = next((f for f in form.fields if f.get("type") == "boxes"), None)
    try:
        like = field or next(f for f in registry.load_form("meeting_issue").fields if f.get("type") == "boxes")
    except (KeyError, OSError, ValueError, StopIteration):
        like = None
    got, body = _cut_boxes(body, like, field is not None, tables.body) if like else (False, body)
    if not known and "title" in keys and not vals.get("title"):
        title, body = T.split_title(body)
        vals["title"] = title
    vals = {k: v for k, v in {**vals, **cells}.items() if v and k in keys}
    if field and got is not False:
        vals[field["key"]] = got                                             # None 이면 양식의 제목 줄과 표를 뺀다(본문에 다른 꼴로 들어 있다)
    return vals, body


def _cut_boxes(text, field, table, grids=()):
    """'□ 추진방향' 아래의 글을 떼어 칸별로 읽는다 → (칸 글 / None: 표로 넣을 글이 아님 / False: 그런 제목이 없음, 나머지 글).
    table: 양식에 그 표가 있는지. 없으면 '◦ 칸 제목 / - 세부' 로 풀어서(표로 읽었으면 표 그대로) 본문에 남긴다"""
    lines = text.replace("\r", "").split("\n")
    a = next((i for i, x in enumerate(lines) if boxes.norm(x) == boxes.norm(field["heading"])), None)
    if a is None:
        return _bare_boxes(lines, boxes.parse(field["default"]), grids) if table else (False, text)
    marked = T.mark_kind(lines[a].strip()) == "h"
    b = next((i for i in range(a + 1, len(lines)) if T.mark_kind(lines[i].strip()) == "h"), len(lines))
    inside = [x for x in lines[a + 1:b] if x.strip()]
    if inside and inside[0].startswith(_MARK[:2]):                            # 표의 칸까지 읽었다
        got = boxes.from_grid(grids[int(inside[0][2:-1])]) if table else None
        return (boxes.to_text(got), "\n".join(lines[:a] + inside[1:] + lines[b:])) if got else (None if table else False, text)
    got = boxes.from_export("\n".join(lines[a + 1:b]), boxes.parse(field["default"]))
    if got is None:
        if inside:
            return (None if marked else False), text
        return False, "\n".join(lines[:a] + lines[b:]) if table else text
    if table:
        return boxes.to_text(got), "\n".join(lines[:a] + lines[b:])
    flat = ["◦ %s\n%s" % (h, "\n".join("- " + i for i in items)) for h, items in got]
    return False, "\n".join(lines[:a] + ["□ 추진방향"] + flat + [""] + lines[b:])


def _bare_boxes(lines, known, grids):
    """제목 줄 없이 표만 골랐을 때 → _cut_boxes 와 같은 꼴. 칸 사이에 좁은 빈 칸이 있거나 칸 제목이 양식의 것(known)과 같은 표만 그 표로 본다"""
    names = [boxes.norm(h) for h, _items in known]
    for n, line in enumerate(lines):
        g = grids[int(line[2:-1])] if line.startswith(_MARK[:2]) else None
        got = boxes.from_grid(g) if g else None
        if got and len(got) > 1 and (g.cols == 2 * len(got) - 1 or any(boxes.norm(h) in names for h, _items in got)):
            return boxes.to_text(got), "\n".join(lines[:n] + lines[n + 1:])
    full = [n for n, x in enumerate(lines) if x.strip()]                      # 글로만 읽은 표: 칸 제목들이 차례로, 그 아래에 '- 세부' 줄들
    s = next((i for i in range(len(full)) if [boxes.norm(lines[n]) for n in full[i:i + len(names)]] == names), None)
    if s is not None:
        end = next((n for n in full[s + len(names):] if T.mark_kind(lines[n].strip()) != "-"), len(lines))
        got = boxes.from_export("\n".join(lines[full[s]:end]), known)
        if got:
            return boxes.to_text(got), "\n".join(lines[:full[s]] + lines[end:])
    return False, "\n".join(lines)
