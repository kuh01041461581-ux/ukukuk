# -*- coding: utf-8 -*-
"""AI 보도자료: 답이 끊기거나 서버·인터넷·키에 문제가 있을 때 알아볼 수 있는 말로 알리는지(서버에는 연결하지 않는다)."""
import http.client
import io
import json
import os
import sys
import unittest
import urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from hwpgen import ai  # noqa: E402

GOOD = json.dumps({"title": "제목", "sub1": "", "sub2": "", "paragraphs": ["첫 문단", "둘째 문단"]}, ensure_ascii=False)


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def reply(text=GOOD, stop="end_turn", **more):
    d = {"content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}], "stop_reason": stop}
    d.update(more)
    return Resp(json.dumps(d, ensure_ascii=False).encode("utf-8"))


def http_error(code, message="", headers=None):
    body = json.dumps({"type": "error", "error": {"type": "x", "message": message}}).encode("utf-8")
    h = http.client.HTTPMessage()
    for k, v in (headers or {}).items():
        h[k] = v
    return urllib.error.HTTPError(ai.API_URL, code, "x", h, io.BytesIO(body))


class PressAITests(unittest.TestCase):
    def ask(self, *answers, key="sk-test", model=None):
        """answers 를 차례로 돌려주는(예외면 던지는) 가짜 서버로 부른다 → (결과 또는 AIError, 보낸 내용들, 쉰 시간들)"""
        sent, slept, left = [], [], list(answers)

        def opener(req, timeout=0):
            sent.append(json.loads(req.data.decode("utf-8")))
            a = left.pop(0)
            if isinstance(a, Exception):
                raise a
            return a
        try:
            got = ai.generate_press("행사 보도자료", "익산시", "문화유산과", "859-5708", key, model=model, opener=opener, sleep=slept.append)
        except ai.AIError as e:
            got = e
        return got, sent, slept

    def test_good_answer(self):
        got, sent, _ = self.ask(reply())
        self.assertEqual((got["title"], got["paras"]), ("제목", ["첫 문단", "둘째 문단"]))
        b = sent[0]
        self.assertGreaterEqual(b["max_tokens"], 8000)                # 생각하는 글자 수까지 들어가므로 넉넉해야 답이 끊기지 않는다
        fmt = b["output_config"]["format"]
        self.assertEqual(fmt["type"], "json_schema")
        self.assertEqual(set(fmt["schema"]["required"]), {"title", "sub1", "sub2", "paragraphs"})
        self.assertNotIn("temperature", b)
        self.assertIn("859-5708", b["messages"][0]["content"])

    def test_answer_after_other_text(self):
        d = Resp(json.dumps({"stop_reason": "end_turn", "content": [{"type": "text", "text": "초안을 씁니다."}, {"type": "text", "text": GOOD}]}).encode())
        self.assertEqual(self.ask(d)[0]["title"], "제목")

    def test_cut_off_or_declined(self):
        for stop, word in (("max_tokens", "끊"), ("refusal", "쓸 수 없")):
            got, sent, _ = self.ask(reply('{"title": "제', stop=stop, stop_details=None))
            self.assertIsInstance(got, ai.AIError)
            self.assertIn(word, str(got))
            self.assertEqual(len(sent), 1)

    def test_broken_shape(self):
        for text in ("[1, 2]", "안녕하세요", '{"title": "가", "paragraphs": []}', '{"title": "가", "paragraphs": null}'):
            self.assertIsInstance(self.ask(reply(text))[0], ai.AIError, text)
        self.assertEqual(self.ask(reply('{"title": null, "paragraphs": "한 문단"}'))[0], {"title": "", "sub1": "", "sub2": "", "paras": ["한 문단"]})
        self.assertIsInstance(self.ask(Resp(b"<html>proxy</html>"))[0], ai.AIError)

    def test_server_busy_is_tried_again(self):
        got, sent, slept = self.ask(http_error(529), http_error(500), reply())
        self.assertEqual(got["title"], "제목")
        self.assertEqual((len(sent), len(slept)), (3, 2))
        got, sent, _ = self.ask(http_error(529), http_error(529), http_error(529), reply())
        self.assertIsInstance(got, ai.AIError)
        self.assertEqual(len(sent), 3)
        self.assertIn("붐", str(got))

    def test_errors_in_plain_words(self):
        for code, word in ((401, "키"), (402, "결제"), (403, "키"), (404, "모델"), (413, "길"), (429, "잠시")):
            got, sent, _ = self.ask(http_error(code, "detail"))
            self.assertIsInstance(got, ai.AIError, code)
            self.assertIn(word, str(got), code)
            self.assertEqual(len(sent), 1, code)
        got, _, slept = self.ask(http_error(429, headers={"retry-after": "2"}), reply())      # 곧 풀리는 한도는 기다렸다 다시
        self.assertEqual((got["title"], slept), ("제목", [2]))

    def test_plain_request_when_format_is_refused(self):
        got, sent, _ = self.ask(http_error(400, "output_config: not supported"), reply())     # 답 형식 지정을 못 받는 모델이면 빼고 다시
        self.assertEqual(got["title"], "제목")
        self.assertNotIn("output_config", sent[1])
        got, sent, _ = self.ask(http_error(400, "Your credit balance is too low"), http_error(400, "Your credit balance is too low"))
        self.assertIn("credit balance", str(got))
        self.assertNotIn("output_config", self.ask(reply(), model="claude-haiku-4-5")[1][0])   # 설정 파일에 따로 적은 모델에는 붙이지 않는다

    def test_network_trouble(self):
        for e, word in ((urllib.error.URLError(OSError("no route")), "인터넷"), (TimeoutError("timed out"), "시간"), (urllib.error.URLError(TimeoutError()), "시간"),
                        (http.client.IncompleteRead(b""), "인터넷"), (ConnectionResetError(), "인터넷")):
            got = self.ask(e, e, e)[0]
            self.assertIsInstance(got, ai.AIError, repr(e))
            self.assertIn(word, str(got), repr(e))

    def test_bad_key_text(self):
        for key in ("", "  ", "한글키", "sk-한"):
            got, sent, _ = self.ask(reply(), key=key)
            self.assertIsInstance(got, ai.AIError)
            self.assertEqual(sent, [])
            self.assertNotIn("sk-한", str(got))                            # 키는 오류 글(기록에도 남는다)에 나오면 안 된다


if __name__ == "__main__":
    unittest.main()
