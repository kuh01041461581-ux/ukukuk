# -*- coding: utf-8 -*-
"""주간업무계획 · 주간 주요일정.

 - 주간업무계획(국 한 쪽): 항목마다 '❶ 행사명 (부서 담당자 내선)' 머리줄 + '◦ 일시/장소/…' 줄
 - 주간 주요일정(표): 월~일 날짜별로 시간·일정명·장소·주관부서·국장님·비고
 - 주간업무계획의 글에서 일정을 뽑아(extract_events) 주요일정 표를 채운다.
"""
import collections
import datetime
import difflib
import itertools
import json
import os
import re
import unicodedata

from lxml import etree

from . import package as P
from . import textfmt as T
from .package import HP, Package, clone, local, own_text, ptext
from .report import sanitize_package, _kv_roles, _empty_like

ITEMS_MARK = "{{ITEMS}}"
DEFAULT_ORGS = ["기획안전국", "청년경제국", "문화교육국", "복지국", "바이오농정국", "녹색도시환경국", "건설국", "보건소",
                "농업기술센터", "상하수도사업단", "홍보담당관", "국가식품클러스터담당관", "감사위원회", "정책개발담당관"]
_PH = re.compile(r"\{\{(\w+)\}\}")
SYMBOL_BASE = 0xF02CD          # 한글 글꼴의 동그라미 숫자 (1 → U+F02CE)


def item_symbol(k):
    if 1 <= k <= 9:
        return chr(SYMBOL_BASE + k)
    return "(%d)" % k


# =========================================================== 주간업무계획 등록
def register_plan(sample_path, out_dir, org_sample="문화교육국"):
    pkg = Package.load(sample_path)
    sec = pkg.section(0)
    ps = sec.findall(HP + "p")
    # 국 이름 쪽(탭) 문단: 표를 품고 글자가 org_sample 인 것
    tab_idx = None
    for i, p in enumerate(ps):
        if any(local(c) == "tbl" for r in p.findall(HP + "run") for c in r) and ptext(p).strip() == org_sample:
            tab_idx = i
    if tab_idx is None:
        raise ValueError("'%s' 이름표 문단을 찾지 못했어요" % org_sample)
    # 항목 문단들: 이름표 다음부터 다음 이름표(표 품은 문단) 전까지
    end = len(ps)
    for j in range(tab_idx + 1, len(ps)):
        if any(local(c) == "tbl" for r in ps[j].findall(HP + "run") for c in r):
            end = j
            break
    block = ps[tab_idx + 1:end]
    protos = {}
    headers, kvs, blanks = [], [], []
    for p in block:
        t = own_text(p)
        s = t.strip()
        if not s:
            blanks.append(p)
        elif s[0] in T.BULLETS:
            kvs.append(p)
        elif re.search(r"\([^()]*\)\s*$", s):
            headers.append(p)
    if not headers or not kvs:
        raise ValueError("주간업무계획 항목(제목줄·◦ 줄)을 찾지 못했어요")
    # 머리줄: 기호 run 이 따로 있는 것(두 번째 항목 모양)을 우선
    hp_ = next((p for p in headers if len(own_text(p).split()) and
                len(p.findall(HP + "run")) >= 3 and len(P.run_text(p.findall(HP + "run")[0]).strip()) <= 2), headers[0])
    runs = [(r.get("charPrIDRef"), P.run_text(r)) for r in hp_.findall(HP + "run")]
    runs = [x for x in runs if x[1] != ""]
    head_roles = {"sym": runs[0][0], "title": runs[1][0] if len(runs) > 1 else runs[0][0],
                  "paren": runs[-1][0]}
    protos["header"] = _empty_like(hp_)
    protos["kv_mid"] = _empty_like(kvs[min(1, len(kvs) - 1)] if len(kvs) > 1 else kvs[0])
    protos["kv_last"] = _empty_like(kvs[-1])
    protos["blank"] = _empty_like(blanks[0]) if blanks else _empty_like(kvs[-1])
    roles_list = [r for r in (_kv_roles(p) for p in kvs) if r]
    kv_roles = None
    if roles_list:
        from .report import cp_info, typical_cp
        info = cp_info(pkg)
        kv_roles = dict(roles_list[0])
        for key in ("label", "value"):                       # 마지막 줄 하나가 아니라 여러 줄의 대표 글자 모양
            kv_roles[key] = typical_cp(info, [r[key] for r in roles_list]) or kv_roles[key]
    prefix = "◦"
    # 프레임: 구역 설정 문단 + 이름표 + 항목 표시
    secpar = clone(ps[0])
    runs0 = secpar.findall(HP + "run")
    for r in runs0[1:]:
        secpar.remove(r)
    P.strip_lineseg(secpar)
    tab = clone(ps[tab_idx])
    for t in tab.iter(HP + "t"):
        if P.t_text(t).strip() == org_sample:
            P.set_t(t, "{{org}}")
    # 이름표 뒤 빈 문단은 한 줄만
    after = clone(ps[tab_idx + 1]) if tab_idx + 1 < len(ps) and not own_text(ps[tab_idx + 1]).strip() else None
    marker = _empty_like(protos["blank"])
    P.set_par_runs(marker, [(protos["blank"].find(HP + "run").get("charPrIDRef"), ITEMS_MARK)])
    for p in list(sec.findall(HP + "p")):
        sec.remove(p)
    for p in (secpar, tab, after, marker):
        if p is not None:
            sec.append(p)
    P.strip_lineseg(sec)
    sanitize_package(pkg)
    os.makedirs(out_dir, exist_ok=True)
    pkg.save(os.path.join(out_dir, "template.hwpx"))
    root = etree.Element("protos")
    for k, p in protos.items():
        e = etree.SubElement(root, "proto", name=k)
        e.append(clone(p))
    with open(os.path.join(out_dir, "protos.xml"), "w", encoding="utf-8") as f:
        f.write(etree.tostring(root, encoding="unicode"))
    form = {
        "id": "weekly_plan", "name": "주간업무계획 (국 쪽)", "audience": "주간 업무", "kind": "weekly_plan",
        "note": "국 이름표 + ❶ 행사명 (부서 담당자 내선) + ◦ 일시/장소/… 줄",
        "style": {"head": head_roles, "kv": kv_roles, "prefix": prefix},
    }
    with open(os.path.join(out_dir, "form.json"), "w", encoding="utf-8") as f:
        json.dump(form, f, ensure_ascii=False, indent=2)
    return {"id": "weekly_plan", "leftover": [t for t in (x.text for x in sec.iter(HP + "t")) if t and t.strip() and "{{" not in t],
            "protos": sorted(protos), "style": form["style"]}


# =========================================================== 주간업무계획 생성
def item_lines(item):
    """항목 → [(이름, 값)] : 일시·장소를 앞에 두고 사용자가 적은 줄을 잇는다."""
    extra = list(item.get("lines") or [])
    if isinstance(item.get("extra"), str):
        extra += [(b[1], b[2]) for b in T.parse_outline(item["extra"]) if b[0] == "kv"]
    item, extra = _join_time(item, extra)
    out = []
    when = item.get("when_raw") or when_text(item)
    if when and not any(_same_when(v, item) for l, v in extra if re.sub(r"\s", "", l) == "일시"):
        note = item.get("when_note") or ""
        if note:                                                  # '*전시기간 …' 주석은 샘플처럼 띄우고, '예정' 같은 말은 바로 뒤에
            when += ("         " if note.startswith("*") else " ") + note
        out.append((item.get("when_label") or "일시", when))
    place = item.get("place") or ""
    if place and not any(place in v for l, v in extra if re.sub(r"\s", "", l) == "장소"):
        out.append(("장소", place))
    out += extra
    return out


def _only_time(v):
    """'10:00 ~ 12:00' · '오후 2시(2회)' 처럼 시각만 적은 글 → (시작, 끝, 괄호 글) / 아니면 None"""
    m = re.match(r"^(.*?)\s*(\([^()]*\)|\*.*)?$", (v or "").strip())
    s, e = T.norm_times(m[1]) if m else ("", "")
    return (s, e, m[2] or "") if re.fullmatch(r"\d\d:\d\d", s) else None


def _split_time(line):
    """'14:00 ~ 16:00, 미륵사지' → ('14:00', '16:00', '미륵사지') / 시각으로 시작하지 않거나 날짜가 있으면 None"""
    t = _unmark(line)
    if not T.TIME_RE.match(t) or T.DATE_RE.search(t):
        return None
    m = re.match(r"^((?:[\d\s:：~∼～\-–]|(?<=\d)[시분]|(?<=\d\s)[시분](?![가-힣])|오전|오후)+)[\s,/]*(.*)$", t)               # '10:00 시청' 의 '시' 는 시각이 아니다
    got = _only_time(m[1]) if m else None
    return (got[0], got[1], _trim(m[2])) if got else None


def _put_clock(cur, line):
    """날짜와 따로 '14:00' · '14:00, 미륵사지' 만 적은 줄을 그 일정의 시각(과 장소)으로 넣는다 → 넣었는지"""
    tm = _split_time(line)
    if not tm or cur.get("time") or cur["lines"] or tm[2] and (cur.get("place") or not _is_place(tm[2])):
        return False
    if "date" in cur:
        cur.update({k: v for k, v in (("time", tm[0]), ("end_time", tm[1])) if v})
    else:
        cur["lines"].append(("시간", line.strip()[:len(line.strip()) - len(tm[2])].strip(" ,/")))
    cur["place"] = cur.get("place") or tm[2]
    return True


def _join_time(item, lines):
    """날짜와 시각을 두 줄로 적은 항목('일자 : 1. 5.' + '시간 : 10:00')의 시각을 날짜에 붙인다 → (항목, 남은 줄)"""
    if item.get("date") and not item.get("time") and not item.get("when_raw"):
        for n, (l, v) in enumerate(lines):
            got = _only_time(v) if re.sub(r"\s", "", l) in ("시간", "일시") else None
            if got:
                note = " ".join(x for x in (got[2], item.get("when_note") or "") if x)
                return dict(item, time=got[0], end_time=got[1], **({"when_note": note} if note else {})), lines[:n] + lines[n + 1:]
    return item, lines


def _same_when(value, item):
    """직접 적은 '일시' 줄이 항목의 날짜를 대신하는지 — 같은 날을 더 자세히 적었거나 '매주 화요일' 같은 글이면 그 줄만 쓴다.
    다른 날·다른 시각이면 둘째 일시이므로 둘 다 적는다"""
    d0 = safe_date(item.get("date"))
    w = T.read_when(value, d0) if d0 is not None else None
    if w is None:
        return bool(value.strip())
    return w["date"] == d0 and (not w["time"] or not item.get("time") or w["time"] == T.read_times(item["time"])[0])


def safe_date(v):
    """날짜 글 → date, 못 읽으면 None (엉뚱한 날짜 하나 때문에 문서 전체가 안 만들어지지 않게)"""
    try:
        return T.parse_date(v) if v else None
    except Exception:                                  # noqa: BLE001
        return None


def when_text(item):
    """항목의 일시 글: '2026. 11. 14.(토) 10:00 ~ 12:00' · 기간이면 '2026. 11. 14.(토) ~ 11. 16.(월) 10:00 ~ 18:00'"""
    if not item.get("date"):
        return ""
    d = safe_date(item["date"])
    if d is None:
        return str(item["date"])                        # 못 읽은 날짜는 적은 글 그대로 보여 준다
    s = T.fmt_date_long(d)
    tm, et = T.norm_times(item.get("time"), item.get("end_time"))
    d1 = safe_date(item.get("end_date"))
    if d1 is not None and d1 > d:
        end = T.fmt_date_long(d1) if d1.year != d.year else T.fmt_date_short(d1)
        if tm and item.get("time_split"):               # 시작일 10:00 ~ 끝일 18:00
            return "%s %s ~ %s%s" % (s, tm, end, " " + et if et else "")
        s += " ~ " + end
    if tm:
        s += " " + tm
        if et:
            s += " ~ " + et
    return s


def item_key(it):
    """날짜 → 시각 순서로 줄 세우는 값 (날짜·시각이 없으면 뒤로, '9:30' 과 '10:00' · '오후 2시' 도 실제 시각대로)"""
    return safe_date(it.get("date")) or datetime.date.max, T.time_key(it.get("time"))


class WeeklyPlanForm:
    def __init__(self, folder):
        self.folder = folder
        with open(os.path.join(folder, "form.json"), encoding="utf-8") as f:
            self.meta = json.load(f)
        with open(os.path.join(folder, "protos.xml"), encoding="utf-8") as f:
            root = P.parse_xml(f.read().encode("utf-8"))
        self.protos = {e.get("name"): e[0] for e in root.findall("proto")}

    id = property(lambda s: s.meta["id"])
    name = property(lambda s: s.meta["name"])

    def _item_pars(self, k, item):
        st = self.meta["style"]
        hd = st["head"]
        h = clone(self.protos["header"])
        paren = "(%s)" % " ".join(x for x in (item.get("dept", ""), item.get("staff", ""), item.get("phone", "")) if x)
        specs = [(hd["sym"], item_symbol(k) + " "), (hd["title"], item.get("title", "") + " ")]
        if paren != "()":
            specs.append((hd["paren"], paren))
        P.set_par_runs(h, specs)
        out = [h]
        lines = item_lines(item)
        kv = st.get("kv")
        for i, (label, value) in enumerate(lines):
            p = clone(self.protos["kv_mid"])               # 모든 줄 같은 문단 모양(샘플의 마지막 줄 모양은 줄바꿈용 특수 모양이라 쓰지 않는다)
            lab = T.pad_label(label)
            if kv:
                specs = [(kv["bullet"], st["prefix"]), (kv["label"], " %s " % lab), (kv["value"], ": %s" % value)]
            else:
                cp = p.find(HP + "run").get("charPrIDRef")
                specs = [(cp, "%s %s : %s" % (st["prefix"], lab, value))]
            P.set_par_runs(p, specs)
            out.append(p)
        return out

    def render(self, data):
        """data: {"org": "문화교육국", "items": [ {title, dept, staff, phone, date, time, end_time, place, lines|extra} ]}"""
        pkg = Package.load(os.path.join(self.folder, "template.hwpx"))
        sec = pkg.section(0)
        for t in sec.iter(HP + "t"):
            P.edit_t(t, lambda x: x.replace("{{org}}", data.get("org") or ""))
        marker = next(p for p in sec.iter(HP + "p") if own_text(p) == ITEMS_MARK)
        parent = marker.getparent()
        idx = parent.index(marker)
        parent.remove(marker)
        items = sorted(data.get("items", []), key=item_key)
        pos = idx
        for k, item in enumerate(items, 1):
            for p in self._item_pars(k, item):
                parent.insert(pos, p)
                pos += 1
            if k < len(items):
                parent.insert(pos, clone(self.protos["blank"]))
                pos += 1
        P.strip_lineseg(sec)
        return pkg


# =========================================================== 주요일정 표 등록
_DAYS = "월화수목금토일"


def _tc_info(tc):
    a = tc.find(HP + "cellAddr")
    s = tc.find(HP + "cellSpan")
    return int(a.get("colAddr")), int(a.get("rowAddr")), int(s.get("colSpan")), int(s.get("rowSpan"))


def _plain_charpr(pkg, cid):
    """글자 모양 cid 에서 노랑 바탕(shade)과 굵게만 뺀 새 글자 모양을 header.xml 에 더하고 번호를 돌려준다."""
    from .package import HH
    hdr = pkg.header()
    props = next(hdr.iter(HH + "charProperties"))
    src = next(c for c in props.findall(HH + "charPr") if c.get("id") == cid)
    if src.get("shadeColor") in (None, "none") and src.find(HH + "bold") is None:
        return cid
    new = clone(src)
    nid = str(max(int(c.get("id")) for c in props.findall(HH + "charPr")) + 1)
    new.set("id", nid)
    new.set("shadeColor", "none")
    b = new.find(HH + "bold")
    if b is not None:
        new.remove(b)
    props.append(new)
    props.set("itemCnt", str(len(props.findall(HH + "charPr"))))
    return nid


def register_schedule(sample_path, out_dir, org_sample="문화교육국"):
    pkg = Package.load(sample_path)
    sec = pkg.section(0)
    tbls = [t for t in sec.iter(HP + "tbl") if t.get("colCnt") == "7" and int(t.get("rowCnt")) >= 9]
    if not tbls:
        raise ValueError("7칸(날짜·시간·일정명·장소·주관부서·국장님·비고) 주요일정 표를 찾지 못했어요")
    big = tbls[0]
    trs = big.findall(HP + "tr")
    header_tr, footer_tr = trs[0], trs[-1]
    # 요일별 묶음
    groups = []
    for tr in trs[1:-1]:
        tcs = tr.findall(HP + "tc")
        if _tc_info(tcs[0])[0] == 0:
            groups.append([tr])
        elif groups:
            groups[-1].append(tr)
    by_day = {}
    for g in groups:
        txt = ptext(g[0].findall(HP + "tc")[0])
        m = re.search(r"\(([%s])\)" % _DAYS, txt)
        if m:
            by_day[m.group(1)] = g
    if len(by_day) < 5:
        raise ValueError("요일별(월~일) 묶음을 찾지 못했어요")

    def cps(tc):
        return [clone(p) for p in tc.find(HP + "subList").findall(HP + "p")]

    # 모양 견본
    ref = by_day.get("화") or next(iter(by_day.values()))
    protos = etree.Element("protos")

    def add(name, el, **attrs):
        e = etree.SubElement(protos, name, **attrs)
        e.append(clone(el))
        return e

    # 칸 틀: 화요일 묶음의 각 위치(처음/중간/끝) 줄의 칸 테두리 번호
    bfs = {}
    n = len(ref)
    for key, tr in (("first", ref[0]), ("mid", ref[1] if n > 2 else ref[0]), ("last", ref[-1])):
        tcs = tr.findall(HP + "tc")
        if key == "first":
            tcs = tcs[1:]
        bfs[key] = [tc.get("borderFillIDRef") for tc in tcs]
    # 칸 틀 하나(내용 칸)
    cell_tc = ref[1].findall(HP + "tc")[0] if n > 1 else ref[0].findall(HP + "tc")[1]
    cell_proto = clone(cell_tc)
    for p in cell_proto.find(HP + "subList").findall(HP + "p"):
        cell_proto.find(HP + "subList").remove(p)
    # 글 모양 견본: normal(검정) / important(노랑 강조) / weekend(빨강)
    first_tcs = by_day["월"][0].findall(HP + "tc")[1:] if "월" in by_day else None
    sat = by_day.get("토")
    if not sat:
        raise ValueError("토요일 묶음이 있어야 주말 글자색 견본을 만들 수 있어요")
    sat_tcs = sat[0].findall(HP + "tc")[1:]
    # 글 모양 견본: important(노랑 강조) / weekend(빨강) / normal(강조에서 노랑 바탕만 뺀 것: 샘플에 강조 없는 평일 줄이 없어서)
    styles = {"important": first_tcs, "weekend": sat_tcs}
    for name_, tcs in styles.items():
        e = etree.SubElement(protos, "style", name=name_)
        for tc in tcs:
            c = etree.SubElement(e, "cell")
            for p in cps(tc):
                P.strip_lineseg(p)
                for t in p.iter(HP + "t"):
                    P.set_t(t, "")
                c.append(p)
    normal = etree.SubElement(protos, "style", name="normal")
    cache = {}
    for c in protos.find("style[@name='important']").findall("cell"):
        nc = etree.SubElement(normal, "cell")
        for p in c:
            q = clone(p)
            for run in q.iter(HP + "run"):
                cid = run.get("charPrIDRef")
                if cid not in cache:
                    cache[cid] = _plain_charpr(pkg, cid)
                run.set("charPrIDRef", cache[cid])
            nc.append(q)
    # 날짜 칸(요일별)
    for d, g in by_day.items():
        tc = clone(g[0].findall(HP + "tc")[0])
        P.strip_lineseg(tc)
        add("daycell", tc, day=d)
    add("cell", cell_proto)
    add("header", header_tr)
    add("footer", footer_tr)
    for k, v in bfs.items():
        etree.SubElement(protos, "bf", pos=k, ids=",".join(v))
    row_h = int(ref[1].findall(HP + "tc")[0].find(HP + "cellSz").get("height", "2400")) if n > 1 else 2400
    # 틀(표 바깥) 만들기: 큰 표의 줄을 지우고 자리표시를 둔다
    for tr in list(big.findall(HP + "tr")):
        big.remove(tr)
    mark = etree.SubElement(big, HP + "tr")
    mark.set("mark", "ROWS")
    # 제목 칸: 메모 필드 제거 후 한 줄로
    for el in list(sec.iter(HP + "fieldBegin")):
        if el.get("type") == "MEMO":
            ctrl = el.getparent()
            ctrl.getparent().remove(ctrl)
    for el in list(sec.iter(HP + "fieldEnd")):
        ctrl = el.getparent()
        ctrl.getparent().remove(ctrl)
    for p in sec.iter(HP + "p"):
        s = ptext(p)
        if s.replace(" ", "").startswith(org_sample + "주간주요일정") and not any(local(c) == "tbl" for r in p.findall(HP + "run") for c in r):
            runs = [r for r in p.findall(HP + "run") if r.find(HP + "t") is not None]
            cp = runs[0].get("charPrIDRef")
            P.set_par_runs(p, [(cp, "{{org}} 주간 주요일정")])
    _mark_period(sec)
    P.strip_lineseg(sec)
    sanitize_package(pkg, extra_roots=[protos])
    os.makedirs(out_dir, exist_ok=True)
    pkg.save(os.path.join(out_dir, "template.hwpx"))
    with open(os.path.join(out_dir, "protos.xml"), "w", encoding="utf-8") as f:
        f.write(etree.tostring(protos, encoding="unicode"))
    form = {"id": "weekly_schedule", "name": "주간 주요일정 (표)", "audience": "주간 업무", "kind": "weekly_schedule",
            "note": "월~일 날짜별 표. 일정이 많으면 그날 줄이 늘어납니다", "row_height": row_h}
    with open(os.path.join(out_dir, "form.json"), "w", encoding="utf-8") as f:
        json.dump(form, f, ensure_ascii=False, indent=2)
    left = [x for x in (P.t_text(t) for t in sec.iter(HP + "t")) if x.strip() and "{{" not in x]
    return {"id": "weekly_schedule", "leftover": left, "protos": ["daycell×%d" % len(by_day)], "style": {}}


def _mark_period(sec):
    """'【2026. 11. 9.(월) ~ 11. 15.(일)】' 가 여러 t 에 나뉘어 있어도 하나의 {{period}} 로 바꾼다."""
    ts = list(sec.iter(HP + "t"))
    for i, t in enumerate(ts):
        acc = P.t_text(t)                                 # 묶음빈칸(fwSpace) 뒤의 글까지
        if "【" in acc:
            pre = acc.split("【")[0]
            j = i
            while "】" not in acc and j + 1 < len(ts):
                j += 1
                acc += P.t_text(ts[j])
            post = acc.split("】", 1)[1] if "】" in acc else ""
            P.set_t(t, pre + "【{{period}}】" + post)
            for k in range(i + 1, j + 1):
                P.set_t(ts[k], "")
            return True
    return False


# =========================================================== 주요일정 표 생성
def _right_parapr(pkg):
    """오른쪽 맞춤이고 여백·문단 간격이 없는 문단 모양 번호(없으면 None)"""
    from .package import HH
    HC = "{http://www.hancom.co.kr/hwpml/2011/core}"
    best = None
    for pp in pkg.header().iter(HH + "paraPr"):
        al = pp.find(HH + "align")
        if al is None or al.get("horizontal") != "RIGHT":
            continue
        mg = next(pp.iter(HH + "margin"), None)
        vals = [int(mg.find(HC + k).get("value", "0")) if mg is not None and mg.find(HC + k) is not None else 0 for k in ("intent", "left", "right", "prev", "next")]
        if not any(vals):
            return pp.get("id")
        if best is None and vals[1] == 0 and vals[2] == 0 and vals[0] == 0:
            best = pp.get("id")
    return best


class WeeklyScheduleForm:
    def __init__(self, folder):
        self.folder = folder
        with open(os.path.join(folder, "form.json"), encoding="utf-8") as f:
            self.meta = json.load(f)
        with open(os.path.join(folder, "protos.xml"), encoding="utf-8") as f:
            root = P.parse_xml(f.read().encode("utf-8"))
        self.daycells = {e.get("day"): e[0] for e in root.findall("daycell")}
        self.cell = root.find("cell")[0]
        self.header = root.find("header")[0]
        self.footer = root.find("footer")[0]
        self.styles = {s.get("name"): [list(c) for c in s.findall("cell")] for s in root.findall("style")}
        self.bf = {b.get("pos"): b.get("ids").split(",") for b in root.findall("bf")}

    id = property(lambda s: s.meta["id"])
    name = property(lambda s: s.meta["name"])

    def _cell(self, pos, col, paras, texts, width_from):
        tc = clone(self.cell)
        tc.set("borderFillIDRef", self.bf[pos][col])
        sub = tc.find(HP + "subList")
        lines = texts if isinstance(texts, list) else [texts]
        for ln_i, ln in enumerate(lines):
            p = clone(paras[min(ln_i, len(paras) - 1)])
            runs = p.findall(HP + "run")
            if col == 1 and len(runs) >= 2 and ln:            # 일정명: '• ' + 이름
                specs = [(runs[0].get("charPrIDRef"), "• "), (runs[-1].get("charPrIDRef"), ln)]
            else:
                cp = runs[0].get("charPrIDRef") if runs else "0"
                for r in runs:
                    if P.run_text(r).strip():
                        cp = r.get("charPrIDRef")
                specs = [(cp, ln)]
                if col == 1 and ln and not ln.startswith("•"):
                    specs = [(cp, "• " + ln)]
            P.set_par_runs(p, specs)
            sub.append(p)
        return tc

    def render(self, data):
        """data: {"org","start":"2026-11-09","events":[{date,time,title,place,dept,attend,note,important}], "min_rows":3}"""
        pkg = Package.load(os.path.join(self.folder, "template.hwpx"))
        sec = pkg.section(0)
        start = T.week_monday(T.parse_date(data["start"]))
        end = start + datetime.timedelta(days=6)
        period = "%s ~ %s" % (T.fmt_date_long(start), T.fmt_date_long(end) if end.year != start.year else T.fmt_date_short(end))   # 해가 바뀌는 주는 끝에도 연도
        for t in sec.iter(HP + "t"):
            if "{{" in P.t_text(t):
                if "{{period}}" in P.t_text(t):              # 표 위에 '【작성 기간】'을 오른쪽 맞춤으로 — 앞 공백으로 맞추면 줄이 넘쳐 '11. 15.】' 조각이 표 위에 겹쳐 보인다
                    P.set_t(t, "【%s】" % period)              # 샘플의 '<fwSpace/>11. 15.(일)】' 꼬리까지 지운다
                    par = t.getparent().getparent()
                    rid = _right_parapr(pkg)
                    if rid is not None and par is not None and par.tag == HP + "p":
                        par.set("paraPrIDRef", rid)
                else:
                    P.edit_t(t, lambda x: x.replace("{{org}}", data.get("org") or ""))
        big = next(t for t in sec.iter(HP + "tbl") if t.find(HP + "tr") is not None and t.find(HP + "tr").get("mark") == "ROWS")
        big.remove(big.find(HP + "tr"))
        by_date = collections.defaultdict(list)
        for ev in data.get("events", []):
            dd = safe_date(ev.get("date"))
            if dd is not None:                          # 날짜를 못 읽은 일정은 표에서 뺀다
                by_date[dd].append(ev)
        min_rows = int(data.get("min_rows", 3))
        row_h = int(self.meta.get("row_height", 2400))
        rows = [clone(self.header)]
        total_h = int(self.header.find(HP + "tc").find(HP + "cellSz").get("height", "1700"))
        # 일정이 많아 줄이 늘면 한 쪽에 들어가도록 줄 높이를 줄인다(최소 1700). 일정이 적으면 원래 높이
        n_rows = sum(max(min_rows, len(by_date.get(start + datetime.timedelta(days=i), []))) for i in range(7))
        foot_h = int(self.footer.find(HP + "tc").find(HP + "cellSz").get("height", "0"))
        row_h = max(1700, min(row_h, (66000 - total_h - foot_h) // max(1, n_rows)))
        for di in range(7):
            day = start + datetime.timedelta(days=di)
            wd = T.WEEKDAYS[di]
            evs = sorted(by_date.get(day, []), key=lambda e: T.time_key(e.get("time")))
            n = max(min_rows, len(evs))
            for i in range(n):
                pos = "first" if i == 0 else "last" if i == n - 1 else "mid"
                if n == 1:
                    pos = "last"
                ev = evs[i] if i < len(evs) else None
                tr = etree.Element(HP + "tr")
                if i == 0:
                    dc = clone(self.daycells[wd] if wd in self.daycells else next(iter(self.daycells.values())))
                    ps = dc.find(HP + "subList").findall(HP + "p")
                    texts = ["%d.%d." % (day.month, day.day), "(%s)" % wd]
                    for p, tx in zip(ps, texts):
                        r = p.find(HP + "run")
                        P.set_par_runs(p, [(r.get("charPrIDRef") if r is not None else "0", tx)])
                    for extra in ps[len(texts):]:
                        dc.find(HP + "subList").remove(extra)
                    dc.find(HP + "cellSpan").set("rowSpan", str(n))
                    dc.find(HP + "cellSz").set("height", str(row_h * n))
                    tr.append(dc)
                style = "important" if ev and ev.get("important") else "normal"             # 토·일 일정도 검은 글씨(붉은 주말 모양은 쓰지 않는다)
                cells = self.styles[style]
                if style == "normal" and not ev:
                    cells = self.styles["normal"]
                vals = ([ev.get("time", ""), ev.get("title", ""), ev.get("place", ""), ev.get("dept", ""),
                         ev.get("attend", ""), ev.get("note", "")] if ev else [""] * 6)
                if ev and ev.get("note"):
                    vals[5] = [x for x in re.split(r"\s*\n\s*", ev["note"]) if x] or [""]
                for col in range(6):
                    paras = cells[col] if col < len(cells) else cells[-1]
                    tc = self._cell(pos, col, paras, vals[col], None)
                    tc.find(HP + "cellSz").set("height", str(row_h))
                    tr.append(tc)
                rows.append(tr)
                total_h += row_h
        foot = clone(self.footer)
        rows.append(foot)
        total_h += int(foot.find(HP + "tc").find(HP + "cellSz").get("height", "0"))
        for tr in rows:
            big.append(tr)
        # rowSpan 으로 비는 열 보정 (날짜 칸이 있는 줄 다음 줄들은 colAddr 1부터)
        _fix_addresses(big)
        big.set("rowCnt", str(len(rows)))
        big.find(HP + "sz").set("height", str(total_h))
        P.strip_lineseg(sec)
        return pkg


def _fix_addresses(tbl):
    """rowSpan 으로 가려진 칸을 감안해 모든 칸의 (행, 열) 주소를 다시 계산."""
    occupied = set()
    for ri, tr in enumerate(tbl.findall(HP + "tr")):
        col = 0
        for tc in tr.findall(HP + "tc"):
            while (ri, col) in occupied:
                col += 1
            a = tc.find(HP + "cellAddr")
            a.set("rowAddr", str(ri))
            a.set("colAddr", str(col))
            sp = tc.find(HP + "cellSpan")
            cs, rs = int(sp.get("colSpan", "1")), int(sp.get("rowSpan", "1"))
            for r in range(ri, ri + rs):
                for c in range(col, col + cs):
                    occupied.add((r, c))
            col += cs


# =========================================================== 주간업무계획 글에서 일정 뽑기
_SYM = r"[\U000F0000-\U000FFFFF①-⑳❶-❿➊-➓㈀-㋿□■▣◆▶●○]"
_GANADA = "[가나다라마바사아자차카타파하]"
# 글머리 줄: '◦ 글' · '- 글' 은 글만, '※ 글' · '가. 글' · '(가) 글' 은 표시까지 내용으로
_BULLET_LINE = re.compile(r"^\s*(?:[%s‣▸▪*\-–—]\s*)?(?:(?<=[%s‣▸▪*\-–—])|(?<=[%s‣▸▪*\-–—]\s)|(?=※|%s[.)]\s*\S|\(%s\)))\s*(.+)$" % (
    (re.escape(T.BULLETS),) * 3 + (_GANADA, _GANADA)))
_SUB_LINE = re.compile(r"^\s*(?:[‣▸▪*\-–—※]|%s[.)]|\(%s\))" % (_GANADA, _GANADA))                     # 바로 위 '◦ 내용' 에 딸린 줄


_COVER_WORDS = {"순서", "목차"}
_DOC_TITLE = re.compile(r"^(?:[가-힣]{2,12}?(?:시|국|과|소|단|실|원|관|센터|본부))?(?:주간)?(?:주요)?(?:업무계획|일정)$")     # '문화교육국 주간 주요일정' · '주간업무계획'
_PERIOD_LINE = re.compile(r"^[\[【〔].*[~∼～].*[\]】〕]$")                                                               # 주요일정 표 위의 【2026. 11. 9.(월) ~ 11. 15.(일)】


_CLOSING = re.compile(r"^(?:끝|이상|이상입니다|감사합니다|고맙습니다|수고하세요|수고하십시오)[\s.!~]*$")                                # 글 끝의 인사·'끝.'
_BYE = re.compile(r"(?:부탁\s*(?:드립니다|드려요|합니다|해요)|바랍니다|바래요|바라요|주세요|주십시오|하세요|하십시오|(?:보내|말씀|공유|안내|전달|송부|제출|보고)\s*드(?:립니다|려요|렸습니다))[\s.!~^)]*$")      # 맨 끝의 '확인 부탁드립니다.'
_GREETING = re.compile(r"(?:니다|세요|십시오|드려요|할게요|[예에]요)[\s.!~^)]*$")                                            # 맨 앞의 '다음 주 일정 보내드립니다.'
# 날짜·숫자·기호를 뺀 머리글: '다음 주 주요 일정' · '[이번주 업무계획]' · '문화유산과 주간업무 보고'
_ORG = r"[가-힣]{2,10}(?:국|과|본부|담당관|사업소|보건소|센터|사업단)"
_WEEK_HEAD = re.compile(r"^(%s)?((?:다음|이번|지난)주|[금차내]주|주간)?(?:간|의)?(%s)?(주간)?(?:주요|행사|업무|추진)*(?:일정|업무|계획|행사|사항)+(?:안내|보고|공유|목록|알림|표)?$" % (_ORG, _ORG))
_WEEK_NO = re.compile(r"(?:(?:19|20)\d{2}년\s*)?\d{1,2}월\s*(?:제?\s*\d\s*주\s*차?|(?:[첫둘셋넷]|다섯)째\s*주|마지막\s*주)")            # '1월 1주' · '1월 첫째 주'


_DOC_NAME = re.compile(r"(?:회의|보고|업무|설명|참고)\s*자료\W*$")                                                          # '확대간부회의 자료'


def _week_title(t):
    """'다음 주 주요 일정' · '1월 1주 주간업무계획' · '2027년 주요업무' 같은 머리글이면 그 match"""
    flat = re.sub(r"\(\s*[월화수목금토일]\s*\)|(?:19|20)\d{2}년|\d{1,2}월|[\d\W_]+", "", T.DATE_RE.sub(" ", _WEEK_NO.sub(" ", t)))
    m = _WEEK_HEAD.match(flat)
    return m if m and (m[1] or m[2] or m[3] or m[4] or T.DATE_RE.search(t) or re.search(r"(?:19|20)\d{2}년|\d{1,2}월", t)) else None


def _week_span(t, base):
    """'2027. 1. 4.(월) ~ 1. 10.(일)' 처럼 작성하는 주(월요일부터 한 주)만 적은 줄인지"""
    if re.search(r"[가-힣]", re.sub(r"[년월일]|\(\s*[월화수목금토일]\s*\)", "", T.DATE_RE.sub(" ", t))):
        return False
    w = T.read_when(t.strip("[]【】〔〕<>〈〉()"), base)
    return bool(w and w["end_date"] and w["date"].weekday() == 0 and 4 <= (w["end_date"] - w["date"]).days <= 6)


def _title_dept(t):
    """'문화유산과 주간업무' 같은 머리글에 적힌 과 이름(국은 뺀다)"""
    m = _week_title(t)
    return next((x for x in (m[1], m[3]) if x and _is_dept(x) and not x.endswith("국")), "") if m else ""


def _lead(lines, k, base):
    """k 번째 줄이 첫 일정 앞의 인사말·머리글·국 이름인지 → 아니면 None, 맞으면 거기 적힌 과 이름(없으면 '')"""
    t = lines[k].strip()
    if _org_tag(t, _org_names("")):
        return ""
    nxt = next((x for x in lines[k + 1:] if x.strip()), "")
    prev = next((x for x in reversed(lines[:k]) if x.strip()), "")
    report = re.compile(r"보고\W*$")

    def numbered():                                                       # 아래에 번호 달린 제목이 있는지(긴 글에서 느려지지 않게 필요할 때만 본다)
        return any(map(_head, lines[k + 1:]))
    if _when_text(t, base) and (_DOC_NAME.search(nxt) or _DOC_NAME.search(prev) or _week_title(nxt) and not report.search(nxt) or report.search(prev) and _week_title(prev) and numbered()) or \
            _is_place(t) and T.TIME_RE.search(_when_text(prev, base)):
        return ""                                                         # '확대간부회의 자료' 의 회의 일시와 그 아래의 장소
    if report.search(t) and _week_title(t) and _bare(lines[k]) and _when_text(nxt, base) and numbered():
        return ""                                                         # 번호 달린 제목들 위의 '주간 주요업무 보고 / 1. 4.(월) 09:00'
    if not _bare(lines[k]) or _head(lines[k]) or T.TIME_RE.search(t):
        return None
    days = list(T.DATE_RE.finditer(_WEEK_NO.sub(" ", t)))
    if _GREETING.search(t) and not days:
        return ""
    if len(days) == 1 and not re.search(r"[~∼～]", t):
        return None                                                       # '1. 4.(월) 주간업무 보고' 는 일정이다
    if (_field(nxt) or ("title",))[0] != "title" and not _title_like(nxt) or report.search(t) and T.TIME_RE.search(_when_text(nxt, base)):
        return None                                                       # 바로 아래에 '일시 : …' 가 오는 '주간업무 보고' 는 회의 이름
    if _DOC_NAME.search(t):
        return ""
    if _week_span(t, base):
        return ""
    m = _week_title(t)
    if not m and _head(nxt) and _WEEK_HEAD.match(re.sub(r"[\W_]+", "", t)):
        return ""                                                         # 번호 달린 제목들 바로 위의 '주요 업무'
    return _title_dept(t) if m else None


def _drop_lead(lines, base=None):
    """첫 일정보다 앞에 적은 인사말·머리글·국 이름 줄을 뺀다(머리글에 적힌 과는 그 아래 일정의 과로 남긴다). 그것 말고 아무것도 없으면 그대로"""
    full = [n for n, x in enumerate(lines) if x.strip()]
    for n in full[:0:-1][:3]:                                             # 맨 끝의 '확인 부탁드립니다.'
        if not _bare(lines[n]) or not _BYE.search(lines[n]) or T.DATE_RE.search(lines[n]) or _field(lines[n]):
            break
        lines = lines[:n]
    k, dept = 0, ""
    above, hello = "", set()
    for n, x in enumerate(lines[:8]):                                     # 표지: 회의 일시·장소·과 이름을 적고 그 아래에 작성하는 주나 자료 이름을 적은 글
        t = x.strip()
        if _is_dept(t):
            above = "" if t.endswith("국") else t
        elif _week_span(t, base) or _bare(x) and not _valued(next((y for y in lines[n + 1:] if y.strip() and not _when_text(y, base)), "")) and (
                _DOC_NAME.search(t) or _week_title(t) and any(map(_head, lines[n + 1:]))):
            k, dept = n + 1, above or _title_dept(t)
        elif _GREETING.search(t) and _lead(lines, n, base) == "":
            hello.add(n)
        elif t and not _when_text(x, base) and not _is_place(t) and _lead(lines, n, base) is None:
            break
    if any(x.strip() for n, x in enumerate(lines) if n not in hello):
        lines = [x for n, x in enumerate(lines) if n < k or n not in hello]
    while k < len(lines):
        t = lines[k].strip()
        got = ("" if t.endswith("국") else t) if _is_dept(t) and any(x.strip() for x in lines[k + 1:]) else _lead(lines, k, base) if t else ""
        if got is None:
            break
        k, dept = k + 1, got or dept
    return ([dept, ""] if dept else []) + lines[k:] if any(x.strip() for x in lines[k:]) else lines


_PAREN_KEY = re.compile(r"^(\s*(?:[◦○ㅇ▸‣\-·•*]\s*)?)[(\[【〔]\s*([가-힣][가-힣\s·ㆍ/]{1,8})\s*[)\]】〕]\s*[:：]?\s*(?=\S)")


_ANY_MARK = re.compile(r"^(\s*)((?:[^\w\s(（\[【〔「『《〈<\"'“”‘’~∼～:：.,+%…]\s*)+)(?=[가-힣(（\[【〔])")


def _same_marks(lines):
    """'■ 일시 : …' · '▶ 장소 : …' · '※ 협조 : …' 처럼 항목 줄에 단 기호를 '◦' 로 고른다. '▶ 행사명 : 석탑 점검' 은 기호를 뺀다"""
    def rest(x):
        m = _ANY_MARK.match(x)
        return x[m.end():] if m and not _MARKS.fullmatch(m[0]) else ""

    def field(t):
        lab = _label_parts(t) if t else None
        return lab if lab and (re.match(r"^[가-힣][가-힣\s·ㆍ/,]*[:：]", t) or lab[0] in ("when", "whenplace") and T.DATE_RE.search(lab[1])) else None
    used = {_ANY_MARK.match(x)[2].strip() for x in lines if (field(rest(x)) or ("title",))[0] != "title"}
    out = []
    for x in lines:
        t, m = rest(x), _ANY_MARK.match(x)
        lab = field(t)
        if lab and lab[0] == "title":
            x = m[1] + t
        elif t and m[2].strip() in used and (lab or (T.split_label(t) or ("", ""))[1].strip() or _label_parts(t) and not _title_like(t)):
            x = m[1] + "◦ " + t
        out.append(x)
    return out


_ISSUE_BOX = re.compile(r"^(?:현안|당면)\s*업무\s*\(\s*[\d\-]*\s*\)$")                                                   # 간부회의 자료의 제목 상자 '현안업무(5)'


def _meeting(lines):
    """간부회의 자료에서 일정이 아닌 줄을 뺀다: '현안업무(5) | 제목 | (문화유산과)' 상자는 과 이름만 남기고,
    '□ 추 진 방 향' 표와 '◦ 일정 / ▸일시 : …' 들을 묶은 '▪ 묶음' 줄은 뺀다"""
    lines = [y for x in lines for y in (x.split("\t") if _ISSUE_BOX.match(x.split("\t")[0].strip()) else [T.TAB_COLON.sub(" : ", x)])]

    def after(k):
        return next((j for j in range(k + 1, len(lines)) if lines[j].strip()), len(lines))
    out, k = [], 0
    while k < len(lines):
        s, nxt = lines[k].strip(), after(k)
        if _ISSUE_BOX.match(s):
            k += 1
            for _ in range(3):                                            # 제목(두 줄까지)과 '(과)'
                m = re.fullmatch(r"[(（]\s*(\S+)\s*[)）]", lines[nxt].strip()) if nxt < len(lines) else None
                if m and _is_dept(m[1]):
                    out += ["", m[1], ""]
                    k = nxt + 1
                    break
                if nxt >= len(lines) or T.mark_kind(lines[nxt].strip()) or _head(lines[nxt]):
                    k = nxt
                    break
                nxt = after(nxt)
            continue
        if T.mark_kind(s) == "h" and re.sub(r"\s", "", s[1:]) == "추진방향":
            end = next((j for j in range(k + 1, len(lines)) if T.mark_kind(lines[j].strip()) == "h"), len(lines))
            if end < len(lines) and _group(lines[end]) and not any(T.DATE_RE.search(x) for x in lines[k:end]):
                k = end
                continue
        if s[:1] == "▪" and nxt < len(lines) and T.mark_kind(lines[nxt].strip()) == "b" and lines[nxt].strip()[0] != "▪" and not _field(lines[k]) and not _field(lines[nxt]):
            sub = lines[after(nxt)] if after(nxt) < len(lines) else ""
            if (_field(sub) or ("",))[0] in ("when", "whenplace", "place") and T.mark_kind(sub.strip()) != "b":
                k += 1
                continue
        out.append(lines[k])
        k += 1
    return out


def clean_plan_lines(lines):
    """표지·목차에서 딸려 온 찌꺼기 줄('ㅍ', '□', '……', '1', '순 서' 같은 글자 없는 줄·표지 글)을 뺀다.
    날짜만 적은 줄(일시 줄)과 글자가 있는 줄은 그대로 둔다."""
    out = []
    for ln in _same_marks(_meeting(lines)):
        t = ln.strip()
        if not t:
            out.append(ln)
            continue
        m = _PAREN_KEY.match(ln)
        if m and re.sub(r"[\s·ㆍ/]", "", m[2]) in {**_LABEL_MAP, **_COMBINED, **dict.fromkeys(_WHEN_KEYS)}:
            ln = m[1] + m[2].strip() + " : " + ln[m.end():]                  # '(장소) 미륵사지' · '[일시] 1. 5.(화)'
            t = ln.strip()
        flat = re.sub(r"[\s·ㆍ]", "", t)
        if flat.upper() == "MEMO":                                           # 메모 쪽(M E M O) 이후는 일정이 아니다
            break
        if _CLOSING.match(t) or flat in _COVER_WORDS or len(flat) > 3 and _DOC_TITLE.match(flat) or _PERIOD_LINE.match(t) and T.DATE_RE.search(t):
            continue
        if not re.search(r"[가-힣A-Za-z]", re.sub(r"[ㄱ-ㅣ]", "", t)):      # 한글 완성 글자·영문이 하나도 없다
            if T.DATE_RE.search(t) or T.TIME_RE.search(t):
                out.append(ln)                                              # 날짜·시각 줄은 일시일 수 있어 남긴다
            continue
        out.append(ln)
    return out


def _org_names(org):
    return {re.sub(r"\s", "", o) for o in [org or ""] + DEFAULT_ORGS if o}


def _org_tag(line, names):
    """국 이름만 적힌 줄이면 그 국 이름('【문화교육국】' · '■ 문화교육국' 도), 아니면 빈 글"""
    key = re.sub(r"[\s\[\]【】()<>〈〉《》「」■□▣◆◇●○]", "", line)
    return key if key in names else ""


def split_org_sections(lines, orgs):
    """줄 목록에서 국 이름만 적힌 줄을 경계로 나눈다 → {국이름: [줄]}"""
    out = collections.OrderedDict()
    cur = None
    names = {re.sub(r"\s", "", o) for o in orgs}
    for ln in lines:
        key = _org_tag(ln, names)
        if key:
            cur = key
            out.setdefault(cur, [])
            continue
        if cur is not None:
            out[cur].append(ln)
    return out


def _has_when(line):
    lab = _label_parts(line)
    return bool(lab and lab[0] in ("when", "whenplace") and _when_rank(lab[2]) > 1 and T.DATE_RE.search(lab[1]))


def doc_lines(body, whole, org=None):
    """열려 있는 문서의 줄 목록: 본문만 훑은 글(body)에 전체 글(whole)의 국 이름표를 제자리에 끼운다.
    본문만 훑으면 표 안에 있는 이름표가 빠지고, 전체 글에는 주요일정 표의 칸 글까지 한 줄씩 섞여 있어 어느 하나만으로는 잘못 읽는다.
    항목을 표 상자 안에 쓴 문서(본문에 일시가 없거나 전체 글에 더 많은 문서)나 주요일정 표만 있는 문서는 전체 글을 쓴다."""
    b, w = (body or "").splitlines(), (whole or "").splitlines()
    if not any(T.DATE_RE.search(x) and not _PERIOD_LINE.match(x.strip()) or _head(x) for x in b) or sum(map(_has_when, w)) > sum(map(_has_when, b)):
        return w if any(x.strip() for x in w) else b

    def keyed(lines):                                                   # 기호·빈칸은 두 방법이 다르게 읽을 수 있어 글자·숫자로만 견준다
        ks = [(i, re.sub(r"[^0-9A-Za-z가-힣]", "", x)) for i, x in enumerate(lines)]
        return [(i, k) for i, k in ks if k]
    kb, kw = keyed(b), keyed(w)
    where = {}                                                          # 전체 글의 줄 번호 → 본문의 줄 번호
    for m in difflib.SequenceMatcher(None, [k for _i, k in kw], [k for _i, k in kb], autojunk=False).get_matching_blocks():
        for n in range(m.size):
            where[kw[m.a + n][0]] = kb[m.b + n][0]
    if len(where) * 2 < len(kb):                                        # 두 글이 거의 맞지 않으면 이름표 자리를 알 수 없다
        return w or b
    names, tags, at = _org_names(org), collections.defaultdict(list), 0
    for j, x in enumerate(w):
        if j in where:
            at = where[j] + 1
        elif _org_tag(x, names):
            tags[at].append(x)
    out = []
    for i, x in enumerate(b + [None]):
        out += tags[i] + ([x] if x is not None else [])
    return out


def _real_title(t):
    """일정 제목다운 글인지 — 날짜·요일·기호뿐이거나('(화)' · '~ 11. 14.(토)') 부서 이름뿐이면 표 칸에서 딸려 온 글이다"""
    s = re.sub(r"[(（]\s*[월화수목금토일]\s*[)）]", " ", T.TIME_RE.sub(" ", T.DATE_RE.sub(" ", t)))
    return len(re.findall(r"[가-힣A-Za-z一-龥]", s)) >= 2 and not _is_dept(t.strip())


def read_plan(lines, org, monday, every=False):
    """문서에서 가져온 줄 → (일정 항목, 다른 국 이름표 목록).
    org 의 이름표가 있으면 그 국 부분만 읽고, 이름표가 하나도 없으면 전체를 우리 국 글로 본다. 다른 국 이름표만 있으면 항목 없이
    그 이름들을 돌려준다(남의 국 일정을 말없이 섞지 않게) — 그래도 모두 읽으려면 every=True."""
    names = _org_names(org)
    lines = clean_plan_lines(lines)
    secs = {} if every else split_org_sections(lines, names)
    key = re.sub(r"\s", "", org or "")
    if key in secs:
        lines = secs[key]
    elif secs:
        return [], list(secs)
    plain, table = _tables([x for x in lines if not _org_tag(x, names)], monday)
    items = _read_items(plain, monday)
    if table and not any(i.get("date") for i in items):                     # 주요일정 표만 있는 문서. 계획이 함께 있으면 표는 보지 않는다(같은 일정이 두 번 들어가지 않게)
        items = [i for i in items if i.get("place") or i.get("lines")] + _read_items(table, monday)
    return items, []


def _read_items(lines, monday):
    """우리 국 부분의 줄 → 일정 항목"""
    lines, left = _arrange(lines, monday, doc=True), []
    items = parse_plan_lines(lines, monday, left)
    seen = {re.sub(r"\W", "", i["title"]) for i in items}                # 주요일정 표의 칸에서 딸려 온 같은 제목은 남은 줄이 아니다
    rest = [i for i in left if _titled(lines, i) and re.sub(r"\W", "", _who_tail(lines[i]) or lines[i]) not in seen]
    if items and not rest and all(i.get("date") for i in items) and sum(map(_has_when, lines)) <= len(items):
        return items                                                    # 번호 달린 제목마다 일시를 찾았고 남는 줄도 없으면 다 읽은 것
    loose = [i for i in parse_loose_plan(lines, "", "", "", monday) if _real_title(i["title"])]

    def score(its):
        return sum(1 for i in its if i.get("date")), sum(1 for i in its if i.get("place")), len(its)
    a, b = score(loose), score(items)
    if a[:2] == b[:2] and items and not left:
        return items                                                    # 번호 달린 제목에 줄이 다 붙었다: 그 앞에 적은 글('상황실' …)은 일정이 아니다
    return loose if a > b or rest and a == b else items                  # 번호 기호 서식이 아니면 '제목 기준'으로 일시·장소·주최·내용을 붙여 읽는다


# 행사 날이 아니라 그 전에 할 일의 날짜: 접수기간 · 신청기한 · 모집기간 …
_PAPER_DAY = re.compile(r"^(?:접수|신청|모집|등록|예매|예약|제출|공모|공고|응모|홍보|준비|사전|투표|설문|공람|열람|참가신청)")


def _when_rank(key):
    """날짜가 붙은 이름의 차례: 일시·행사일(3) > 운영기간·점검기간(2) > 접수기간·이름 모를 항목(1). 한 항목에 여럿이면 큰 것이 일시다"""
    if _PAPER_DAY.match(key):
        return 1
    if key.endswith(("기간", "기한")):
        return 2
    return 3 if key in _LABEL_MAP or key in _WHEN_KEYS or key in _COMBINED or key.endswith(("일시", "일자")) else 1


def _put_when(cur, key, val, base=None):
    """날짜가 붙은 줄을 항목에 넣는다 → 그 줄이 항목의 일시가 되었는지.
    앞에 읽은 '접수기간' 보다 '일시' 가 나중에 나오면 바꾼다. 일시가 되지 못한 줄은 적은 이름 그대로 남긴다."""
    rank = _when_rank(key)
    name = "일시" if rank == 3 and not (key == "시간" and T.read_when(val, base) is None) else key
    old = cur.get("_when")
    if "date" in cur:
        if not old or rank <= old[0] or T.read_when(val, base) is None:
            cur["lines"].append((name, val))
            return False
        for k in ("date", "end_date", "time", "end_time", "time_split", "when_raw", "when_note", "_when"):
            cur.pop(k, None)
        if old[3]:                                                       # 접수기간 줄에서 떼어 온 장소는 행사 장소가 아니다
            cur["place"] = ""
        cur["lines"].append(old[1:3])
    n = len(cur["lines"])
    _fill_when(cur, val, base)
    if "date" not in cur:
        cur["lines"][n:] = [(name, val)]
        return False
    had = cur.get("place")
    _take_place(cur)
    if not cur.get("place") and _is_place(cur.get("when_note") or ""):    # '일시 : 1. 5.(화) 14:00, 시청 대회의실'
        cur["place"] = cur.pop("when_note")
    cur["_when"] = (rank, name, val, cur.get("place") != had)
    return True


def _put_day(cur, text, base, placed):
    """이름표 없이 '1. 5.(화) 14:00, 솜리마루' 로 적은 줄 → 일시와 장소. placed: 아래에 '장소 : …' 줄이 따로 있는지"""
    if _put_when(cur, "일시", text, base) and not cur.get("place") and not placed and cur.get("time") and _spot(cur.get("when_note") or ""):
        cur["place"] = cur.pop("when_note")


NO_TITLE = "(행사·업무명)"                                             # 제목 없이 일시부터 적은 글의 제목 자리


def _finish(items, base=None):
    """다 읽은 항목들: 제목이나 일시 뒤에 붙여 적은 날짜·장소·과를 제자리로 옮기고, 따로 적은 시각을 날짜에 붙이고, 읽는 동안만 쓰던 값을 지운다"""
    for n, it in enumerate(items):
        one = None if "date" in it or any(re.sub(r"\s", "", l) == "일시" for l, _v in it["lines"]) else _one_line(it["title"], base)
        if one and _wordy(one[0]):                                        # '1. 석탑 점검 : 1. 5.(화) 14:00, 미륵사지'
            it["title"] = one[0]
            _put_one(it, one, base)
        for key in ("title", "place"):                                    # '석탑 점검(문화유산과) 1. 5.(화)' · '1. 5.(화) 14:00 / 미륵사지 / 문화유산과' · '미륵사지 (담당: 홍길동)'
            m = _TAIL_PAREN.search(it.get(key) or "") or re.search(r"\s*[/,]\s*([^/,]+)$|\s+([가-힣]+과)$", it.get(key) or "")
            text = next(filter(None, m.groups()), "") if m and m.start() and (one or key == "place") else ""
            man = re.match(r"^담당자?\s*[:：]?\s*([가-힣]{2,4})(?:\s+(\d[\d\-]+))?$", text)
            who = ("", man[1], man[2] or "") if man and _name_line(man[1]) else _who_line(text)
            if who and all(map(_name_line, who[1].split())):
                it[key] = _trim(it[key][:m.start()])
                _set_who(it, *who)
        m = re.match(r"^(?:[(（\[【〔<〈]\s*([^()（）\[\]【】〔〕<>〈〉]+?)\s*[)）\]】〕>〉]|([가-힣]+(?: [가-힣]{3})?)\s*[:：])\s*(.+)$", it["title"])                # '[문화유산과] 석탑 점검' · '문화유산과 : 석탑 점검'
        who = _who_line(m[1] or m[2]) if m else None
        if who:
            it["title"] = m[3]
            _set_who(it, *who)
        w = it.pop("_when", None)
        if w and w[0] == 1:                                               # '설계 심의 : 1. 7.(목)' 의 날짜로 정했으면 계획에는 적은 이름 그대로 쓴다
            it["when_label"] = w[1]
        got, lines = _join_time(it, it["lines"])
        got = dict(got, lines=lines)
        if got.get("date") and not got.get("time") and _HALF_DAY.fullmatch(got.get("when_note") or ""):      # '1. 5.(화) 오전' — 시간 칸에 적은 말 그대로
            got["time"] = got.pop("when_note")
        got["title"] = got["title"].strip() or (NO_TITLE if got.get("date") or got.get("place") or got["lines"] else "")
        got = {k: v.replace(_GAP, "") if isinstance(v, str) else v for k, v in got.items()}
        got["lines"] = [(l, v.replace(_GAP, "")) for l, v in got["lines"]]
        items[n] = got
    return [i for i in items if i["title"]]                               # '▶' 처럼 기호만 있던 줄은 일정이 아니다


def _set_who(cur, dept, name, phone):
    """적혀 있는 담당 정보를 항목에 넣는다. 다른 과·다른 사람이면 앞서 채워 둔 이름·내선(내 정보)은 그 사람 것이 아니므로 지운다"""
    if dept and dept != cur.get("dept"):
        cur.update(dept=dept, staff=name, phone=phone)
    elif name and name != cur.get("staff"):
        cur.update(staff=name, phone=phone)
    elif phone:
        cur["phone"] = phone


def _apply_label(cur, kind, val, key, base=None):
    """이름 붙은 줄을 항목에 넣는다 → 다음 줄이 이어 쓸 자리("place" · "line" · None)"""
    if kind in ("when", "whenplace"):
        if _put_when(cur, key, in_week(val, base), base) and kind == "whenplace" and not cur.get("place") and cur.get("when_note", "*")[:1] != "*":
            cur["place"] = re.sub(r"^\(([^()]*)\)$", r"\1", cur.pop("when_note"))      # '일시/장소 : 11. 21. 10:00 회의실' — 시각 뒤의 글이 장소
        return None
    if kind == "place" and not cur.get("place"):
        cur["place"] = val
        return "place"
    if kind in ("staff", "dept"):
        flat = " ".join(re.sub(r"[()（）,/]", " ", val).split())                        # '문화유산과 홍길동(5708)'
        who = read_who(flat)
        m = None if who else re.fullmatch(r"([가-힣]{2,4})(?:\s*(?:주무관|담당|팀장|계장|과장))?(?:\s+(\d[\d\-~.]{2,}))?", flat)
        if who or m and kind == "staff":
            _set_who(cur, *(who or ("", m[1], m[2] or "")))
            return None
    cur["lines"].append((key, val))
    return "line"


def _take_place(cur):
    """'일시 : … / 장소' 로 한 줄에 적은 장소를 장소 칸으로"""
    pl = cur.pop("place_from_when", "")
    if pl and not cur.get("place"):
        cur["place"] = pl


def _wordy(t):
    return bool(re.search(r"[가-힣A-Za-z]{2}", t))


def _number_of(line):
    """제목 줄의 번호 → (모양, 번호): '1.' → ('.', 1) · '2)' → (')', 2) · '①' → ('①', 1) · '❷' → ('❶', 2). 번호가 아닌 기호는 번호 0"""
    s = line.strip()
    m = re.match(r"(\(?)(\d{1,2})([.)]?)", s)
    if m:
        return m[1] + m[3], int(m[2])
    for first, last in (("①", "⑳"), ("❶", "❿"), ("➊", "➓"), ("\U000F02B1", "\U000F02C4"), ("\U000F02CE", "\U000F02E1")):
        if first <= s[:1] <= last:
            return first, ord(s[0]) - ord(first) + 1
    return s[:1], 0


def _sub_numbers(lines):
    """한 일정의 내용에 번호를 매긴 목록('1. 축제' 아래의 '1) 먹거리 부스' · '2) 체험 부스')을 '- ' 줄로 바꾼다 — 따로 된 일정으로 읽히지 않게.
    번호 모양이 제목과 다르고 1부터 새로 시작하며, 그 아래에 일시(또는 이미 읽은 장소)가 따로 없을 때만. subs: 그 일정 안에서 쓴 번호 모양(바깥 것부터) → 마지막 번호"""
    out, top, subs, seen = [], None, {}, set()
    for i, ln in enumerate(lines):
        if not _head(ln):
            if not ln[:1].isspace() and _is_dept(ln.strip()):
                top, subs, seen = None, {}, set()                         # 과 이름 아래에서 번호를 새로 매긴다
            lab = _label_of(ln)
            if lab or ln.strip() and _BULLET_LINE.match(ln):
                seen.add(lab[0] if lab else "content")
            out.append(ln)
            continue
        no = _number_of(ln)
        if top is not None and seen and no[0] != top and no[1] == subs.get(no[0], 0) + 1:
            below = set()
            for x in lines[i + 1:]:
                if _head(x):
                    break
                below.add("when" if _date_line(x, None) else (_label_of(x) or ("",))[0])
            if not below & {"when", "whenplace"} and not ("place" in below and "place" in seen):
                outer = list(subs)
                subs = {k: subs[k] for k in (outer[:outer.index(no[0])] if no[0] in subs else outer)}      # 바깥 번호로 돌아오면 안쪽 번호는 1부터 다시
                subs[no[0]] = no[1]
                out.append(ln[:len(ln) - len(ln.lstrip())] + "- " + ln.strip())
                continue
        top, subs, seen = no[0], {}, set()
        out.append(ln)
    return out


def parse_plan_lines(lines, year=None, left=None):
    """주간업무계획 글 줄 → 항목 목록 (title, dept, staff, phone, date, time, end_time, place, lines).
    제목 줄(1 · 1. · ① · ❶ 등 번호 기호로 시작) 아래의 일시·장소·'일시/장소'·주최·내용 줄을 그 제목에 붙인다.
    year: 연도 없이 적은 날짜를 읽을 기준 — 작성하는 주의 월요일(date)이면 그 주에 가까운 해, 연도(정수)면 그 해.
    left: 목록을 주면 어느 제목에도 붙이지 못한 글 줄(번호 없이 적은 제목 등)의 번호를 담아 준다."""
    items = []
    cur, tail = None, None                                               # tail: 바로 앞 줄의 글을 이어 쓸 자리
    sect, blank, label = None, True, "내용"                              # sect: '문화유산과' 만 적은 줄 — 그 아래 제목들의 과
    owner = ""                                                           # label 을 적은 줄: 그보다 안쪽의 '- 글' 만 그 항목에 딸린다

    def placed(i):
        """이 항목 아래쪽에 '장소 : …' 줄이 따로 있는지"""
        below = itertools.takewhile(lambda x: not _head(x), lines[i + 1:])
        return any((_label_of(x) or ("",))[0] in ("place", "whenplace") for x in below)
    for i, ln in enumerate(lines):
        if not ln.strip():
            tail, blank = None, True
            continue
        after_blank, blank = blank, False
        h = _head_at(lines, i)
        if h:
            dept, staff, phone = h[1] or sect or ("", "", "")
            cur, tail, label = {"title": h[0].strip(), "dept": dept, "staff": staff, "phone": phone, "lines": []}, None, "내용"
            items.append(cur)
            continue
        lab = _field(ln)
        if cur is not None and lab:
            tail = _apply_label(cur, *lab, base=year)
            label, owner = cur["lines"][-1][0] if tail == "line" else "내용", ln
            continue
        k = _BULLET_LINE.match(ln)
        if cur is not None and (k or not (_bare(ln) and _titled(lines, i)) and (T.split_label(ln.strip()) or ("", ""))[1].strip()):       # 글머리 없이 '협조 : …' 로 적은 줄도
            body = k.group(1).strip() if k else ln.strip()
            kv = T.split_label(_MARKS.sub("", body))
            if "date" not in cur and _sure_date(body) and kv is None:    # '◦ 1. 5.(화) 14:00, 미륵사지'
                _put_day(cur, body, year, placed(i))
                tail = None
            elif kv is None and _put_clock(cur, body):                   # 날짜 줄 다음의 '- 14:00'
                tail = None
            elif kv is None:                                             # 이름 없는 '◦ 글' · '- 글' 줄도 버리지 않는다
                if ("date" in cur or _sure_date(_unmark(next(iter(lines[i + 1:]), "")))) and not cur.get("place") and not cur["lines"] and _is_place(body) and not placed(i):
                    cur["place"], tail = body, "place"                   # 일시 바로 다음이나 바로 앞의 '- 미륵사지'
                elif (_who_line(body) or ("", ""))[1] and not cur["staff"]:
                    _set_who(cur, *_who_line(body))                      # '- 문화유산과 홍길동(5708)'
                elif _wordy(body) or _only_time(body):
                    beside = _style(ln) == _style(owner) and len(ln) - len(ln.lstrip()) <= len(owner) - len(owner.lstrip())
                    label = label if _SUB_LINE.match(ln) and not beside else "내용"
                    _add_text(cur, label, body)
                    tail = "line"
            elif "date" not in cur and _sure_date(kv[1]):                # 이름 모를 항목이라도 날짜가 나오면 일시로 읽는다
                _put_when(cur, re.sub(r"\s", "", kv[0]), kv[1].strip(), year)
                tail = None
            else:
                label, owner, tail = re.sub(r"\s", "", kv[0]), ln, "line"
                cur["lines"].append((label, kv[1].strip()))
            continue
        if not _wordy(ln) or _org_tag(ln, _org_names(None)):
            continue
        if cur is not None and not after_blank and "date" not in cur and not cur["lines"] and not _is_dept(cur["title"]) and _sure_date(ln) and _spot((_one_line(ln, year) or ("",))[0]):
            _put_day(cur, ln.strip(), year, placed(i))
            tail = None
            continue
        who = _who_line(ln.strip())
        if who and (cur is None or after_blank or _section_at(lines, i)):
            sect = who
        elif who and not cur["dept"]:
            _set_who(cur, *who)
        elif cur is None:
            if left is not None and _titled(lines, i):                   # 첫 번호보다 앞에 번호 없이 적은 일정
                left.append(i)
        elif tail and ln[:1].isspace() and not _titled(lines, i):        # 들여 쓴 줄은 앞 줄을 이어 쓴 것
            if tail == "place" and not _is_place(ln.strip()) and (_GUEST.search(ln) or _NOTE_END.search(ln)):      # '장소 : 미륵사지' 아래의 '시장님 참석'
                _add_text(cur, "내용", ln.strip())
                label, tail = "내용", "line"
            elif tail == "place":
                cur["place"] += " " + ln.strip()
            else:
                cur["lines"][-1] = (cur["lines"][-1][0], (cur["lines"][-1][1] + " " + ln.strip()).strip())
        elif not after_blank and ("date" in cur or cur.get("place")) and not _titled(lines, i) and (_GUEST.search(ln) or _NOTE_END.search(ln)):
            _add_text(cur, "내용", ln.strip())                           # 항목 줄 다음에 맨 앞에서 적은 '시장님 참석'
        elif left is not None:
            left.append(i)
    for it in items:
        it.setdefault("place", "")
    return _finish(items, year)


# 연·월 없이 적은 날: '화요일' · '(화)' · '5일' · '5일(화)'
_DAY_WORD = re.compile(r"(?<![가-힣])([월화수목금토일])요일(?=부터|까지|에|[^가-힣]|$)|\(\s*([월화수목금토일])\s*\)|"
                       r"(?<![\d.\-/~∼～])(\d{1,2})일(?!\s*(?:간|차|째|동안))(?:\s*\(\s*([월화수목금토일])(?:요일)?\s*\))?(?=부터|까지|에|[^가-힣]|$)")
_OTHER_WEEK = re.compile(r"(?<![가-힣])매\s*[주월년일달]|격주|(?:다다음|다음|지난|저번)\s*주|(?<![가-힣])(?:차주|전주(?=\s*\(?\s*[월화수목금토일](?:요일|\s*\))))|(?:[첫둘셋넷]째|마지막)\s*(?:주|[월화수목금토일]요일)")      # '국립전주박물관' 의 전주는 아니다
_DAY_FIRST = re.compile(r"^\s*(?:[◦○ㅇ▸‣\-·•*]\s*)?(?:[월화수목금토일]요일|\([월화수목금토일]\)|\d{1,2}일(?:\s*\(\s*[월화수목금토일](?:요일)?\s*\))?)\s")


_DAY_SHORT = re.compile(r"^(\s*(?:[◦○ㅇ▸‣\-·•*]\s*)?)([월화수목금토일])\s*(?:[):：]\s*|[\-–—]\s+|(?=\s\d{1,2}\s*(?::\s*\d\d|시)))\s*(?=\S)")


_DAY_LAST = re.compile(r"^(\s*(?:[◦○ㅇ▸‣\-·•*]\s*)?)([^\s◦○▸‣\-·•*].*?)\s*[(（]\s*([월화수목금토일])(?:요일)?\s*[)）]\s*$")


def _long_days(lines):
    """'화) 14:00 석탑 점검' · '화 14:00 …' · '화: 석탑 점검' → '화요일 …' (시각이 이어지거나 그런 줄이 둘 이상일 때)"""
    if sum(1 for x in lines if x.strip()) > 1 and all(_DAY_LAST.match(x) for x in lines if x.strip()):
        lines = [_DAY_LAST.sub(r"\1\3요일 \2", x) for x in lines]            # '석탑 점검 (월)' 만 늘어놓은 글
    got = [_DAY_SHORT.match(x) for x in lines]
    many = len({m[2] for m in got if m}) > 1
    return [m[1] + m[2] + "요일 " + x[m.end():] if m and (many or T.TIME_RE.match(x[m.end():])) else x for m, x in zip(got, lines)]


def in_week(text, monday):
    """'화요일 14:00' · '5일(화) 14:00' → '1. 5.(화) 14:00': 작성하는 주(월~일)의 날로 바꾼다. 날짜를 이미 적었거나 그 주의 날인지 또렷하지 않으면 그대로"""
    if not isinstance(monday, datetime.date) or T.DATE_RE.search(text) or _OTHER_WEEK.search(text):
        return text
    first = T.week_monday(monday)
    week = [first + datetime.timedelta(days=i) for i in range(7)]
    lost = []

    def day(m):
        d = next((x for x in week if x.day == int(m[3])), None) if m[3] else week[_DAYS.index(m[1] or m[2])]
        if d is None or m[4] and _DAYS[d.weekday()] != m[4]:
            lost.append(m[0])
            return m[0]
        return T.fmt_date_short(d)
    out = _DAY_WORD.sub(day, text)
    return text if lost else out


def _sure_date(text):
    """값이 날짜로 시작하는지 — 연도·요일·'월'·시각까지 적은 것만('규모 : 1/2층' · '인원 : 10-20명' 은 날짜가 아니다)"""
    m = T.DATE_RE.match(text.strip())
    return bool(m and (m["y"] or m["w"] or "월" in m[0] or T.TIME_RE.match(text.strip()[m.end():].lstrip())))


def _fill_when(it, value, base=None):
    """일시 글을 읽어 항목의 date·end_date·time·end_time 을 채운다. 날짜를 못 읽으면 적은 글을 '일시' 줄로 남긴다."""
    w = T.read_when(value, base)
    if w is None:
        it["lines"].append(("일시", value))
        return
    end = _days_end(value.strip())
    if end:                                                               # '1. 5.(화), 7.(목) 14:00, 시청' — 날짜들과 그 뒤의 글을 나눈다
        raw, (tail, star, note) = value.strip()[:end], value.strip()[end:].partition("*")
        rest, _s, place = tail.partition("/") if re.match(r"\s*/|.*\s/\s", tail) else (tail, "", "")
        w = dict(w, raw=raw.strip(), rest=rest.strip(" ,·"), place=place.strip(), note=(star + note).strip())
    it["date"] = w["date"].isoformat()
    for k in ("time", "end_time"):
        if w[k]:
            it[k] = w[k]
    if w["end_date"]:
        it["end_date"] = w["end_date"].isoformat()
        if w["split"]:
            it["time_split"] = True
    if w["place"]:
        it["place_from_when"] = w["place"]
    if w["raw"]:
        it["when_raw"] = w["raw"]
    if w["note"] or w["rest"]:
        it["when_note"] = w["note"] or w["rest"]


_ATTEND_LABELS = ("참석", "참석자", "참가", "참가자", "초청", "대상")


def _pairs(it):
    """항목에 더 적힌 (이름, 값) 줄들 — 읽어 온 lines 와 일정 입력 창의 '그 밖의 줄'('이름: 값' 줄들)"""
    out = [(str(l), str(v)) for l, v in it.get("lines") or []]
    for ln in (it.get("extra") or "").split("\n"):
        if ":" in ln:
            l, v = ln.split(":", 1)
            out.append((l, v))
    return out


def _attendance(it, default=""):
    """참석자 줄에 '국장님'이 있으면 국장님 칸에 '참석', '시장님·부시장님'이 있으면 비고에 '시장, 부시장 참석'을 적는다.
    불참은 일정·주간업무에 적히지 않으므로 다루지 않는다(없으면 빈칸). 사용자가 칸에 직접 적어 둔 값은 그대로 둔다."""
    attend, note = it.get("attend", default), it.get("note", "")
    pairs = _pairs(it)
    note = note or ", ".join(v.strip() for l, v in pairs if re.sub(r"\s", "", l) == "비고" and v.strip())
    blob = " ".join(v for l, v in pairs if any(k in l.replace(" ", "") for k in _ATTEND_LABELS) or re.search(r"참석(?:\s*예정)?\W*$", v))      # '- 시장님 참석' 도
    if not attend and re.search(r"(?<!사무)(?<!보도)(?<!편집)국장", blob):
        attend = "참석"
    if not note:
        names = [n for n, r in (("시장", _MAYOR), ("부시장", _VICE_MAYOR)) if r.search(blob)]
        if names:
            note = ", ".join(names) + " 참석"
    return attend, note


# 전통시장·북부시장·시장 상인 은 시장님이 아니다
_AFTER_MAYOR = r"(?:님|(?![가-힣])|(?=외|및|등|과|와|께|이하))(?!\s*(?:상인|상점|점포|번영회|활성화|이용객|방문객|입점|골목|투어|장보기))"
_MAYOR = re.compile(r"(?<![가-힣])(?:익산\s?)?시장" + _AFTER_MAYOR)
_VICE_MAYOR = re.compile(r"(?<![가-힣])(?:익산\s?)?(?:행정|정무|경제)?부시장" + _AFTER_MAYOR)


# 제목 끝 괄호의 담당 정보: '문화유산과 홍길동 5708'. '1단계'·'결과'·'중국'·'참석명단' 같은 말은 부서가 아니다
_DEPT_NAME = re.compile(r"^[가-힣]*(?:과|계|팀|센터|담당관|담당관실|사업소|보건소|관리소|연구소|사무소|출장소|상담소|보건지소|사업단|추진단|기획단|지원단|"
                        r"예술단|합창단|무용단|풍물단|재단|공단|감사위원회|고충처리위원회|국)$")
_NOT_DEPT = re.compile(r"(?:결과|효과|(?<!여)성과|(?<!환)경과|단계|설계|합계|누계|집계|총계|관계|연계|체계|세계|한계|회계|중계|생중계|(?<!안)전국|외국|각국|중국|미국|한국|"
                       r"(?<!운)영국|(?<!생)태국|본국|타국|(?<!해)양국|(?:참가|참여|출전|우승|공연|선발|대표|상위)팀|주민센터|복지센터)$")
_PLACE_ORG = re.compile(r"^[가-힣]{2,}(?:관|당|원|청|처|실|회)$")                 # 과·팀이 아닌 기관: 이름·내선이 함께 있을 때만 담당으로 본다
_SURNAME = ("김이박최정강조윤장임한오서신권황안송류유전홍고문양손배백허남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반라"
            "왕금옥육인맹제모탁국어은편용예경봉사부가복태목형피두감음빈동온호범좌팽승간상갈")
_PERSON = re.compile(r"^(?:[%s][가-힣]{1,2}|(?:남궁|황보|제갈|선우|사공|독고|서문)[가-힣]{1,2})$" % _SURNAME)
_PHONE = re.compile(r"^(?:☎|T\.?|내선)?\s*\d[\d\-~.]{2,}$")
_ROLE_WORDS = {"주관", "주최", "담당", "소관", "추진"}


def _is_place(t):
    """'시청 대회의실' · '중앙체육관' 처럼 장소로 볼 수 있는 말인지('야간 개장' · '수립 용역' 은 아니다)"""
    t = _TAIL_PAREN.sub("", t) or t                                       # '금마면 행정복지센터(2층)' · '온라인(Zoom)'
    return bool(_PLACE_END.match(t)) and not _NOT_PLACE.search(t)


_NOT_SPOT = re.compile(r"우천|취소|연기|순연|변경|예정|미정|까지|부터|이후|이전|집결|출발|도착|시작|종료|마감|소요|개회|입장|접수|매주|매월|\d\s*(?:시간|분|회|일간|부제|명)|(?:함|됨|임|음|요|다)\W*$")


def _spot(t):
    """제목 아래의 '1. 5.(화) 14:00, 솜리마루' 에서 시각 뒤의 말을 장소로 볼 수 있는지('예정' · '우천 시 취소' · '시장님 참석' 은 아니다)"""
    return _is_place(t) or 1 < len(t) <= 24 and _wordy(t) and not (_WHEN_TAIL.match(t) or _HALF_DAY.match(t) or _GUEST.search(t) or _NOT_SPOT.search(t) or re.search(_EVENT_END + "$", t))


def _is_person(w):
    """'김철수' 처럼 이름으로 볼 수 있는 세 글자 — '음악회' · '전시회' · '문화제' · '기념식' 은 아니다"""
    return len(w) == 3 and bool(_PERSON.match(w)) and w[-1] not in "회제전막극쇼과국팀단청관실장소표행" and w not in ("기념식", "기공식", "추모식", "이임식")


def _name_line(t):
    """제목 아래에 이름만 적은 줄인지: 세 글자 이름, 또는 '남궁민수' 처럼 두 글자 성"""
    return _is_person(t) or len(t) == 4 and bool(_PERSON.match(t))


def _is_dept(w):
    return len(w) >= 3 and bool(_DEPT_NAME.match(w)) and not _NOT_DEPT.search(w)


def read_who(text):
    """'문화유산과 홍길동 5708' → ('문화유산과', '홍길동', '5708') / 담당 정보가 아니면 None"""
    text = (text or "").strip()
    more = re.search(r"\s*(?:외|등)\s*(?:\d*\s*개?\s*(?:부서|과|팀|기관))?$", text)             # '도시재생과 외 3개 부서' → 도시재생과 외
    ws = [w for w in re.split(r"[\s,/]+", text[:more.start()] if more else text) if w and w not in _ROLE_WORDS]
    if not ws:
        return None
    phone = ws.pop() if len(ws) > 1 and _PHONE.match(ws[-1]) else ""
    dept, mid = ws[0], ws[1:]
    if all(_is_dept(x) for x in re.split(r"[·ㆍ]", dept)):
        same = [w for w in mid if _is_dept(w) and w[-1] == dept[-1]]              # '문화유산과, 관광과'
        if same:
            dept, mid = "·".join([dept] + same), [w for w in mid if w not in same]
        if all(re.fullmatch(r"[가-힣]{1,4}", w) or _is_dept(w) for w in mid):
            return dept + (" 외" if more else ""), " ".join(mid), phone
        return None
    if len(mid) == 1 and _PERSON.match(mid[0]) and not re.search(r"\d", dept) and (phone or _PLACE_ORG.match(dept) and mid[0][-1] not in "실장홀층관" and not _is_place(text)):
        return dept, mid[0], phone
    return None


_TAIL_PAREN = re.compile(r"\s*[(（\[]([^()（）\[\]]*)[)）\]]\s*$")
_OPEN_END = re.compile(r"(?:(?:^|\s)및|,|·|[가-힣]와|를|(?<![가마노])을|에서|으로|하고|하여|위해|위한|\()$")          # 다음 줄로 이어지는 줄의 끝('회의' · '도로' · '가을' 은 아니다)
_PLACE_END = re.compile(r"^(?:[가-힣A-Za-z\d\s()·ㆍ&.]|(?<=\d)-(?=\d))*(?:관|당|장|실|(?:시|구|군|도|교육|지원|유산|경찰|검찰)청|(?:경찰|소방|세무)서|법원|(?:시|도|구|군)의회|센터|공원|광장|회관|전당|사지|유적지?|왕릉|쌍릉|고분군|산성|향교|서원|성당|교회|고택|생가|일원|일대|인근|부근|"
                        r"홀|층|로비|입구|정문|후문|옥상|터미널|역|학교|캠퍼스|(?:문화|교육|연수|연구|진흥|수련|유치|어린이|요양)원|병원|시장|마을|거리|단지|저수지|호수|둔치|강변|천변|나루|포구|호텔|리조트|컨벤션|카페|갤러리|스튜디오|(?:놀이|쉼)터|"
                        r"(?:시청|역|관|당|장|청|센터|공원|학교|교회|호텔)\s?(?:앞|옆|뒤)|읍\s?[·ㆍ]?\s?면\s?[·ㆍ]?\s?동|\d호|청사|"
                        r"(?:문화체육관광|문체|기획재정|기재|행정안전|행안|국토교통|국토|교육|환경|고용노동|보건복지|복지|농림축산식품|농식품|산업통상자원|해양수산)부)$|^(?:온라인|비대면|화상|유튜브|줌|Zoom|ZOOM|zoom|국회|"
                        r"(?:서울|부산|대구|인천|광주|대전|울산|세종|제주|전주|군산|정읍|남원|김제|완주|부여|공주|경주|충주|천안|논산|서천|목포|여수|순천)(?:시|군)?)$")
_NOT_PLACE = re.compile(r"^찾아가는|^(?:익산)?시장$|(?:(?<!학교 )(?<!층 )교실|(?<!앞)(?<!외)마당|장관|차관|보좌관|비서관|정책관|사무관|서기관|(?<![대시사연])회장|(?<![공행조봉])사장|원장|관장|청장|처장|(?<!놀)이장|통장|총장|교장|학장|부장|(?<!주)차장|개장|(?<!공)연장|성장|포장|확장|입장|퇴장|출장|(?<!회)의장|과장|국장|팀장|계장|소장|단장|실장|면장|(?<!운)동장|위원장|개관|경관|주관|유관|기관|소관|이관|담당|"
                        r"계층|청년층|지역|구역|용역|방역|영역|통역|번역|검역|볼거리|먹거리|일거리|현실|부실|내실|결실)$")


def _split_title_dept(title, dept=""):
    """제목 끝의 '(문화유산과 홍길동 5708)' 같은 담당 정보는 제목에서 빼고, 과 이름은 주관부서로 옮긴다"""
    title = title or ""
    m = _TAIL_PAREN.search(title)
    who = read_who(m.group(1)) if m and title[:m.start()].strip() else None
    if who:
        return title[:m.start()].strip(), dept or who[0]
    return title, dept


def _norm_time(t):
    """주요일정 표의 시간 칸: 시작 시각 'HH:MM'. 시각이 아닌 글('오후', '종일')은 적은 그대로"""
    return T.read_times(t)[0] or (t or "").strip()


def _more_days(it, d0):
    """첫 일시 말고 더 적힌 날들: 둘째 '일시' 줄 · 한 줄에 여럿 적은 '1. 5.(화), 1. 7.(목) 10:00' → [read_when 결과]"""
    out, raw = [], it.get("when_raw") or ""
    dates = [m for m in T.DATE_RE.finditer(raw) if m["y"] or m["w"] or "월" in m[0] or m[0].rstrip().endswith(".")]
    spans = [(m.start(), m.end(), None) for m in dates]
    spans += [(m.start(), m.end(), int(m["d"])) for m in T.LIST_DAY_RE.finditer(raw) if not any(a.start() <= m.start() < a.end() for a in dates)]
    starts, last = [], None
    for a, b, day in sorted(spans):
        if last is None or not re.search(r"[~∼～\-]\s*$", raw[last:a]):                            # '~' 뒤의 날짜는 기간의 끝
            starts.append((a, b, day))
        last = b
    month = d0
    for n, (a, b, day) in enumerate(starts):
        piece = raw[a:starts[n + 1][0]] if n + 1 < len(starts) else raw[a:]
        if day is not None:
            piece = "%d. %d. %s" % (month.month, day, raw[b:a + len(piece)])
        w = T.read_when(piece, month)
        if w is None:
            continue
        month = w["date"]
        if n:
            out.append(dict(w, time=w["time"] or T.read_times(raw[b:])[0]))
    for l, v in _pairs(it):
        w = T.read_when(v, d0) if re.sub(r"\s", "", l) == "일시" else None
        if w and not _same_when(v, it):
            out.append(w)
    return [w for i, w in enumerate(out) if (w["date"], w["time"]) != (d0, _norm_time(it.get("time", "")))
            and (w["date"], w["time"]) not in [(x["date"], x["time"]) for x in out[:i]]]


def extract_events(items, attend_default=""):
    """계획 항목 → 주요일정 표 행 (날짜 있는 것만). 일시가 여럿인 항목은 날마다 한 줄. item: 몇 번째 항목인지"""
    ev = []
    for n, it in enumerate(items):
        if not it.get("date"):
            continue
        attend, note = _attendance(it, attend_default)
        it = _join_time(it, _pairs(it))[0]
        title, dept = _split_title_dept(it.get("title", ""), it.get("dept", ""))
        base = {"title": title, "place": it.get("place", ""), "dept": dept,
                "attend": attend, "note": note, "important": bool(it.get("important"))}
        d0 = safe_date(it["date"])
        date = d0.isoformat() if d0 is not None else it["date"]
        end_txt = ""
        if d0 is not None and it.get("end_date"):                 # 기간이면 시작일·시각만 일정으로, 끝나는 날은 비고에
            d1 = safe_date(it["end_date"])
            if d1 is not None and d1 > d0:
                end_txt = "~ " + T.fmt_date_short(d1)
        note2 = ", ".join(x for x in (end_txt, base["note"]) if x)
        ev.append(dict(base, note=note2, date=date, time=_norm_time(it.get("time", "")), item=n))
        for w in _more_days(it, d0) if d0 is not None else ():
            end_txt = "~ " + T.fmt_date_short(w["end_date"]) if w["end_date"] else ""
            ev.append(dict(base, note=", ".join(x for x in (end_txt, base["note"]) if x), date=w["date"].isoformat(), time=w["time"],
                           place=w["place"] or base["place"], item=n))
    ev.sort(key=item_key)                                             # 날짜 → 시간 순서(시각 없는 일정은 그날 맨 뒤)
    return ev


def week_events(items, monday):
    """항목 → (그 주(월~일) 주요일정 행, 다른 주의 일정 행, 날짜를 알 수 없는 항목 제목)"""
    end = monday + datetime.timedelta(days=6)
    here, other = [], []
    for e in extract_events(items):
        d = safe_date(e["date"])
        if d is not None:
            (here if monday <= d <= end else other).append(e)
    told = {e["item"] for e in here}                                 # 여러 날 가운데 하루라도 표에 들어간 일정은 빠졌다고 알리지 않는다
    first = {}
    for e in other:
        if e["item"] not in told:
            first.setdefault(e["item"], e)
    return here, list(first.values()), [it.get("title") or "" for it in items if safe_date(it.get("date")) is None]


def _is_schedule_table(tbl):
    """'날짜 · 시간 · 일정명 · 장소 …' 머리줄이 있는 주요일정 표인지"""
    heads = {"날짜", "일자", "일시", "시간", "일정명", "행사명", "사업명", "장소", "주관부서", "담당부서", "국장님", "비고"}
    return any(len(heads & {re.sub(r"\s", "", ptext(tc)) for tc in tr.findall(HP + "tc")}) >= 4 for tr in tbl.findall(HP + "tr")[:3])


def plan_text_lines(pkg):
    """hwpx 에서 문단 글을 차례로 (표 칸 안 포함) 뽑아 줄 목록으로. 주요일정 표는 뺀다(칸 글이 한 줄씩 일정 제목처럼 섞이지 않게).
    표 말고는 일시를 적은 줄이 없는 문서면 표의 줄을 칸마다 탭으로 나눠 제자리에 둔다"""
    def rows(tbl):
        for tr in tbl.findall(HP + "tr"):
            cells = [""] * int(tbl.get("colCnt") or 0)
            for tc in tr.findall(HP + "tc"):
                at = int(tc.find(HP + "cellAddr").get("colAddr"))
                cells += [""] * (at + 1 - len(cells))
                cells[at] = " ".join(" ".join(own_text(p) for p in tc.iter(HP + "p")).split())
            yield "\t".join(cells)
    out = []                                                              # (줄, 표의 줄인지)
    for n in pkg.section_names():
        root = pkg.xml(n)
        inside = {}                                                       # 주요일정 표 안의 문단 → 그 표의 첫 문단이면 표의 줄들
        for tbl in filter(_is_schedule_table, root.iter(HP + "tbl")):
            ps = list(tbl.iter(HP + "p"))
            inside.update(dict.fromkeys(ps, ()))
            inside.update({p: list(rows(tbl)) for p in ps[:1]})
        for p in root.iter(HP + "p"):
            if p in inside:
                out += [(x, True) for x in inside[p]]
            elif own_text(p).strip():
                out.append((own_text(p), False))
    dated = any(_has_when(x) for x, table in out if not table)
    return [x for x, table in out if not (table and dated)]


# =========================================================== 주간업무계획 표지
_PERIOD_RE = re.compile(r"\d{2}\.\s*\d{1,2}\.\s*\d{1,2}\.\s*~\s*\d{1,2}\.\s*\d{1,2}\.")


def register_cover(sample_path, out_dir, first_org="기획안전국"):
    """시 전체 주간업무계획의 표지(날짜 상자·로고·제목 배너·그림·순서 목차)만 따로 양식으로."""
    pkg = Package.load(sample_path)
    sec = pkg.section(0)
    ps = sec.findall(HP + "p")
    cut = None
    for i, p in enumerate(ps):
        if i > 0 and ptext(p).strip() == first_org and any(local(c) == "tbl" for r in p.findall(HP + "run") for c in r):
            cut = i
            break
    if cut is None:
        raise ValueError("표지 뒤 첫 국 이름표(%s)를 찾지 못했어요" % first_org)
    for p in ps[cut:]:
        sec.remove(p)
    done = False
    for t in sec.iter(HP + "t"):
        if _PERIOD_RE.search(P.t_text(t)):
            P.set_t(t, _PERIOD_RE.sub("{{period}}", P.t_text(t)))
            done = True
    if not done:
        raise ValueError("표지에서 날짜 상자를 찾지 못했어요")
    for tbl in sec.iter(HP + "tbl"):                      # 목차의 쪽 번호는 비운다
        for tc in tbl.iter(HP + "tc"):
            if ptext(tc).strip().isdigit():
                for t in tc.iter(HP + "t"):
                    P.set_t(t, "")
    P.strip_lineseg(sec)
    sanitize_package(pkg)
    os.makedirs(out_dir, exist_ok=True)
    pkg.save(os.path.join(out_dir, "template.hwpx"))
    form = {"id": "weekly_cover", "name": "주간업무계획 표지", "audience": "주간 업무", "kind": "weekly_cover",
            "note": "날짜 상자 + 제목 배너 + 그림 + 순서 목차"}
    with open(os.path.join(out_dir, "form.json"), "w", encoding="utf-8") as f:
        json.dump(form, f, ensure_ascii=False, indent=2)
    return {"id": "weekly_cover", "leftover": [], "protos": [], "style": {}}


class WeeklyCoverForm:
    def __init__(self, folder):
        self.folder = folder
        with open(os.path.join(folder, "form.json"), encoding="utf-8") as f:
            self.meta = json.load(f)

    id = property(lambda s: s.meta["id"])
    name = property(lambda s: s.meta["name"])

    def render(self, data):
        """data: {"start": "2026-11-09"} → 표지"""
        pkg = Package.load(os.path.join(self.folder, "template.hwpx"))
        start = T.week_monday(T.parse_date(data["start"]))
        period = T.fmt_range_short(start, start + datetime.timedelta(days=6))
        for t in pkg.section(0).iter(HP + "t"):
            P.edit_t(t, lambda x: x.replace("{{period}}", period))
        return pkg


# =========================================================== 아무렇게나 쓴 글·읽어 온 글 → 주간업무계획 항목
_LABEL_MAP = {"때": "when", "언제": "when", "곳": "place", "어디서": "place", "일시": "when", "일자": "when", "날짜": "when", "기간": "when", "시간": "when", "장소": "place", "위치": "place",
              "주최": "host", "주관": "host", "내용": "content", "주요내용": "content", "참석": "attend", "참석자": "attend", "대상": "attend",
              "담당": "staff", "담당자": "staff", "이름": "staff", "성명": "staff", "제목": "title", "행사명": "title", "업무명": "title",
              "사업명": "title", "비고": "note", "담당부서": "dept", "주관부서": "dept", "소관부서": "dept", "추진부서": "dept", "담당과": "dept"}
_WHEN_ONLY = re.compile(r"^[\d\s.\-/~∼～:()월화수목금토일년시분오전후]+$")
_FULL_DATE = re.compile(r"\d{4}\.\s*\d{1,2}\.\s*\d{1,2}")


_WHEN_KEYS = {"일정", "기한", "행사일", "개최일", "점검일", "수거일", "운영일", "접수기간", "신청기간", "행사기간"}
_COMBINED = {"일시장소": "whenplace", "시간장소": "whenplace", "일정장소": "whenplace", "일시및장소": "whenplace", "일시장소등": "whenplace",
             "일자장소": "whenplace", "기간장소": "whenplace", "장소일시": "whenplace"}


# 줄 앞의 글머리·번호: '◦ ' '- ' '가. ' '1) ' ('1. 5.(화)' 의 1. 은 날짜다)
_MARKS = re.compile(r"^(?:\s*(?:[◦○ㅇ∘ㆍ▸‣▪·•*\-–—]|%s[.)]|\(%s\)|\(?\d{1,2}[.)](?!\s*\d)|[①-⑳]))*\s*" % (_GANADA, _GANADA))


# 쌍점 없이 적은 항목 이름: '일 시 …' · '일시 및 장소 …' · '장소 …'
_PLAIN_KEYS = [re.compile(r"^(%s)(?=[\s:：]|$)\s*[:：]?\s*(?!및\s)(.*)$" % k) for k in
               (r"[가-힣]\s{1,8}[가-힣]", r"[가-힣]{2}\s*(?:[·ㆍ/,]|및)\s*[가-힣]{2}", r"[가-힣]{1,4}")]


def _label_of(line):
    """이름 붙은 줄 → (표준이름, 값) / 아니면 None. 표준이름은 _label_parts 와 같다"""
    r = _label_parts(line)
    return r and r[:2]


def _field(line):
    """이름 붙은 줄이면 _label_parts, 글머리도 쌍점도 값도 없는 낱말('장소' — 표 머리 칸)이면 None"""
    lab = _label_parts(line)
    return lab if lab and (lab[1] or re.search(r"[:：]", line) or _BULLET_LINE.match(line)) else None


def _valued(line):
    """_field 와 같되 '장소 협의' 처럼 제목인 줄은 뺀다"""
    return None if _title_like(line) else _field(line)


def _bare(line):
    """글머리도 들여쓰기도 없는 줄인지"""
    return not line[:1].isspace() and not _BULLET_LINE.match(line)


def _sub(line):
    """'- 세부' 줄이나 들여 쓴 줄인지('◦ 제목' 은 아니다)"""
    return line[:1].isspace() or bool(_SUB_LINE.match(line))


def _who_tail(t):
    """'가을 축제 (문화유산과 홍길동 5708)' 처럼 끝에 담당이 붙은 제목 → 담당을 뺀 제목 / 아니면 ''"""
    m = _TAIL_PAREN.search(t.strip())
    head = t.strip()[:m.start()].strip() if m else ""
    return head if head and not _is_person(head) and read_who(m.group(1)) else ""


_EDGE = re.compile(r"^(?:ㅇ(?=\s)|[^\w(（'’‘~∼～])+|[\s\]】>〉》:]+$")                                                           # 날짜 줄 앞뒤의 글머리·괄호: '▷ 1/5(화)' · '< 1월 5일 >'


def _day_line(line, base):
    """'1. 5.(화)' · '□ 1월 5일' · '[화요일]' 처럼 날짜 하나만 적은 줄 → 그 날짜 글 / 아니면 ''"""
    s = in_week(_EDGE.sub("", line), base)
    m = T.DATE_RE.match(s)
    return s if m and len(s) < 24 and not re.sub(r"\(?\s*[월화수목금토일]?(?:요일)?\s*\)?\s*\.?", "", s[m.end():]) else ""


def _when_text(line, base):
    """'1. 5.(화) 14:00' · '□ 1월 5일' · '[화요일 14:00]' · '1. 5.(화), 7.(목) 14:00' 처럼 날짜(와 시각)만 적은 줄 → 그 글 / 아니면 ''"""
    s = in_week(_EDGE.sub("", _unmark(line)), base)
    w = T.read_when(s, base) if (len(s) > 3 or re.fullmatch(r"\d/\d", s)) and _starts_with_date(s) else None
    return s if w and (not (w["rest"] or w["raw"] or w["place"]) or _days_end(s) == len(s)) else ""


def _style(x):
    """줄 앞의 들여쓰기·글머리 모양: 같은 모양이면 같은 단계의 줄이다"""
    m = re.match(r"^(\s*)(\(?\d{1,2}[.)](?!\d)|[가나다라마바사아자차카타파하]\.(?=\s)|ㅇ(?=\s)|[^\w\s(\[「『'\"“‘]?)", x)
    return bool(m[1]), "1" if m[2][-1:] in (".", ")") else m[2]


def _title_like(line):
    """'주관부서 회의' · '담당자 교육' · '장소 협의' 처럼 쌍점 없이 항목 이름과 같은 말로 시작하지만 뒤의 말이 그 항목의 값답지 않은 줄"""
    lab = _label_parts(line)
    if not lab or lab[0] in ("when", "whenplace", "title") or re.match(r"^[가-힣][가-힣\s·ㆍ/,]*[:：]", _MARKS.sub("", line)):
        return False
    val = _TAIL_PAREN.sub("", lab[1].partition(" / ")[0].strip()).strip()          # 뒤에 붙은 '(관광과)' · '/ 시청' 은 빼고 본다
    word = re.split(r"[\s,/·ㆍ(]", val)[0]
    if lab[0] == "dept":
        return not _is_dept(word)
    if lab[0] == "staff":
        return not (_name_line(word) or _is_dept(word) or _PHONE.match(word))
    return bool(re.search(r"(?:회의|협의|교육|간담회|설명회|보고회|토론회|발표회|전시회|시상식|행사|공모|모집|선정|점검|검토|답사|워크숍)$", val))


_NUM_SYM = re.compile(r"^\s*[\U000F0000-\U000FFFFF①-⑳❶-❿➊-➓㈀-㋿]")                                                      # '❶ 제목' — 주간업무계획 서식의 제목 줄
# 일정이 아니라 업무를 적은 글에 나오는 줄: '추진상황 : …' · '확대간부회의 자료'
_WORK_LINE = re.compile(r"^[◦○ㅇ▸‣\-·•*]*(?:[가-힣]*(?:추진|상황|실적|공정률|현황|문제점|대책|사업비|예산|사업기간|경과|향후|성과|건의)[가-힣]*[:：]|[^:：]*(?:자료|보고서|계획서?|현황)$)")      # 빈칸을 뺀 글로 견준다


_ROOM = re.compile(r"(?:상황실|회의실|강당|접견실|집무실)\s*(?:\([^()]*\))?\s*$")                                                # 행사 이름일 수 없는 곳


def _days_first(lines, base, doc=False):
    """날짜 줄을 제목보다 먼저 적은 글('1. 5.(화) 14:00' 아래에 '석탑 점검')이면 '❶ 제목 / 일시 : …' 차례로 바꾼다.
    날짜만 적은 줄 아래에 같은 모양의 줄이 여럿이면 모두 그날의 일정이다. 제목을 먼저 적은 글은 그대로 둔다.
    맨 위의 날짜가 문서 날짜(표지의 회의 일시)면 일정에 붙이지 않고 뺀다: ❶ 서식의 글, 아래에 '일시 : …' 가 따로 있는 글, 날짜 줄이 하나뿐인 문서(doc)·업무 자료."""
    whens = [_when_text(x, base) for x in lines]
    full = [k for k, x in enumerate(lines) if x.strip()]
    if len(full) > 2 and whens[full[1]] and _is_dept(lines[full[0]].strip()):                                  # 머리글에서 읽은 과 이름 아래
        return lines[:full[1]] + _days_first(lines[full[1]:], base, doc)
    if len(full) < 2 or not whens[full[0]]:
        return lines
    apart = [a for a, b in zip(full, full[1:]) if whens[a] and not T.TIME_RE.search(whens[a]) and _only_time(_unmark(lines[b]))]
    if apart:                                                             # '1. 5.(화)' 아래에 '14:00' 만 적고 그 아래에 제목
        out, day, last, hour = [], "", 0, False                          # hour: 이 날짜는 시각을 제목보다 먼저 적었는지
        for k, x in enumerate(lines):
            if day and _only_time(_unmark(x)) and (hour or out[last] == day):
                out = out[:last] if out[last] == day else out
                x, hour = day + " " + _unmark(x), True
            elif whens[k]:
                day, hour = T.TIME_RE.split(whens[k])[0].strip(), bool(T.TIME_RE.search(whens[k]))
                x = x if hour else day
            last = len(out) if x.strip() else last
            out.append(x)
        return _days_first(out, base, doc)
    i, nxt, timed = full[0], lines[full[1]], bool(T.TIME_RE.search(whens[full[0]]))

    def own_date(block):
        return any((_field(x) or ("",))[0] in ("when", "whenplace") or _sure_date((T.split_label(_MARKS.sub("", x)) or ("", ""))[1]) for x in block)
    j = next((k for k in range(i + 1, len(lines)) if whens[k]), len(lines))
    only = j == len(lines) and not (T.TIME_RE.search(nxt) and not _field(nxt))                              # 날짜 줄이 하나뿐('- 10:00 석탑 점검' · '석탑 점검(14:00)' 이 이어지면 그날의 일정이다)
    work = any(_WORK_LINE.match(re.sub(r"\s", "", x)) for x in lines)
    spot = timed and len(full) > 2 and _is_place(nxt.strip()) and (
        bool(whens[full[2]]) or _title_like(lines[full[2]]) or not (_field(lines[full[2]]) or T.split_label(_MARKS.sub("", lines[full[2]]))))      # 바로 아래에 '장소 : …' 가 오면 행사 이름
    room = only and spot and (
        work or full[2] > full[1] + 1 or bool(_org_tag(lines[full[2]], _org_names(""))) or _style(lines[full[2]]) != _style(nxt) or bool(_ROOM.search(nxt)) and sum(1 for x in lines if _who_tail(x)) > 1)      # 회의 일시 아래의 '상황실'
    next_day = whens[full[2] if spot else full[1]]                        # 표지와 첫 쪽에 되풀이한 날짜
    again = bool(next_day) and T.read_when(next_day, base)["date"] == T.read_when(whens[i], base)["date"]
    form = [k for k in full if _NUM_SYM.match(lines[k])]                  # '❶ 제목' 서식 — 날짜 줄마다 바로 아래에 '❶ 14:00 석탑 점검' 을 늘어놓은 글은 아니다
    if form and all(T.TIME_RE.search(lines[k]) for k in form) and all(b in form for a, b in zip(full, full[1:] + [None]) if whens[a]):
        form = []
    clocks = not timed and any(_split_time(lines[k]) for k in full[2:])                                      # 날짜 · 제목 · 시각을 한 줄씩 적은 일정 하나
    if form or own_date(lines[i + 1:j]) or only and (work or doc and not (timed or clocks)) or room or again:
        return _days_first(_drop_lead(lines[full[1] + 1 if room or spot and (again or own_date(lines[i + 1:j])) else i + 1:], base), base, doc)
    out = []
    while i < len(lines):
        j = next((k for k in range(i + 1, len(lines)) if whens[k]), len(lines))
        day, block, i = whens[i], lines[i + 1:j], j
        names = [k for k, x in enumerate(block) if x.strip() and not _is_dept(x.strip()) and (_title_like(x) or not _field(x) and not (
            T.split_label(_MARKS.sub("", x)) and not T.TIME_RE.match(T.split_label(_MARKS.sub("", x))[1].strip())))]            # '석탑 점검 : 14:00, 미륵사지' 도
        if not names or own_date(block):
            out += (["", "일시 : " + day] if not names and any(x.strip() for x in block) else []) + block
            continue
        timed = bool(T.TIME_RE.search(day))
        heads = names[:1] if timed else [k for k in names if _style(block[k]) == _style(block[names[0]])]
        placed = any((_field(x) or ("",))[0] == "place" for x in block)
        if timed and not placed and names[1:2] == [names[0] + 1] and _ROOM.search(block[names[0]]) and not _is_place(block[names[1]].strip()):
            block[names[0]:names[1] + 1] = [block[names[1]], block[names[0]]]                                 # 장소를 제목보다 먼저 적었다
        out += block[:names[0]]
        prev = when = None                                                # 바로 앞의 제목 줄 · 시각을 아직 못 본 '일시 : 1. 5.(화)' 의 자리
        for k in range(names[0], len(block)):
            x = block[k]
            text = _unmark(x)
            clock = when and _split_time(x)
            if clock and (not clock[2] or _is_place(clock[2])):            # 제목 아래에 '14:00' · '14:00, 미륵사지' 만 적은 줄
                out[when] += " " + (clock[0] + (" ~ " + clock[1] if clock[1] else "") if clock[2] else text)
                out += ["장소 : " + clock[2]] if clock[2] else []
                prev, when = None if clock[2] else prev, None
            elif k in names and prev is not None and not placed and (_is_place(text) or timed and _style(x) == (False, "") and len(text) <= 24):
                out.append("장소 : " + text)                               # 제목 바로 다음 줄의 장소
                prev = None
            elif k in heads:
                title, _s, place = text.partition(" / ")
                title, place = (title, place) if place else _cut_place(title)
                got = [] if timed else _dated(text, day, base)
                when = None if got or timed else len(out) + 2
                out += got or ["", chr(0x2776) + " " + title, "일시 : " + day] + (["장소 : " + place] if place else [])
                prev = None if (got[-1].startswith("장소 : ") if got else place) else k
            else:
                out.append(x)
                prev = prev if not x.strip() else None
    return out


_CELL = re.compile(r"\s*[\t|｜│]\s*|\s+/\s+")
_COLS = {"날짜": "day", "일자": "day", "일시": "day", "기간": "day", "시간": "time", "장소": "place", "국장님": "boss", "참석": "guest", "참석자": "guest", "비고": "note", "구분": "text",
         "내용": "text", "주요내용": "text", "담당": "name", "담당자": "name", **dict.fromkeys(("순번", "연번", "번호"), "no"),
         **dict.fromkeys(("일정", "일정명", "행사명", "사업명", "업무명", "제목"), "title"),
         **dict.fromkeys(("주관", "주관부서", "담당부서", "소관부서", "부서", "부서명"), "dept")}                                  # 표의 머리 칸 이름 → 칸의 종류
_HEAD_CELLS = set(_COLS)


def _fits(kind, t, base):
    """칸의 글이 그 종류의 칸(_COLS)에 적을 만한 말인지"""
    if t[:1] == "•":                                                      # 이 프로그램의 표는 일정명 앞에 '•' 를 단다
        return kind == "title"
    if re.fullmatch(r"(?:국장님?|시장님?|부시장님?)?\s*(?:참석|불참)(?:\s*예정)?", t):
        return kind in ("boss", "guest", "note", "text")
    if kind == "day":
        return bool(_when_text(t, base)) or len(t) <= 12 and bool(_VAGUE.search(t))
    hour = bool(_only_time(t) or _HALF_DAY.fullmatch(t))
    if kind in ("time", "no"):
        return hour if kind == "time" else t.isdigit()
    if hour or t.isdigit() or _when_text(t, base):
        return False
    who = bool(_who_line(t)) or all(_is_dept(w) for w in re.split(r"[\s,·ㆍ/]+", t))
    if kind in ("dept", "name"):
        return who or kind == "name" and _name_line(t)
    if kind in ("boss", "guest"):
        return len(t) == 1 or bool(re.search(r"참석|불참|주재", t) or kind == "guest" and _GUEST.search(t))
    return kind in ("note", "text") or not who and not re.match(r"[~∼～]", t)


def _grid(cells, cols, base):
    """차례로 늘어놓은 칸들을 머리 칸(cols)의 차례에 맞춰 줄로 묶는다 → [{칸 번호: 글}]. 빈 글은 빈 칸이다"""
    rows, last = [{}], -1
    for n, t in enumerate(cells):
        if not t:
            last += 1
            continue
        if rows[-1] and re.fullmatch(r"\(.*\)", t):                       # '1.5.' 아래의 '(화)' · 제목 아래의 '(2차)'
            rows[-1][max(rows[-1])] += t
            continue
        c = next((k for k in range(last + 1, len(cols)) if _fits(cols[k], t, base)), None)
        if c is None or cols[c] == "note" and cols[0] == "title" and _fits("title", t, base) and any(_fits("day", x, base) for x in cells[n + 1:n + 2]):      # 날짜 바로 앞은 다음 일정의 제목
            c = next((k for k in range(len(cols)) if _fits(cols[k], t, base)), None)
            if c is None:
                if rows[-1]:
                    rows[-1][max(rows[-1])] += " " + t
                continue
            rows.append({})
        rows[-1][c] = t
        last = c
    return rows


def _fill_days(lines, base):
    """머리줄 없이 옮겨 온 표의 줄(탭으로 나뉜 칸): 합친 날짜 칸 — 첫 칸이 빈 줄 — 에 위 줄의 날짜를 적고, 날짜나 '비고' 만 있는 줄은 뺀다"""
    out, day = [], ""
    for x in lines:
        cs = [c.strip() for c in x.split("\t")]
        some = [c for c in cs if c]
        if len(cs) > 3 and some:
            day = cs[0] if _when_text(cs[0], base) else "" if cs[0] else day
            if len(some) == 1 and (day and cs[0] or re.sub(r"\s", "", some[0]) == "비고"):
                continue
            if day and not cs[0]:
                x = (T.TIME_RE.split(day)[0].strip() if any(map(_only_time, cs)) else day) + x
        elif some:
            day = ""
        out.append(x)
    return out


_OWN_HEAD = "날짜 시간 일정명 장소 주관부서 국장님 비고".split()                                                              # 이 프로그램이 만든 표의 머리 칸


def _cells(line):
    """표에서 옮겨 온 한 줄 → 칸들(탭 · '|' · ' / ' 로 나뉜 줄). 칸이 하나뿐이면 []"""
    cs = line.split("\t") if "\t" in line else re.split(r"[|｜│]", line.strip().strip("|｜│")) if re.search(r"[|｜│]", line) else re.split(r"\s+/\s+", line)
    return [c.strip() for c in cs] if len(cs) > 1 else []


def _table(lines, base):
    """첫 주요일정 표 — '날짜 · 시간 · 일정명 · 장소 …' 머리 칸이 한 줄에 있거나 한 줄에 하나씩 이어진 곳부터 표 끝까지 — 를 찾는다
    → (표가 시작하는 줄 번호, 칸 종류들, 표의 줄들 [{칸 번호: 글}], 표 다음의 줄 번호) / 없으면 None"""
    flat = [re.sub(r"\s", "", x) for x in lines]
    full = [k for k, x in enumerate(flat) if x]

    def run(n):                                                           # full[n] 부터 이어지는 머리 칸 줄의 수
        return next((m for m in range(n, len(full)) if flat[full[m]] not in _COLS), len(full)) - n
    for n, k in enumerate(full):
        names = [re.sub(r"\s", "", c) for c in _cells(lines[k])]
        wide = len(names) > 2 and all(c in _COLS for c in names)
        if not wide:
            names = [flat[x] for x in full[n:n + run(n)]] if flat[k] in _COLS else []
        cols = [_COLS[c] for c in names]
        if "title" not in cols and "text" in cols:
            cols[cols.index("text")] = "title"
        if len(cols) > 2 and "day" in cols and "title" in cols:
            break
    else:                                                                 # 이 프로그램이 만든 표를 머리줄 없이 골랐는지
        rows, head = [[c.strip() for c in lines[k].split("\t")] for k in full], []
        if len(full) > 2 and re.fullmatch(r"\d{1,2}\.\d{1,2}\.", flat[full[0]]) and re.fullmatch(r"\([월화수목금토일]\)", flat[full[1]]):      # 날짜 칸이 두 줄
            head = _OWN_HEAD
        elif rows and len(rows[0]) == len(_OWN_HEAD) and all(len(r) == len(_OWN_HEAD) and all(not r[c] or _fits(_COLS[_OWN_HEAD[c]], r[c], base) for c in (0, 1, 5))
                                                             or not any(r[1:]) and re.sub(r"\s", "", r[0]) == "비고" for r in rows):
            head = ["\t".join(_OWN_HEAD)]
        got = _table(head + lines, base) if head else None
        return (0, got[1], got[2], got[3] - len(head)) if got and got[3] > len(head) else None
    end = len(lines)
    if wide:
        rows = []
        for m in range(k + 1, len(lines)):
            cs = _cells(lines[m])
            if not cs and flat[m]:
                end = m
                break
            grid = [{c: t for c, t in enumerate(cs) if t}] if len(cs) == len(cols) else [r for r in _grid(cs, cols, base) if r]
            if len(grid) > 1:                                             # 머리 칸과 차례가 다른 표
                return None
            rows += grid
    else:
        body = full[n + len(cols):]
        for m, x in enumerate(body):
            when = (_valued(lines[x]) or ("",))[0] in ("when", "whenplace", "place")
            if flat[x] == "비고" or _NUM_SYM.match(lines[x]) or when or run(n + len(cols) + m) > 2:
                end = body[m - 1] if when and m else x                    # '일시 : …' 앞줄은 표 다음에 적은 일정의 제목
                break
        cells = [re.sub(r"^\?\s+(?=\S)", "• ", x.strip()) for x in lines[body[0] if body else end:end]]            # 한글이 '•' 를 '?' 로 바꿔 줄 때가 있다
        plain = [re.sub(r"^[•·∙◦▸‣*]\s*(?=\S)", "", x) for x in cells]
        if any(x[:1] == "•" and (_is_place(p) or any(_fits(kind, p, base) for kind in ("day", "time", "dept"))) for x, p in zip(cells, plain)):      # 칸마다 '•' 를 단 표
            cells = plain
        cells = [x if x[:1] == "•" else p for x, p in zip(cells, plain)]

        def score(rows):
            named = [cols.index("title") in r for r in rows if set(r) - {cols.index("day")}]
            return 2 * sum(named) - len(named)
        rows = max(_grid(cells, cols, base), _grid([c for c in cells if c], cols, base), key=score)
    return k, cols, rows, end + (1 if end < len(lines) and flat[end] == "비고" else 0)


def _tables(lines, base):
    """주요일정 표에서 옮겨 온 부분을 가른다 → (표를 뺀 줄들, 표의 줄마다 '❶ 제목 / 일시 : …' 로 바꾼 줄들)"""
    plain, out = [], []
    while True:
        found = _table(lines, base)
        if not found:
            return plain + _fill_days(lines, base), out
        start, cols, rows, end = found
        plain, lines, day = plain + lines[:start], lines[end:], ""
        for r in rows:
            got = {}
            for c, t in sorted(r.items()):
                got.setdefault(cols[c], []).append(re.sub(r"^[•·∙]\s*", "", t))
            one = {kind: ts[0] for kind, ts in got.items()}
            hour, till = one.get("time", ""), re.match(r"[~∼～]\s*" + T.DATE_RE.pattern, one.get("note", ""))
            day = one.get("day") or (T.DATE_RE.search(day)[0].strip() if hour and T.TIME_RE.search(day) and T.DATE_RE.search(day) else day)      # 합친 칸의 날짜
            if not one.get("title"):
                continue
            when = ["" if T.TIME_RE.search(day) else hour, till[0] if till else ""]
            when = " ".join(x for x in [day] + (when if _only_time(hour) and not _only_time(hour)[1] else when[::-1]) if x)          # '1.7.(목) ~ 1. 10.(일) 종일'
            note = one.get("note", "")[till.end():].strip(" ,") if till else one.get("note", "")
            out += ["", chr(0x2776) + " " + one["title"]] + ["%s : %s" % x for x in (
                ("일시", when), ("장소", one.get("place")), ("주관부서", one.get("dept")), ("담당자", one.get("name")),
                ("참석", "국장님" if one.get("boss") and "불참" not in one["boss"] else ""), ("참석", one.get("guest")), ("비고", note)) if x[1]] + ["내용 : " + t for t in got.get("text", ())]


_VAGUE = re.compile(r"매\s*[주월일]|격주|미정|추후|별도|수시|상시|연중|협의\s*중|조율\s*중|[초중하]순")                                # 날짜를 정하지 않은 일정의 날짜 칸


def _row(cells, base, alone, at=None, vague=False):
    """한 줄의 칸들('1. 5.(화) 14:00' · '시청' · '간부회의' · '문화유산과')을 차례와 상관없이 읽어 ['❶ 제목(과)', '일시 : …', '장소 : …'] 줄로.
    날짜 칸이 하나가 아니거나 제목이 어느 칸인지 또렷하지 않으면 None. alone: 다른 줄도 모두 이런 줄인지
    at: {} 를 주면 제목이 또렷한 줄의 제목 칸 번호를 (칸 수, 날짜 칸) 별로 세어 두고, 낯선 말만 있는 줄은 그 번호를 따른다
    vague: '매주 화요일' · '추후 확정' 처럼 날짜를 정하지 않은 칸도 날짜 칸으로 볼지"""
    def day(c):
        s = in_week(c, base)
        w = T.read_when(s, base) if _starts_with_date(s) else None
        return s if w and (_days_end(s) == len(s) or not w["raw"] and not w["place"] and (not w["rest"] or _WHEN_TAIL.match(w["rest"]) or _HALF_DAY.fullmatch(w["rest"]))) else ""
    days = [c for c in cells if day(c)] or [c for c in cells if vague and _VAGUE.search(c) and not T.DATE_RE.search(c)][:1]
    if len(days) != 1:
        return None
    rest = [c for c in cells if c != days[0]]
    when, who = day(days[0]) or days[0], ""
    for c in list(rest):
        if not T.TIME_RE.search(when) and (_only_time(c) or _HALF_DAY.fullmatch(c)):
            when += " " + c
        elif not who and _who_line(c) and len(rest) > 1:
            who = c
        elif who and _name_line(c) and " " not in who:
            who += " " + c
        else:
            continue
        rest.remove(c)
    named = [c for c in rest if re.search(_EVENT_END + r"(?:\s*\([^()]*\))?$", c) and not _is_place(c)]
    if not rest or len(rest) == 1 and (_is_place(rest[0]) or cells[0] == days[0] and not named and not alone):
        return None
    other = [c for c in rest if not _is_place(c) and not _GUEST.search(c)]
    title, key = (named or other or rest)[0], (len(cells), cells.index(days[0]))
    if at is not None and (named or len(other) == 1):
        at.setdefault(key, collections.Counter())[cells.index(title)] += 1
    elif at and at.get(key) and cells[at[key].most_common(1)[0][0]] in rest:
        title = cells[at[key].most_common(1)[0][0]]
    rest.remove(title)
    place = next((c for c in rest if _is_place(c)), next((c for c in rest if not _GUEST.search(c)), ""))
    return [chr(0x2776) + " " + title + ("(" + who + ")" if who else ""), "일시 : " + when] + (["장소 : " + place] if place else []) + [
        ("참석 : " if _GUEST.search(c) else "내용 : ") + c for c in rest if c != place]


def _as_item(line, base):
    """한 줄에 다 적은 일정 '1. 5.(화) 14:00 석탑 점검 / 미륵사지' → ['❶ 석탑 점검', '일시 : …', '장소 : …'] / 날짜가 없으면 ['❶ 적은 글']"""
    lab = _label_parts(line)
    line = lab[1] if lab and lab[0] == "title" else line                  # '행사명 : 석탑 점검 / 일시 : …'
    one = None if len(_split_fields(line)) > 1 else _one_line(line, base)
    if not one or not _wordy(one[0]):
        return [chr(0x2776) + " " + _unmark(line)]
    it = {"lines": []}
    _put_one(it, one, base)
    when = " ".join(x for x in (it.get("when_raw") or when_text(it), one[3]) if x)
    return [chr(0x2776) + " " + one[0], "일시 : " + when] + (["장소 : " + one[2]] if one[2] else [])


def _rows(lines, base):
    """한 줄을 칸으로 나눠 적은 일정('1. 5.(화) 14:00 / 시청 / 간부회의' · 표에서 옮겨 온 '5일(화)\t14:00\t석탑 점검\t미륵사지\t문화유산과')을 '❶ 제목 / 일시 : …' 줄들로 바꾼다.
    번호 달린 제목이 따로 있거나 다른 제목 아래에 '- ' 로 적은 줄(그 행사의 세부 일정)은 그대로 둔다."""
    cells = {}
    for k, x in enumerate(lines):
        cs = [re.sub(r"^[•∙◦▸‣]\s*(?=\S)", "", c) for c in _CELL.split(_unmark(x).strip()) if c]
        cs = cs[1:] if cs and cs[0].isdigit() else cs
        if len(cs) > 1 and not _field(x):
            cells[k] = cs
    heads = [k for k, cs in cells.items() if len(cs) > 2 and all(re.sub(r"\s", "", c) in _HEAD_CELLS for c in cs)]      # 표의 머리줄
    first = min(cells, default=0)
    full = [k for k, x in enumerate(lines) if x.strip() and k not in heads and not _who_line(x.strip()) and not (k < first and _lead(lines, k, base) is not None)]
    alone = all(k in cells for k in full)
    at, use = {}, {k: cs for k, cs in cells.items() if k not in heads and (len(cs) > 2 or alone) and (alone or not _sub(lines[k]))}
    for cs in use.values():
        _row(cs, base, alone, at)
    got = {k: _row(cs, base, alone, at) for k, cs in use.items()}
    if any(got.values()):
        got = {k: r or _row(use[k], base, alone, at, True) for k, r in got.items()}
    got = {k: r for k, r in got.items() if r}
    if any(k not in got and _head(lines[k]) and (_field(next((x for x in lines[k + 1:] if x.strip()), "")) or ("",))[0] not in ("when", "whenplace") for k in full):
        return lines
    for k in full if got else ():                                         # 바꾸지 못한 줄도 한 일정이면 빠뜨리지 않는다
        if k not in got and not _sub(lines[k]) and not _field(lines[k]) and _wordy((_one_line(lines[k], base) or (lines[k] if k in cells else "",))[0]):
            got[k] = _as_item(lines[k], base)
    out = []
    for k, x in enumerate(lines):
        if k in got:
            out += [""] + got[k]
        elif k not in heads:
            out += [""] if got and x.strip() and _who_line(x.strip()) else []
            out.append(x)
    return out


def _dated(text, day, base):
    """날짜 줄(day) 아래의 '14:00 석탑 점검 / 미륵사지' · '석탑 점검(14:00, 미륵사지)' → ['', '❶ 석탑 점검', '일시 : …', '장소 : …'] / 시각이 없으면 []"""
    m = T.TIME_RE.search(text)
    if not m:
        return []
    line = text[:m.start()] + day + " " + text[m.start():]
    cells = [c for c in _CELL.split(line) if c]
    row = _row(cells, base, True) if len(cells) > 2 else None
    one = None if row else _one_line(line, base)
    return [""] + (row or (_as_item(line, base) if one and _wordy(one[0]) else [line]))


# 한 줄에 이어 적은 항목의 이름('… / 장소 : 미륵사지')
_KEY_IN = re.compile(r"(\s*[,/;|]\s*|\s+|(?<=[(（\[])\s*)(일\s*시\s*(?:[/·ㆍ,]|및)\s*장\s*소|일\s*시|일\s*자|날\s*짜|기\s*간|시\s*간|장\s*소|위\s*치|주\s*최|주\s*관|참\s*석\s*자?|대\s*상|내\s*용|비\s*고|"
                     r"담\s*당\s*자?|(?:담당|주관|소관)\s*부서)\s*[:：]\s*(?=\S)")


def _split_fields(line):
    """'◦ 일시 : 1. 5.(화) 14:00 / 장소 : 미륵사지' 처럼 한 줄에 이어 적은 항목을 한 줄씩으로, '석탑 점검(일시 : …, 장소 : …)' 은 제목과 항목 줄들로 나눈다.
    '내용 : …' 의 값에 적은 말과 괄호 안의 설명('미륵사지(시간 : 14:00 집결)')은 나누지 않는다."""
    lead, lab = _MARKS.match(line)[0], _label_parts(line)
    first = re.search(r"[:：]", line) if lab else None                      # '일시/장소 : …' 의 장소는 맨 앞 이름의 일부
    keys = [m for m in _KEY_IN.finditer(line) if m.start(2) > (first.start() if first else len(lead))]
    if not keys or lab and lab[0] not in ("when", "whenplace", "place", "title"):
        return [line]

    def dated(m):
        return re.sub(r"\s", "", m[2])[:2] in ("일시", "일자", "날짜", "기간") and bool(T.DATE_RE.match(line[m.end():]) or _DAY_WORD.match(line[m.end():]))

    def depth(m):
        front = re.sub(r"^\s*\(?\d{1,2}[.)]", "", line[:m.start(2)])
        return len(re.findall(r"[(（\[]", front)) - len(re.findall(r"[)）\]]", front))
    if lab:
        cuts, at = [], 0
        for m in keys:
            if not depth(m) and (re.search(r"[,/;|]|\s\s", m[1]) or T.DATE_RE.search(line[at:m.start()]) or dated(m)):
                cuts.append(m)
                at = m.start(2)
        ends = [m.start() for m in cuts[1:]] + [len(line)]
        return [line[:cuts[0].start()]] + [lead + line[m.start(2):e].rstrip(" ,/;|") for m, e in zip(cuts, ends)] if cuts else [line]
    m = next(filter(dated, keys), None)
    front = line[:m.start()].rstrip(" \t-–—:,/;|(（[") if m else ""
    if not _wordy(front) or depth(m) > 1 or not (depth(m) or re.search(r"[,/;|\-–—:]|\s\s", line[len(front):m.start(2)]) or any(k.start() > m.start() for k in keys)):
        return [line]
    body = line[m.start(2):].rstrip()
    if depth(m):
        body = _trim(body) if body.endswith((")", "）", "]")) else body
    return [front] + [" ◦ " + x for x in _split_fields(body)]


_BOXED = re.compile(r"^(\s*(?:(?:[^\w\s(（\[【<〈《]|ㅇ(?=\s)|[가나다라마바사아자차카타파하][.)](?=\s)|\(?\d{1,2}[.)](?!\d)|[①-⑳❶-❿➊-➓])\s*)*)(?:\[([^\[\]]+)\]|【([^【】]+)】|<([^<>]+)>|〈([^〈〉]+)〉|《([^《》]+)》)\s*(\S.*)$")                          # '[1/5 화] 14:00 석탑 점검'
_DAY_TIME = re.compile(r"(?<![가-힣\d.])(?:([월화수목금토일])(?:요일)?|\([월화수목금토일]\)|\d{1,2}일(?:\s*\(\s*[월화수목금토일]\s*\))?)\s+(?=(?:(?:오전|오후)\s*)?\d{1,2}\s*(?:[:：]\s*\d\d|시(?!간)))")


def _name_in(line):
    """'1. 문화유산과' · '[관광과]' · '□ 주요 행사 :' → 번호·기호·바깥 괄호를 뺀 이름"""
    t = _unmark(line)
    m = re.fullmatch(r"[\[【〔<〈《(（]\s*(.+?)\s*[\]】〕>〉》)）]|(.+?)\s*[:：]", t)
    return next(filter(None, m.groups())) if m else t


def _plain_depts(lines, base):
    """'1. 문화유산과' · '[관광과]' · '□ 관광과 주요일정' 처럼 번호·기호·괄호를 단 과 이름 아래에 일정을 묶은 글이면 그 줄을 과 이름만 남긴다(맨 처음 줄도 과 이름일 때)"""
    def dept(x):
        t = _name_in(x) if x.strip() and not x[:1].isspace() else ""
        t = t if _is_dept(t) else _title_dept(t)
        return t if t != x.strip() else ""
    first = next((k for k, x in enumerate(lines) if x.strip() and _lead(lines, k, base) is None), None)
    if first is None or not dept(lines[first]):
        return lines
    return [y for x in lines for y in (["", dept(x)] if dept(x) else [x])]


_GROUP_WORDS = r"(?:(?:금|차|내|당|전|이번|다음|지난)주(?:간)?의?|주간|월간|[금익]월|이달의?|주요|각종|기타|당면|현안|공통|부서별|부?시장님?|국장님?|과장님?|추진|참석|참여|협조|공지|전달|건의|당부|지시|요청|홍보|문화|체육|예술|관광|교육|예정|및|등|" \
               r"행사|회의|일정|업무|계획|실적|사항|과제|목록|현황|사업|동향)"
_GROUP = re.compile(r"^%s*(?:일정|업무|계획|실적|사항|과제|목록|현황|동향|현안|참석|기타)$|^(?=.*(?:주요|각종|기타|참석|[금차내]주|이번주|다음주|지난주))%s+$" % (_GROUP_WORDS, _GROUP_WORDS))


_NEXT_PLAN = re.compile(r"^(?:금후|향후|앞으로의?)(?:주요|추진|업무)*(?:계획|일정|행사)$")


def _group(line):
    """'□ 주요 행사' · '1. 이번 주 추진계획' · '[시장님 참석 행사]' 처럼 그 아래 일정들을 묶은 이름만 적은 줄인지('참석 : 국장님' 은 아니다).
    '금후계획' · '향후 계획' 은 일정의 내용에도 적으므로 '□ 금후계획' 처럼 큰 제목일 때만"""
    if len(line) >= 40:
        return False
    t = re.sub(r"[^가-힣]", "", _unmark(line))
    return bool(_GROUP.match(t) or T.mark_kind(line.strip()) == "h" and _NEXT_PLAN.match(t)) and not re.search(r"\d|[:：]\s*[^\s\])】>]", _unmark(line))


def _number(line):
    """줄 앞 번호의 값: '3.' · '③' · '❸' · '다.' → 3 / 번호가 없거나 값을 알 수 없으면 0"""
    m = re.match(r"\s*\(?(?:(\d{1,2})(?=[.)\s])|([①-⑳❶-❿➊-➓])|(%s)[.)])" % _GANADA, line)
    return 0 if not m else int(m[1]) if m[1] else int(unicodedata.numeric(m[2])) if m[2] else "가나다라마바사아자차카타파하".index(m[3]) + 1


def _level(line):
    """줄 앞의 들여쓰기·번호·기호 모양 — 같은 모양이면 같은 단계의 줄이다. _style 과 달리 '1.' · '1)' · '가.' · 'Ⅰ.' 를 가린다"""
    s = line.strip()
    mark = s[:len(s) - len(_unmark(s))].strip()
    for pat, one in ((r"\d{1,2}", "1"), (_GANADA + r"(?=[.)])", "가"), (r"[Ⅰ-ⅿ]+|[IVX]+", "Ⅰ"), ("[①-⑳]", "①"), ("[❶-❿]", "❶"), ("[➊-➓]", "➊"), ("[\U000F0000-\U000FFFFF]", "❶")):
        mark = re.sub(pat, one, mark)
    return line[:1].isspace(), mark


def _dedent(lines, base=None, heads=False):
    """줄마다 똑같이 들여 쓴 만큼을 뺀다. heads: 머리글·과 이름만 맨 앞에서 시작하고 그 아래 일정은 모두 들여 쓴 글도"""
    flat = [k for k, x in enumerate(lines) if x.strip() and not x[:1].isspace()]
    deep = [len(x) - len(x.lstrip()) for x in lines if x.strip() and x[:1].isspace()]
    if not deep or flat and not (heads and all(_who_line(lines[k].strip()) or _lead(lines, k, base) is not None for k in flat)):
        return lines
    return [x[min(deep):] if x[:1].isspace() else x for x in lines]


def _ungroup(lines, base, depth=0):
    """묶음 이름 줄('□ 주요 행사' · '1. 이번 주 추진계획' · '[시장님 참석 행사]')로 시작해 그 아래에 일정을 늘어놓은 글이면 묶음 이름을 빼고
    그 아래의 제목들을 맨 앞으로 올린다. 바로 아래에 일시가 오는 줄은 행사 이름이고, 날짜도 번호 달린 제목도 없는 묶음('□ 협조 사항 / - 홍보물 배부')은 그대로 둔다."""
    def plain(k):
        """기호 없이 적은 묶음 이름인지 — 앞 일정에 이어 적은 '시장님 참석' 은 아니다"""
        nxt = next((x for x in lines[k + 1:] if x.strip()), "")
        if _level(lines[k]) != (False, "") or not _group(lines[k]):
            return False
        if k == first or not lines[k - 1].strip() or _name_in(lines[k]) != lines[k].strip():
            return True
        above = next((x for x in reversed(lines[:k]) if _head(x)), "") if _head(nxt) else ""
        if above and (_number(nxt) == _number(above) + 1 if _number(nxt) else not any(_level(x) == (False, "") and _group(x) for x in lines[:k])):
            return False                                                  # '❶ …' 과 '❷ …' 사이에 적은 '시장님 참석'
        return _level(nxt) != (False, "")
    while True:
        full = [k for k, x in enumerate(lines) if x.strip()]
        first = start = next((k for k in full if not _is_dept(lines[k].strip()) and (_group(lines[k]) or _lead(lines, k, base) is None)), None)
        if first is not None and not _group(lines[first]):                  # 기호 없이 적은 묶음 이름은 첫 줄이 아니어도('주요 일정' 같은 머리글은 이미 빠졌다)
            first = next(filter(plain, full), None)
        if first is None:
            return lines
        top, below = _level(lines[first]), next((x for x in lines[first + 1:] if x.strip()), "")
        if top[1] or below[:1].isspace() or not _is_dept(below.strip()):
            break
        lines = lines[:first] + lines[first + 1:]                         # 과 이름들 위에 적은 '다음 주 주요 일정'
    tops = [k for k in full if k >= first and (_level(lines[k]) == top if top[1] else plain(k))]
    ends = sorted(tops + [k for k in full if k > start and not lines[k][:1].isspace() and _is_dept(lines[k].strip())]) + [len(lines)]      # 과 이름에서도 묶음이 끝난다
    parts = [(k, lines[k + 1:end], _open_group(lines[k + 1:end], base, depth) if k in tops and _group(lines[k]) else None) for k, end in zip(ends, ends[1:])]
    if all(got is None for _k, _b, got in parts):
        return lines
    out = lines[:start] + (_open_group(lines[start:ends[0]], base, depth) or lines[start:ends[0]])                             # 묶음 이름 없이 먼저 적은 일정들
    for k, block, got in parts:
        if k not in tops:
            got = [lines[k]] + (_open_group(block, base, depth) or block)
        elif got is None:
            got = ([lines[k]] if _when_text(lines[k], base) or not _group(lines[k]) and _head(lines[k]) else ["□ " + _name_in(lines[k])]) + block
        out += [""] + got
    return out if any(x.strip() for x in out) else lines


def _open_group(block, base, depth=0):
    """묶음 이름 아래의 줄들 → 일정마다 제목을 맨 앞에서 시작하는 줄로 바꾼 줄들 / 그 묶음을 풀지 않을 것이면 None"""
    block = _dedent(block)
    inner = _ungroup(block, base, depth + 1) if depth < 4 else block
    if inner != block:
        return inner                                                      # 묶음 안의 묶음
    full = [x for x in block if x.strip()]
    if not full:
        return []
    top, nxt = full[0], _split_time(full[1]) if len(full) > 1 else None

    def inner_line(x):
        """같은 글머리라도 더 깊이 들여 쓴 줄은 위 제목의 내용이다 — 첫 줄처럼 날짜까지 한 줄에 적었으면 따로 된 일정"""
        return len(x) - len(x.lstrip()) > len(top) - len(top.lstrip()) and not (T.DATE_RE.search(top) and T.DATE_RE.search(x))
    items = [x for x in full if _level(x) == _level(top) and (_valued(x) or ("title",))[0] == "title" and not inner_line(x)]
    cells = [x for x in items if len(_CELL.split(_unmark(x))) > 2 and not _label_parts(x)]                                # '- 1. 5.(화) 14:00 / 미륵사지 / 석탑 점검'
    if cells and not any(T.DATE_RE.search(x) for x in items if x not in cells):
        rows = _rows([_unmark(x) if x in cells else x for x in block], base)
        if any(x[:1] == chr(0x2776) for x in rows):
            return [y for x in rows for y in ([""] + _as_item(x, base) if x in items and x not in cells else [x])]        # 날짜 없는 '- 홍보물 배부 협조' 도 따로 된 일
    one, when = None if len(_split_fields(top)) > 1 else _one_line(top, base), _when_text(top, base)
    days = bool(when and not T.TIME_RE.search(when) and nxt and _wordy(nxt[2]) and not _is_place(nxt[2]))              # '1. 5.(화)' 아래의 '14:00 석탑 점검'
    after = T.TIME_RE.split(one[1])[-1] if one and sum(1 for x in full if _one_line(x, base)) < 2 else ""
    if (_valued(top) or ("title",))[0] != "title" and not _head(top) or _date_line(_unmark(top), base) and not days or one and (
            _is_place(one[0]) or not _wordy(one[0]) or _starts_with_date(_unmark(top)) and re.match(r"\s*[,/]", after) and not re.search(_EVENT_END + "$", one[0])):
        return None                                                       # 바로 아래에 일시·장소가 온다: 행사 이름
    if not (_head(top) or any(_has_when(x) or _sure_date(_unmark(x)) or _one_line(x, base) for x in full)):
        return None
    if when or _head(top) or not _level(top)[1] and not _level(top)[0]:
        return block
    return [y for x in block for y in ([""] + _as_item(x, base) if x in items else [x])]


def _tidy(lines, base):
    """'[1/5 화] 14:00 …' · '석탑 점검(화 14:00, …)' · ': 1. 5.(화) …' 처럼 적은 날짜를 읽는 모양으로 고친다"""
    out, known = [], any(T.DATE_RE.search(x) for x in lines) or any((_valued(x) or ("",))[0] in ("when", "whenplace") for x in lines)
    for x in lines:
        said = _SAID.sub("", x.strip()) if _bare(x) else ""
        if said and said != x.strip() and re.search(_EVENT_END + "$", said) and not T.DATE_RE.search(said) and not _week_title(said):      # '석탑 점검을 실시합니다.' 아래에 일시를 적은 글
            x = said
        x = re.sub(r"^(\s+)[:：]\s*(?=\S)", r"\1- ", x)
        x = re.sub(r"^(\s*\(?\d{1,2}[.)]\s+)(\d{1,2}일(?:\s*\(\s*[월화수목금토일]\s*\))?)(?=\s)", lambda m: m[1] + in_week(m[2], base), x)      # '2. 7일(목) 17:00 …' 의 2. 는 번호
        x = re.sub(r"^(\s*(?:%s|\(?\d{1,2}[.)])\s*)(?:행\s*사\s*명|사\s*업\s*명|업\s*무\s*명|일\s*정\s*명|제\s*목|건\s*명)\s*[:：]\s*(?=\S)" % _SYM, r"\1", x)        # '❶ 행사명 : 석탑 점검'
        m = _BOXED.match(x)
        day = _when_text(next(filter(None, m.groups()[1:6])), base) if m else ""
        if day:
            x = m[1] + day + " " + m[7]
        elif _when_text(x, base):
            x = in_week(x, base)                                          # '5일(화)' · '화요일' 만 적은 줄
        if not _label_parts(x) and not T.DATE_RE.search(x) and not _OTHER_WEEK.search(x) and not (known and _sub(x)):              # 다른 날짜가 있는 글의 '- 수요일 10:00 공연' 은 내용
            x = _DAY_TIME.sub(lambda m: in_week(m[1] + "요일 " if m[1] else m[0], base), x)
        out.append(x)
    return out


def _top_marks(lines, base):
    """'- 1. 5.(화) 14:00 석탑 점검' 아래에 ' - 내용 : …' 을 적은 글처럼 맨 앞에서 시작하는 줄마다 같은 글머리(또는 '가.' · '나.')를 달았으면 그 글머리를 뺀다.
    번호 달린 제목이나 글머리 없는 제목이 따로 있으면 그대로 둔다(과 이름·날짜·머리글 줄은 상관없다)."""
    top, first, sub = [], "", False
    for k, x in enumerate(lines):
        if not x.strip():
            continue
        m = re.match(r"^(ㅇ(?=\s)|[%s‣▸▪*\-–—]|%s(?=[.)]\s))[.)]?\s*(?=\S)" % (re.escape(T.BULLETS.replace("ㅇ", "")), _GANADA), x)
        mark = re.sub(_GANADA, "가", m[1]) if m else ""
        if x[:1].isspace() or _valued(x) or m and first and mark != first:
            sub = True
        elif m:
            top.append((k, m.end()))
            first = mark
        elif _head(x) or not (_who_line(x.strip()) or _when_text(x, base) or _lead(lines, k, base) is not None):
            return lines
    cut = dict(top) if sub else {}
    return [x[cut.get(k, 0):] for k, x in enumerate(lines)]


_GAP = "\u2060"                                                           # 읽는 동안 번호와 뒤의 숫자를 가르는, 보이지 않는 글자
_NOT_COUNT = re.compile(r"\d{1,2}(?:부터|까지|에|자|경|쯤|오전|오후|낮|밤|저녁|새벽|아침|이후|이전|현재|기준|[화수목금토](?:요일)?)(?![가-힣])")      # '1. 5부터' · '1. 5화' 의 5 는 날


def _part_marks(lines, base):
    """'1. 10주년 기념식' · '1. 9일(화) 14:00 석탑 점검' 의 번호가 뒤의 숫자와 붙어 날짜(1월 10일)로 읽히지 않게 사이에 _GAP 을 넣는다(_finish 에서 뺀다).
    '1 10주년 기념식' · '2 석탑 점검' 처럼 점 없이 이어지는 번호에는 점을 찍는다"""
    out, runs = list(lines), {}
    for k, x in enumerate(lines):
        m = re.match(r"^(\s*)(\d{1,2})\s+(?=\S)", x)
        if m:
            seen = runs.setdefault(m[1], [[]])
            if int(m[2]) == 1:
                seen.append([])
            if int(m[2]) == len(seen[-1]) + 1:
                seen[-1].append((k, m))
    for seen in [s for ss in runs.values() for s in ss if len(s) > 1 and any(lines[k][m.end()].isdigit() for k, m in s)]:
        for k, m in seen:
            out[k] = m[1] + m[2] + ". " + lines[k][m.end():]
    marks = [re.match(r"^(\s*)(\d{1,2})\.\s+", x) for x in out]
    used = {(m[1], int(m[2])) for m in marks if m}
    for k, m in enumerate(marks):
        if not m:
            continue
        n, rest = int(m[2]), out[k][m.end():]
        listed = {(m[1], n - 1), (m[1], n + 1)} & used                     # 앞뒤 번호가 있다
        day = re.match(r"(\d{1,2})\s*(월(?![가-힣])|일(?![가-힣]))?", rest)
        listed = listed or re.match(r"\d{1,2}\s*일\s*\(", rest) and in_week(re.match(r"[^)]*\)?", rest)[0], base) != re.match(r"[^)]*\)?", rest)[0]      # 그 주의 '7일(목)'
        monday = day and day[2] == "월" and isinstance(base, datetime.date) and (n, int(day[1])) == (T.week_monday(base).month, T.week_monday(base).day)      # '1. 4월 14:00' 은 1월 4일 월요일
        if listed or n == 1 if day and day[2] == "일" else re.match(r"\d{1,2}[가-힣]", rest) and not _NOT_COUNT.match(rest) and (listed or not monday):
            out[k] = m[0] + _GAP + rest
    return out


_CELL_NAME = re.compile(r"[가-힣](?:[\s·ㆍ/,]*(?:및\s*)?[가-힣]){1,7}")
_MORE_NAMES = re.compile(r"[가-힣]{0,4}(?:내용|대상|인원|예산|방법|개요|계획|사항|효과|규모|목적|배경|문의처?|사업비|후원|협조|경과|현황)")


def _cell_name(line):
    """'일시' · '장 소 :' · '참석대상' 처럼 항목 이름만 적은 줄 → (표준이름, 빈칸을 뺀 이름) — 모르는 이름은 'more' / 아니면 None"""
    t = re.sub(r"\s*[:：]\s*$", "", _MARKS.sub("", line).strip())
    if not _CELL_NAME.fullmatch(t):
        return None
    flat = re.sub(r"\s", "", t)
    lab = _label_parts(flat + " : .")
    return (lab[0], flat) if lab else ("more", flat) if _MORE_NAMES.fullmatch(flat) and not re.search(r"[가-힣]{2}\s", t) else None


def _label_cells(lines, base):
    """행사개요 표에서 옮겨 온 글처럼 '일시' 아래 줄에 '1. 5.(화) 14:00' 을 적은 글을 '일시 : 1. 5.(화) 14:00' 한 줄로 잇는다"""
    names = [_cell_name(x) if x.strip() else None for x in lines] + [None]
    first = next(filter(None, names), None)                              # 일정마다 맨 먼저 적은 이름
    if not first:
        return lines

    def title(k):
        """다음 일정의 제목 줄인지: 바로 아래에 맨 먼저 적은 이름이 다시 나온다"""
        return first[0] != "title" and names[k + 1] == first and not names[k] and not re.match(r"\s*[(（※*]", lines[k])
    pairs = [k for k in range(len(lines) - 1) if names[k] and lines[k + 1].strip() and not names[k + 1] and not title(k + 1)]
    kinds = {names[k][0] for k in pairs}
    sure = [k for k in pairs if names[k][0] in ("when", "whenplace") and (T.DATE_RE.match(_unmark(lines[k + 1])) or in_week(lines[k + 1], base) != lines[k + 1])]
    if not sure or len(kinds) < 2 and (not any(x.strip() for x in lines[:sure[0]]) or names[sure[0]][1] in ("일정", "기한")):
        return lines
    out, inside = [], False                                              # inside: 값 칸이 이어지는지
    for k, x in enumerate(lines):
        value = re.sub(r"^\s*[◦○ㅇ∘ㆍ▸‣▪·•*\-–—]\s*", "", x).strip()
        if k - 1 in pairs:
            out[-1] += " : " + value
            inside = True
        elif names[k]:
            if k in pairs:
                out.append(re.sub(r"\s*[:：]\s*$", "", x))
        elif inside and value and not title(k):
            out.append(" - " + value)
        else:
            out += ["", x] if inside and value else [x]
            inside = False
    return out


def _arrange(lines, base, doc=False):
    """글 줄 → 머리글을 빼고 '제목 다음에 일시·장소' 차례로 고른 줄. '문서' 와 '선택' 이 함께 쓴다"""
    lines = _part_marks(_label_cells(lines, base), base)
    lines = _top_marks(_sub_numbers(_ungroup(_tidy(_dedent(_plain_depts(lines, base), base, True), base), base)), base)
    return _days_first(_drop_lead(_rows([y for x in lines for y in _split_fields(x)], base), base), base, doc)


def _split_days(lines, base):
    """날짜 줄 아래에 '- 10:00 석탑 점검 / 미륵사지' 를 늘어놓은 글이면 시각 줄마다 그 날짜를 붙인다"""
    def timed(x):
        s = _MARKS.sub("", x).strip()
        m = T.TIME_RE.match(s)
        return s if m and _wordy(T.TIME_RE.sub("", s[m.end():])) else ""
    out, day, prev = [], "", ""
    for i, x in enumerate(lines):
        if not x.strip():
            out.append(x)
            prev = ""
            continue
        d = _day_line(x, base) if not prev or day else ""                 # 제목 바로 아래의 날짜는 그 제목의 일시다
        nxt = next((y for y in lines[i + 1:] if y.strip()), "")
        if d and timed(nxt):
            day = d
            continue
        t = timed(x) if day else ""
        out += _rows([day + " " + t], base) if t else [x]
        prev = x
        if not t and (_head(x) or _bare(x) and not _field(x)):
            day = ""
    return out


def _titled(lines, i):
    """i 번째 줄이 제목인지: 바로 다음이 일시·장소 줄이거나, 맨 앞에서 시작하는 줄 아래에 글머리·들여쓰기로 적은 '주최 : …' 줄이 온다"""
    nxt = next((x for x in lines[i + 1:] if x.strip()), "")
    lab = _field(nxt)
    if lab and lab[0] in ("when", "whenplace", "place"):
        return True
    if _bare(lines[i]) and _starts_with_date(lines[i].strip()) and _wordy((_one_line(lines[i], None) or ("",))[0]):
        return True                                                       # '1. 5.(화) 14:00 석탑 점검 / 미륵사지'
    prev = next((x for x in reversed(lines[:i]) if x.strip()), "")
    lab = lab or T.split_label(_MARKS.sub("", nxt))
    return _bare(lines[i]) and bool(_who_tail(lines[i]) or lab and not _bare(nxt) and not _OPEN_END.search(prev.strip()))


def _section_at(lines, i):
    """i 번째 줄이 그 아래 일정들의 과 이름인지: 맨 앞줄부터 과 이름을 적은 글에서, 과 이름만 적었고 다음 줄이 일시·장소가 아닌 줄"""
    if not _who_line(lines[i].strip()) or not _who_line(next(x for x in lines if x.strip()).strip()):
        return False
    nxt = next((x for x in lines[i + 1:] if x.strip()), "")
    return bool(nxt) and (_valued(nxt) or ("title",))[0] == "title" and not _WHEN_ONLY.match(_unmark(nxt))


def _add_text(cur, label, body):
    """이름 없는 줄을 항목에 넣는다. 바로 위에 이름만 적은 줄('◦ 내용')이 있으면 그 자리를 채운다"""
    if cur["lines"] and not cur["lines"][-1][1] and cur["lines"][-1][0] == label:
        cur["lines"][-1] = (label, body)
    else:
        cur["lines"].append((label, body))


def _label_parts(line):
    """'일시 …' / '일 시 : …' / '◦ 장소: …' / '가. 일시 : …' / '일시/장소 : …' / '일시·장소 …' → (표준이름, 값, 적은 이름). 라벨이 아니면 None
    표준이름: when · place · whenplace(일시와 장소가 한 줄) · host · attend · content · staff · dept · title · note"""
    s = _MARKS.sub("", line)
    m = re.match(r"^([가-힣](?:[\s·ㆍ/,]*(?:및\s*)?[가-힣]){0,7}?)\s*[:：]\s*(.*)$", s)
    for m in [m] if m else filter(None, (x.match(s) for x in _PLAIN_KEYS)):
        key = re.sub(r"[\s·ㆍ/,]|및", "", m.group(1))
        val = m.group(2).strip()
        if key in _COMBINED:
            kind = "whenplace"
        elif key in _WHEN_KEYS or len(key) >= 3 and key.endswith(("기간", "일시", "일자")) and not re.search(r"\s[/,]\s", m[1]):      # 점검기간·행사일시 … 도 일시로 읽는다('용역 보고회 / 일시 : …' 는 아니다)
            kind = "when"
        elif re.fullmatch(r"(?:행사|개최|교육|회의|점검|공연|운영|전시|진행|시연|체험|강의|협의|면담)장소", key):
            kind = "place"
        else:
            kind = _LABEL_MAP.get(key)
        if kind is None:
            continue
        if kind in ("when", "whenplace") and val and not re.match(r"\s*[:：]", s[m.end(1):]) and not (T.DATE_RE.search(val) or T.TIME_RE.search(val) or _DAY_WORD.match(val)):
            return None                                                            # 쌍점 없이 '시간 여행 축제' 처럼 쓴 글은 항목 이름이 아니다
        return kind, val, key
    return None


_BULLET_START = tuple(T.BULLETS) + ("◦", "○", "ㅇ", "▸", "‣", "-", "·", "•", "*", "※", "ㆍ")
_HEAD_NUM = re.compile(r"^\s*(?:(?:%s)|\(?\d{1,2}[.)]?)\s*(.+?)\s*$" % _SYM)


def _head(line):
    """일정 제목 줄인지: '1 제목', '1. 제목', '(1) 제목', '① 제목', 한글 글꼴 원숫자(❶) 제목 … 끝의 (부서 이름 내선)은 담당 정보.
    → (제목, 담당정보) 또는 None. 글머리(◦ - 등)로 시작하거나 라벨·날짜 줄이면 제목이 아니다."""
    if not line.strip() or line.lstrip().startswith(_BULLET_START):
        return None
    m = _HEAD_NUM.match(line)
    if not m:
        return None
    body = m.group(1)
    sym = re.match(r"^\s*(?:%s)" % _SYM, line) is not None
    if not sym:
        # 숫자만 있는 머리는 '1 제목' 꼴(숫자 뒤 공백/점)이어야 하고, 날짜·시각·라벨 줄은 제외('3.1절'·'8.15 광복절' 의 앞 숫자도 번호가 아니다)
        named = re.match(r"^\s*\(?\d{1,2}[.)]\s*" + T.DAY_NAME, line)                       # '1. 3.1절 기념행사'
        if not named and (not re.match(r"^\s*\(?\d{1,2}(?:[.)]\s+|[.)](?=\D|(?:19|20)\d\d)|\s+)\S", line) or re.match(r"^\s*\d{1,2}\.\s*\d{1,2}\.", line)):
            return None
        if _starts_with_date(body) or re.match(r"^\d{1,2}:\d{2}", body) or _label_of(body):
            return None
    who = None
    pm = _TAIL_PAREN.search(body)
    if pm and body[:pm.start()].strip():
        who = read_who(pm.group(1))                             # 담당 정보가 아닌 괄호(1단계·결과 …)는 제목에 그대로 둔다
        if who:
            body = body[:pm.start()].strip()
    if not body or _label_of(body) and (not sym or re.match(r"^[가-힣][가-힣\s·ㆍ/,]*[:：]", body)):          # '① 일시 : …' 은 항목 이름, '❶ 대상 수상작 전시' 는 제목
        return None
    return body, who


def _head_at(lines, i):
    """_head 와 같다. '3) 주관부서 회의' · '(2) 장소 협의' 처럼 항목 이름으로 시작해도 값다운 말이 아니거나 바로 아래에 번호 없는 '일시 …' 줄이 오면 제목으로 읽는다"""
    h = _head(lines[i])
    m = None if h else _NUMBERED.match(lines[i])
    lab = _label_parts(m[1]) if m else None
    if not lab or lab[0] in ("when", "whenplace") or re.match(r"^[가-힣][가-힣\s·ㆍ/,]*[:：]", m[1]):
        return h
    nxt = next((x for x in lines[i + 1:] if x.strip()), "")
    above = next((x for x in reversed(lines[:i]) if _NUMBERED.match(x)), "")                                  # '1) 일시 … / 2) 장소 … / 3) 내용 업무 협의' 는 항목 목록
    title = _title_like(m[1]) and not (_field(above) and not _title_like(above)) or not _NUMBERED.match(nxt) and (_field(nxt) or ("",))[0] in ("when", "whenplace")
    return _head(chr(0x2776) + " " + m[1]) if title else None


_NUMBERED = re.compile(r"^\s*\(?\d{1,2}[.)]\s*(\D.*)$")


def _starts_with_date(t):
    return bool(T.DATE_RE.match(t))


# 제목 목록에서 앞의 번호·글머리: '1. ' '2) ' '◦ ' — '2026 …' · '100인 …' · '3.1절' 의 숫자는 제목의 일부
_ONE_MARK = re.compile(_SYM + r"|[\sㅇ]+(?=\s)|[^\w\s(（\[【〔「『《〈<\"'“‘’~∼～]+|[Ⅰ-ⅿ]+[.)]?\s*|(?:I{1,3}|IV|VI{0,3}|IX|X)\.\s+|\(?\d{1,2}[.)](?=\s|[^\d\s]|" + T.DAY_NAME + r")|\d{1,2}\s+(?=[^\d\s])|[가나다라마바사아자차카타파하]\.\s*(?=\S)")


def _unmark(t):
    """줄 앞의 번호·글머리를 뺀다 — '1) 1. 5.(화) 14:00 …' 의 1. 5. 은 날짜다"""
    def day(s, dot):
        d = T.DATE_RE.match(s)
        return bool(d and (d["y"] or d["w"] or "월" in d[0] or T.TIME_RE.match(s[d.end():].lstrip()) or dot and d[0].rstrip().endswith((".", "일"))))
    t = t.strip()
    while True:
        m = _ONE_MARK.match(t)
        rest = t[m.end():].lstrip() if m else ""
        if not rest or day(t, True) and not (day(rest, False) or T.DATE_RE.match(t)["y"] is None and re.match(r"\d{1,2}\s*\.\s*\d{1,2}\s*\.", rest)):      # '2. 1. 1.자 인사발령' 의 2. 는 번호
            return t
        t = rest


# 날짜 뒤에 남은 글이 장소가 아닌 말: '14:00 예정' · '1. 8. 마감'
_WHEN_TAIL = re.compile(r"^(?:개최|잠정|추후)?\s*(?:예정|미정|까지|부터|이후|이전|종일|마감|개최|실시|시작|진행|취소|연기|순연|변경|완료)(?![가-힣])")
_HALF_DAY = re.compile(r"(오전|오후|종일|하루\s*종일|시간\s*미정|저녁|아침|새벽|야간)(?:에)?(?:\s*[,/]\s*|\s+|$)")              # 시각 대신 적은 말
_GUEST = re.compile(r"(?:님|참석|\d\s*(?:여\s*)?명)(?:\s*(?:외|등).*)?$")                                                         # '시장님' · '시민 100명' — 제목도 장소도 아니다
_NOTE_END = re.compile(r"(?:참석|불참|예정|요청|협조|필요|요망|확정|미정|보고|협의|점검|준비|추진|안내|배부|제출)(?:\s*\([^()]*\))?\W*$")                                      # '홍보 협조 요청' — 장소를 이어 쓴 줄이 아니다
_EVENT_END = (r"(?:회의|협의|교육|워크숍|행사|점검|답사|견학|면담|접견|방문|축제|공연|강연|특강|심의|심사|회|식|발표|보고|교실|강좌|체험|전시|개막|개관|개장|착공|준공|착수|준비|세미나|포럼|캠페인|토론|"
              r"시상|모집|공모|접수|촬영|인터뷰|연수|탐방|순시|출장|훈련|투어|[는은의] 날)")


def _trim(t):
    """'미륵사지)' 처럼 짝 없는 괄호와 바깥 괄호, 끝의 쉼표를 뺀다"""
    t = (t or "").strip(" \t,/·")
    while t.endswith((")", "）")) and len(re.findall("[)）]", t)) > len(re.findall("[(（]", t)):
        t = t[:-1].rstrip()
    m = re.fullmatch(r"[(（]([^()（）]*)[)）]", t)
    return m[1].strip() if m else t


def _cut_place(t):
    """'석탑 점검(미륵사지)' · '석탑 점검 - 미륵사지' · '간부회의 상황실' → (제목, 장소) / 끝의 말이 장소인지 또렷하지 않으면 (그대로, '')"""
    if _is_place(t) and not re.search(_EVENT_END + r"(?![가-힣])", t):
        return t, ""                                                      # '금마면 행정복지센터(2층)'
    m = re.match(r"^(\S+(?:\s\S+){0,2})에서\s+(.+)$", t)                 # '미륵사지에서 석탑 점검'
    if m and _is_place(m[1]) and _wordy(m[2]):
        return m[2].strip(), m[1]
    for pat in (r"^(.+?)(?:\s+[\-–—@]\s*|\s*,\s*)([^,]+)$", r"^(.+?)\s*[(（]((?:[^()（）]|[(（][^()（）]*[)）])+)[)）]$", r"^(.*" + _EVENT_END + r")\s+(\S+(?:\s\S+){0,2})$"):
        m = re.match(pat, t)
        if m and _wordy(m[1]) and _is_place(m[2].strip()):
            return m[1].strip(), m[2].strip()
    return t, ""


def _place_first(t):
    """'미륵사지, 시장님 참석' → ('미륵사지', '시장님 참석') / 앞의 말이 장소가 아니면 ('', '')"""
    m = re.match(r"^([^,/]+?)\s*[,/]\s*(\S.*)$", t)
    return (m[1], m[2]) if m and _is_place(m[1]) else ("", "")


def _put_one(it, one, base):
    """한 줄에 적은 일정(_one_line)의 날짜·장소를 항목에 넣는다"""
    _fill_when(it, one[1], base)
    it.pop("place_from_when", None)
    it.pop("when_note", None)
    if one[3]:
        it["when_note"] = one[3]
    it["place"] = one[2] or it.get("place") or ""


# 문장으로 적은 일정의 끝: '석탑 점검이 있습니다' · '간담회 예정입니다' · '점검을 실시합니다'
_SAID = re.compile(r"(?<=[가-힣)）])(?:이|가)?\s*(?:있습니다|있음|있어요|있을\s*예정(?:입니다|임)?)[\s.!~^]*$|(?<=[가-힣)）])\s*(?:예정(?:입니다|임)|입니다|이에요|예요)[\s.!~^]*$|"
                   r"(?:을|를)\s*(?:개최|실시|진행|추진)(?:합니다|할\s*예정(?:입니다|임)?)[\s.!~^]*$")
_AND = re.compile(r"\s*(?:[,·ㆍ&]|및|와|과)\s*")


def _days_end(t):
    """'1. 5.(화), 7.(목) 14:00 석탑 점검' 앞에 이어 적은 날짜들(과 시각)이 끝나는 자리 / 날짜가 하나뿐이면 0"""
    at = end = n = 0
    while True:
        m = T.DATE_RE.match(t, at) or (T.LIST_DAY_RE.match(t, at) if n else None)
        if not m:
            break
        end, n = m.end(), n + 1
        sep = _AND.match(t, end)
        if not sep:
            break
        at = sep.end()
    if n < 2:
        return 0
    m = re.match(r"\s*(?:오전|오후|[\d\s:：~∼～\-–시분])+", t[end:])
    got = _only_time(m[0]) if m else None
    return end + len(m[0].rstrip()) if got else end


def _one_line(line, base):
    """'11. 20.(금) 14:00 가을 음악회 / 시청' · '가을 음악회 11. 20. 14:00 시청' 처럼 한 줄에 다 적은 일정
    → (제목, 날짜부터 적은 글, 장소, 날짜 뒤에 붙은 말) / 날짜가 또렷하지 않으면 None"""
    t = _SAID.sub("", _unmark(line))
    m = T.DATE_RE.search(t)
    if not m:
        return None
    if not (m["y"] or m["w"] or "월" in m[0] or m[0].rstrip().endswith(".") or T.TIME_RE.match(t[m.end():].lstrip())):       # '3/4분기' · '10-20대' 는 날짜가 아니다
        w = T.read_when(m[0], base) if re.match(r"\s|\)|$|[~∼～]\s*\d{1,2}/\d{1,2}(?!\d)", t[len(m[0].rstrip()) + m.start():]) else None      # '1/5 석탑 점검' — 작성하는 주의 날이면 날짜
        if not w or not isinstance(base, datetime.date) or not 0 <= (w["date"] - T.week_monday(base)).days < 7:
            return None
    if re.match(r"\s*(?:자|기준|현재|까지|부터|이후|이전)(?![가-힣])", t[m.end():]):                              # '1. 1.자 인사발령' · '1. 8.까지 접수'
        return None
    title, when = _trim(t[:m.start()].lstrip(" ,:-·/").rstrip(" \t,:-·(/")), _trim(t[m.start():])
    w = T.read_when(when, base)
    if w is None:
        return None
    rest, place, end = w["rest"], _trim(w["place"]), _days_end(when)
    if end:                                                               # '석탑 점검(1. 5.(화), 1. 6.(수) 14:00)' · '1. 5.(화), 7.(목) 14:00 석탑 점검 / 미륵사지'
        when, tail = when[:end].strip(), when[end:].strip(" ,/·")
        rest, _s, place = re.sub(r"\s+/\s+", " / ", tail).partition(" / ")
        w, place = dict(w, time=T.read_times(when)[0]), _trim(place)
    elif w["raw"]:
        return None
    half = None if w["time"] else _HALF_DAY.match(rest)
    note, rest = (half[1], rest[half.end():]) if half else ("", rest)
    if not title:
        title, got = _cut_place(rest)
        return (_trim(title), when, place or got, note) if title and not re.fullmatch(_WHEN_TAIL.pattern[1:] + r"(?:\s*\([^()]*\))?", title) else None
    rest = _trim(rest)
    if rest and not place and not _WHEN_TAIL.match(rest) and (w["time"] or _is_place(rest)):
        rest, place = "", rest
    return title, when, place, " ".join(x for x in (note, rest) if x)


def _date_line(line, base):
    """날짜·시각(과 '/ 장소')만 적은 줄인지"""
    t = line.strip()
    if _WHEN_ONLY.match(t) and len(t) > 3 and T.DATE_RE.search(t):
        return True
    b = re.sub(r"^[\s◦○ㅇ▸‣\-·•*]+", "", t)
    w = T.read_when(b, base) if len(b) > 3 and _starts_with_date(b) else None
    return bool(w and (not w["rest"] and not w["raw"] or _days_end(b) == len(b)))


def _who_line(t):
    """'문화유산과' · '문화유산과 홍길동 5708' · '홍길동(문화유산과 5708)' 처럼 담당만 적은 줄 → (과, 이름, 내선) / 아니면 None"""
    m = _TAIL_PAREN.search(t)
    if m and _PHONE.match(m.group(1).strip()):                           # '문화유산과 홍길동(5708)'
        t = t[:m.start()] + " " + re.sub(r"^\D+", "", m.group(1).strip())
    elif m and _is_person(t[:m.start()].strip()):
        w = read_who(m.group(1))
        return (w[0], t[:m.start()].strip(), w[2]) if w and not w[1] else None
    w = read_who(t)
    return w if w and _is_dept(re.split(r"[·ㆍ ]", w[0])[0]) and all(_PERSON.match(x) for x in w[1].split()) else None


def parse_loose_plan(lines, dept="", staff="", phone="", year=None):
    """제목을 기준으로 항목을 만든다: 제목 줄 다음에 오는 이름·일시·장소·주최·내용 줄을 그 제목에 붙인다. (year 는 parse_plan_lines 와 같다)
    라벨은 '일시 : …' 처럼 쌍점이 있어도 없어도, 라벨 없이 날짜만 적어도 알아본다.
    제목은 ❶ 제목(부서 담당자) 꼴·'제목 :' 라벨·빈 줄 뒤 새로 시작하는 줄·라벨 없는 첫 줄."""
    items, cur = [], None
    lines = _split_days(lines, year)
    if not any(map(_valued, lines)):                                      # 이름표 없이 '화요일 14:00 간담회' 처럼 적은 글
        lines = _long_days(lines)
        days = [bool(_DAY_FIRST.match(x)) for x in lines if x.strip()]
        lines = [in_week(x, year) if _DAY_FIRST.match(x) and (T.TIME_RE.search(x) or len(days) > 1 and all(days)) else x for x in lines]
    text = [x for k, x in enumerate(lines) if x.strip() and not _section_at(lines, k)] or [x for x in lines if x.strip()]
    if not text:
        return []                                                         # 줄표·기호만 고른 글
    any_field = any(_label_of(x) and not _title_like(x) or _date_line(x, year) for x in text)
    dated = [_starts_with_date(_unmark(x)) for x in text]
    pairs = (len(text) > 3 or bool(re.search(_EVENT_END + "$", text[0]))) and dated == [False, True] * (len(text) // 2)      # 제목 한 줄, '1. 5.(화) 14:00 솜리마루' 한 줄씩 번갈아 적은 글
    blank_before = True
    fields = [x for x in lines if _valued(x)]

    def under(x):
        """제목 아래에 딸린 줄: '- 세부' · '◦ 추진상황 : 부처 협의'"""
        kv = None if _bare(x) else T.split_label(_MARKS.sub("", x).strip())
        return _sub(x) or bool(kv and kv[1].strip() and not T.DATE_RE.search(kv[1]))
    marked = [x for x in text if under(x)]
    # 날짜·장소가 없는 제목 목록에서 맨 앞에서 시작하는 줄과 '- 세부' 줄이 섞여 있는지 ('다음 주 일정' 아래에 '- 제목' 을 늘어놓은 글은 아니다)
    detailed = bool(marked) and _bare(text[0]) and not (len(text) - len(marked) == 1 and len(marked) > 1 and re.search(r"(?:일정|업무|계획|목록|현황|행사|사항)\s*:?$", text[0].strip()))
    neat = len(fields) + len(marked) > 1 and bool(fields) and not any(_bare(x) for x in fields) and not any(_head(x) for x in lines)      # 번호 없는 제목은 맨 앞에서, 일시·장소는 글머리나 들여쓰기로 적은 글

    def new_item(title, who=None):
        nonlocal cur
        title = _unmark(title)
        pm = None if who else _TAIL_PAREN.search(title)
        if pm and title[:pm.start()].strip():                 # 번호 없는 제목 끝의 '(문화유산과 홍길동 5708)'
            who = read_who(pm.group(1))
            title = title[:pm.start()].strip() if who else title
        d = {"title": title, "dept": dept, "staff": staff, "phone": phone, "lines": []}
        if who:
            _set_who(d, *who)
        items.append(d)
        cur = d
        return d

    def when_line(t):
        t = t.strip()
        lab = _label_parts(t)
        b = re.sub(r"^[\s◦○ㅇ▸‣\-·•*]+", "", t)
        return bool(lab and lab[0] in ("when", "whenplace") and _when_rank(lab[2]) > 1) or bool(_starts_with_date(b) and len(b) > 3)

    def title_ahead(idx):
        """이 줄 바로 뒤가 일시(또는 이름 한 줄 + 일시)면 이 줄은 새 제목이다 — 앞 항목에 이미 일시가 있을 때 제목을 내용으로 합치지 않게"""
        nxt = [x.strip() for x in lines[idx + 1:idx + 6] if x.strip()][:2]
        if not _bare(lines[idx]) and T.split_label(_MARKS.sub("", lines[idx])):
            return False                                                 # '◦ 협조 : 익산문화재단'
        inner = _one_line(nxt[0], year) if nxt and not _bare(lines[idx]) and _level(lines[idx]) != _level(text[0]) else None
        if inner and _wordy(inner[0]) and not _is_place(inner[0]):
            return False                                                 # '❶ 석탑 점검' 의 '◦ 추진계획' 아래에 늘어놓은 '- 1. 8.(금) 14:00 결과 보고'
        if nxt and when_line(nxt[0]):
            return not (_sub(lines[idx]) and _style(lines[idx]) != _style(text[0]) and _bare(next(x for x in lines[idx + 1:] if x.strip())))      # 들여 쓴 줄은 맨 앞에서 시작하는 날짜 줄의 제목이 아니다
        if nxt and cur and cur.get("place") and (_field(nxt[0]) or ("",))[0] == "place" and not _BULLET_LINE.match(lines[idx]):
            return True
        has_more = bool(cur and (cur.get("place") or cur["lines"]))      # 장소가 아직 없으면 날짜 다음의 짧은 줄은 장소로 본다
        return has_more and len(nxt) > 1 and (_name_line(nxt[0]) or bool(cur.get("place")) and _is_place(_unmark(nxt[0]))) and when_line(nxt[1])

    def new_title(idx):
        """앞 항목의 일시·장소·내용 다음에 맨 앞에서 시작하는 줄이 새 제목인지(앞 항목에 일시가 없어도)"""
        ln = lines[idx].strip()
        if cur is None or not _bare(lines[idx]) or when_line(ln) or _who_line(ln) or _GREETING.search(ln):       # '주민 300명이 참석할 예정입니다.' 는 앞 일정의 설명
            return False
        if _who_tail(ln):
            return True
        prev = next((x.strip() for x in reversed(lines[:idx]) if x.strip()), "")
        if not cur.get("place") and not cur["lines"] and when_line(prev) and (_is_place(ln) or not blank_before and re.fullmatch(r"[가-힣A-Za-z\d]{2,8}", ln) and not re.search(_EVENT_END + "$", ln)):
            return False                                                 # 일시 바로 다음에 '상황실' · '솜리마루' 만 적은 줄은 장소
        if not ("date" in cur or cur.get("place") or cur["lines"] or blank_before or _who_tail(prev)) or _name_line(ln):
            return False
        return not _OPEN_END.search(prev) and (neat or _titled(lines, idx) and not _bare(next(x for x in lines[idx + 1:] if x.strip())))

    def place_ahead(idx):
        """이 항목 아래쪽(빈 줄이나 다음 제목 전)에 '장소 …' 줄이 따로 있는지 — 있으면 날짜 다음 줄을 장소로 짐작하지 않는다"""
        for x in lines[idx + 1:]:
            if not x.strip() or _head(x):
                return False
            if (_label_of(x) or ("",))[0] == "place":
                return True
        return False

    for idx, raw in enumerate(lines):
        ln = raw.strip()
        if not ln:
            blank_before = True
            continue
        hm = _head_at(lines, idx)
        if hm:
            new_item(hm[0], hm[1])
            blank_before = False
            continue
        lab = _label_parts(raw)
        colon = bool(lab and re.match(r"^[가-힣][가-힣\s·ㆍ/,]*[:：]", _MARKS.sub("", raw)))
        if lab and lab[0] == "title":
            new_item(lab[1])
            blank_before = False
            continue
        if lab and not colon and lab[0] not in ("when", "whenplace") and not (lab[0] == "place" and cur is not None and "date" in cur and not cur.get("place") and not blank_before and not _title_like(raw)) and (
                (cur is None or blank_before and "date" in cur) and title_ahead(idx) or new_title(idx) or _bare(raw) and _title_like(raw) and not any(map(_bare, fields))):
            new_item(re.sub(r"^[\s◦○ㅇ▸‣\-·•*]+", "", ln))    # '대상 수상작 전시회' 처럼 항목 이름과 같은 말로 시작하는 제목
            blank_before = False
            continue
        if lab and cur is None and (colon or lab[0] in ("when", "whenplace")):
            new_item(NO_TITLE)                                # 제목 없이 '일시 : …' 부터 적은 글
        if cur is not None and _put_clock(cur, ln):           # '1. 5.(화) 석탑 점검' 다음 줄의 '14:00, 미륵사지'
            blank_before = False
            continue
        if cur is not None and not any_field and not cur.get("place") and [l for l, _v in cur["lines"]] == ["시간"] and _is_place(ln):
            cur["place"] = ln                                 # 제목 · 시각 · 장소를 한 줄씩 적은 글
            continue
        plain = not any_field and not (detailed and cur is not None and under(raw)) and not (_is_dept(ln) and len(text) > 1 or _section_at(lines, idx))      # 라벨·날짜가 전혀 없으면 한 줄이 한 행사(제목 목록)
        mixed = any_field and _bare(raw) and _starts_with_date(ln) and (cur is None or blank_before or "date" in cur)
        one = _one_line(ln, year) if plain or mixed else None                                 # 한 줄에 날짜·제목·장소를 다 적은 일정
        if one and cur is not None and "date" not in cur and lines[idx - 1].strip() and not one[2] and _starts_with_date(_unmark(ln)) and (
                _is_place(one[0]) or pairs and not re.search(_EVENT_END + "$", one[0])):
            _put_one(cur, (cur["title"], one[1], one[0], ""), year)                           # 제목 바로 아래에 '1. 5.(화) 14:00 미륵사지'
            blank_before = False
            continue
        if plain or one and _wordy(one[0]):
            d = new_item(one[0] if one else ln)
            if one:
                _put_one(d, one, year)
                blank_before = False
            continue
        if lab and cur is not None:
            _apply_label(cur, *lab, base=year)
            blank_before = False
            continue
        if cur is not None and _bare(raw) and all(_wordy((_one_line(x, year) or ("",))[0]) for x in (cur["title"], ln)):
            new_item(ln)                                      # '석탑 점검 : 1. 5.(화) 14:00, 시청' 처럼 한 줄에 다 적은 일정이 이어진다
            blank_before = False
            continue
        body = re.sub(r"^[\s◦○ㅇ▸‣\-·•*]+", "", ln)
        who = _who_line(body)
        if who and cur is not None and not blank_before and not _section_at(lines, idx):      # 항목에 붙여 쓴 '문화유산과 홍길동' 은 내용이 아니라 그 항목의 담당
            _set_who(cur, *who)
            continue
        if who:                                               # 따로 떨어진 부서 이름: 그 아래 항목들의 부서
            dept, staff, phone, cur, blank_before = who[0], who[1], who[2], None, False
            continue
        if cur is not None and "date" in cur and not when_line(ln) and title_ahead(idx) or new_title(idx):
            new_item(body)                                    # 제목 하나에 일정 하나: 새 제목이면 앞 항목에 합치지 않고 따로 만든다
            blank_before = False
            continue
        if cur is not None and (_starts_with_date(body) and len(body) > 3 or _WHEN_ONLY.match(body) and T.DATE_RE.search(body)
                                or _FULL_DATE.search(body)) and ("date" not in cur or cur.get("_when", (3,))[0] < 3):      # 라벨 없이 날짜만
            _put_day(cur, body, year, place_ahead(idx))
            blank_before = False
            continue
        if cur is not None and "date" in cur and not cur.get("time") and not cur["lines"] and _only_time(body):
            cur["lines"].append(("시간", body))               # 날짜 다음 줄에 시각만 적은 글
            blank_before = False
            continue
        if cur is not None and not cur["lines"] and "date" not in cur and not cur.get("place") and _name_line(body) and (
                not cur.get("staff") or when_line(next((x for x in lines[idx + 1:] if x.strip()), ""))):
            _set_who(cur, "", body, "")                       # 제목 바로 다음의 이름 한 줄은 담당자(내 정보가 채워져 있어도 적은 이름이 먼저)
            blank_before = False
            continue
        if cur is not None and not cur["lines"] and "date" not in cur and not cur.get("place") and not blank_before and _is_place(body) and (
                when_line(next((x for x in lines[idx + 1:] if x.strip()), "")) and not place_ahead(idx)):
            cur["place"] = body                               # 제목과 날짜 사이에 '시청' · '중앙체육관' 만 적은 줄
            continue
        has_fields = cur is not None and ("date" in cur or cur.get("place") or cur["lines"])
        kv = T.split_label(_MARKS.sub("", body)) if cur is not None and (has_fields or not _bare(raw)) and not (blank_before and _bare(raw)) else None
        if kv and kv[1].strip():                              # '- 협조 : 익산문화재단' 은 적은 이름 그대로, '- 설계 심의 : 1. 7.(목)' 의 날짜는 일시로
            if "date" not in cur and _sure_date(kv[1]):
                _put_when(cur, re.sub(r"\s", "", kv[0]), kv[1].strip(), year)
            else:
                cur["lines"].append((re.sub(r"\s", "", kv[0]), kv[1].strip()))
            blank_before = False
            continue
        spot, more = _place_first(body)
        if spot and more and cur is not None and "date" in cur and not cur.get("place") and not blank_before and not place_ahead(idx):
            cur["place"] = spot                               # '- 미륵사지, 시장님 참석'
            _add_text(cur, "내용", more)
            continue
        if cur is not None and "date" in cur and not cur.get("place") and all(l == "시간" for l, _v in cur["lines"]) and len(body) <= 24 and not blank_before and not place_ahead(idx) and (
                not _GUEST.search(body)):
            if _bare(raw) and not _bare(lines[idx - 1]) and not _is_place(body):
                new_item(body)                                # '◦ 일시 : …' 다음에 맨 앞에서 시작하는 줄은 장소가 아니라 다음 제목
                continue
            cur["place"] = body                               # 날짜 바로 다음의 짧은 줄은 장소
            blank_before = False
            continue
        if cur is None or (blank_before and has_fields and not _GREETING.search(body)):
            new_item(body)
        else:
            _add_text(cur, "내용", body)
        blank_before = False
    return _finish(items, year)


def parse_rough_plan(text, dept="", staff="", phone="", year=None):
    """선택한 글 → 항목: 엄격한 서식(❶ 제목(부서 담당자) + ◦ 일시 : …)이면 그대로, 아니면 제목 기준으로 느슨하게 읽는다.
    주요일정 표가 함께 있으면 표에만 있는 일정을 뒤에 더한다"""
    def read(lines):
        lines, left = _arrange(lines, year), []
        strict = parse_plan_lines(lines, year, left)
        if strict and not left and (any(map(_NUM_SYM.match, lines)) or sum(1 for it in strict if it.get("date") or it.get("place")) * 2 >= len(strict)):
            return strict
        return parse_loose_plan(lines, dept, staff, phone, year)
    plain, table = _tables(clean_plan_lines((text or "").replace("\r", "").split("\n")), year)
    items = read(plain)
    if table:
        if not any(i.get("date") for i in items):                         # 표 위의 제목·기간 줄
            items = [i for i in items if i.get("place") or i.get("lines")]
        names = [re.sub(r"\W", "", i["title"]) for i in items]
        times = {(i["date"], i["time"]) for i in items if i.get("date") and i.get("time")}
        items += [i for i in read(table) if not any(re.sub(r"\W", "", i["title"]) in n for n in names) and (i.get("date"), i.get("time")) not in times]
    return items


def schedule_file_name(org, monday):
    """저장 파일 이름: '2. 문화교육국 주간 주요일정(2026.11.23.~11.29.)' — 뒤의 날짜만 그 주(월~일) 날짜로 바뀐다"""
    end = monday + datetime.timedelta(days=6)
    a = "%d.%d.%d." % (monday.year, monday.month, monday.day)
    b = ("%d.%d.%d." % (end.year, end.month, end.day)) if end.year != monday.year else "%d.%d." % (end.month, end.day)
    return "2. %s 주간 주요일정(%s~%s)" % (org, a, b)


def plan_file_name(monday):
    """저장 파일 이름: '주간업무계획 (2026. 11. 23.~ 11. 29.)' — 그 주(월~일) 날짜. 해가 넘어가면 끝 날짜에도 연도"""
    end = monday + datetime.timedelta(days=6)
    a = "%d. %d. %d." % (monday.year, monday.month, monday.day)
    b = ("%d. %d. %d." % (end.year, end.month, end.day)) if end.year != monday.year else "%d. %d." % (end.month, end.day)
    return "주간업무계획 (%s~ %s)" % (a, b)
