# -*- coding: utf-8 -*-
"""보도자료 초안: 대략 적은 글(제목·일시·장소·내용 …)을 보도자료에서 흔히 쓰는 문단 구성으로 정리한다.
 - 규칙 기반이라 적은 사실만 재배치한다(없는 사실·인용문은 만들어 내지 않음). 문장은 한글에서 다듬어 쓰도록 초안으로 넣는다."""
import re

from . import textfmt as T

ORG = "익산시"                # 보도자료의 주어(내 정보의 '국 이름'이 아니라 시 이름으로 쓴다)

_KEYS = {"일시": "when", "일자": "when", "날짜": "when", "기간": "when", "일정": "when", "행사일": "when", "개최일": "when", "시간": "time", "시각": "time",
         "장소": "place", "위치": "place", "주최": "host", "주관": "run", "주최주관": "hostrun", "주관주최": "runhost",
         "대상": "target", "대상자": "target", "내용": "content", "주요내용": "content", "사업내용": "content", "행사내용": "content",
         "문의": "contact", "문의처": "contact", "담당": "contact", "담당부서": "contact", "예산": "budget", "사업비": "budget", "소요예산": "budget",
         "목적": "purpose", "취지": "purpose", "배경": "purpose", "추진배경": "purpose", "기대효과": "effect", "효과": "effect",
         "신청": "apply", "접수": "apply", "신청방법": "apply", "접수방법": "apply", "참가신청": "apply", "참여신청": "apply", "방법": "apply",
         "신청기간": "apply", "접수기간": "apply", "모집기간": "apply",
         "제목": "title", "명칭": "title", "행사명": "title", "사업명": "title", "공연명": "title", "대회명": "title", "축제명": "title", "전시명": "title",
         "교육명": "title", "강좌명": "title", "프로그램명": "title"}
# 보고서 글을 골라 보도자료로 바꿀 때의 묶음 제목: 그 아래 줄이 어디에 들어갈지('' 는 그냥 넘긴다)
_SECTIONS = {"개요": "", "사업개요": "", "행사개요": "", "추진개요": "", "교육개요": "", "주요내용": "content", "사업내용": "content", "행사내용": "content",
             "세부내용": "content", "추진계획": "content", "향후계획": "content", "추진배경": "purpose", "추진목적": "purpose", "사업목적": "purpose",
             "목적": "purpose", "취지": "purpose", "배경": "purpose", "기대효과": "effect"}
_EVENT = ("행사", "축제", "대회", "공연", "회의", "포럼", "설명회", "박람회", "전시", "세미나", "발표회", "기념식", "개막", "페스티벌", "교육", "음악회", "콘서트", "문화제", "투어", "탐방", "워크숍", "강연", "강좌", "체험", "시상식", "개최", "한마당")


_DIGIT_END = {"0": "ㅇ", "1": "ㄹ", "2": "", "3": "ㅁ", "4": "", "5": "", "6": "ㄱ", "7": "ㄹ", "8": "ㄹ", "9": ""}      # 영 일 이 삼 …
_LETTER_END = {"L": "ㄹ", "M": "ㅁ", "N": "ㄴ", "R": "ㄹ"}


def _final(word):
    """읽을 때의 끝소리 받침: 없으면 '', ㄹ 이면 'ㄹ', 그 밖에는 아무 글자. '문화유산과(859-5708)' 은 괄호 앞 글자로 본다"""
    w = re.sub(r"\s*\([^()]*\)\s*$", "", word.strip()) or word
    for ch in reversed(w):
        if "가" <= ch <= "힣":
            k = (ord(ch) - 0xAC00) % 28
            return "" if k == 0 else "ㄹ" if k == 8 else "ㄱ"
        if ch.isalnum():
            return _DIGIT_END.get(ch, _LETTER_END.get(ch, ""))
    return ""


def _josa(word, a, b):
    """받침 있으면 a, 없으면 b (을/를 등). '으로/로' 는 ㄹ 받침도 '로'(이메일로)"""
    f = _final(word)
    return a if f and not (a == "으로" and f == "ㄹ") else b


def _add(word, a, b):
    return word + _josa(word, a, b)


def _ida(word, end="다"):
    """'시청' → 시청이다, '경찰서' → 경찰서다 / end='며' → 시청이며, 경찰서이며"""
    return word + (("이" if _final(word) or end != "다" else "") + end)


def _label(line, titled):
    """'장소: 시청' · '일시 및 장소 : …' · '일시 2026. 11. 21.' → (항목, 값) / 아니면 None. titled: 제목이 이미 나왔는지"""
    m = re.match(r"^([^:：]{1,12}?)\s*[:：]\s*(.+)$", line)
    if m:
        name = re.sub(r"[\s·ㆍ/,()]|및", "", m[1])
        key = _KEYS.get(name)
        if key is None and "장소" in name and re.search(r"일시|일자|기간|시간", name):
            key = "whenplace"
        elif key is None and len(name) <= 6:
            key = next((k for w, k in (("기간", "when"), ("일시", "when"), ("장소", "place"), ("대상", "target"), ("방법", "apply"), ("내용", "content"))
                        if name.endswith(w)), None)
        return (key, m[2].strip()) if key else None
    m = re.match(r"^([가-힣]{2,3})\s+(.+)$", line)                                    # 쌍점 없이 띄어 쓴 꼴 — 제목·문장의 첫 낱말과 헷갈리지 않는 것만
    key = _KEYS.get(m[1]) if m else None
    if key is None:
        return None
    v = m[2].strip()
    ok = {"when": T.DATE_RE.match(v) or T.TIME_RE.match(v), "time": T.TIME_RE.match(v), "title": True,
          "contact": titled and re.search(r"\d|(?:과|팀|계|부|소|센터|재단)$", v), "budget": titled and re.match(r"\D{0,4}\d", v)}.get(
              key, titled and key in ("place", "host", "run", "target") and len(v) <= 30 and not re.search(r"다\.?$", v))
    return (key, v) if ok else None


def _more(old, new):
    return "%s, %s" % (old, new) if old and new else old or new


_SENTENCE = re.compile(r"(?P<place>[가-힣A-Za-z0-9()·]+(?:\s[가-힣A-Za-z0-9()·]+){0,2}?)에서\s*(?:열리는|여는|개최하는|개최되는|진행하는|진행되는|운영하는|열릴|있을|하는)\s+"
                       r"(?P<title>[^.,\n]{2,40}?)(?=\s*(?:보도\s*자료|[.,\n]|$))")
_REQUEST = re.compile(r"\s*(?:에\s*대한|관련|관한)?\s*보도\s*자료(?:\s*(?:초안|작성|써|만들|부탁|요청)[^.\n]*)?")


def _from_request(text):
    """'11월 20일 오후 2시 체육관에서 열리는 푸드 페스티벌 보도자료. 시민 누구나 참여, …' 처럼 부탁하듯 적은 글 → 항목으로 나눈 줄"""
    text = _REQUEST.sub("", text)
    first = text.strip().split("\n")[0]
    m = _SENTENCE.search(first)
    if not m or _label(first, False):
        return text
    d = T.DATE_RE.search(first)
    place = m["place"]
    out = ["제목: " + m["title"]]
    if d and d.start() < m.end("place"):
        w = first[d.start():m.end("place")]
        t = T.TIME_RE.search(w)
        cut = max(d.end() - d.start(), t.end() if t else 0)
        out.append("일시: " + w[:cut])
        place = w[cut:]
    out.append("장소: " + re.sub(r"^[\s,에]+", "", place))
    for x in re.split(r"[.\n]", text[text.index(first) + m.end():]):
        x = x.strip(" ,")
        if x:
            out.append("대상: " + re.sub(r"\s*(?:참여|참가|입장|관람)(?:\s*(?:가능|환영))?$", "", x) if "누구나" in x else x)
    return "\n".join(out)


def parse_rough(text):
    d = {"title": "", "when": "", "place": "", "host": "", "run": "", "target": "", "contact": "", "budget": "", "purpose": "", "effect": "",
         "apply": "", "content": []}
    section, times = "content", ""

    def put(key, val):
        if key == "content":
            d["content"].append(val)
        elif key in ("purpose", "effect"):
            d[key] = (d[key].rstrip(".") + (". " if d[key].rstrip(".").endswith("다") else ", ") if d[key] else "") + val
        else:
            d[key] = _more(d[key], val)
    lines = [x.strip() for x in _from_request((text or "").replace("\r", "")).split("\n") if x.strip()]
    for i, s in enumerate(lines):
        body = re.sub(r"^(?:[\s○◦ㅇ▸‣►\-·ㆍ•□■▣◆▶※]+(?![○ㅇ])|\(?\d{1,2}[.)]\s+(?!\d{1,2}\.)|[①-⑳❶-❿]\s*)", "", s)
        if not body:
            continue
        lab = _label(body, bool(d["title"]))
        name = re.sub(r"\s", "", body)
        if lab is None and (name in _SECTIONS or s[0] in "□■▣◆▶" and d["title"] and i + 1 < len(lines) and lines[i + 1][0] in "◦○ㅇ▸‣►-·ㆍ•"):
            section = _SECTIONS.get(name) or "content"                                # 아래에 글머리 줄이 딸린 □ 줄은 묶음 제목
            continue
        if lab is None:
            if not d["title"] and not re.match(r"^[○◦ㅇ▸‣►\-·ㆍ•]", s) and len(body) <= 60 and not T.DATE_RE.match(body):
                d["title"] = body
            elif not d["when"] and T.DATE_RE.match(body) and not re.search(r"다\.?$", body):          # 이름 없이 적은 '2026. 11. 21.(토) 14:00 시청'
                d["when"] = body
            else:
                put(section, body)
            continue
        key, val = lab
        if key == "title":
            if d["title"]:
                d["content"].insert(0, d["title"])
            d["title"] = val
        elif key == "time":
            times = _more(times, val)
        elif key in ("when", "whenplace"):
            if not d["when"]:
                d["when"] = val
            elif T.DATE_RE.search(d["when"]) and not T.DATE_RE.search(val):
                times = _more(times, val)
            else:                                                                    # 둘째 일정(접수 기간 등)은 버리지 않고 내용으로 남긴다
                d["content"].append(body)
        elif key in ("hostrun", "runhost"):
            two = [x.strip() for x in re.split(r"\s*/\s*", val, maxsplit=1)]
            a, b = (two + two)[:2]
            put("host", a if key == "hostrun" else b)
            put("run", b if key == "hostrun" else a)
        else:
            put(key, val)
    if times and not T.read_times(d["when"])[0]:
        day, slash, place = d["when"].partition(" / ")
        d["when"] = (day + " " + times).strip() + slash + place
    return d


def _clock(hm, before=""):
    """'14:00' → 오후 2시 / before: 앞 시각 — 같은 오전·오후면 뒤에는 적지 않는다(오후 2시부터 4시까지)"""
    h, mi = int(hm[:2]), int(hm[3:])

    def half(x):
        return "낮" if x == 12 else "오전" if x < 12 else "밤" if x == 24 else "오후"
    ap = "" if before and half(int(before[:2])) == half(h) else half(h) + " "
    return ap + "%d시" % (h if h <= 12 else h - 12) + (" %d분" % mi if mi else "")


def _day(d, base=None):
    """11월 20일(금) / base 와 같은 달이면 '22일(일)', 해가 바뀌면 연도까지"""
    out = "%d일(%s)" % (d.day, T.weekday_ko(d))
    if base is None or (d.year, d.month) != (base.year, base.month):
        out = "%d월 " % d.month + out
    if base is not None and d.year != base.year:
        out = "%d년 " % d.year + out
    return out


def read_period(text):
    """일시 글 → (문장에 넣을 글, 부제에 넣을 짧은 글, 장소, 덧붙인 말, 기간인지). 날짜를 읽지 못하면 적은 그대로"""
    text = re.sub(r"\s+", " ", text or "").strip()
    w = T.read_when(text)
    m = re.fullmatch(r"(\d{4})\s*[.년]\s*(\d{1,2})\s*[.월]?\s*[~∼～]\s*(?:(\d{4})\s*[.년]\s*)?(\d{1,2})\s*[.월]?", text)
    if m:                                                                            # 달만 적은 기간: 2026. 1. ~ 12.
        end = ("%s년 " % m[3] if m[3] and m[3] != m[1] else "") + "%d월" % int(m[4])
        return "%s년 %d월부터 %s까지" % (m[1], int(m[2]), end), "%s년 %d월~%s" % (m[1], int(m[2]), end), "", "", True
    if w is None or w["raw"]:
        text = text.rstrip(". ")
        return text, text, "", "", bool(re.search(r"[~∼～]|기간|까지|동안|중$", text))
    a, b = w["date"], w["end_date"]
    t0, t1 = w["time"], w["end_time"]
    if w["split"]:
        full = "%s%s부터 %s%s까지" % (_day(a), " " + _clock(t0) if t0 else "", _day(b, a) if b else "", (" " if b else "") + _clock(t1) if t1 else "")
        short = "%s%s~%s%s" % (_day(a), " " + _clock(t0) if t0 else "", _day(b, a) if b else "", (" " if b else "") + _clock(t1) if t1 else "")
    else:
        full, short = _day(a), _day(a)
        if b:
            full, short = "%s부터 %s까지" % (full, _day(b, a)), "%s~%s" % (short, _day(b, a))
        if t0 and t1:
            full += "%s %s부터 %s까지" % (" 매일" if b else "", _clock(t0), _clock(t1, t0))
            short += " %s~%s" % (_clock(t0), _clock(t1, t0))
        elif t0:
            full, short = full + " " + _clock(t0), short + " " + _clock(t0)
    note = _more(re.sub(r"^\((.*)\)$", r"\1", w["rest"]), w["note"].lstrip("* "))
    if re.fullmatch(r"예정|\(?예정\)?|개최|예정일", note):
        note = ""
    return full, short, w["place"], note, b is not None


ORD = ("첫째", "둘째", "셋째", "넷째", "다섯째")

_TYPES = (
    ("open", ("개관", "개장", "준공", "개원", "오픈", "개소", "준공식")),
    ("recruit", ("모집", "공모", "접수", "신청")),
    ("support", ("지원", "보조", "장려", "바우처", "지급", "감면")),
    ("meeting", ("회의", "간담회", "설명회", "포럼", "토론", "세미나", "보고회", "협약")),
    ("edu", ("교육", "강좌", "강연", "워크숍", "체험", "학교", "아카데미", "프로그램", "캠프")),
    ("event", _EVENT),
)

_PHR = {          # 유형별 문구: (동사, 취지 문장, 기대 문장, 인용문 앞부분, 인용문 끝부분)
    "event": ("개최한다고 밝혔다", "시민들에게 다채로운 볼거리와 즐길 거리를 제공하고 지역에 활력을 불어넣기 위해 마련됐다",
              "시민들이 함께 즐기며 지역의 매력을 새롭게 느끼는 계기가 될 것으로 기대하고 있다",
              "많은 시민이 찾아 즐겁고 뜻깊은 시간을 보내시길 바란다", "시민 여러분의 많은 관심과 참여를 당부드린다"),
    "recruit": ("실시한다고 밝혔다", "더 많은 시민에게 참여 기회를 넓히고 시민이 체감할 수 있는 성과를 거두기 위해 마련됐다",
                "더 많은 시민이 혜택을 누릴 수 있는 기회가 될 것으로 기대하고 있다",
                "관심 있는 시민들이 놓치지 않고 신청하시길 바란다", "빠짐없이 안내해 참여 기회를 넓혀 가겠다"),
    "support": ("추진한다고 밝혔다", "시민의 부담을 덜고 실질적인 도움이 닿도록 하기 위해 추진된다",
                "지원이 필요한 시민들에게 실질적인 도움이 될 것으로 기대하고 있다",
                "꼭 필요한 분들께 도움이 닿도록 세심하게 살피겠다", "지원 대상이 한 분도 빠지지 않도록 꼼꼼히 안내하겠다"),
    "meeting": ("개최한다고 밝혔다", "현안을 공유하고 다양한 의견을 듣고 정책에 반영하기 위해 마련됐다",
                "충분한 의견 수렴을 바탕으로 정책의 완성도를 높일 것으로 기대하고 있다",
                "현장의 목소리를 정책에 담아내겠다", "논의된 의견은 꼼꼼히 살펴 반영하겠다"),
    "edu": ("운영한다고 밝혔다", "시민들이 일상에서 배움과 체험의 즐거움을 누릴 수 있도록 하기 위해 마련됐다",
            "참여자들이 새로운 지식과 경험을 쌓는 기회가 될 것으로 기대하고 있다",
            "시민들이 배우고 체험하는 즐거움을 느끼시길 바란다", "다양한 분야의 프로그램을 꾸준히 확대해 가겠다"),
    "open": ("개관한다고 밝혔다", "시민의 생활 편의를 높이고 지역 균형 발전에 이바지하기 위해 추진됐다",
             "시민들의 일상에 편리함과 즐거움을 더하는 공간이 될 것으로 기대하고 있다",
             "시민들께서 편하게 이용하시는 공간이 되길 바란다", "이용에 불편이 없도록 운영에 만전을 기하겠다"),
    "etc": ("추진한다고 밝혔다", "시민이 체감할 수 있는 변화를 만들기 위해 추진된다",
            "시민의 삶의 질을 높이는 데 도움이 될 것으로 기대하고 있다",
            "시민이 체감할 수 있는 성과로 이어지도록 최선을 다하겠다", "앞으로도 시민의 목소리에 귀 기울이겠다"),
}


def _kind(title, rest=""):
    for src in (title, rest):                    # 제목에서 먼저 찾고, 없으면 내용에서 찾는다
        for k, words in _TYPES:
            if any(w in src for w in words):
                return k
    return "etc"


def _list(items):
    items = [re.sub(r"\s+등$", "", i.rstrip(". ").strip()) for i in items if i.strip()]
    return " ".join("△%s" % i for i in items)


def _short_org(org):
    """둘째 문단부터 쓰는 줄임 주어: 익산시 → 시는, ○○재단 → ○○재단은"""
    m = re.fullmatch(r"[가-힣]{2,}(시|군|구|도)", org)
    return _add(m[1] if m else org, "은", "는")


def _apply_sentence(ap):
    """신청 방법·기간 → 문장(끝의 마침표 없이)"""
    if not ap:
        return ""
    if ap.endswith("다"):
        return ap
    parts, period = [], ""
    for x in re.split(r",\s*(?=\D)", ap):
        w = T.read_when(x)
        if w and not w["raw"] and not period and not w["rest"]:
            period = read_period(x)[0]
        elif x.strip():
            parts.append(x.strip())
    how = ", ".join(parts)
    head = "신청은 %s%s" % (period, " " if period and how else "")
    if not how:
        return "신청 기간은 %s" % _ida(period)
    if re.search(r"(?:에서|으로|로)$", how):
        return head + how + " 하면 된다"
    if re.search(r"(?:방문|전화|우편|이메일|메일|팩스|현장)(?:\s*(?:접수|신청))?$", how):
        return head + _add(how, "으로", "로") + " 하면 된다"
    if re.search(r"(?:누리집|홈페이지|사이트|앱|포털|시스템|온라인)(?:\s*\([^()]*\))?$", how):
        return head + how + "에서 할 수 있다"
    return ("신청 기간은 %s, " % _ida(period, "며") if period else "") + "신청 방법은 %s" % _ida(how)


def _purpose_sentence(topic, pu):
    pu = pu.rstrip(". ")
    if pu.endswith("다"):
        return "%s %s." % (topic, pu)
    if re.search(r"위(?:해|하여|해서)$", pu):
        return "%s %s 마련됐다." % (topic, pu)
    pu = re.sub(r"(?:을|를)?\s*위(?:함|한 것임?)$", "", pu)
    if pu.endswith("기"):
        return "%s %s 위해 마련됐다." % (topic, pu)
    return "%s %s 위해 마련됐다." % (topic, _add(pu, "을", "를"))


def draft_full(text, org=ORG, dept="", tel=""):
    """→ {"title","sub1","sub2","paras"}. 보도자료 흐름: 리드문 → 취지 → 일시·장소·주최 → 주요 내용(△ 나열 또는 첫째·둘째) →
    사업비·대상·신청 → 기대효과 → 관계자 인용 → 문의. 입력한 사실은 그대로 쓰고, 취지·기대·인용은 유형에 맞는 일반 문장으로 채운다(꼭 확인·수정)."""
    d = parse_rough(text)
    org = org or ORG
    title = d["title"] or "(제목)"
    kind = _kind(title, " ".join(d["content"]) + " " + d["apply"])
    verb, purpose_s, expect_s, quote_a, quote_b = _PHR[kind]
    noun = "행사" if kind in ("event", "meeting", "edu") else ("모집" if kind == "recruit" else "사업")
    topic = "이번 " + _add(noun, "은", "는")
    when, when_short, place2, note, is_period = read_period(d["when"])
    place = re.sub(r"(?<=[가-힣)])에서$", "", d["place"])
    if not place:
        place = place2
        if not place and note and re.fullmatch(r"[가-힣A-Za-z0-9\s()·]{2,30}", note) and not re.search(r"예정|취소|순연|연기|변경|\d\s*회|간$|매[주월일]", note):
            place, note = note, ""                                                   # '2026. 11. 21. 14:00 시청' — 시각 뒤의 글이 장소
    elif place2:
        note = _more(place2, note)
    note = "(%s)" % note if note else ""
    at = " ".join(x for x in (when, place + "에서" if place else "") if x)
    what = title                                                                    # 문장에서 부르는 이름
    m = re.fullmatch(r"(.+?)\s+(개관|개장|준공|개원|개소|오픈)", title)
    if m and kind == "open":                                                         # ‘○○도서관 개관’을 개관한다 → ‘○○도서관’을 개관한다
        what, verb = m[1], m[2] + "한다고 밝혔다"
    paras = ["%s %s‘%s’%s %s." % (_add(org, "은", "는"), at + " " if at else "", what, _josa(what, "을", "를"), verb)]
    # 취지
    paras.append(_purpose_sentence(topic, d["purpose"]) if d["purpose"] else "%s %s." % (topic, purpose_s))
    # 일시·장소·주최
    host, run = d["host"], d["run"]
    if host and host == run:
        who = "%s 주최·주관한다" % _add(host, "이", "가")
    elif host and run:
        who = "%s 주최하고 %s 주관한다" % (_add(host, "이", "가"), _add(run, "이", "가"))
    else:
        who = "%s 주최한다" % _add(host, "이", "가") if host else "%s 주관한다" % _add(run, "이", "가") if run else ""
    if kind in ("event", "meeting", "edu", "open"):
        if at:
            paras.append("%s %s %s%s." % (topic, at, "열리며, " + who if who else "열린다", note))
        elif who:
            paras.append("%s %s%s." % (topic, who, note))
    else:
        bits = []
        if when:
            name = {"recruit": "접수 ", "support": "지원 "}.get(kind, "추진 ") + "기간" if is_period else "일정"
            bits.append(_add(name, "은", "는") + " " + (_ida(when, "며") + ", 장소는 " + _ida(place) if place else _ida(when)))
        elif place:
            bits.append("장소는 " + _ida(place))
        if bits:
            paras.append(bits[0] + note + ".")
        if who:
            paras.append(who + ".")
    # 주요 내용
    content = [c.rstrip(".") for c in d["content"] if c.strip()]
    if len(content) >= 2 and not any(c.endswith("다") for c in content):
        paras.append(("주요 프로그램은 %s 등으로 구성된다." if noun == "행사" else "주요 내용은 %s 등이다.") % _list(content))
    elif len(content) == 1:
        c = content[0]
        paras.append(c + "." if c.endswith("다") else "주요 %s %s." % ("프로그램은" if noun == "행사" else "내용은", _ida(c)))
    elif content:
        for i, c in enumerate(content[:5]):
            if c.endswith("다"):
                paras.append("%s, %s." % (ORD[i], c))
            else:
                paras.append("%s, %s 마련된다." % (ORD[i], _add(c, "이", "가")))
        if len(content) > 5:
            paras.append("이 밖에 %s 등도 마련된다." % ", ".join(content[5:]))
    if d["budget"]:
        paras.append("사업비는 %s." % _ida(d["budget"].rstrip(".")))
    tg, apply_s = d["target"].rstrip("."), _apply_sentence(d["apply"].rstrip("."))
    if tg:
        if tg.endswith("누구나"):
            who = "%s 참여할 수 %s" % (tg, "있으며, " + apply_s if apply_s else "있다")
        else:
            name = {"support": "지원", "recruit": "모집"}.get(kind, "참여") + " 대상은 "
            who = name + (_ida(tg, "며") + ", " + apply_s if apply_s else _ida(tg))
        paras.append(who + ".")
    elif apply_s:
        paras.append(apply_s + ".")
    # 기대효과
    if d["effect"]:
        ef = d["effect"].rstrip(". ")
        paras.append("%s %s" % (_short_org(org), ef + "." if ef.endswith("다") else "%s 이어질 것으로 기대하고 있다." % _add(ef, "으로", "로")))
    else:
        who = "‘%s’%s" % (what, _josa(what, "을", "를")) if len(what) <= 20 else "이번 " + _add(noun, "을", "를")
        paras.append("%s %s 통해 %s." % (_short_org(org), who, expect_s))
    paras.append("%s 관계자는 “%s”며 “%s”고 말했다." % (org, quote_a, quote_b))
    tail = d["contact"] or (dept + ("(%s)" % tel if tel else "") if dept else tel) or "담당 부서"
    paras.append("한편, 자세한 사항은 %s 문의하면 된다." % _add(tail, "으로", "로"))
    # 부제(소제목)
    sub1 = ""
    if when or place:
        word = {"event": "개최", "meeting": "개최", "edu": "운영", "open": "개관", "recruit": "접수", "support": "시행", "etc": "추진"}[kind]
        sub1 = "– %s %s –" % (" ".join(x for x in (when_short, place) if x), word)
    sub2 = ""
    bits = []
    if tg:
        bits.append(tg)
    if content:
        bits.append(" · ".join(content[:3]) + (" 마련" if kind in ("event", "edu", "meeting") else ""))
    if bits:
        sub2 = "– %s –" % (", ".join(bits))
    return {"title": title, "sub1": sub1, "sub2": sub2, "paras": paras}


def draft(text, org=ORG, dept="", tel=""):
    """→ (제목, 본문 문단 목록)"""
    r = draft_full(text, org, dept, tel)
    return r["title"], r["paras"]
