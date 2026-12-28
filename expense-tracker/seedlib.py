#!/usr/bin/env python3
"""엑셀(공공요금·일상경비)에서 초기 데이터를 읽는 함수 모음. exe 안에서도 쓰입니다.
"""
import argparse, json, re, sys
from pathlib import Path
import copy
import re
import openpyxl


# 일상경비 행 정의: (그룹, 엑셀 사업명) -> (예산서 세부사업명, 편성목코드(5자리))
DAILY_MAP = {
    ("사무관리비", "문화유적지 보존관리"): ("문화유적지 보존관리", "20101"),
    ("사무관리비", "문화유적지 정비"): ("문화유적지 정비", "20101"),
    ("사무관리비", "기본경비"): ("기본경비", "20101"),
    ("사무관리비", "익산고도육성사업"): ("익산고도육성사업", "20101"),
    ("사무관리비", "백제왕궁 편의시설 운영"): ("백제왕궁 편의시설 운영", "20101"),
    ("사무관리비", "세계유산 보존관리 사업"): ("세계유산 보존관리 사업", "20101"),
    ("사무관리비", "세계유산 활용 및 홍보"): ("세계유산 활용 및 홍보 사업", "20101"),
    ("사무관리비", "통합전수교육관운영"): ("국가무형유산 통합전수교육관 운영", "20101"),
    ("공공운영비", "문화유적지 보존관리"): ("문화유적지 보존관리", "20102"),
    ("공공운영비", "문화유적지 정비"): ("문화유적지 정비", "20102"),
    ("공공운영비", "익산고도육성사업"): ("익산고도육성사업", "20102"),
    ("공공운영비", "기본경비"): ("기본경비", "20102"),
    ("업무추진비", "시책추진업무추진비"): ("국가유산 운영", "20303"),
    ("업무추진비", "부서운영업무추진비"): ("기본경비", "20304"),
    ("여비", "국내여비"): ("국가유산 운영", "20201"),
}
GROUPS = ["사무관리비", "공공운영비", "업무추진비", "여비"]
# 위 매핑에 없는 사업(다른 과 등)은 구분별 기본 편성목 코드로 읽음
GROUP_CODE = {"사무관리비": "20101", "공공운영비": "20102", "업무추진비": "20303", "여비": "20201"}
# 엑셀 비고에 '예정'이라고 적힌 금액만 지급예정으로 옮김(나머지는 비고 글로 보존)
SEED_SCHEDULED = {
    ("사무관리비", "문화유적지 보존관리"): [("남중마트 청소용품(미납분 처리 예정)", 600000)],
    ("사무관리비", "통합전수교육관운영"): [("일직수당", 1980000)],
}


def num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(round(v))
    return None


def txt(v):
    return "" if v is None else str(v).replace("\r", "").strip()


def find_daily_sheet(wb):
    if "사무관리비" in wb.sheetnames:
        return wb["사무관리비"]
    for ws in wb.worksheets:
        a1 = ws["A1"].value
        if isinstance(a1, str) and "집행현황" in a1:
            return ws
    return None


def parse_daily(path, sheet=None):
    wb = openpyxl.load_workbook(path, data_only=False)
    ws = wb[sheet] if sheet and sheet in wb.sheetnames else find_daily_sheet(wb)
    if ws is None:
        raise ValueError("일상경비 표('사무관리비' 탭)를 찾지 못했습니다.")
    lines, group, seq = [], None, 0
    # 열 위치: 머리글(사업명·총예산액·지출액·비고)로 찾고, 못 찾으면 기본 위치(B·C·E·H)
    cB, cBud, cSp, cNote = 2, 3, 5, 8
    for hr in range(1, 8):
        heads = {c: txt(ws.cell(hr, c).value) for c in range(1, min(ws.max_column, 20) + 1)}
        lab = [c for c, t in heads.items() if "사업명" in t or t.replace(" ", "") == "사업"]
        bud = [c for c, t in heads.items() if "총예산" in t or t.replace(" ", "") in ("예산액", "예산")]
        spn = [c for c, t in heads.items() if t.replace(" ", "") in ("지출액", "집행액", "지출")]
        nte = [c for c, t in heads.items() if "비고" in t]
        if lab and bud and spn:
            cB, cBud, cSp = lab[0], bud[0], spn[0]
            cNote = nte[0] if nte else cNote
            break
    for r in range(4, ws.max_row + 1):
        a, b = ws.cell(r, 1).value, ws.cell(r, cB).value
        if isinstance(a, str) and a.strip() in GROUPS:
            group = a.strip()
            continue
        if group is None or not isinstance(a, (int, float)) or not b:
            continue
        label = txt(b)
        key = (group, label)
        if key not in DAILY_MAP:
            biz, code = label, GROUP_CODE.get(group, "")
            if group == "업무추진비" and "부서" in label:
                code = "20304"
        else:
            biz, code = DAILY_MAP[key]
        note = txt(ws.cell(r, cNote).value)
        extra = ws.cell(r, cNote + 1).value if cNote == 8 else None
        if extra not in (None, ""):
            note += (" / " if note else "") + ("엑셀 I열 메모: " + (f"{extra:,}" if isinstance(extra, (int, float)) else txt(extra)))
        seq += 1
        lines.append({
            "id": f"L{seq}", "group": group, "label": label, "biz": biz, "code": code,
            "budget": num(ws.cell(r, cBud).value) or 0, "spent": num(ws.cell(r, cSp).value) or 0,
            "note": note,
            "scheduled": [{"id": f"S{seq}_{i}", "text": t, "amount": amt}
                          for i, (t, amt) in enumerate(SEED_SCHEDULED.get(key, []))],
            "ehojo": None,
        })
    asof_raw = txt(ws["A2"].value)
    m = re.match(r"(\d{4})\.(\d{1,2})\.(\d{1,2})", asof_raw)
    asof = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else "2026-11-06"
    return lines, txt(ws["H2"].value), asof


UTIL_DEF = [
    # key, title, 제목행 키워드, no1 라벨, no2 라벨
    ("elec", "전기요금", "전기요금", "계약번호", "납부번호(지로·가상계좌)"),
    ("water", "상하수도요금", "상하수도요금", "수전번호", "납부번호(지로·가상계좌)"),
    ("tel", "통신요금(U-안전관리시스템)", "통신요금", "고객번호", "납부계좌(농협)"),
]


def find_blocks(ws):
    blocks = {}
    for r in range(1, ws.max_row + 1):
        a = ws.cell(r, 1).value
        if isinstance(a, str) and "년" in a and "요금" in a:
            for key, _, kw, *_ in UTIL_DEF:
                if kw in a:
                    blocks[key] = r
    return blocks


def norm_key(s):
    return re.sub(r"[\s\n]", "", txt(s))


def months_of(ws, r):
    out = []
    for c in range(5, 17):  # E..P
        out.append(num(ws.cell(r, c).value))
    return out


def parse_util(path, year=2026, sheet=None, prev=None):
    """sheet: 읽을 탭 이름(없으면 연도 이름 탭), prev: 전년도 비교 탭 이름('' 이면 비교 안 함, None 이면 전년도 이름 탭)"""
    wb = openpyxl.load_workbook(path)
    ys = sheet or str(year)
    if ys not in wb.sheetnames:
        raise ValueError(f"엑셀에 '{ys}' 탭이 없습니다. (탭 이름: {', '.join(wb.sheetnames[:8])})")
    ws = wb[ys]
    pn = prev if prev is not None else str(year - 1)
    w25 = wb[pn] if pn and pn in wb.sheetnames and pn != ys else None
    b26 = find_blocks(ws)
    b25 = find_blocks(w25) if w25 is not None else {}
    if not b26:
        raise ValueError(f"'{ys}' 탭에서 전기·상하수도·통신 표를 찾지 못했습니다.")
    # 전달처 안내표(T:V 열, 제목행 '관리항목')
    sections, infos = {}, {}
    ends = sorted(b26.values()) + [ws.max_row + 1]
    for key, title, kw, l1, l2 in UTIL_DEF:
        start = b26[key]
        end = min(x for x in ends if x > start)
        # 항목 영역: 제목+5 (제목, 단위, 헤더, 합계 다음) ~ end
        first = start + 4
        items, forwards, tips = [], [], []
        # 안내표 파싱
        for r in range(start, end):
            t = ws.cell(r, 20).value
            if isinstance(t, str) and t.strip() == "관리항목":
                continue
            if t not in (None, "") and r >= first - 1:
                forwards.append({
                    "name": txt(t).replace("\n", " "),
                    "numbers": txt(ws.cell(r, 21).value).replace("\n", " / "),
                    "to": txt(ws.cell(r, 22).value).replace("\n", " "),
                    "memo": txt(ws.cell(r, 23).value) or ("" if ws.cell(r, 19).value in (None, "") else ""),
                })
        # 25 시트 매칭용 맵
        py_map = {}
        if key in b25 and w25 is not None:
            s25 = b25[key]
            e25 = min([x for x in sorted(b25.values()) if x > s25] + [w25.max_row + 1])
            for r in range(s25 + 4, e25):
                if key == "tel":
                    k = norm_key(w25.cell(r, 3).value)
                else:
                    k = norm_key(w25.cell(r, 2).value)
                if k and any(isinstance(w25.cell(r, c).value, (int, float)) for c in range(5, 17)):
                    py_map[k] = months_of(w25, r)
        for r in range(first, end):
            a = ws.cell(r, 1).value
            b = ws.cell(r, 2).value
            c = ws.cell(r, 3).value
            if a is None and b is None:
                continue
            nm = txt(a)
            if key != "tel" and (nm.startswith("한국전력") or (b and "안내" in txt(b))):
                tips.append((nm + " " + txt(b)).strip())
                continue
            if key == "elec" and a is None and "2000원" in txt(ws.cell(r, 14).value):
                continue
            if key != "tel" and not nm and not txt(b):
                continue
            if key == "tel":
                blines = [x.strip() for x in txt(b).split("\n") if x.strip()]
                carrier = blines[0] if blines else ""
                no1 = next((x for x in reversed(blines[1:]) if re.fullmatch(r"[\d-]+", x)), "")
                bmemo = " ".join(x for x in blines[1:] if x != no1)
                nlines = [x.strip() for x in nm.split("\n")
                          if x.strip() and not x.strip().startswith("농협") and not re.fullmatch(r"[\d-]+", x.strip())]
                name = "\n".join(nlines)
                no2 = txt(c)
            else:
                name, no1, no2, bmemo, carrier = nm, txt(b), txt(c), "", ""
            amts = months_of(ws, r)
            dec = num(ws.cell(r, 4).value)
            memo_parts = [bmemo] if bmemo else []
            if txt(ws.cell(r, 18).value):
                memo_parts.append(txt(ws.cell(r, 18).value).replace("\n", " "))
            for cc in range(5, 17):
                v = ws.cell(r, cc).value
                if isinstance(v, str) and v.strip():
                    memo_parts.append(v.strip().replace("\n", " "))
            memo = " · ".join(memo_parts)
            k = norm_key(c) if key == "tel" else norm_key(b)
            py = py_map.get(k)
            items.append({
                "id": f"{key}{r}", "name": name, "no1": no1, "no2": no2, "carrier": carrier,
                "memo": memo, "inactive": False, "dec": dec, "amt": amts, "py": py,
                "forward": "",
            })
        # 안내표에서 번호 일치 → 전달처 표시 / 이름 없는 통신 항목 보강
        for it in items:
            for f in forwards:
                nums = [x.strip() for x in f["numbers"].split("/")]
                cand = [it["no1"], it["no2"]]
                cand = [re.sub(r"^농협\s*", "", x) for x in cand if x]
                if any(any(cn and cn in n for n in nums) for cn in cand):
                    it["forward"] = f["to"]
                    if key == "tel" and not it["name"]:
                        it["name"] = f["name"]
        for it in items:
            if not it["name"]:
                it["name"] = "(명칭 미입력) " + (it["no2"] or it["no1"])
        # 수령 상태 결정
        last = 0
        for it in items:
            for i, v in enumerate(it["amt"]):
                if v:
                    last = max(last, i + 1)
        for it in items:
            has_any = any(v for v in it["amt"])
            if not has_any:
                it["inactive"] = True
                it["memo"] = (it["memo"] + " · " if it["memo"] else "") + "2026년 청구 내역 없음(미사용 처리)"
            if "사용자 납부" in it["memo"]:
                it["inactive"] = True
            it["rcv"] = []
            for i in range(12):
                v = it["amt"][i]
                if v:
                    it["rcv"].append(1)
                elif i < last:
                    it["rcv"].append(2)  # 지난 달 빈칸 = 청구 없음/합산으로 처리
                else:
                    it["rcv"].append(0)
            if it["inactive"]:
                it["rcv"] = [2 if x == 0 else x for x in it["rcv"]]
        sections[key] = {
            "key": key, "title": title, "no1Label": l1, "no2Label": l2,
            "items": items, "forwards": forwards, "tips": tips, "budget": None,
        }
    return sections




def parse_ledger_xlsx(wb, sheet=None):
    """통계목별 조회 엑셀(e-호조 내려받기)에서 실집행액을 읽습니다. 없으면 None.
    실집행액 = '집행누계액'. entries 에는 '당해예산'만 담고, 이월(명시·사고) 행은 carry 에 따로 담습니다.
    재원 열이 있는 파일이면 재원별 예산·집행을 funds 에 모으고, 재원 때문에 나뉜 줄은 하나로 합칩니다."""
    need = {"세부사업": None, "통계목": None, "예산구분": None, "예산현액": None,
            "원인행위누계액": None, "결의누계액": None, "지급누계액": None, "집행누계액": None}
    for ws in ([wb[sheet]] if sheet and sheet in wb.sheetnames else wb.worksheets):
        cols = dict(need)
        head_rows = []
        for r in (1, 2, 3):
            head_rows.append([ws.cell(r, c).value for c in range(1, min(ws.max_column, 60) + 1)])
        for row in head_rows:
            for i, v in enumerate(row):
                k = str(v).strip() if v is not None else ""
                if k in cols and cols[k] is None:
                    cols[k] = i + 1
        if not (cols["세부사업"] and cols["통계목"] and cols["집행누계액"]):
            continue
        src = next((i + 1 for row in head_rows for i, v in enumerate(row)
                    if re.fullmatch(r"재원(구분|명|유형)?", re.sub(r"\s", "", txt(v)))), None)
        entries, carry, funds, seen, skipped = [], [], {}, {}, 0
        for r in range(1, ws.max_row + 1):
            code = ws.cell(r, cols["통계목"]).value
            code = str(code).strip() if code is not None else ""
            if not code.isdigit() or len(code) != 5:
                continue
            dtype = str(ws.cell(r, cols["예산구분"]).value or "").strip() if cols["예산구분"] else ""
            g = lambda k: num(ws.cell(r, cols[k]).value) if cols[k] else 0
            e = {
                "biz": txt(ws.cell(r, cols["세부사업"]).value), "code": code,
                "name": txt(ws.cell(r, cols["통계목"] + 1).value),
                "budget": g("예산현액") or 0, "commit": g("원인행위누계액") or 0,
                "resolved": g("결의누계액") or 0, "paid": g("집행누계액") or 0, "order": g("지급누계액") or 0,
            }
            old = bool(dtype and dtype != "당해예산")
            if old:
                skipped += 1
                e["kind"] = dtype
            elif src and txt(ws.cell(r, src).value):
                f = funds.setdefault((e["biz"], code, txt(ws.cell(r, src).value)), {"budget": 0, "paid": 0})
                f["budget"] += e["budget"]
                f["paid"] += e["paid"]
            key = (e["biz"], code, dtype)
            if src and key in seen:   # 재원만 다른 줄
                for k in ("budget", "commit", "resolved", "paid", "order"):
                    seen[key][k] += e[k]
                continue
            seen[key] = e
            (carry if old else entries).append(e)
        if entries:
            dept = ""
            dc = next((i + 1 for i, v in enumerate([ws.cell(1, c).value for c in range(1, min(ws.max_column, 40) + 1)]) if v and "부서" in str(v)), None)
            if dc:
                for r in range(2, ws.max_row + 1):
                    v = txt(ws.cell(r, dc).value)
                    if v and v not in ("합계",):
                        dept = v
                        break
            return {"entries": entries, "skipped": skipped, "sheet": ws.title, "dept": dept, "carry": carry,
                    "funds": [{"biz": b, "code": c, "src": x, **f} for (b, c, x), f in funds.items()]}
    return None


def extract_form_rows(wb, limit=4000):
    """지출 폼(스캔한 고지서 기록 등) 엑셀의 모든 행을 있는 그대로 읽어 옵니다.
    어떤 열에 무엇이 있는지는 화면 쪽에서 계약번호·납부번호와 맞춰 보며 찾습니다."""
    import datetime
    rows = []
    def _head_has_id(ws):
        for r in range(1, min(ws.max_row, 30) + 1):
            vals = [txt(ws.cell(r, c).value) for c in range(1, min(ws.max_column, 40) + 1)]
            if sum(bool(v) for v in vals) >= 3:
                return any(("계좌번호" in v or "지로번호" in v or "계약번호" in v or "고객번호" in v or "납부번호" in v) for v in vals)
        return False
    sheets = [ws for ws in wb.worksheets if not any(w in ws.title for w in ("설명", "참고", "안내"))]
    id_sheets = [ws for ws in sheets if _head_has_id(ws)]
    for ws in (id_sheets or sheets):
        header, hdr_row = [], None
        for r in range(1, min(ws.max_row, 30) + 1):
            vals = [ws.cell(r, c).value for c in range(1, min(ws.max_column, 40) + 1)]
            if sum(isinstance(v, str) and v.strip() != "" for v in vals) >= 3:
                header = [txt(v) for v in vals]
                hdr_row = r
                break
        start = (hdr_row or 0) + 1
        for r in range(start, ws.max_row + 1):
            cells, nums, dates = [], [], []
            for c in range(1, min(ws.max_column, 40) + 1):
                v = ws.cell(r, c).value
                if v is None or (isinstance(v, str) and not v.strip()):
                    cells.append("")
                    continue
                if isinstance(v, (datetime.datetime, datetime.date)):
                    dates.append(v.strftime("%Y-%m-%d"))
                    cells.append(v.strftime("%Y-%m-%d"))
                elif isinstance(v, bool):
                    cells.append(str(v))
                elif isinstance(v, (int, float)):
                    h = header[c - 1] if c - 1 < len(header) else ""
                    nums.append([c - 1, h, v])
                    cells.append(str(int(v)) if float(v).is_integer() else str(v))
                else:
                    cells.append(txt(v))
            if any(cells):
                rows.append({"sheet": ws.title, "r": r, "cells": cells, "nums": nums, "dates": dates,
                             "header": header if header else []})
                if len(rows) >= limit:
                    return rows
    return rows


def _hkey(h):
    """머리글 첫 단어 ('거래처명\n(100자리이하)' -> '거래처명')"""
    return re.split(r"[\s(]", str(h or "").strip())[0]


def export_payform(tpl_bytes, rows):
    """사용자가 올렸던 거래처입력 폼(양식)을 그대로 두고 데이터 행만 새로 채워 xlsx 바이트로 돌려줍니다.
    rows: [{'거래처명':..., '계좌번호':..., '공급가액': 숫자, ...}] (키는 머리글 첫 단어)"""
    import io
    wb = openpyxl.load_workbook(io.BytesIO(tpl_bytes))
    ws = None
    for w in wb.worksheets:
        heads = [_hkey(w.cell(1, c).value) for c in range(1, min(w.max_column, 40) + 1)]
        if "거래처명" in heads and "공급가액" in heads:
            ws = w
            break
    if ws is None:
        raise ValueError("양식에서 '거래처명'·'공급가액' 머리글을 찾지 못했습니다.")
    cols = {_hkey(ws.cell(1, c).value): c for c in range(1, min(ws.max_column, 40) + 1) if ws.cell(1, c).value}
    styles = {c: copy.copy(ws.cell(2, c)._style) for c in cols.values()}
    height = ws.row_dimensions[2].height
    if ws.max_row >= 2:
        ws.delete_rows(2, ws.max_row)
    for i, row in enumerate(rows):
        r = 2 + i
        for key, c in cols.items():
            cell = ws.cell(r, c)
            if c in styles:
                cell._style = copy.copy(styles[c])
            v = row.get(key)
            if v is not None and v != "":
                cell.value = v
        if height:
            ws.row_dimensions[r].height = height
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def inspect_workbook(path, year=2026):
    """엑셀의 탭마다 어떤 자료로 읽을 수 있는지 알아봅니다 (공공요금·일상경비·통계목별 조회)."""
    wb = openpyxl.load_workbook(path)
    sheets = []
    for ws in wb.worksheets:
        kinds = []
        try:
            if find_blocks(ws):
                kinds.append("util")
        except Exception:  # noqa
            pass
        a1 = ws["A1"].value
        if ws.title == "사무관리비" or (isinstance(a1, str) and "집행현황" in a1):
            kinds.append("daily")
        try:
            heads = [str(ws.cell(r, c).value or "").strip() for r in (1, 2, 3) for c in range(1, min(ws.max_column, 60) + 1)]
            if "집행누계액" in heads and "세부사업" in heads:
                kinds.append("ledger")
        except Exception:  # noqa
            pass
        sheets.append({"name": ws.title, "kinds": kinds})
    names = [x["name"] for x in sheets]
    def has(n, k):
        return any(x["name"] == n and k in x["kinds"] for x in sheets)
    def first(k):
        return next((x["name"] for x in sheets if k in x["kinds"]), "")
    ys = str(year)
    util = ys if has(ys, "util") else first("util")
    prev = str(year - 1) if str(year - 1) in names and has(str(year - 1), "util") and str(year - 1) != util else ""
    return {"sheets": sheets, "default": {"util": util, "prev": prev, "daily": first("daily"), "ledger": first("ledger")}}
