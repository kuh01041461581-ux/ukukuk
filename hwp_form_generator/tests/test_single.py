# -*- coding: utf-8 -*-
"""하나만 실행: 새로 받은 버전을 열었는데 트레이에 남아 있던 예전 버전 창만 뜨는 일이 없는지."""
import os
import queue
import socket
import subprocess
import sys
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from hwpgen import registry, single  # noqa: E402
from hwpgen.single import SingleInstance  # noqa: E402

# 버전을 말할 줄 모르는 예전 프로그램: 'show' 만 알아듣고 다른 말에는 답 없이 끊는다
OLD = """
import socket, sys
s = socket.socket(); s.bind(("127.0.0.1", int(sys.argv[1]))); s.listen(4); print("ready", flush=True)
while True:
    c, _ = s.accept(); c.recv(16); c.close()
"""


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class SingleTests(unittest.TestCase):
    def setUp(self):
        self.port, self.made = free_port(), []

    def tearDown(self):
        for s in self.made:
            s.close()

    def one(self, version=""):
        s = SingleInstance(port=self.port, version=version)
        self.made.append(s)
        return s

    def test_same_version_wakes_the_window(self):
        a, b = self.one("1"), self.one("1")
        self.assertTrue(a.acquire())
        self.assertFalse(b.acquire())
        self.assertEqual((b.other, a.q.get(timeout=2)), ("same", "show"))

    def test_other_version_can_take_over(self):
        a, b = self.one("2026. 12. 1. 10:00 (aaa)"), self.one("2026. 12. 29. 10:00 (bbb)")
        self.assertTrue(a.acquire())
        self.assertFalse(b.acquire())
        self.assertEqual((b.other, b.version_running), ("other", "2026. 12. 1. 10:00 (aaa)"))
        with self.assertRaises(queue.Empty):                       # 물어보기 전에는 아무 신호도 보내지 않는다
            a.q.get(timeout=0.3)

        def app():                                                 # 켜져 있던 프로그램: '끝내 줘'를 받으면 스스로 끝낸다
            while a.q.get() != "quit":
                pass
            a.close()
        threading.Thread(target=app, daemon=True).start()
        self.assertTrue(b.replace(wait=5))

    def test_version_that_cannot_answer(self):
        p = subprocess.Popen([sys.executable, "-c", OLD, str(self.port)], stdout=subprocess.PIPE)
        try:
            p.stdout.readline()
            b = self.one("새 버전")
            path = b.owner()[1]                                    # 윈도우가 아니면 알 수 없어 빈 글
            self.assertEqual(bool(path), sys.platform == "win32")
            old, single.SingleInstance.ours = single.SingleInstance.ours, staticmethod(lambda q: q == path)
            try:
                self.assertFalse(b.acquire())
                self.assertEqual((b.other, b.version_running), ("other", None))
                if sys.platform == "win32":
                    self.assertTrue(b.replace(wait=10))            # 윈도우에서는 그 프로그램을 끝내고 이어받는다
                    self.assertIsNotNone(p.wait(timeout=5))
            finally:
                single.SingleInstance.ours = old
            if sys.platform == "win32":
                self.assertFalse(old(path))                        # python.exe 는 양식 도우미가 아니다
            self.assertTrue(old(r"C:\Users\x\Downloads\HwpFormGenerator (3).exe".replace("\\", os.sep)))
        finally:
            p.kill()
            p.stdout.close()
            p.wait()

    @unittest.skipUnless(sys.platform == "win32", "윈도우에서만")
    def test_other_program_on_the_port(self):
        p = subprocess.Popen([sys.executable, "-c", OLD, str(self.port)], stdout=subprocess.PIPE)
        try:
            p.stdout.readline()
            b = self.one("새 버전")
            self.assertFalse(b.acquire())
            self.assertEqual(b.other, "foreign")
            self.assertIsNone(p.poll())                            # 남의 프로그램은 건드리지 않는다
        finally:
            p.kill()
            p.stdout.close()
            p.wait()

    def test_port_is_not_usable(self):
        """윈도우가 그 번호를 막아 두어 자리를 못 잡아도 프로그램은 열려야 한다"""
        b = self.one("1")
        b._bind = lambda: False
        t = time.time()
        self.assertFalse(b.acquire())
        self.assertEqual(b.other, "foreign")
        self.assertLess(time.time() - t, 5)

    def test_version_text(self):
        self.assertIsInstance(registry.version(), str)


if __name__ == "__main__":
    unittest.main()
