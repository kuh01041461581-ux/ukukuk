# -*- coding: utf-8 -*-
"""보도자료를 AI(Claude)로 쓰기 — 사용자가 프롬프트처럼 적은 글을 보도자료 문체의 초안으로 만들어 준다.
인터넷과 사용자의 API 키가 필요하다(키는 이 PC 의 설정 파일에만 저장). 적은 글은 Anthropic 서버로 전송된다."""
import http.client
import json
import re
import time
import urllib.error
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 16000              # 모델이 생각하는 데 쓰는 양까지 들어간다. 적으면 답이 중간에 끊긴다
RETRIES = 2                     # 서버가 붐빌 때 다시 해 보는 횟수
# 답의 모양을 정해 둔다(기본 모델에만 붙인다. 설정 파일에 따로 적은 모델은 이 기능이 없을 수 있다)
OUTPUT = {"effort": "medium", "format": {"type": "json_schema", "schema": {
    "type": "object", "additionalProperties": False, "required": ["title", "sub1", "sub2", "paragraphs"],
    "properties": {"title": {"type": "string"}, "sub1": {"type": "string"}, "sub2": {"type": "string"},
                   "paragraphs": {"type": "array", "items": {"type": "string"}}}}}}
_HINT = {400: "AI 서버가 요청을 받지 않았어요", 401: "API 키가 맞지 않아요. 더보기의 'AI 작성' 에서 다시 넣어 주세요",
         402: "API 결제 정보나 남은 금액을 확인해 주세요", 403: "이 키로는 쓸 수 없어요", 404: "AI 모델 이름을 찾지 못했어요",
         413: "적은 글이 너무 길어요", 429: "요청 한도를 넘었어요. 잠시 뒤 다시 해 주세요"}

SYSTEM = """당신은 대한민국 지방자치단체 홍보 담당 공무원입니다. 사용자가 적은 요청·메모를 바탕으로 언론 배포용 보도자료 초안을 씁니다.

규칙
- 사용자가 제공한 사실(날짜·시각·장소·금액·인원·기관명)은 그대로 쓰고 바꾸거나 새로 지어내지 않습니다. 모르는 사실은 [  ] 로 비워 둡니다.
- 문체는 보도자료체: '~한다', '~밝혔다', '~될 예정이다', '~기대하고 있다'. 과장·광고 문구는 피하고 담백하게 씁니다.
- 첫 문단은 리드문(누가·언제·어디서·무엇을)이고 제목은 핵심을 담아 간결하게 씁니다.
- 이어서 추진 배경·취지, 주요 내용(여러 항목은 △ 로 나열), 참여 대상·신청 방법·사업비(있을 때), 기대효과 순으로 구성합니다.
- 인용문은 '시 관계자는' 또는 요청에 적힌 인물이 한 말로, 사실을 해치지 않는 무난한 내용으로 한 문단만 씁니다. 요청에 인용 대상이 없으면 '[   ]' 로 이름을 비웁니다.
- 마지막 문단은 문의처(요청에 담당부서·전화가 있으면 그것)로 맺습니다.
- 각 문단은 2~3문장, 전체 6~10문단.

출력은 JSON 한 덩어리만 냅니다(설명·코드블록 없이):
{"title": "제목", "sub1": "부제1(– … –)", "sub2": "부제2(– … –)", "paragraphs": ["문단1", "문단2", ...]}"""


class AIError(Exception):
    pass


def _extract_json(text):
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip(), flags=re.S).strip()
    m = re.search(r"\{.*\}", t, re.S)
    for x in (t, m.group(0) if m else ""):
        try:
            j = json.loads(x)
        except ValueError:
            continue
        if isinstance(j, dict):
            return j
    raise AIError("AI 응답을 읽지 못했어요")


def _post(body, key, timeout, opener, sleep):
    """요청 보내기 → 답(dict). 서버가 붐비면 잠깐 쉬었다 다시 보낸다"""
    for turn in range(RETRIES + 1):
        req = urllib.request.Request(API_URL, data=json.dumps(body).encode("utf-8"), method="POST", headers={
            "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        try:
            with opener(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail, wait = "", None
            try:
                detail = str(json.loads(e.read().decode("utf-8")).get("error", {}).get("message", ""))
            except Exception:                              # noqa: BLE001
                pass
            if e.code == 400 and body.pop("output_config", None):       # 답 모양 지정을 못 받는 경우: 빼고 다시(프롬프트에도 같은 모양을 적어 두었다)
                return _post(body, key, timeout, opener, sleep)
            if e.code >= 500:
                wait = 1 + 2 * turn
            elif e.code == 429:
                after = (e.headers.get("retry-after") or "") if e.headers else ""
                wait = int(after) if after.isdigit() and int(after) <= 10 else None
            if wait is not None and turn < RETRIES:
                sleep(wait)
                continue
            raise AIError("%s (%s) %s" % (_HINT.get(e.code, "AI 서버가 붐비거나 고장이에요. 잠시 뒤 다시 해 주세요"), e.code, detail)) from None
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            if isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError):
                raise AIError("시간이 너무 오래 걸려 그만뒀어요. 잠시 뒤 다시 해 주세요") from None
            raise AIError("인터넷에 연결하지 못했어요 (업무망에서는 막혀 있을 수 있어요): %s" % (e or type(e).__name__)) from None
        except ValueError:                                 # 답이 JSON 이 아님: 사내망의 안내 쪽 등
            raise AIError("AI 응답을 읽지 못했어요 (인터넷 접속이 막혀 있는지 확인해 주세요)") from None


def generate_press(prompt, org, dept, tel, key, model=None, timeout=180, opener=None, sleep=time.sleep):
    """→ {"title","sub1","sub2","paras"}. 실패하면 AIError"""
    key = (key or "").strip()
    if not key:
        raise AIError("API 키가 없어요 (더보기 → AI 작성에서 입력)")
    if not re.fullmatch(r"[!-~]+", key):
        raise AIError("API 키에 한글이나 빈칸이 섞여 있어요. 더보기의 'AI 작성' 에서 다시 넣어 주세요")
    user = "기관: %s\n담당부서: %s\n전화: %s\n\n요청:\n%s" % (org or "", dept or "", tel or "", prompt.strip())
    body = {"model": model or DEFAULT_MODEL, "max_tokens": MAX_TOKENS, "system": SYSTEM, "messages": [{"role": "user", "content": user}]}
    if body["model"] == DEFAULT_MODEL:
        body["output_config"] = OUTPUT
    data = _post(body, key, timeout, opener or urllib.request.urlopen, sleep)
    stop = data.get("stop_reason") if isinstance(data, dict) else "?"
    if stop == "max_tokens":
        raise AIError("글이 길어져 AI 답이 중간에 끊겼어요. 적은 내용을 줄여 다시 해 주세요")
    if stop == "refusal":
        raise AIError("AI가 이 내용으로는 쓸 수 없다고 답했어요")
    if stop not in (None, "end_turn", "stop_sequence"):
        raise AIError("AI가 답을 끝내지 못했어요. 다시 해 주세요 (%s)" % stop)
    texts = [b.get("text", "") for b in data.get("content") or [] if isinstance(b, dict) and b.get("type") == "text"]
    try:
        j = _extract_json(texts[-1] if texts else "")      # 답은 맨 끝 글 덩어리에 있다
    except AIError:
        j = _extract_json("".join(texts))
    paras = j.get("paragraphs") or []
    paras = [" ".join(str(x).split()) for x in (paras.split("\n") if isinstance(paras, str) else paras)]
    paras = [x for x in paras if x]
    if not paras:
        raise AIError("AI가 본문을 쓰지 못했어요")
    return dict({k: " ".join(str(j.get(k) or "").split()) for k in ("title", "sub1", "sub2")}, paras=paras)
