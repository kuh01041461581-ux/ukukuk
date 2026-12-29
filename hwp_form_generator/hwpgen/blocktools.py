# -*- coding: utf-8 -*-
"""선택한 글을 다듬는 도구(콤마·금액 한글·줄 정리·번호·글머리·날짜). 글자만 바꾸는 순수 함수라 한글 없이도 시험할 수 있다."""
import datetime
import re
from decimal import Decimal

_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_GROUPED = re.compile(r"(?<![\d,.])\d{1,3}(?:,\d{3})+(?![\d,])")          # 1,234,567 꼴로 바르게 끊어 적은 수
# 콤마를 넣으면 안 되는 네 자리 이상의 수: 날짜 · 전화번호 · 내선 · 제○호 · ○호(방 번호)
_NOT_AMOUNT = re.compile(r"\d{4}\s*[.\-/년]\s*\d{1,2}(?:\s*[.\-/월]\s*\d{1,2})?(?!\d)|\d{2,4}[-)]\s?\d{3,4}-\d{4}|\d{3,4}-\d{4}|0\d{1,2}\s\d{3,4}\s\d{4}|제\s*\d+|\d+\s*(?:호|번지|번길|학년도|년|동(?![가-힣]))"
                         r"|(?<=[가-힣]\s)\d{4}(?=\s*\))|☎\s*\d+|내선\s*\d+")
_COUNTED = re.compile(r"\s*(?:원|명|개|건|만|천|백|억|㎡|㎥|㎞|m|k|K|톤|권|부|곳|회|점|대|석|세대|가구|필지|평|주(?![가-힣])|그루|매|장|쪽|리터|L)")


def comma_add(text):
    keep = [m.span() for m in _NOT_AMOUNT.finditer(text)]

    def fix(m):
        num = m.group(0).rstrip(",")
        head, dot, tail = num.replace(",", "").partition(".")
        if len(head) <= 3 or head[0] == "0" or any(a < m.end() and m.start() < b for a, b in keep):
            return m.group(0)
        if len(head) == 4 and 1900 <= int(head) <= 2100 and not dot and not _COUNTED.match(text, m.start() + len(num)) and text.strip() != num:
            return m.group(0)                                               # 연도로 보이는 수
        return "{:,}".format(int(head)) + dot + tail + m.group(0)[len(num):]
    return _NUM.sub(fix, text)


def comma_del(text):
    return _GROUPED.sub(lambda m: m.group(0).replace(",", ""), text)


_D = "영일이삼사오육칠팔구"
_U = ("", "십", "백", "천")
_B = ("", "만", "억", "조")


def _four(n):
    out = ""
    for i in range(3, -1, -1):
        d = (n // 10 ** i) % 10
        if d:
            out += _D[d] + _U[i]
    return out


def num_to_korean(n):
    """113560 → 일십일만삼천오백육십. 공문서 규정의 금액 적기(금113,560원(금일십일만삼천오백육십원))대로 십·백·천 앞의 '일' 도 적는다"""
    if n == 0:
        return "영"
    parts, i = [], 0
    while n:
        n, r = divmod(n, 10000)
        if r:
            parts.append(_four(r) + _B[i])
        i += 1
    return "".join(reversed(parts))


def _won(text):
    """금액 글 → 원 단위 수(Decimal). '304,441,020' · '3억 5천만' · '1.5억' · '250백만원' · '12,000천원'. 읽지 못하면 None"""
    t = re.sub(r"[\s,]", "", text or "")
    t = re.sub(r"(?:원정?|정)$", "", re.sub(r"^(?:일?금|₩|￦|\\)", "", t))
    if not t:
        return None

    def small(x):
        """만 아래의 수: '5천' '2천3백' '250백' '12000천' '1.5' """
        v, pos = Decimal(0), 0
        for m in re.finditer(r"(\d+(?:\.\d+)?)?(천|백|십)|(\d+(?:\.\d+)?)$", x):
            if m.start() != pos:
                return None
            pos = m.end()
            v += Decimal(m[3]) if m[3] else Decimal(m[1] or 1) * {"천": 1000, "백": 100, "십": 10}[m[2]]
        return v if x and pos == len(x) else None
    total, first = Decimal(0), True
    for unit, mul in (("조", 10 ** 12), ("억", 10 ** 8), ("만", 10 ** 4), ("", 1)):
        if unit and unit not in t or not t:
            continue
        head, t = t.split(unit, 1) if unit else (t, "")
        v = Decimal(1) if first and unit and not head else small(head)          # '억' · '만원' 은 1억·1만
        if v is None:
            return None
        total, first = total + v * mul, False
    return total


# '3억 5천' 은 말로는 3억 5천만 원이다(글자 그대로면 3억 5,000원)
_SPOKEN = re.compile(r"(.*억\s*)((?:\d+\s*천)?\s*(?:\d+\s*백)?)(\s*원?\s*)")


def parse_money(text):
    """금액 글 → 원 단위 정수(원 아래는 버림) / 읽지 못하면 None"""
    m = _SPOKEN.fullmatch(text or "")
    won = _won(m[1] + m[2] + "만" if m and m[2].strip() else text)
    return None if won is None else int(won)


# '원' 이 붙은 금액: 30,000원 · 250백만원 · 1억 2,000만원 · 3.5억원
_WON = re.compile(r"(?<![\d.,])\d[\d,]*(?:\.\d+)?(?:\s*[조억만천백십]+)*(?:\s*\d[\d,]*(?:\.\d+)?\s*[조억만천백십]+)*(?:\s*\d[\d,]*)?\s*원")


def money_korean(text):
    """금액을 한글로: 304,441,020원 → 삼억사백사십사만일천이십원. '원' 이 붙은 수와 숫자만 있는 줄(표의 금액 칸)만 바꾸고 날짜·건수는 그대로 둔다"""
    def fix(m):
        spoken = _SPOKEN.fullmatch(m.group(0))
        won = None if spoken and spoken[2].strip() else _won(m.group(0))          # 두 가지로 읽히는 금액은 그대로 둔다
        return m.group(0) if won is None or won != int(won) or won >= 10 ** 16 else num_to_korean(int(won)) + "원"
    out = []
    for ln in text.split("\n"):
        if re.fullmatch(r"\s*\d[\d,]*\s*", ln):
            n = int(re.sub(r"\D", "", ln))
            out.append(re.sub(r"\d[\d,]*", num_to_korean(n), ln) if n < 10 ** 16 else ln)
        else:
            out.append(_WON.sub(fix, ln))
    return "\n".join(out)


def clean_spaces(text):
    out = []
    for ln in text.split("\n"):
        ln = re.sub(r"[ \t　]{2,}", " ", ln).strip()
        out.append(ln)
    return "\n".join(out)


def join_lines(text):
    """엔터 정리: 빈 줄로 나뉜 문단은 두고, 그 안의 줄바꿈은 없애 한 줄로 잇는다. 글머리·번호로 시작하는 줄은 새 항목이라 그대로 새 줄에 둔다"""
    out = []
    for p in re.split(r"\n\s*\n", text.replace("\r", "")):
        rows = []
        for ln in p.split("\n"):
            if ln.strip():
                if rows and not _BULLET.match(ln):
                    rows[-1] += " " + ln.strip()
                else:
                    rows.append(ln.strip())
        if rows:
            out.append("\n".join(rows))
    return "\n\n".join(out)


def drop_blank_lines(text):
    return "\n".join(ln for ln in text.split("\n") if ln.strip())


def sort_lines(text, reverse=False):
    def key(ln):                                                            # 숫자는 크기대로: 2. 가 → 10. 나
        return [int(x) if i % 2 else x for i, x in enumerate(re.split(r"(\d+)", ln.strip()))]
    return "\n".join(sorted((ln for ln in text.split("\n") if ln.strip()), key=key, reverse=reverse))


_CIRC = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
_GANA = "가나다라마바사아자차카타파하"
# 줄 앞의 글머리·번호. 10.5% · 11. 20. · -5도 · 12:30 · ㅇㅇㅇ 과장 · '네. 알겠습니다' 는 글이지 번호가 아니다
_BULLET = re.compile(r"^\s*(?:([□■▣◆◇▶▷►▸‣◦○●ㅇ•·ㆍ※*★☆✓✔])(?!\1)|[\-–－](?![\d\-–－])|\(\d{1,2}\)|\d{1,2}\)(?!\d)|\d{1,2}\.(?!\d|\s*\d{1,2}\s*\.(?!\d))"
                     r"|[①-⑳❶-❿➀-➓㉠-㉻]|[%s][.)]|\([%s]\))\s*" % (_GANA, _GANA))


def number_lines(text, style="1."):
    lines = [ln for ln in text.split("\n") if ln.strip()]
    out = []
    for i, ln in enumerate(lines):
        body = _BULLET.sub("", ln)
        if style == "①":
            mark = _CIRC[i] if i < len(_CIRC) else "(%d)" % (i + 1)
        elif style == "가.":
            mark = (_GANA[i] if i < len(_GANA) else str(i + 1)) + "."
        else:
            mark = "%d." % (i + 1)
        out.append("%s %s" % (mark, body))
    return "\n".join(out)


def strip_bullets(text):
    return "\n".join(_BULLET.sub("", ln) for ln in text.split("\n"))


_WD = r"(?:\s*\(\s*[월화수목금토일](?:요일)?\s*\)|\s*[월화수목금토일]요일)?"
_DATE = re.compile(r"(?<![\d.])((?:19|20)\d{2}|['’‘]\d{2})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})(?!\d|-\d|\.\d)(?:\s*일)?\.?" + _WD +
                   r"(?:(\s*[~∼～]\s*)(?:((?:19|20)\d{2}|['’‘]\d{2})\s*[.\-/년]\s*)?(\d{1,2})\s*[.\-/월]\s*(\d{1,2})(?!\d|:)(?:\s*일)?\.?" + _WD + ")?")


def date_fmt(text):
    """2026-11-20 / 2026.11.20 / 2026년 11월 20일 / ’26. 11. 20. → 2026. 11. 20.(금). 기간이면 끝 날짜도(~ 11. 22.(일))"""
    def year(y):
        return int(y) if len(y) == 4 else 2000 + int(y[1:])

    def show(d, with_year):
        return ("%d. " % d.year if with_year else "") + "%d. %d.(%s)" % (d.month, d.day, "월화수목금토일"[d.weekday()])

    def fix(m):
        try:
            a = datetime.date(year(m[1]), int(m[2]), int(m[3]))
        except ValueError:
            return m.group(0)
        out = show(a, True)
        if m[4]:
            try:
                out += " ~ " + show(datetime.date(year(m[5]) if m[5] else a.year, int(m[6]), int(m[7])), bool(m[5]))
            except ValueError:
                out += m.group(0)[m.start(4) - m.start():]
        return out
    return _DATE.sub(fix, text)


def add_around(text, before="", after=""):
    return "\n".join((before + ln + after) if ln.strip() else ln for ln in text.split("\n"))


def replace_all(text, old, new):
    return text.replace(old, new) if old else text


# (이름, 설명, 함수) — 화면 단추 순서
TOOLS = (
    ("콤마 넣기", "숫자에 천 단위 콤마를 넣어요 (날짜·전화번호는 그대로)", comma_add),
    ("콤마 빼기", "숫자의 콤마를 없애요", comma_del),
    ("금액 한글", "30,000원 같은 금액을 한글(삼만원)로 바꿔요", money_korean),
    ("날짜 맞추기", "날짜를 2026. 11. 20.(금) 꼴로 맞춰요", date_fmt),
    ("엔터 정리", "문단 안의 줄바꿈을 없애 한 줄로 이어요 (글머리 줄은 그대로)", join_lines),
    ("빈 줄 삭제", "빈 줄을 모두 없애요", drop_blank_lines),
    ("공백 정리", "겹친 띄어쓰기·앞뒤 공백을 정리해요", clean_spaces),
    ("글머리 삭제", "줄 앞 기호·번호를 지워요", strip_bullets),
    ("번호 1. 2.", "줄마다 번호를 붙여요", lambda t: number_lines(t, "1.")),
    ("번호 ① ②", "줄마다 원 번호를 붙여요", lambda t: number_lines(t, "①")),
    ("번호 가. 나.", "줄마다 가나다 번호를 붙여요", lambda t: number_lines(t, "가.")),
    ("가나다순", "줄을 가나다순으로 늘어놓아요", lambda t: sort_lines(t, False)),
    ("역순 정렬", "줄을 거꾸로 늘어놓아요", lambda t: sort_lines(t, True)),
)
