# -*- coding: utf-8 -*-
"""양식 추가 마법사의 계산 부분(화면과 분리): 샘플 hwpx 를 '쪽 단위 덩어리'로 나누고, 바뀌는 칸 이름을 추천한다."""
import re

from .package import HP
from .report import own_text

_BIG_TABLE = 52000


def _ptext(p):
    return "".join(t.text or "" for t in p.iter(HP + "t")).strip()


def segments(pkg):
    """샘플 본문 문단을 쪽 나눔·쪽만 한 표를 경계로 덩어리로 나눈다 → [{"a","b","label","tables"}] (문단 번호 [a, b))"""
    ps = pkg.section(0).findall(HP + "p")
    cuts = [0]
    for i, p in enumerate(ps):
        big = any(int(t.find(HP + "sz").get("height", "0")) >= _BIG_TABLE for t in p.iter(HP + "tbl") if t.find(HP + "sz") is not None)
        if i > 0 and (p.get("pageBreak") == "1" or big) and i != cuts[-1]:
            cuts.append(i)
    cuts.append(len(ps))
    out = []
    for a, b in zip(cuts, cuts[1:]):
        texts = [x for x in (_ptext(p) for p in ps[a:b]) if x]
        tables = sum(len(list(p.iter(HP + "tbl"))) for p in ps[a:b])
        if not texts and not tables:
            continue
        label = " · ".join(t[:18] for t in texts[:3]) or "(표)"
        out.append({"a": a, "b": b, "label": label[:60], "tables": tables})
    return out


def suggest_label(text):
    """샘플 글자를 보고 입력 칸 이름을 추천(날짜 꼴 → 날짜, 전화 꼴 → 전화, 그 밖에는 비움)"""
    t = (text or "").strip()
    if re.search(r"\d{4}\.\s*\d{1,2}\.\s*\d{1,2}", t):
        return "날짜"
    if re.search(r"\d{2,4}-\d{3,4}-\d{4}", t):
        return "전화"
    return ""


def contiguous(segs, picked):
    """고른 덩어리 번호들이 이어져 있으면 (a, b) 문단 범위, 아니면 None"""
    if not picked:
        return None
    picked = sorted(picked)
    if picked != list(range(picked[0], picked[-1] + 1)):
        return None
    return segs[picked[0]]["a"], segs[picked[-1]]["b"]
