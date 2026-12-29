# -*- coding: utf-8 -*-
"""공문서 글 모양 규칙 — 항목 이름 맞춤, 날짜·요일, 개요 입력 해석."""
import datetime
import re

WEEKDAYS = "월화수목금토일"
BULLETS = "◦○ㅇ∘•ㆍ·"
HEAD_MARKS = "□■▣◆▶"
SUB_MARKS = "▸►▹‣"          # 둘째 단계 글머리
DASH_MARKS = "-－–ㅡ"        # 셋째 단계 글머리


def weekday_ko(d):
    return WEEKDAYS[d.weekday()]


def fmt_date_long(d):
    """2026. 11. 9.(월)"""
    return "%d. %d. %d.(%s)" % (d.year, d.month, d.day, weekday_ko(d))


def fmt_date_short(d):
    """11. 9.(월)"""
    return "%d. %d.(%s)" % (d.month, d.day, weekday_ko(d))


def fmt_date_dot(d):
    """2026. 11. 9."""
    return "%d. %d. %d." % (d.year, d.month, d.day)


def fmt_range_short(a, b):
    """26. 11. 9. ~ 11. 15. (해가 바뀌면 끝에도 연도: 26. 12. 28. ~ 27. 1. 3.)"""
    end = "%d. %d." % (b.month, b.day)
    if b.year != a.year:
        end = "%02d. %s" % (b.year % 100, end)
    return "%02d. %d. %d. ~ %s" % (a.year % 100, a.month, a.day, end)


def week_monday(d):
    return d - datetime.timedelta(days=d.weekday())


def near_date(month, day, base=None):
    """연도 없이 적은 날짜 → 기준일(없으면 오늘)에 가장 가까운 해의 날짜.
    12월 마지막 주 업무계획의 '1. 1.' 은 다음 해, 1월 첫 주의 '12. 30.' 은 지난해. base 가 연도(정수)면 그 해로 읽는다."""
    if isinstance(base, int):
        return datetime.date(base, month, day)
    base = base or datetime.date.today()
    best = None
    for y in (base.year, base.year + 1, base.year - 1):
        try:
            d = datetime.date(y, month, day)
        except ValueError:                              # 2. 29. 처럼 그 해에 없는 날
            continue
        if best is None or abs((d - base).days) < abs((best - base).days):
            best = d
    if best is None:
        raise ValueError("없는 날짜예요: %d. %d." % (month, day))
    return best


def _year(text):
    """'2026' · '26' · "'26" → 2026"""
    y = int(re.sub(r"\D", "", text))
    return y if y >= 1000 else 2000 + y


_WD = r"(?:\(\s*[월화수목금토일](?:요일)?\s*\))?"
_DATE_INPUT = re.compile(r"(?:((?:19|20)\d{2}|['’‘]?\s?\d{2})(?:\s*년\s*|[-./\s]+))?(\d{1,2})(?:\s*월\s*|[-./\s]+)(\d{1,2})\s*일?\s*\.?\s*" + _WD)


def parse_date(s, today=None):
    """'2026-11-09', '2026. 11. 9.(월)', "'26. 11. 9.", '2026년 11월 9일', '20261109', '261109', '11.9', '11월 9일' 같은 입력을 날짜로.
    연도를 안 적으면 today(없으면 오늘)에 가까운 해."""
    s = (s or "").strip()
    m = re.fullmatch(r"((?:19|20)\d{2}|\d{2})(\d{2})(\d{2})", s) or _DATE_INPUT.fullmatch(s)
    if not m:
        raise ValueError("날짜를 읽을 수 없어요: %r" % s)
    if m[1]:
        return datetime.date(_year(m[1]), int(m[2]), int(m[3]))
    return near_date(int(m[2]), int(m[3]), today)


# 글 속의 날짜·시각 찾기 -------------------------------------------------
# 날짜: 2026. 11. 9.(월) · '26. 11. 9. · 11/9(월) · 11월 9일. 두 자리 연도는 13 이상이거나 ' 가 붙은 것만(11. 7. 10:00 의 11 은 달이다)
DATE_RE = re.compile(
    r"(?<![\d:])(?:(?P<y>(?:19|20)\d{2}|['’‘]\s?\d{2}|1[3-9]|[2-9]\d)\s*[.\-/년]\s*)?"
    r"(?P<m>1[0-2]|0?[1-9])\s*[.\-/월]\s*(?P<d>3[01]|[12]\d|0?[1-9])(?!\d)(?!\s*[:：]\s*\d)(?!시(?:$|[^가-힣]|부터|까지))"
    r"\s*일?\.?\s*(?:[(\[]\s*(?P<w>[월화수목금토일])(?:요일)?\s*[)\]]|[월화수목금토일](?:요일)?(?![가-힣]))?")
# 끝 날짜에 일만 적은 기간의 뒷부분: '11. 7. ~ 8.(일)' 의 '8.(일)'
_DAY_ONLY = re.compile(r"(?P<d>3[01]|[12]\d|0?[1-9])(?!\d)(?!\s*[:：시])\s*일?\.?\s*" + _WD)
# 시각: 14:00 · 14시 · 14시 30분 · 오후 2시 반 ('14시간'·'3:1'·'1:100' 은 시각이 아니다)
TIME_RE = re.compile(
    r"(?:(?P<ap>오전|오후|낮|밤|저녁|새벽|아침)\s*)?(?<![\d:：])(?P<h>2[0-4]|[01]?\d)\s*"
    r"(?:[:：]\s*(?P<m>[0-5]\d)(?!\d)|시\s*(?P<m2>[0-5]?\d)\s*분|시\s*(?P<half>반)(?![가-힣])|시(?=$|[^가-힣]|부터|까지|에|경|쯤|정각|이후|이전))")
# 앞 시각의 '시' 를 줄여 쓴 꼴: '10~12시', '오후 2-4시'
_HOUR_RANGE = re.compile(r"(?:(?P<ap>오전|오후|낮|밤|저녁|새벽|아침)\s*)?(?<![\d:：.])(?P<h>2[0-4]|[01]?\d)(?=\s*[~∼～〜\-–—]\s*(?:오전|오후|낮|밤|저녁)?\s*(?:2[0-4]|[01]?\d)\s*시(?!간))")
_RANGE = r"\s*(?:부터\s*)?[~∼～〜\-–—]\s*"
_RANGE_RE = re.compile(r"\s*(?:부터\s*(?:[~∼～〜\-–—]\s*)?|[~∼～〜\-–—]\s*)")
_TIME_SEP = re.compile(r"[^\d~∼～〜/*]{0,12}[~∼～〜][^\d/*]{0,8}?(?=오전|오후|낮|밤|저녁|새벽|아침|\d)|" + _RANGE + r"|\s*부터\s*")
_UNTIL = re.compile(r"\s*까지")


def _hm(m, first=None):
    """시각 표현 하나 → 'HH:MM'. 오후 2시~4시 처럼 뒤에 오전·오후가 없으면 앞 시각(first)의 것을 따른다."""
    g = m.groupdict()
    h = int(g["h"])
    mi = int(g.get("m") or g.get("m2") or (30 if g.get("half") else 0))
    ap = g["ap"] or (first["ap"] if first is not None else None)
    if ap in ("오후", "저녁") and h < 12 or ap == "밤" and 5 <= h < 12 or ap == "낮" and h <= 5:
        h += 12
    elif first is not None and ap and not g["ap"] and h < int(first["h"]):       # 오전 11시 ~ 1시 → 13시
        h += 12
    return "%02d:%02d" % (h, mi)


def _until(s, pos):
    m = _UNTIL.match(s, pos)
    return m.end() if m else pos


def _times_at(s, pos, near=False):
    """s 의 pos 부터 시각(~ 시각)을 읽는다 → (시작, 끝, 처음 위치, 다음 위치) / 없으면 None. near=True 면 바로 이어진 것만."""
    if near:
        lead = re.compile(r"[\s,]*").match(s, pos).end()
        m = TIME_RE.match(s, lead) or _HOUR_RANGE.match(s, lead)
    else:
        found = [x for x in (TIME_RE.search(s, pos), _HOUR_RANGE.search(s, pos)) if x]
        m = min(found, key=lambda x: x.start()) if found else None
    if not m:
        return None
    sep = _TIME_SEP.match(s, m.end())
    m2 = TIME_RE.match(s, sep.end()) if sep else None
    if m2:
        return _hm(m), _hm(m2, m), m.start(), _until(s, m2.end())
    return _hm(m), "", m.start(), m.end()


def read_times(text):
    """글에서 시작·끝 시각 → ('14:00', '16:00'). 없으면 ('', '')"""
    t = _times_at(text or "", 0)
    return (t[0], t[1]) if t else ("", "")


def norm_times(start, end=""):
    """시각 칸에 적은 글을 'HH:MM' 으로 고른다('오후 2시~4시' → 14:00, 16:00). 시각 말고 다른 글이 있으면 적은 그대로."""
    start, end = (start or "").strip(), (end or "").strip()
    both = start + (" ~ " + end if end else "")
    t = _times_at(both, 0, near=True)
    if t and not both[t[3]:].strip() and (t[1] or not end):
        return t[0], t[1]
    return start, end


def time_key(text):
    """시간순으로 줄 세울 때 쓰는 값: 9:30 → 09:30, 시각이 없으면 맨 뒤"""
    return read_times(text)[0] or "99:99"


def _mkdate(m, base):
    try:
        if m["y"]:
            return datetime.date(_year(m["y"]), int(m["m"]), int(m["d"]))
        return near_date(int(m["m"]), int(m["d"]), base)
    except ValueError:
        return None


_PUNCT = " \t\u3000\u00a0,.·ㆍ~-–"


LIST_DAY_RE = re.compile(r"(?<![\d.])(?P<d>\d{1,2})\s*[.일]?\s*\(\s*[월화수목금토일]\s*\)")                 # '1. 5.(화), 7.(목)' 의 7.(목)


def read_when(value, base=None):
    """일시 글 → {"date", "end_date", "time", "end_time", "split", "place", "note", "rest", "raw"} / 날짜가 없으면 None.

    '2026. 11. 14.(토) ~ 11. 16.(월) 10:00 ~ 18:00 / 예술의전당   *우천 시 순연'
    split: 시각이 시작일·끝일에 따로 붙은 꼴(14일 10:00 ~ 16일 18:00) / place: '/' 뒤 / note: '*' 뒤 주석
    rest: 날짜·시각 말고 남은 글(예정, 우천 시 취소 …) / raw: 날짜가 여럿이라 옮겨 적을 수 없는 글(적은 그대로 보여 준다)
    base: 연도 없는 날짜를 읽을 기준일(또는 연도)"""
    core, star, after = (value or "").partition("*")
    m = DATE_RE.search(core)
    d0 = _mkdate(m, base) if m else None
    if d0 is None:
        return None
    out = {"date": d0, "end_date": None, "time": "", "end_time": "", "split": False, "place": "", "rest": "", "raw": "",
           "note": (star + after).strip()}
    pos = m.end()

    def end_date(at):
        """'~' 뒤의 끝 날짜 → (날짜, 다음 위치)"""
        sep = _RANGE_RE.match(core, at)
        if not sep:
            return None
        dm = DATE_RE.match(core, sep.end())
        if dm:
            d1 = _mkdate(dm, d0.year)
            if d1 is not None and d1 < d0 and not dm["y"]:                       # 12. 30. ~ 1. 3. → 끝은 다음 해
                d1 = _mkdate(dm, d0.year + 1)
            return (d1, _until(core, dm.end())) if d1 is not None and d1 >= d0 else None
        dm = _DAY_ONLY.match(core, sep.end())                                     # 11. 7. ~ 8.(일) → 같은 달
        if dm and int(dm["d"]) >= d0.day:
            try:
                return d0.replace(day=int(dm["d"])), _until(core, dm.end())
            except ValueError:
                return None
        return None

    wd = re.compile(r"\s*\(\s*[월화수목금토일]\s*[~∼～\-,·]\s*[월화수목금토일]\s*\)")          # 11. 7~8.(토~일) 의 (토~일)
    e = end_date(pos)
    if e:
        pos = e[1]
        w = wd.match(core, pos)
        pos = w.end() if w else pos
        t = _times_at(core, pos, near=True)
        if t:
            out["time"], out["end_time"], pos = t[0], t[1], t[3]
    else:
        t = _times_at(core, pos, near=True)
        if t:
            out["time"], out["end_time"], pos = t[0], t[1], t[3]
            e = None if t[1] else end_date(pos)
            if e:
                pos, out["split"] = e[1], True
                t2 = _times_at(core, pos, near=True)
                if t2:
                    out["end_time"], pos = t2[0], _until(core, t2[3])
    if e and e[0] > d0:
        out["end_date"] = e[0]
    left = core[pos:]
    sl = re.search(r"(?<!\d)\s*/\s*|\s*/\s*(?!\d)", left)                        # '1/2층' 의 / 는 나눔표가 아니다
    if sl:
        left, out["place"] = left[:sl.start()], left[sl.end():].strip()
    if not out["time"]:                                                          # 날짜와 시각 사이에 다른 말이 낀 꼴
        t = _times_at(left, 0)
        if t:
            out["time"], out["end_time"] = t[0], t[1]
            left = left[:t[2]] + " " + left[t[3]:]
    pre = core[:m.start()].strip(_PUNCT + ":：()")
    out["rest"] = re.sub(r"\s+", " ", left).strip(_PUNCT) if re.search(r"[가-힣A-Za-z0-9]", left) else ""
    if pre or DATE_RE.search(out["rest"]) or TIME_RE.search(out["rest"]) or LIST_DAY_RE.search(out["rest"]):
        whole = core
        if sl:
            whole = core[:pos + sl.start()]
        out["raw"], out["rest"] = whole.strip(), ""
    return out


def pad_label(label):
    """항목 이름 맞춤. 2글자 '일시' → '일    시', 3글자 '사업명' → '사 업 명', 4글자 이상은 그대로."""
    lab = re.sub(r"\s+", "", label or "")
    if len(lab) == 2:
        return lab[0] + "    " + lab[1]
    if len(lab) == 3:
        return " ".join(lab)
    return lab


_NOT_LABEL = {"사", "재", "주", "유", "합", "사단", "재단", "가칭", "약칭"}            # (사)한국예총, (재)문화재단 은 항목 이름이 아니다


def split_label(body):
    """'일시: 값' → ('일시', '값') / 항목 이름이 아니면 None. '14:00 개회' · '비율 3:1' 처럼 숫자 사이의 쌍점은 이름이 아니다."""
    m = re.match(r"^([^\s:：()][^:：]{0,11}?)(\s*[:：]\s*)(.*)$", body)
    if not m or len(re.sub(r"\s", "", m[1])) > 8:
        return None
    if re.fullmatch(r"(?:19|20)\d{2}", m[1]) and m[2] != ":":                   # '2026 : 10명'
        return m[1], m[3]
    if not re.search(r"[^\W\d_]", m[1]) or m[1][-1].isdigit() and m[3][:1].isdigit():
        return None
    return m[1], m[3]


def split_paren_label(body):
    """'(일시) 값' → ('일시', '값') / '(12:30) 점심' · '(사)한국예총' 은 None"""
    m = re.match(r"^\(([^()]{1,12})\)\s*(.*)$", body)
    if not m or not re.search(r"[^\W\d_]", m[1]) or re.sub(r"\s", "", m[1]) in _NOT_LABEL or TIME_RE.search(m[1]):
        return None
    return m[1], m[2]


def parse_outline(text):
    """입력창의 개요 글을 줄 단위 블록으로 바꾼다.

    □ 제목              → ('h1', '제목')
    ◦ 일시: 2026...     → ('kv', '일시', '2026...')     (◦ 는 생략 가능, '이름: 값' 모양이면 항목)
    ◦ 그냥 글           → ('item1', '그냥 글')
    - 하위 글           → ('item2', '하위 글')
    | 칸 | 칸 |         → ('table', [[칸,...], ...])  (연속한 | 줄이 표 하나)
    빈 줄               → ('blank',)
    """
    blocks = []
    table = []
    for raw in (text or "").splitlines():
        line = raw.rstrip()
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s[1:-1 if s.endswith("|") and len(s) > 1 else None].split("|")]
            if any(cells) and all(re.fullmatch(r":?-{2,}:?|:-:?|-:", c) for c in cells if c):   # 마크다운 구분선은 무시('| | |' 은 빈 칸 줄, '| - | - |' 은 자료)
                continue
            table.append(cells)
            continue
        if table:
            blocks.append(("table", table))
            table = []
        if not s:
            blocks.append(("blank",))
            continue
        if re.fullmatch(r"-{3,}|\[쪽\s*나눔\]", s):
            blocks.append(("pagebreak",))
            continue
        if s[0] in HEAD_MARKS:
            blocks.append(("h1", s[1:].strip()))
            continue
        if s.startswith("#"):
            blocks.append(("h1", s.lstrip("#").strip()))
            continue
        if s[0] == "▪":                                         # ▪ 묶음 제목(◦ 항목들 위의 작은 네모 줄)
            blocks.append(("item0", s[1:].strip()))
            continue
        if s[0] in SUB_MARKS:                                   # ▸ 둘째 단계 ("▸ 일시: 값" 이면 이름 맞춤)
            body = s[1:].strip()
            kv = split_label(body)
            blocks.append(("kv2",) + kv if kv else ("item2", body))
            continue
        if re.match(r"^[-－–ㅡ*](\s+|$)", s) or re.match(r"^[-－–](?=[^\d\s])", s) or (raw[:2].isspace() and re.match(r"^[-－–]\s*", s)):
            blocks.append(("item3", re.sub(r"^[-－–ㅡ*]\s*", "", s)))
            continue
        body = s
        if s[0] in BULLETS:
            body = s[1:].strip()
        kv = split_paren_label(body) or split_label(body)            # (일시) 값 · 일시: 값
        blocks.append(("kv",) + kv if kv else ("item1", body))
    if table:
        blocks.append(("table", table))
    return blocks


# 보고서 본문 기본 틀: 사업개요(사업비·사업내용 …) → 지난 실적 → 향후 계획 → 참고자료
DEFAULT_STARTER = ("□ 사업개요\n◦ 사 업 명: \n◦ 사업기간: \n◦ 사업장소: \n◦ 사 업 비: \n◦ 사업내용: \n\n"
                   "□ 지난 실적\n◦ \n\n□ 향후 계획\n◦ \n\n□ 참고자료\n◦ ")


# ---------------------------------------------------------------- 다른 서식으로 쓴 글 → 개요 글
_H1 = "□■ㅁ▣"
_B1 = "○◦ㅇ❍●∘o"
_B2 = "▸‣·ㆍ▷►▶◆"
_B3 = "-–—"


# '1. 제목' · '1.제목' 은 큰 제목, '11. 4.(수)' · '2026. 11. 4.' · '1.5배' 는 아니다
_NUM_HEAD = re.compile(r"^\d{1,2}\.(?:\s+(?!\d{1,2}\s*\.)|(?=[^\W\d_]|[「『“\"(\[]))")


def normalize_outline(text):
    """이미 다른 서식으로 쓴 글(한글에서 읽어 온 글자)을 □ ◦ ▸ - 개요 글로 바꾼다.
    기호가 있으면 그 단계로, 없으면 들여쓴 줄은 ▸ 아니면 ◦. '1. 제목' 은 □. 탭으로 나뉜 줄은 표 줄(| a | b |)."""
    out = []
    for raw in (text or "").replace("\r", "").split("\n"):
        line = raw.rstrip()
        s = line.strip()
        if not s:
            if out and out[-1] != "":
                out.append("")
            continue
        if "\t" in s and len([c for c in s.split("\t") if c.strip()]) >= 2:
            out.append("| " + " | ".join(c.strip() for c in s.split("\t")) + " |")
            continue
        lead = line[:len(line) - len(line.lstrip())]
        indent = len(lead.replace("\t", "    ").replace("\u3000", "  "))
        c = s[0]
        rest = s[1:].strip()
        if c in _H1:
            out.append("□ " + rest)
        elif c == "▪":
            out.append("▪ " + rest)
        elif c in _B2 and c != "o":
            out.append("▸ " + rest)
        elif c in _B1 and not (c == "o" and rest[:1].isalpha() and not s[1:2].isspace()):
            out.append("◦ " + rest)
        elif c in _B3 and s[1:2] in (" ", "") or (c in _B3 and len(s) > 1):
            out.append("- " + rest)
        elif c == "※":
            out.append("▸ " + s)
        elif _NUM_HEAD.match(s) and indent == 0:
            out.append("□ " + _NUM_HEAD.sub("", s, count=1))
        else:
            out.append(("▸ " if indent >= 4 else "◦ ") + s)
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out)


def split_title(text):
    """글 맨 앞의 기호 없는 짧은 한 줄은 제목으로 떼어 낸다 → (제목, 나머지)"""
    lines = (text or "").replace("\r", "").split("\n")
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not s:
            continue
        if len(s) <= 60 and s[0] not in _H1 + _B1 + _B2 + _B3 + "※|" and not _NUM_HEAD.match(s) and ":" not in s:
            return s, "\n".join(lines[i + 1:])
        break
    return "", text


_RE_EVENT_HEAD = re.compile(r"^(.*?)\s*\(\s*(.*?)\s*/\s*보고\s*:?\s*(.*?)\s*\)\s*/\s*과장\s*(.*?)\s*,\s*계장\s*(.*?)\s*,\s*담당자?\s*(.*)$")
_MAYOR_LABELS = {"보고일시": "date", "담당과장": "head", "담당계장": "lead", "담당부서": "dept", "담당자": "staff"}


def extract_report(text):
    """보고서 양식으로 쓴 글에서 머리 표의 값(제목·부서·계·보고일·과장·계장·담당자)을 읽어 내고 나머지를 본문으로 돌려준다.
    → (값 사전, 본문 글). 머리를 알아보지 못하면 ({}, 원래 글)."""
    lines = (text or "").replace("\r", "").split("\n")
    nz = [i for i, ln in enumerate(lines) if ln.strip()]
    for pos, i in enumerate(nz[:12]):                       # 행사·사업 보고: '부서 (계 / 보고 : 날짜) / 과장 …, 계장 …, 담당자 …'
        m = _RE_EVENT_HEAD.match(lines[i].strip())
        if m:
            vals = {"dept": m[1].strip(), "team": m[2].strip(), "date": m[3].strip(), "head": m[4].strip(), "lead": m[5].strip(), "staff": m[6].strip()}
            if pos > 0:
                vals["title"] = lines[nz[pos - 1]].strip()
            return vals, "\n".join(lines[i + 1:]).lstrip("\n")
    # 시장님 보고: 라벨 줄 다음 줄이 값
    vals, i, last = {}, 0, -1
    while i < min(len(lines), 40):
        key = re.sub(r"\s+", "", lines[i])
        lab = next((k for k in _MAYOR_LABELS if key.startswith(k)), None)
        if lab:
            rest = key[len(lab):]
            if rest:
                vals[_MAYOR_LABELS[lab]] = rest
            else:
                j = i + 1
                while j < len(lines) and not lines[j].strip():
                    j += 1
                nxt = re.sub(r"\s+", "", lines[j]) if j < len(lines) else ""
                if j < len(lines) and not any(nxt.startswith(k) for k in _MAYOR_LABELS):
                    vals[_MAYOR_LABELS[lab]] = lines[j].strip()
                    i = j
            last = i
        i += 1
    if len(vals) >= 3 and last >= 0:
        j = last + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j < len(lines) and len(lines[j].strip()) <= 80 and lines[j].strip()[:1] not in "□■◦○ㅇ▸-":
            vals["title"] = lines[j].strip()
            j += 1
        return vals, "\n".join(lines[j:]).lstrip("\n")
    return {}, text
