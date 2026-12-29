# -*- coding: utf-8 -*-
"""주간업무계획 · 주간 주요일정.

 - 주간업무계획(국 한 쪽): 항목마다 '❶ 행사명 (부서 담당자 내선)' 머리줄 + '◦ 일시/장소/…' 줄
 - 주간 주요일정(표): 월~일 날짜별로 시간·일정명·장소·주관부서·국장님·비고
 - 주간업무계획의 글에서 일정을 뽑아(extract_events) 주요일정 표를 채운다.
"""
import collections
import datetime
import difflib
import json
import os
import re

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


def _lead(lines, k, base):
    """k 번째 줄이 첫 일정 앞의 인사말·머리글·국 이름인지 → 아니면 None, 맞으면 거기 적힌 과 이름(없으면 '')"""
    t = lines[k].strip()
    if _org_tag(t, _org_names("")):
        return ""
    nxt = next((x for x in lines[k + 1:] if x.strip()), "")
    prev = next((x for x in reversed(lines[:k]) if x.strip()), "")
    report, numbered = re.compile(r"보고\W*$"), any(map(_head, lines[k + 1:]))
    if _when_text(t, base) and (_DOC_NAME.search(nxt) or _DOC_NAME.search(prev) or _week_title(nxt) and not report.search(nxt) or numbered and report.search(prev) and _week_title(prev)) or \
            _is_place(t) and T.TIME_RE.search(_when_text(prev, base)):
        return ""                                                         # '확대간부회의 자료' 의 회의 일시와 그 아래의 장소
    if numbered and report.search(t) and _week_title(t) and _bare(lines[k]) and _when_text(nxt, base):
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
    return next((x for x in (m[1], m[3]) if x and _is_dept(x) and not x.endswith("국")), "") if m else None


def _drop_lead(lines, base=None):
    """첫 일정보다 앞에 적은 인사말·머리글·국 이름 줄을 뺀다(머리글에 적힌 과는 그 아래 일정의 과로 남긴다). 그것 말고 아무것도 없으면 그대로"""
    k, dept = 0, ""
    above = ""
    for n, x in enumerate(lines[:8]):                                     # 표지: 회의 일시·장소·과 이름을 적고 그 아래에 작성하는 주나 자료 이름을 적은 글
        t = x.strip()
        if _is_dept(t):
            above = "" if t.endswith("국") else t
        elif _week_span(t, base) or _bare(x) and (_DOC_NAME.search(t) or _week_title(t) and any(map(_head, lines[n + 1:]))):
            k, dept = n + 1, above
        elif t and not _when_text(x, base) and not _is_place(t) and _lead(lines, n, base) is None:
            break
    while k < len(lines):
        t = lines[k].strip()
        got = ("" if t.endswith("국") else t) if _is_dept(t) and any(x.strip() for x in lines[k + 1:]) else _lead(lines, k, base) if t else ""
        if got is None:
            break
        k, dept = k + 1, got or dept
    return ([dept, ""] if dept else []) + lines[k:] if any(x.strip() for x in lines[k:]) else lines


def clean_plan_lines(lines):
    """표지·목차에서 딸려 온 찌꺼기 줄('ㅍ', '□', '……', '1', '순 서' 같은 글자 없는 줄·표지 글)을 뺀다.
    날짜만 적은 줄(일시 줄)과 글자가 있는 줄은 그대로 둔다."""
    out = []
    for ln in lines:
        t = ln.strip()
        if not t:
            out.append(ln)
            continue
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
    항목을 표 상자 안에 쓴 문서(본문에 일시가 없거나 전체 글에 더 많은 문서)는 전체 글을 쓴다."""
    b, w = (body or "").splitlines(), (whole or "").splitlines()
    if not any(T.DATE_RE.search(x) or _head(x) for x in b) or sum(map(_has_when, w)) > sum(map(_has_when, b)):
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
    lines, left = _days_first(_drop_lead(_sub_numbers([x for x in lines if not _org_tag(x, names)]), monday), monday, doc=True), []
    items = parse_plan_lines(lines, monday, left)
    seen = {re.sub(r"\W", "", i["title"]) for i in items}                # 주요일정 표의 칸에서 딸려 온 같은 제목은 남은 줄이 아니다
    rest = [i for i in left if _titled(lines, i) and re.sub(r"\W", "", _who_tail(lines[i]) or lines[i]) not in seen]
    if items and not rest and all(i.get("date") for i in items) and sum(map(_has_when, lines)) <= len(items):
        return items, []                                                # 번호 달린 제목마다 일시를 찾았고 남는 줄도 없으면 다 읽은 것
    loose = [i for i in parse_loose_plan(lines, "", "", "", monday) if _real_title(i["title"])]

    def score(its):
        return sum(1 for i in its if i.get("date")), sum(1 for i in its if i.get("place")), len(its)
    a, b = score(loose), score(items)
    if a[:2] == b[:2] and items and not left:
        return items, []                                                # 번호 달린 제목에 줄이 다 붙었다: 그 앞에 적은 글('상황실' …)은 일정이 아니다
    return (loose if a > b or rest and a == b else items), []            # 번호 기호 서식이 아니면 '제목 기준'으로 일시·장소·주최·내용을 붙여 읽는다


# 행사 날이 아니라 그 전에 할 일의 날짜: 접수기간 · 신청기한 · 모집기간 …
_PAPER_DAY = re.compile(r"^(?:접수|신청|모집|등록|예매|예약|제출|공모|공고|응모|홍보|준비|사전|투표|설문|공람|열람|참가신청)")


def _when_rank(key):
    """날짜가 붙은 이름의 차례: 일시·행사일(3) > 운영기간·점검기간(2) > 접수기간·이름 모를 항목(1). 한 항목에 여럿이면 큰 것이 일시다"""
    if _PAPER_DAY.match(key):
        return 1
    if key.endswith(("기간", "기한")):
        return 2
    return 3 if key in _LABEL_MAP or key in _WHEN_KEYS or key in _COMBINED else 1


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
    cur["_when"] = (rank, name, val, cur.get("place") != had)
    return True


def _finish(items):
    """다 읽은 항목들: 따로 적은 시각을 날짜에 붙이고, 읽는 동안만 쓰던 값을 지운다"""
    for n, it in enumerate(items):
        w = it.pop("_when", None)
        if w and w[0] == 1:                                               # '설계 심의 : 1. 7.(목)' 의 날짜로 정했으면 계획에는 적은 이름 그대로 쓴다
            it["when_label"] = w[1]
        got, lines = _join_time(it, it["lines"])
        items[n] = dict(got, lines=lines)
    return items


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
    번호 모양이 제목과 다르고 1부터 새로 시작하며, 그 아래에 일시(또는 이미 읽은 장소)가 따로 없을 때만."""
    out, top, sub, seen = [], None, None, set()
    for i, ln in enumerate(lines):
        if not _head(ln):
            lab = _label_of(ln)
            if lab or ln.strip() and _BULLET_LINE.match(ln):
                seen.add(lab[0] if lab else "content")
            out.append(ln)
            continue
        no = _number_of(ln)
        if top is not None and seen and no[0] != top and no == ((sub[0], sub[1] + 1) if sub else (no[0], 1)):
            below = set()
            for x in lines[i + 1:]:
                if _head(x):
                    break
                below.add((_label_of(x) or ("",))[0])
            if not below & {"when", "whenplace"} and not ("place" in below and "place" in seen):
                sub = no
                out.append("- " + ln.strip())
                continue
        top, sub, seen = no[0], None, set()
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
            label = cur["lines"][-1][0] if tail == "line" else "내용"
            continue
        k = _BULLET_LINE.match(ln)
        if cur is not None and (k or not (_bare(ln) and _titled(lines, i)) and (T.split_label(ln.strip()) or ("", ""))[1].strip()):       # 글머리 없이 '협조 : …' 로 적은 줄도
            body = k.group(1).strip() if k else ln.strip()
            kv = T.split_label(_MARKS.sub("", body))
            if kv is None:                                               # 이름 없는 '◦ 글' · '- 글' 줄도 버리지 않는다
                if _wordy(body):
                    label = label if _SUB_LINE.match(ln) else "내용"
                    _add_text(cur, label, body)
                    tail = "line"
            elif "date" not in cur and _sure_date(kv[1]):                # 이름 모를 항목이라도 날짜가 나오면 일시로 읽는다
                _put_when(cur, re.sub(r"\s", "", kv[0]), kv[1].strip(), year)
                tail = None
            else:
                label, tail = re.sub(r"\s", "", kv[0]), "line"
                cur["lines"].append((label, kv[1].strip()))
            continue
        if not _wordy(ln) or _org_tag(ln, _org_names(None)):
            continue
        who = _who_line(ln.strip())
        if who and (cur is None or after_blank):
            sect = who
        elif who and not cur["dept"]:
            _set_who(cur, *who)
        elif cur is None:
            if left is not None and _titled(lines, i):                   # 첫 번호보다 앞에 번호 없이 적은 일정
                left.append(i)
        elif tail and ln[:1].isspace() and not _titled(lines, i):        # 들여 쓴 줄은 앞 줄을 이어 쓴 것
            if tail == "place":
                cur["place"] += " " + ln.strip()
            else:
                cur["lines"][-1] = (cur["lines"][-1][0], (cur["lines"][-1][1] + " " + ln.strip()).strip())
        elif left is not None:
            left.append(i)
    for it in items:
        it.setdefault("place", "")
    return _finish(items)


# 연·월 없이 적은 날: '화요일' · '(화)' · '5일' · '5일(화)'
_DAY_WORD = re.compile(r"(?<![가-힣])([월화수목금토일])요일(?=부터|까지|에|[^가-힣]|$)|\(\s*([월화수목금토일])\s*\)|"
                       r"(?<![\d.\-/~∼～])(\d{1,2})일(?!\s*(?:간|차|째|동안))(?:\s*\(\s*([월화수목금토일])(?:요일)?\s*\))?(?=부터|까지|에|[^가-힣]|$)")
_OTHER_WEEK = re.compile(r"매\s*[주월년일달]|격주|(?:다다음|다음|지난|저번)\s*주|[차전]주|[첫둘셋넷]째|마지막")
_DAY_FIRST = re.compile(r"^\s*(?:[◦○ㅇ▸‣\-·•*]\s*)?(?:[월화수목금토일]요일|\([월화수목금토일]\)|\d{1,2}일(?:\s*\(\s*[월화수목금토일](?:요일)?\s*\))?)\s")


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
    """값이 날짜로 시작하는지 — 연도나 요일까지 적은 것만('규모 : 1/2층' · '인원 : 10-20명' 은 날짜가 아니다)"""
    m = T.DATE_RE.match(text.strip())
    return bool(m and (m["y"] or m["w"]))


def _fill_when(it, value, base=None):
    """일시 글을 읽어 항목의 date·end_date·time·end_time 을 채운다. 날짜를 못 읽으면 적은 글을 '일시' 줄로 남긴다."""
    w = T.read_when(value, base)
    if w is None:
        it["lines"].append(("일시", value))
        return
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
    blob = " ".join(v for l, v in pairs if any(k in l.replace(" ", "") for k in _ATTEND_LABELS))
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
    return bool(_PLACE_END.match(t)) and not _NOT_PLACE.search(t)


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
    if len(mid) == 1 and _PERSON.match(mid[0]) and not re.search(r"\d", dept) and (phone or _PLACE_ORG.match(dept) and mid[0][-1] not in "실장홀층관"):
        return dept, mid[0], phone
    return None


_TAIL_PAREN = re.compile(r"\s*[(（\[]([^()（）\[\]]*)[)）\]]\s*$")
_OPEN_END = re.compile(r"(?:(?:^|\s)및|,|·|[가-힣]와|를|(?<![가마노])을|에서|으로|하고|하여|위해|위한|\()$")          # 다음 줄로 이어지는 줄의 끝('회의' · '도로' · '가을' 은 아니다)
_PLACE_END = re.compile(r"^[가-힣\d\s()]*(?:관|당|장|실|시청|구청|군청|센터|공원|광장|회관|전당|사지|일원|홀|층|로비|터미널|역|학교|병원|시장|마을|거리)$")
_NOT_PLACE = re.compile(r"(?:개장|(?<!공)연장|성장|포장|확장|입장|퇴장|출장|(?<!회)의장|과장|국장|팀장|계장|소장|단장|실장|면장|(?<!운)동장|위원장|개관|경관|주관|유관|기관|소관|이관|담당|"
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
    """hwpx 에서 문단 글을 차례로 (표 칸 안 포함) 뽑아 줄 목록으로. 주요일정 표는 뺀다(칸 글이 한 줄씩 일정 제목처럼 섞이지 않게)"""
    out = []
    for n in pkg.section_names():
        root = pkg.xml(n)
        skip = {p for tbl in root.iter(HP + "tbl") if _is_schedule_table(tbl) for p in tbl.iter(HP + "p")}
        out += [own_text(p) for p in root.iter(HP + "p") if p not in skip and own_text(p).strip()]
    return out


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
_LABEL_MAP = {"일시": "when", "일자": "when", "날짜": "when", "기간": "when", "시간": "when", "장소": "place", "위치": "place",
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


def _day_line(line, base):
    """'1. 5.(화)' · '□ 1월 5일' · '[화요일]' 처럼 날짜 하나만 적은 줄 → 그 날짜 글 / 아니면 ''"""
    s = in_week(re.sub(r"^[\s□■◆▶◦○ㅇ▸‣\-·•*\[【<〈《]+|[\s\]】>〉》:]+$", "", line), base)
    m = T.DATE_RE.match(s)
    return s if m and len(s) < 24 and not re.sub(r"\(?\s*[월화수목금토일]?(?:요일)?\s*\)?\s*\.?", "", s[m.end():]) else ""


def _when_text(line, base):
    """'1. 5.(화) 14:00' · '□ 1월 5일' · '[화요일 14:00]' 처럼 날짜(와 시각)만 적은 줄 → 그 글 / 아니면 ''"""
    s = in_week(re.sub(r"^[\s□■◆▶◦○ㅇ▸‣\-·•*\[【<〈《]+|[\s\]】>〉》:]+$", "", line), base)
    w = T.read_when(s, base) if len(s) > 3 and _starts_with_date(s) else None
    return s if w and not (w["rest"] or w["raw"] or w["place"]) else ""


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
    i, nxt, timed = full[0], lines[full[1]], bool(T.TIME_RE.search(whens[full[0]]))

    def own_date(block):
        return any((_field(x) or ("",))[0] in ("when", "whenplace") or _sure_date((T.split_label(_MARKS.sub("", x)) or ("", ""))[1]) for x in block)
    j = next((k for k in range(i + 1, len(lines)) if whens[k]), len(lines))
    only = j == len(lines) and not T.TIME_RE.match(_MARKS.sub("", nxt).strip())                             # 날짜 줄이 하나뿐('- 10:00 석탑 점검' 이 이어지면 그날의 일정이다)
    work = any(_WORK_LINE.match(re.sub(r"\s", "", x)) for x in lines)
    spot = timed and len(full) > 2 and _is_place(nxt.strip()) and (
        bool(whens[full[2]]) or _title_like(lines[full[2]]) or not (_field(lines[full[2]]) or T.split_label(_MARKS.sub("", lines[full[2]]))))      # 바로 아래에 '장소 : …' 가 오면 행사 이름
    room = only and spot and (
        work or full[2] > full[1] + 1 or _style(lines[full[2]]) != _style(nxt) or bool(_ROOM.search(nxt)) and sum(1 for x in lines if _who_tail(x)) > 1)      # 회의 일시 아래의 '상황실'
    next_day = whens[full[2] if spot else full[1]]                        # 표지와 첫 쪽에 되풀이한 날짜
    again = bool(next_day) and T.read_when(next_day, base)["date"] == T.read_when(whens[i], base)["date"]
    if any(map(_NUM_SYM.match, lines)) or own_date(lines[i + 1:j]) or only and (work or doc and not timed) or room or again:
        return _days_first(_drop_lead(lines[full[1] + 1 if room or spot and (again or own_date(lines[i + 1:j])) else i + 1:], base), base, doc)
    out = []
    while i < len(lines):
        j = next((k for k in range(i + 1, len(lines)) if whens[k]), len(lines))
        day, block, i = whens[i], lines[i + 1:j], j
        names = [k for k, x in enumerate(block) if x.strip() and not _is_dept(x.strip()) and (_title_like(x) or not _field(x) and not T.split_label(_MARKS.sub("", x)))]
        if not names or own_date(block):
            out += (["", "일시 : " + day] if not names and any(x.strip() for x in block) else []) + block
            continue
        timed = bool(T.TIME_RE.search(day))
        heads = names[:1] if timed else [k for k in names if _style(block[k]) == _style(block[names[0]])]
        placed = any((_field(x) or ("",))[0] == "place" for x in block)
        if timed and not placed and names[1:2] == [names[0] + 1] and _ROOM.search(block[names[0]]) and not _is_place(block[names[1]].strip()):
            block[names[0]:names[1] + 1] = [block[names[1]], block[names[0]]]                                 # 장소를 제목보다 먼저 적었다
        out += block[:names[0]]
        prev = None                                                       # 바로 앞의 제목 줄
        for k in range(names[0], len(block)):
            x = block[k]
            text = _LIST_MARK.sub("", re.sub(r"^[\s□■◆▶]+", "", x)).strip()
            if k in names and prev is not None and not placed and (_is_place(text) or timed and _style(x) == (False, "") and len(text) <= 24):
                out.append("장소 : " + text)                               # 제목 바로 다음 줄의 장소
                prev = None
            elif k in heads:
                title, _s, place = text.partition(" / ")
                out += ["", day + " " + text] if T.TIME_RE.match(text) else ["", chr(0x2776) + " " + title, "일시 : " + day] + (["장소 : " + place] if place else [])
                prev = None if place else k
            else:
                out.append(x)
                prev = prev if not x.strip() else None
    return out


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
        out.append(day + " " + t if t else x)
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
        elif key in _WHEN_KEYS or (len(key) >= 3 and key.endswith("기간")):        # 점검기간·수거기간·운영기간 … 도 일시로 읽는다
            kind = "when"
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
_LIST_MARK = re.compile(r"^(?:[\s◦○ㅇ▸‣\-·•*]+|\(?\d{1,2}[.)](?=\s|[^\d\s]|" + T.DAY_NAME + r")|\d{1,2}\s+(?=[^\d\s])|[가나다라마바사아자차카타파하]\.\s*(?=\S))+")


def _one_line(line, base):
    """'11. 20.(금) 14:00 가을 음악회 / 시청' · '가을 음악회 11. 20. 14:00 시청' 처럼 한 줄에 다 적은 일정
    → (제목, 날짜부터 적은 글, 장소) / 날짜가 또렷하지 않으면 None"""
    t = _LIST_MARK.sub("", line).strip() if not T.DATE_RE.match(line.strip()) else line.strip()
    m = T.DATE_RE.search(t)
    if not m:
        return None
    if not (m["y"] or m["w"] or "월" in m[0] or m[0].rstrip().endswith(".") or T.TIME_RE.match(t[m.end():])):       # '3/4분기' · '10-20대' 는 날짜가 아니다
        return None
    title, when = t[:m.start()].strip(" ,:-·("), t[m.start():]
    w = T.read_when(when, base)
    if w is None or w["raw"]:
        return None
    if not title:
        return (w["rest"], when, w["place"]) if w["rest"] else None
    return title, when, w["place"] or w["rest"].strip("()")


def _date_line(line, base):
    """날짜·시각(과 '/ 장소')만 적은 줄인지"""
    t = line.strip()
    if _WHEN_ONLY.match(t) and len(t) > 3 and T.DATE_RE.search(t):
        return True
    b = re.sub(r"^[\s◦○ㅇ▸‣\-·•*]+", "", t)
    w = T.read_when(b, base) if len(b) > 3 and _starts_with_date(b) else None
    return bool(w and not w["rest"] and not w["raw"])


def _who_line(t):
    """'문화유산과' · '문화유산과 홍길동 5708' · '홍길동(문화유산과 5708)' 처럼 담당만 적은 줄 → (과, 이름, 내선) / 아니면 None"""
    m = _TAIL_PAREN.search(t)
    if m and _is_person(t[:m.start()].strip()):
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
    if not any(_field(x) for x in lines):                                 # 이름표 없이 '화요일 14:00 간담회' 처럼 적은 글
        lines = [in_week(x, year) if _DAY_FIRST.match(x) and T.TIME_RE.search(x) else x for x in lines]
    text = [x for x in lines if x.strip()]
    any_field = any(_label_of(x) and not _title_like(x) or _date_line(x, year) for x in text)
    blank_before = True
    fields = [x for x in lines if _field(x) and not _title_like(x)]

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
        title = _LIST_MARK.sub("", title).strip() or title.strip()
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
        if nxt and when_line(nxt[0]):
            return True
        if nxt and cur and cur.get("place") and (_field(nxt[0]) or ("",))[0] == "place" and not _BULLET_LINE.match(lines[idx]):
            return True
        has_more = bool(cur and (cur.get("place") or cur["lines"]))      # 장소가 아직 없으면 날짜 다음의 짧은 줄은 장소로 본다
        return has_more and len(nxt) > 1 and _name_line(nxt[0]) and when_line(nxt[1])

    def new_title(idx):
        """앞 항목의 일시·장소·내용 다음에 맨 앞에서 시작하는 줄이 새 제목인지(앞 항목에 일시가 없어도)"""
        ln = lines[idx].strip()
        if cur is None or not _bare(lines[idx]) or when_line(ln) or _who_line(ln):
            return False
        if _who_tail(ln):
            return True
        prev = next((x.strip() for x in reversed(lines[:idx]) if x.strip()), "")
        if not cur.get("place") and not cur["lines"] and _is_place(ln) and when_line(prev):
            return False                                                 # 일시 바로 다음에 '상황실' 만 적은 줄은 장소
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
        if lab and not colon and lab[0] not in ("when", "whenplace") and (
                (cur is None or blank_before and "date" in cur) and title_ahead(idx) or new_title(idx) or _bare(raw) and _title_like(raw) and not any(map(_bare, fields))):
            new_item(re.sub(r"^[\s◦○ㅇ▸‣\-·•*]+", "", ln))    # '대상 수상작 전시회' 처럼 항목 이름과 같은 말로 시작하는 제목
            blank_before = False
            continue
        if lab and cur is None and (colon or lab[0] in ("when", "whenplace")):
            new_item("(행사·업무명)")                         # 제목 없이 '일시 : …' 부터 적은 글
        plain = not any_field and not (detailed and cur is not None and under(raw)) and not (_is_dept(ln) and len(text) > 1)      # 라벨·날짜가 전혀 없으면 한 줄이 한 행사(제목 목록)
        mixed = any_field and _bare(raw) and _starts_with_date(ln) and (cur is None or blank_before or "date" in cur)
        one = _one_line(ln, year) if plain or mixed else None                                 # 한 줄에 날짜·제목·장소를 다 적은 일정
        if plain or one and _wordy(one[0]):
            d = new_item(one[0] if one else ln)
            if one:
                _fill_when(d, one[1], year)
                d.pop("place_from_when", None)
                d.pop("when_note", None)
                d["place"] = one[2]
                blank_before = False
            continue
        if lab and cur is not None:
            _apply_label(cur, *lab, base=year)
            blank_before = False
            continue
        body = re.sub(r"^[\s◦○ㅇ▸‣\-·•*]+", "", ln)
        who = _who_line(body)
        if who and cur is not None and not blank_before:      # 항목에 붙여 쓴 '문화유산과 홍길동' 은 내용이 아니라 그 항목의 담당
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
            _put_when(cur, "일시", body, year)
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
        kv = T.split_label(body) if cur is not None and (has_fields or not _bare(raw)) and not (blank_before and _bare(raw)) else None
        if kv and kv[1].strip():                              # '- 협조 : 익산문화재단' 은 적은 이름 그대로, '- 설계 심의 : 1. 7.(목)' 의 날짜는 일시로
            if "date" not in cur and _sure_date(kv[1]):
                _put_when(cur, re.sub(r"\s", "", kv[0]), kv[1].strip(), year)
            else:
                cur["lines"].append((re.sub(r"\s", "", kv[0]), kv[1].strip()))
            blank_before = False
            continue
        if cur is not None and "date" in cur and not cur.get("place") and all(l == "시간" for l, _v in cur["lines"]) and len(body) <= 24 and not blank_before and not place_ahead(idx):
            if _bare(raw) and not _bare(lines[idx - 1]) and not _is_place(body):
                new_item(body)                                # '◦ 일시 : …' 다음에 맨 앞에서 시작하는 줄은 장소가 아니라 다음 제목
                continue
            cur["place"] = body                               # 날짜 바로 다음의 짧은 줄은 장소
            blank_before = False
            continue
        if cur is None or (blank_before and has_fields):
            new_item(body)
        else:
            _add_text(cur, "내용", body)
        blank_before = False
    return _finish(items)


def parse_rough_plan(text, dept="", staff="", phone="", year=None):
    """선택한 글 → 항목: 엄격한 서식(❶ 제목(부서 담당자) + ◦ 일시 : …)이면 그대로, 아니면 제목 기준으로 느슨하게 읽는다"""
    lines = _days_first(_drop_lead(_sub_numbers(clean_plan_lines((text or "").replace("\r", "").split("\n"))), year), year)
    left = []
    strict = parse_plan_lines(lines, year, left)
    if strict and not left and (any(map(_NUM_SYM.match, lines)) or sum(1 for it in strict if it.get("date") or it.get("place")) * 2 >= len(strict)):
        return strict
    return parse_loose_plan(lines, dept, staff, phone, year)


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
