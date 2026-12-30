# -*- coding: utf-8 -*-
"""틀만 있는 양식(이월 조서·국가예산 신규사업 등)에 이미 쓴 글을 옮겨 넣는다.

이미 쓴 글(다른 양식으로 쓴 것도 됨)에서 '항목 이름 : 값' 줄과 '□ 제목' 아래의 내용 줄을 읽어,
양식의 같은 항목 칸('◦ 사업기간 :', 'ㅇ (사업내용)')과 같은 제목 아래 빈 줄에 채운다. 항목 이름이 조금 달라도
(사업장소↔사업위치, 사업비↔총사업비, 그간 추진사항↔추진상황 …) 같은 뜻이면 맞춘다.

read_source 는 본문이 있는 보고 양식용: 골라 둔 글에서 제목 상자의 값(번호·제목·과)과 글이 든 표(추진방향)를 읽어 내고 나머지를 본문 개요로 돌려준다."""
import copy
import functools
import os
import re

from . import boxes
from . import package as P
from . import textfmt as T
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
        if cur is not None:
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
            items = [x for x in sections.get(key, []) if not re.match(r"^\(?[가-힣][가-힣\s/·]{0,12}?\)?\s*[:：]", x)] if key not in used_sec else []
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


# ------------------------------------------------------------------ 골라 둔 글 → 양식 칸의 값 + 본문 개요
_DOTS = "·ㆍ‧∙•・･"
_KNOWN_HEADS = ("meeting_issue", "issue_card", "nbud_meet_list", "meeting_card", "ref_std")      # 다른 양식의 글을 골랐을 때도 알아볼 제목 상자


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
        for i in range(at, min(at + (len(held) + (2 if letters > 1 or at else 1) if held else 1), len(pieces))):      # 두 줄로 나뉜 제목까지
            m = rx.fullmatch(pieces[i])
            if m:
                put(held, pieces[at:i])
                put(keys, [g or "" for g in m.groups()])
                at, held = i + 1, []
                break
            if T.mark_kind(pieces[i]) and not marked:
                break
    if at and len(held) == 1 and at < len(pieces) and not T.mark_kind(pieces[at]) and len(pieces[at]) <= 80:       # 과 이름이 없는 제목 상자의 제목
        if held[0] != "no" or re.fullmatch(r"\d[\d\-]*", pieces[at]):
            put(held, pieces[at:at + 1])
            at += 1
    return (vals, at) if at else ({}, 0)


def _head_rows(form):
    path = os.path.join(form.folder, "template.hwpx")
    return _frame_rows(path, os.path.getmtime(path))


def _pieces(text):
    """글 → [(줄 번호, 조각)] (표의 칸은 줄이 바뀌거나 탭으로 나뉘어 온다)"""
    return [(n, c.strip()) for n, line in enumerate((text or "").replace("\r", "").split("\n")) for c in line.split("\t") if c.strip()]


def read_head(form, text):
    """맨 앞의 제목 상자를 읽는다 → (값, 나머지 글). 누른 양식의 틀을 먼저, 아니면 간부회의 자료들의 틀로 알아본다"""
    from . import registry
    where = _pieces(text)[:60]
    for fid in (form.id,) + tuple(x for x in _KNOWN_HEADS if x != form.id):
        try:
            f = form if fid == form.id else registry.load_form(fid)
        except (KeyError, OSError, ValueError):
            continue
        vals, used = _match_head(_head_rows(f), [c for _n, c in where], f is form)
        if used:
            end = where[used - 1][0]
            left = [c for n, c in where[used:] if n == end]                                  # 같은 줄에 탭으로 이어진 나머지
            return vals, "\n".join((["\t".join(left)] if left else []) + text.replace("\r", "").split("\n")[end + 1:])
    return {}, text


def read_frame(form, text):
    """틀만 있는 양식(이월 조서·목록 …)을 골라 둔 글로 채울 때 입력 칸의 값 → {칸: 값}. 날짜 칸은 새로 만드는 날짜를 쓰도록 읽지 않는다"""
    keys = {f["key"] for f in form.fields if f.get("type") != "date"}
    vals, rest = read_head(form, text)
    pieces = [c for _n, c in _pieces(text)]
    for rx, names, letters, _marked in _head_rows(form):                      # '사업명 : …' 처럼 이름이 붙은 줄은 어디에 있든
        m = next(filter(None, map(rx.fullmatch, pieces)), None) if rx and names and letters > 1 else None
        for k, v in zip(names, m.groups() if m else ()):
            vals.setdefault(k, v)
    if "title" in keys and not vals.get("title") and rest is text:
        vals["title"] = T.split_title(text)[0]
    return {k: v for k, v in vals.items() if v and k in keys}


def _cut_boxes(text, field, table):
    """'□ 추진방향' 아래의 글을 떼어 칸별로 읽는다 → (칸 글 / None: 표로 넣을 글이 아님 / False: 그런 제목이 없음, 나머지 글).
    table: 양식에 그 표가 있는지. 없으면 '◦ 칸 제목 / - 세부' 로 풀어서 본문에 남긴다"""
    lines = text.replace("\r", "").split("\n")
    a = next((i for i, x in enumerate(lines) if boxes.norm(x) == boxes.norm(field["heading"])), None)
    if a is None:
        return False, text
    marked = T.mark_kind(lines[a].strip()) == "h"
    b = next((i for i in range(a + 1, len(lines)) if T.mark_kind(lines[i].strip()) == "h"), len(lines))
    got = boxes.from_export("\n".join(lines[a + 1:b]), boxes.parse(field["default"]))
    if got is None:
        if any(x.strip() for x in lines[a + 1:b]):
            return (None if marked else False), text
        return False, "\n".join(lines[:a] + lines[b:]) if table else text
    if table:
        return boxes.to_text(got), "\n".join(lines[:a] + lines[b:])
    flat = ["◦ %s\n%s" % (h, "\n".join("- " + i for i in items)) for h, items in got]
    return False, "\n".join(lines[:a] + ["□ 추진방향"] + flat + [""] + lines[b:])


def read_source(form, text):
    """골라 둔 글(다른 서식으로 쓴 것도 됨) → (양식 칸의 값, 본문 개요 글)"""
    from . import registry
    keys = {f["key"] for f in form.fields}
    vals, body = T.extract_report(text)
    if not vals:
        vals, body = read_head(form, text)
        vals.setdefault("title", vals.get("issue"))                          # 사업 카드의 '현안 제목'
        if "title" in keys and not vals.get("title"):
            title, body = T.split_title(body)
            if title:
                vals["title"] = title
    vals = {k: v for k, v in vals.items() if v and k in keys}
    field = next((f for f in form.fields if f.get("type") == "boxes"), None)
    try:
        known = field or next(f for f in registry.load_form("meeting_issue").fields if f.get("type") == "boxes")
    except (KeyError, OSError, ValueError, StopIteration):
        known = None
    if known:
        got, body = _cut_boxes(body, known, field is not None)
        if field and got is not False:
            vals[field["key"]] = got
    return vals, T.normalize_outline(body)
