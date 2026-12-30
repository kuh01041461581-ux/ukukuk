# -*- coding: utf-8 -*-
"""화면 연기 시험 (xvfb-run -a python3.12 -m pytest tests/test_gui.py). 한글 대신 가짜 다리를 쓴다."""
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

try:
    import tkinter as tk
    HAVE_TK = sys.platform == "win32" or bool(os.environ.get("DISPLAY"))
except ImportError:
    HAVE_TK = False


class FakeBridge:
    def __init__(self):
        self.inserted, self.opened = [], []
        self.connected = True
        self.text = ""

    def connect(self, launch=True):
        return True

    def insert_file(self, p, keep_section=False):
        self.keeps = getattr(self, 'keeps', []) + [keep_section]
        self.inserted.append((p, os.path.getsize(p)))
        from hwpgen.package import Package, ptext
        self.last_text = ptext(Package.load(p).section(0))
        self.all_texts = getattr(self, "all_texts", []) + [self.last_text]

    def compose_chars(self, text, shape_no, char_size=-3):
        self.composed = getattr(self, 'composed', []) + [(text, shape_no)]

    def move_doc_end(self):
        self.moves = getattr(self, 'moves', 0) + 1

    def prepare_insert(self, at_end):
        self.prepared = getattr(self, 'prepared', []) + [at_end]
        return True

    def break_para(self):
        self.breaks = getattr(self, 'breaks', 0) + 1

    def at_doc_end(self):
        return getattr(self, 'at_end', True)

    def is_empty_doc(self):
        return True

    def apply_page_setup(self, d):
        self.page = d

    def insert_text(self, s):
        self.texts = getattr(self, 'texts', []) + [s]

    def open_file(self, p):
        self.opened.append(p)

    def get_text(self):
        return self.text

    def doc_key(self):
        return getattr(self, "doc", "1:1")

    def get_selection_text(self):
        return getattr(self, "selection", "")

    def get_blocks(self, plain, whole=False):
        """표의 칸까지 읽은 것(hwpml 에 한글이 내줄 HWPML 을 넣어 두면)"""
        from hwpgen import hwpml
        self.asked = getattr(self, "asked", []) + [(plain, whole)]
        return hwpml.from_export(self.hwpml, plain) if getattr(self, "hwpml", None) is not None else None

    def get_all_text(self):
        return self.text

    def clear_target(self, whole):
        self.cleared = getattr(self, "cleared", []) + [whole]
        return True

    def undo(self, n=1):
        self.undos = getattr(self, "undos", []) + [n]
        return n

    def redo(self, n=1):
        self.redos = getattr(self, "redos", []) + [n]
        return n

    def run_action(self, *names):
        self.actions = getattr(self, "actions", []) + [names]
        return names[0]

    def char_shape(self, **kw):
        self.shapes = getattr(self, "shapes", []) + [kw]

    def split_cell(self, r, c):
        self.splits = getattr(self, "splits", []) + [(r, c)]

    def cell_fill(self, r, g, b):
        self.fills = getattr(self, "fills", []) + [(r, g, b)]

    def page_number(self, pos=5):
        self.pagenums = getattr(self, "pagenums", []) + [pos]

    def replace_selection(self, text):
        self.replaced = getattr(self, "replaced", []) + [text]

    def insert_table(self, r, c):
        self.tables = getattr(self, "tables", []) + [(r, c)]

    def break_page(self):
        self.pagebreaks = getattr(self, "pagebreaks", 0) + 1


@unittest.skipUnless(HAVE_TK, "tk/DISPLAY 없음")
class GuiTests(unittest.TestCase):
    boxes = []

    @classmethod
    def setUpClass(cls):
        os.environ["APPDATA"] = tempfile.mkdtemp()
        from hwpgen import gui
        cls.gui = gui
        from tkinter import messagebox as mb
        for n in ("showinfo", "showwarning", "showerror", "askyesno"):       # 뜻밖의 메시지 창에서 시험이 멈춰 서지 않게(내용은 cls.boxes 에)
            setattr(mb, n, lambda t="", m="", _n=n, **k: cls.boxes.append((_n, str(t), str(m))) or _n == "askyesno")
        cls.br = FakeBridge()
        cls.widget = gui.Widget(cls.br)
        cls.widget.update()
        cls.app = gui.DetailWindow(cls.widget)
        cls.app.update()

    def setUp(self):
        # 시험끼리 영향을 주지 않게: 기본은 '한 번에', 빈 문서·문서 끝 상태
        self.widget.ui["insert_mode"] = "whole"
        self.widget.ui["insert_delay"] = 0
        self.br.__dict__.pop("is_empty_doc", None)
        self.br.at_end = True
        self.br.selection = self.br.text = ""
        self.widget.last_insert = self.widget.single_doc = None
        self.widget.ask_rough = lambda *a, **k: ""

    @classmethod
    def tearDownClass(cls):
        cls.widget.destroy()

    def test_compose(self):
        n0 = len(self.br.inserted)
        self.widget.shape.set(1)
        self.widget.put_compose("3")
        self.assertEqual(self.br.composed[-1], ("3", 4))     # 명령을 직접 실행
        self.assertEqual(len(self.br.inserted) - n0, 0)

    def test_reference_page(self):
        n0 = len(self.br.inserted)
        self.widget.make_reference()
        self.assertEqual(len(self.br.inserted) - n0, 1)

    def test_close_goes_to_tray_and_quit_is_separate(self):
        w = self.widget
        calls = []
        orig_tray, orig_quit = w.to_tray, w.quit_app
        w.to_tray = lambda: calls.append("tray") or True
        w.quit_app = lambda: calls.append("quit")
        w.on_close()
        self.assertEqual(calls, ["tray"])                 # X = 트레이로
        w.to_tray = lambda: calls.append("tray2") or False
        w.on_close()
        self.assertEqual(calls[-2:], ["tray2", "quit"])   # 트레이를 못 쓰면 그냥 종료
        w.to_tray, w.quit_app = orig_tray, orig_quit

    def test_alpha_and_tray(self):
        self.widget.set_alpha(70)
        self.assertAlmostEqual(self.widget.alpha, 0.7)
        # 트레이: 보내고 → 대기열 신호로 다시 나타남 (pystray 가 없거나 화면이 없으면 최소화로 대체됨)
        self.widget.to_tray()
        q = getattr(self.widget, "_tray_q", None)
        if q is not None:
            q.put("show")
            for _ in range(10):
                self.widget.update()
                import time; time.sleep(0.1)
            self.assertIsNone(self.widget._tray)
        self.widget.deiconify()

    def test_single_instance(self):
        from hwpgen.single import SingleInstance
        import time
        import socket
        _s = socket.socket(); _s.bind(("127.0.0.1", 0)); port = _s.getsockname()[1]; _s.close()      # 매번 새 포트(방금 쓴 포트의 대기 상태에 안 걸리게)
        a, b = SingleInstance(port=port), SingleInstance(port=port)
        try:
            self.assertTrue(a.acquire())            # 첫 실행
            self.assertFalse(b.acquire())           # 두 번째 실행은 신호만 보내고 끝
            for _ in range(20):
                if not a.q.empty():
                    break
                time.sleep(0.05)
            self.assertEqual(a.q.get_nowait(), "show")
        finally:
            a.close()
            b.close()

    def test_press_draft_and_rough_week(self):
        self.widget.ask_rough = lambda *a, **k: "익산 음악회\n일시: 2026. 11. 20.(금) 14:00\n장소: 시청\n내용: 공연"
        self.widget.make_report("press_release")
        self.assertIn("익산 음악회", self.br.last_text)
        self.assertIn("개최한다고 밝혔다", self.br.last_text)
        self.br.selection = "가을 간담회\n일시: 2026. 11. 19.(목) 10:00\n장소: 회의실"
        try:
            self.widget.make_week("plan")
        finally:
            self.br.selection = ""
        self.assertEqual(self.br.cleared[-1], False)
        self.assertIn("가을 간담회", self.br.last_text)

    def test_auto_move_between_report_forms(self):
        """보고서 양식 하나를 빈 문서에 넣고 내용을 쓴 뒤 다른 보고서 양식을 누르면 값·본문이 새 양식으로 옮겨진다(묻지 않음)"""
        w, br = self.widget, self.br
        w.make_report("report_event")
        self.assertEqual(w.single_doc["fid"], "report_event")
        br.text = ("가을 음악회\n문화관광과  ( 문화계 / 보고 : 11. 20.) / 과장 홍길동(1234), 계장 김철수(5678), 담당자 이영희(9012)\n\n"
                   "□ 사업개요\n◦ 일시: 가\n◦ 장소: 나")
        br.cleared = []
        w.make_report("report_mayor")
        self.assertEqual(br.cleared[-1], True)                  # 문서 전체를 바꿈
        for want in ("가을 음악회", "홍길동(1234)", "이영희(9012)", "사업개요", ": 나"):
            self.assertIn(want, br.last_text)
        self.assertEqual(w.single_doc["fid"], "report_mayor")

    def test_no_auto_move_after_other_insert(self):
        w, br = self.widget, self.br
        w.make_report("report_event")
        w.single_doc = None                                     # 다른 곳에 이어 넣은 문서는 건드리지 않는다
        br.text = "가을 음악회\n□ 개요"
        br.cleared = []
        w.make_report("report_mayor")
        self.assertEqual(getattr(br, "cleared", []), [])

    def test_tidy_selection(self):
        w, br = self.widget, self.br
        from hwpgen import blocktools as BT
        br.selection = "사업비 304441020원\n2026-11-20"
        try:
            w.tidy("콤마 넣기", BT.comma_add)
            w.tidy("날짜 맞추기", BT.date_fmt)
        finally:
            br.selection = ""
        self.assertEqual(br.replaced[-2], "사업비 304,441,020원\n2026-11-20")
        self.assertEqual(br.replaced[-1], "사업비 304441020원\n2026. 11. 20.(금)")
        n = len(br.replaced)
        w.tidy("콤마 넣기", BT.comma_add)                         # 선택이 없으면 아무것도 바꾸지 않는다
        self.assertEqual(len(br.replaced), n)

    def test_hwp_commands(self):
        w, br = self.widget, self.br
        w.cmd("자간 좁게", "CharShapeSpacingDecrease")
        w.cmd("위로 5줄", *(["MoveUp"] * 5), many=True)
        w.char_fmt("빨간 글자", TextColor=(255, 0, 0))
        w.pagenum("가운데 아래", 5)
        self.assertEqual(br.actions[-6:], [("CharShapeSpacingDecrease",)] + [("MoveUp",)] * 5)
        self.assertEqual(br.shapes[-1], {"TextColor": (255, 0, 0)})
        self.assertEqual(br.pagenums[-1], 5)

    def test_press_ai_with_fallback(self):
        """API 키가 있으면 AI 로 쓰고, AI 가 실패하면 규칙 방식 초안으로 대신한다"""
        from hwpgen import ai
        w, br = self.widget, self.br
        w.ask_rough = lambda *a, **k: "익산 음악회 보도자료 써줘"
        w.ui["ai_key"] = "sk-test"
        orig = ai.generate_press
        try:
            ai.generate_press = lambda *a, **k: {"title": "AI 제목", "sub1": "", "sub2": "", "paras": ["AI가 쓴 본문 문단"]}
            w.make_report("press_release")
            self.assertIn("AI가 쓴 본문 문단", br.last_text)
            self.assertIn("AI 제목", br.last_text)

            def boom(*a, **k):
                raise ai.AIError("인터넷 없음")
            ai.generate_press = boom
            import tkinter.messagebox as mb
            old = mb.showwarning
            mb.showwarning = lambda *a, **k: None
            try:
                w.make_report("press_release")
            finally:
                mb.showwarning = old
            self.assertIn("익산 음악회", br.last_text)
        finally:
            ai.generate_press = orig
            w.ui["ai_key"] = ""

    def _dialogs(self):
        return [x for x in self.widget.winfo_children() if isinstance(x, tk.Toplevel) and x.title() == "AI 작성"]

    def _with_ai(self, fake, run):
        """가짜 AI(fake)로 run() 을 해 본다"""
        from hwpgen import ai
        orig, self.widget.ui["ai_key"] = ai.generate_press, "sk-test"
        ai.generate_press = fake
        try:
            run()
        finally:
            ai.generate_press = orig
            self.widget.ui["ai_key"] = ""

    def test_window_stays_alive_while_ai_writes(self):
        """AI 가 쓰는 동안 창이 멈추지 않고, 기관은 익산시·전화는 859-내선으로 넘긴다"""
        import time
        w, br, seen = self.widget, self.br, {}
        w.ask_rough = lambda *a, **k: "익산 음악회 보도자료 써줘"
        self.gui.PR.save_profile(dict(self.gui.PR.load_profile(), org="문화교육국", dept="문화유산과", staff_ext="5708"))

        def slow(*a, **k):
            seen["args"] = a
            for _ in range(60):
                if seen.get("tick"):
                    break
                time.sleep(0.05)
            return {"title": "AI 제목", "sub1": "", "sub2": "", "paras": ["AI가 쓴 본문 문단"]}
        w.after(100, lambda: seen.update(tick=True, dialogs=len(self._dialogs())))
        self._with_ai(slow, lambda: w.make_report("press_release"))
        self.assertEqual((seen.get("tick"), seen.get("dialogs")), (True, 1))
        self.assertEqual(seen["args"][1:4], ("익산시", "문화유산과", "859-5708"))
        self.assertIn("AI가 쓴 본문 문단", br.last_text)
        self.assertEqual(self._dialogs(), [])

    def test_ai_can_be_skipped_or_stopped(self):
        import threading
        w, br, hold = self.widget, self.br, threading.Event()
        w.ask_rough = lambda *a, **k: "익산 음악회 보도자료 써줘"

        def never(*a, **k):
            hold.wait(5)
            return {"title": "늦은 답", "sub1": "", "sub2": "", "paras": ["늦은 답"]}
        try:
            n = len(br.inserted)
            w.after(100, lambda: self._dialogs()[0].close("skip"))
            self._with_ai(never, lambda: w.make_report("press_release"))         # 기본 초안으로
            self.assertEqual(len(br.inserted), n + 1)
            self.assertIn("익산 음악회", br.last_text)
            self.assertNotIn("늦은 답", br.last_text)
            w.after(100, lambda: self._dialogs()[0].close("stop"))
            self._with_ai(never, lambda: w.make_report("press_release"))         # 그만두기
            self.assertEqual(len(br.inserted), n + 1)
        finally:
            hold.set()

    def test_selection_moved_while_ai_writes(self):
        """AI 가 쓰는 사이 한글에서 다른 글을 고르면, 그 글을 지우지 않고 커서 자리에 넣는다"""
        w, br = self.widget, self.br
        for change, cleared in ((False, [False]), (True, [])):
            br.selection, br.cleared = "익산 음악회 보도자료 써줘", []

            def fake(*a, **k):
                if change:
                    br.selection = "지우면 안 되는 글"
                return {"title": "AI 제목", "sub1": "", "sub2": "", "paras": ["AI가 쓴 본문 문단"]}
            try:
                self._with_ai(fake, lambda: w.make_report("press_release"))
            finally:
                br.selection = ""
            self.assertIn("AI가 쓴 본문 문단", br.last_text)
            self.assertEqual(br.cleared, cleared)

    def test_target_moved_while_preview_is_open(self):
        """미리보기를 보는 사이 한글에서 다른 글·다른 문서로 옮겨 갔으면 지우지도 넣지도 않는다"""
        w, br = self.widget, self.br
        src = "미륵사지 정비\n□ 사업개요\n◦ 사업기간 : 2026. 1. ~ 12."
        real = w.show_preview

        def run(go, change):
            w.show_preview = lambda *a, **k: (change(), True)[1]
            br.cleared, n = [], len(br.inserted)
            try:
                go()
            finally:
                w.show_preview = real
            return br.cleared, len(br.inserted) - n
        try:
            for go in (lambda: w.make_report("report_project", preview=True), lambda: w.make_week("plan", preview=True)):
                br.selection = src
                self.assertEqual(run(go, lambda: None), ([False], 1))
                self.assertEqual(run(go, lambda: setattr(br, "selection", "지우면 안 되는 글")), ([], 0))
            br.selection, br.text, w.ui["convert"] = "", src, True                                     # 문서 전체 바꾸기
            go = lambda: w.make_report("report_project", preview=True)                                  # noqa: E731
            self.assertEqual(run(go, lambda: None), ([True], 1))
            br.doc = "1:1"
            self.assertEqual(run(go, lambda: setattr(br, "doc", "1:2")), ([], 0))
            br.doc = "1:1"
            self.assertEqual(run(go, lambda: setattr(br, "text", src + "\n그사이 더 쓴 글")), ([], 0))
        finally:
            br.selection, br.text, br.doc, w.ui["convert"] = "", "", "1:1", False

    def test_example_text_stays_until_typing(self):
        """보도자료 입력창의 예시는 창이 뜨자마자 사라지지 않고, 쓰기 시작하면 사라진다"""
        w, seen = self.widget, {}
        w.__dict__.pop("ask_rough", None)

        def look():
            dlg = [x for x in w.winfo_children() if isinstance(x, tk.Toplevel) and x.title() == "입력 시험"][0]
            box = [x for x in dlg.winfo_children() if isinstance(x, tk.Text)][0]
            box.event_generate("<FocusIn>")
            seen["focus"] = box.get("1.0", "end").strip()
            box.focus_force()
            box.update()
            box.event_generate("<Key>", keysym="a")
            seen["typed"] = box.get("1.0", "end").strip()
            dlg.destroy()
        w.after(100, look)
        self.assertIsNone(w.ask_rough("입력 시험", "안내", "예) 예시 글"))
        self.assertEqual(seen["focus"], "예) 예시 글")
        self.assertNotIn("예시", seen["typed"])

    def test_small_windows_do_not_cover_the_widget(self):
        w = self.widget
        old = w.geometry()
        try:
            for x in (0, 40, w.winfo_screenwidth() - w.winfo_width()):
                w.geometry("+%d+20" % x)
                w.update()
                dlg = tk.Toplevel(w)
                tk.Label(dlg, text="가" * 20, width=40, height=8).pack()
                w.beside(dlg)
                dlg.update()
                a0, a1, b0, b1 = w.winfo_rootx(), w.winfo_rootx() + w.winfo_width(), dlg.winfo_rootx(), dlg.winfo_rootx() + dlg.winfo_width()
                dlg.destroy()
                self.assertTrue(b1 <= a0 or b0 >= a1, (x, a0, a1, b0, b1))
                self.assertGreaterEqual(b0, 0)
                self.assertLessEqual(b1, w.winfo_screenwidth())
        finally:
            w.geometry(old)
            w.update()

    def test_other_version_running(self):
        """다른 버전이 켜져 있으면 물어보고, '예'면 켜져 있던 것이 스스로 끝난다"""
        import time
        from tkinter import messagebox as mb
        from hwpgen.single import SingleInstance
        import socket
        with socket.socket() as s0:
            s0.bind(("127.0.0.1", 0))
            port = s0.getsockname()[1]
        w, gone = self.widget, []
        a, b = SingleInstance(port=port, version="옛 버전"), SingleInstance(port=port, version="새 버전")
        old_destroy, old_ask, asked = w.destroy, mb.askyesno, []
        w.destroy = lambda: gone.append(1)
        try:
            self.assertTrue(a.acquire())
            w.attach_single(a)
            self.assertFalse(b.acquire())
            mb.askyesno = lambda t, m, **k: asked.append(m)                                # '아니요'
            self.assertFalse(self.gui.ask_replace(b))
            self.assertIn("옛 버전", asked[0])
            self.assertIn("새 버전", asked[0])
            real = b.replace

            def replace():                                                                # 시험에서는 두 프로그램이 한 줄기라서, 기다리는 동안 켜져 있던 쪽을 움직여 준다
                import threading
                got = {}
                t = threading.Thread(target=lambda: got.update(ok=real(5)))
                t.start()
                while t.is_alive():
                    w.update()
                    time.sleep(0.02)
                return got["ok"]
            b.replace, mb.askyesno = replace, lambda t, m, **k: True                       # '예'
            self.assertTrue(self.gui.ask_replace(b))
            self.assertEqual(gone, [1])
        finally:
            w.destroy, mb.askyesno = old_destroy, old_ask
            w._single = None
            a.close()
            b.close()

    def test_convert_selection_into_frame_form(self):
        """틀만 있는 양식(사고이월)도 글을 선택하고 누르면 항목 칸에 옮겨 넣는다"""
        w, br = self.widget, self.br
        br.selection = "미륵사지 정비\n□ 사업개요\n◦ 사업기간 : 2025. 1. ~ 2027. 2.\n□ 이월사유\n◦ 준공시기 미도래"
        br.cleared = []
        try:
            w.make_report("carry_acc")
        finally:
            br.selection = ""
        self.assertEqual(br.cleared[-1], False)                  # 선택한 글만 바꿈
        self.assertIn("2025. 1. ~ 2027. 2.", br.last_text)
        self.assertIn("준공시기 미도래", br.last_text)
        self.assertIn("미륵사지 정비", br.last_text)

    def test_unwritten_template_is_replaced_not_converted(self):
        """행사 보고를 넣고 아무것도 안 쓴 채 사업 보고를 누르면, 행사 틀을 옮기지 않고 사업 보고 처음 모양(사업개요…)으로 넣는다"""
        w, br = self.widget, self.br
        w.make_report("report_event")
        br.text = w.single_doc["sig"]                           # 문서 글이 방금 넣은 틀 그대로
        br.cleared = []
        n0 = len(br.all_texts)
        w.make_report("report_project")
        new = "".join(br.all_texts[n0:])
        self.assertEqual(br.cleared[-1], True)
        self.assertIn("사업개요", new)
        self.assertIn("사 업 명", new)
        self.assertNotIn("행사개요", new)
        self.assertNotIn("행 사 명", new)

    def test_weekly_tab_checkbox_bulk_delete(self):
        """일정 목록에서 ✓ 칸으로 여러 개를 체크해 한 번에 지운다(전체 선택/해제 포함)"""
        from hwpgen import gui as G
        import tkinter.messagebox as mb
        tab = G.WeeklyTab(self.widget, self.widget)
        tab.data["items"] = [{"title": "가", "date": "2026-11-10"}, {"title": "나", "date": "2026-11-11"}, {"title": "다", "date": "2026-11-12"}]
        tab.refresh()
        old = (mb.askyesno, mb.showinfo)
        mb.askyesno = lambda *a, **k: True
        mb.showinfo = lambda *a, **k: None
        try:
            tab._chk = {id(tab.data["items"][0]), id(tab.data["items"][2])}        # 가·다 체크
            tab.refresh()
            self.assertEqual([tab.tv.set(i, "chk") for i in tab.tv.get_children()], ["☑", "☐", "☑"])
            tab.delete_checked()
            self.assertEqual([i["title"] for i in tab.data["items"]], ["나"])
            tab.toggle_all()
            self.assertEqual(len(tab._chk), 1)
            tab.toggle_all()
            self.assertEqual(len(tab._chk), 0)
            tab.tv.selection_set(tab.tv.get_children()[0])                       # 체크가 없으면 선택한 줄을 지운다
            tab.delete_checked()
            self.assertEqual(tab.data["items"], [])
        finally:
            mb.askyesno, mb.showinfo = old
            tab.destroy()

    def test_undo_and_redo_last_insert(self):
        """방금 넣은 양식을 넣을 때 쓴 조각 수만큼 한 번에 되돌리고, 다시 넣기로 복구한다"""
        w, br = self.widget, self.br
        w.ui["insert_mode"] = "step"
        n0 = len(br.inserted)
        w.make_report("report_event")
        k = len(br.inserted) - n0
        self.assertGreaterEqual(w.last_insert["steps"], k)
        w.undo_last()
        self.assertEqual(br.undos[-1], w.last_insert["steps"])
        self.assertTrue(w.last_insert["undone"])
        w.undo_last()                                           # 두 번 눌러도 이미 되돌린 것은 다시 되돌리지 않는다
        self.assertEqual(len(br.undos), 1)
        w.redo_last()
        self.assertEqual(br.redos[-1], w.last_insert["steps"])
        self.assertFalse(w.last_insert["undone"])

    def test_favorites_tab(self):
        """양식 단추를 즐겨찾기에 넣고 빼면 ★ 탭에 나타난다"""
        w = self.widget
        w.ui["favorites"] = []
        w.show_tab("fav")
        w.update()
        self.assertEqual(w.favorites(), [])
        w.toggle_fav("report_event")
        w.toggle_fav("audit_i05")
        self.assertEqual(w.favorites(), ["report_event", "audit_i05"])
        w.show_tab("fav")
        w.update()
        labels = []

        def walk(x):
            for c in x.winfo_children():
                if hasattr(c, "text") and getattr(c, "badge", None):
                    labels.append(c.text)
                walk(c)
        walk(w.body)
        self.assertEqual(len(labels), 2)
        w.toggle_fav("report_event")
        self.assertEqual(w.favorites(), ["audit_i05"])
        w.ui["favorites"] = []
        w.show_tab("report")

    def test_preview_before_insert(self):
        """'넣기 전에 항상 미리보기'를 켜면 미리보기에서 '넣기'를 눌러야 들어가고, 닫으면 안 들어간다"""
        w, br = self.widget, self.br
        calls = []
        orig = w.show_preview
        try:
            w.ui["preview_first"] = True
            w.show_preview = lambda pkg, title: calls.append(title) or False          # 닫기
            n0 = len(br.inserted)
            w.make_report("report_project")
            self.assertEqual(len(br.inserted), n0)
            w.show_preview = lambda pkg, title: calls.append(title) or True           # 넣기
            w.make_report("report_project")
            self.assertGreater(len(br.inserted), n0)
            w.ui["preview_first"] = False
            n1 = len(br.inserted)
            w.show_preview = lambda pkg, title: calls.append("x") or False
            w.make_report("report_project")                                            # 설정이 꺼져 있으면 미리보기 없이 바로
            self.assertGreater(len(br.inserted), n1)
            self.assertEqual(len(calls), 2)
            w.make_report("report_project", preview=True)                              # 오른쪽 단추 ▸ 미리보기는 설정과 상관없이
            self.assertEqual(len(calls), 3)
        finally:
            w.show_preview = orig
            w.ui["preview_first"] = False

    def test_preview_renders_pages(self):
        from hwpgen import preview, registry as R
        f = R.load_form("report_event")
        pages = preview.render_pages(f.render({x["key"]: "가" for x in f.fields}, f.meta["starter"]))
        self.assertTrue(pages and pages[0].size[0] > 500)
        px = pages[0].convert("L").getextrema()
        self.assertLess(px[0], 100)                                                      # 글자·표 선이 그려져 있다

    def test_add_form_wizard_steps(self):
        """양식 추가 마법사: 파일 → 이름 → 덩어리 고르기 → 칸 이름 → 등록하면 내 양식으로 만들어져 쓸 수 있다"""
        from hwpgen import gui as G, registry as R
        import tempfile
        f = R.load_form("report_project")
        data = f.render({x["key"]: x["label"] for x in f.fields}, f.meta["starter"]).to_bytes()
        path = os.path.join(tempfile.mkdtemp(), "sample.hwpx")
        open(path, "wb").write(data)
        w = self.widget
        wz = G.AddFormWizard(w, w, path)
        try:
            wz.update()
            wz.name.set("시험 양식")
            wz.aud.set("시험 묶음")
            wz.next()                                              # ① → ②
            self.assertEqual(wz.step, 1)
            self.assertTrue(wz.segs)
            wz.lb.selection_set(0, "end")
            wz.next()                                              # ② → ③
            self.assertEqual(wz.step, 2)
            kids = wz.tv.get_children()
            self.assertTrue(kids)
            wz.tv.item(kids[0], values=(wz.tv.item(kids[0], "values")[0], "제목"))
            wz.next()                                              # ③ → 등록 → ④
            self.assertEqual(wz.step, 3)
            self.assertTrue(wz.done)
            made = [m for _fid, _d, m in R.list_forms() if m["name"] == "시험 양식"]
            self.assertEqual(len(made), 1)
            self.assertEqual(made[0]["audience"], "시험 묶음")
            form = R.load_form(made[0]["id"])
            self.assertTrue(any(x["label"] == "제목" for x in form.fields))
            form.render({x["key"]: "가" for x in form.fields}, form.meta.get("starter", "")).to_bytes()
            R.remove_user_form(made[0]["id"])
        finally:
            wz.destroy()

    def test_add_form_wizard_frame_only_sample(self):
        """□ 제목이 없는 틀만 있는 샘플도 마법사로 틀 양식이 된다"""
        from hwpgen import gui as G, registry as R
        import tempfile
        f = R.load_form("policy_list")
        path = os.path.join(tempfile.mkdtemp(), "frame.hwpx")
        open(path, "wb").write(f.render({x["key"]: "x" for x in f.fields}, "").to_bytes())
        wz = G.AddFormWizard(self.widget, self.widget, path)
        try:
            wz.update()
            wz.name.set("틀 시험")
            wz.next()
            wz.lb.selection_set(0)
            wz.next()
            self.assertIsNone(wz.bodyr)
            wz.next()
            self.assertTrue(wz.done)
            made = [m for _fid, _d, m in R.list_forms() if m["name"] == "틀 시험"]
            self.assertEqual(len(made), 1)
            self.assertFalse(made[0].get("has_body"))
            R.remove_user_form(made[0]["id"])
        finally:
            wz.destroy()

    def test_symbols(self):
        self.widget.put_symbol('○')
        self.widget.put_symbol('❶')
        self.assertEqual(self.br.texts[-2:], ['○', '❶'])

    def test_tools_tab(self):
        self.widget.show_tab("tools")
        self.widget.update()
        self.widget._tb_rows.set(4)
        self.widget._tb_cols.set(5)
        self.widget.put_table()
        self.assertEqual(self.br.tables[-1], (4, 5))
        self.widget.put_pagebreak()
        self.assertEqual(self.br.pagebreaks, 1)
        self.widget._money.set("304441020")
        self.widget.refresh_money()
        self.assertIn("304,441천원", self.widget.money_forms(304441020))
        self.assertIn("3억 444만 1,020원", self.widget.money_forms(300000000 + 4441020))

    def test_convert_existing_text(self):
        """이미 쓴 글을 누른 양식으로 바꿔 넣기: 선택한 글이 □ ◦ ▸ 개요로 바뀌어 들어가고 먼저 지운다"""
        import tkinter.messagebox as mb
        self.widget.ui["convert"] = False        # 선택한 글은 체크 없이도 바뀐다
        self.widget.ui["insert_delay"] = 0
        self.br.selection = "시험 사업\n1. 개요\n  ㅇ 일시: 가나다\n    ▸ 라마바"
        old = mb.askyesno
        mb.askyesno = lambda *a, **k: True
        try:
            self.widget.make_report("report_project")
        finally:
            mb.askyesno = old
            self.widget.ui["convert"] = False
            self.br.selection = ""
        self.assertEqual(self.br.cleared[-1], False)           # 선택한 글만 지움
        self.assertIn("가나다", self.br.last_text)
        self.assertIn("시험 사업", self.br.last_text)            # 첫 줄은 제목 칸으로

    def test_step_by_step(self):
        """차례대로 입력: 여러 조각으로 나뉘어 들어가고, 쪽 설정(secPr)은 빠지며, 빈 문서면 용지·여백 적용"""
        import zipfile
        from hwpgen.package import HP
        self.widget.ui["insert_mode"] = "step"
        self.widget.ui["insert_delay"] = 0
        n0 = len(self.br.inserted)
        m0 = getattr(self.br, "moves", 0)
        self.widget.make_report("report_event")
        k = len(self.br.inserted) - n0
        self.assertGreater(k, 5)
        self.assertEqual(self.br.moves - m0, k)          # 조각마다 문서 끝으로 이동한 뒤 넣는다(순서 보장)
        self.assertTrue(getattr(self.br, "page", None))
        self.assertEqual(self.br.keeps[n0:], [False] * k)   # 구역 설정은 가져오지 않는다(가져오면 맨 앞에 빈 쪽이 생김) — 여백은 쪽 설정 명령으로
        self.assertEqual(getattr(self.br, 'breaks', 0), 0)   # 문단 나눔(Enter)에 의존하지 않는다 — 받침 문단으로 이어 붙임
        for p, size in self.br.inserted[n0:]:
            self.assertGreater(size, 1000)
        self.widget.ui["insert_mode"] = "whole"
        n1 = len(self.br.inserted)
        self.widget.make_report("report_event")
        self.assertEqual(len(self.br.inserted) - n1, 1)                 # 한 번에: 정확히 한 번(두 번 들어가지 않음)

    def test_step_default_and_tabs_and_week(self):
        w = self.widget
        self.assertEqual(w.ui.get("insert_mode", "step"), "whole")      # setUp 이 바꿔 둠 — 실제 기본값은 아래에서
        fresh = self.gui.Widget.__dict__["TABS"]
        self.assertEqual([k for _, k in fresh][:6], ["report", "week", "budget", "press", "assembly", "audit"])
        # 양식이 탭마다 나뉘어 들어간다
        def ids(tab):
            return {fid for g in w.tab_forms(tab).values() for fid, _ in g}
        self.assertEqual(ids("report") >= {"report_event", "report_project", "report_mayor"}, True)
        self.assertIn("meeting_issue", ids("week"))
        self.assertTrue({"budget_cover", "budget_project", "budget_ref_cover", "budget_ref_detail", "budget_ref_return"} <= ids("budget"))
        self.assertEqual(ids("press"), {"press_release"})
        self.assertTrue({"written_item", "policy_item", "policy_ref"} <= ids("assembly"))
        self.assertTrue({"audit_cover", "audit_common", "audit_i01", "audit_i37", "audit_req"} <= ids("audit"))
        # 작성 대상 주 = 다음 주
        import datetime
        from hwpgen import textfmt as TT
        w.ui.pop("week_offset", None)
        self.assertEqual(w.target_monday(), TT.week_monday(datetime.date.today()) + datetime.timedelta(days=7))
        self.assertEqual(w.default_value("target_monday"), w.target_monday().isoformat())
        w.shift_week(-1)
        self.assertEqual(w.target_monday(), TT.week_monday(datetime.date.today()))
        w.shift_week(1)

    def test_covers_use_target_week(self):
        from hwpgen.package import ptext
        w = self.widget
        w.ui["week_offset"] = 1
        w.make_week("cover")
        self.assertIn(self.expected_range(w), self.br.last_text)
        w.make_report("meeting_cover")
        self.assertIn(self.expected_mdate(w), self.br.last_text)

    @staticmethod
    def expected_range(w):
        from hwpgen import textfmt as TT
        import datetime
        m = w.target_monday()
        return TT.fmt_range_short(m, m + datetime.timedelta(days=6))

    @staticmethod
    def expected_mdate(w):
        from hwpgen import textfmt as TT
        return TT.fmt_date_long(w.target_monday())

    def test_non_empty_doc_inserts_whole(self):
        """내용이 있는 문서에서는 '차례대로'를 켜도 한 번에 넣는다(커서가 중간이면 순서가 뒤집힐 수 있어서)"""
        self.widget.ui["insert_mode"] = "step"
        self.br.is_empty_doc = lambda: False
        self.br.at_end = False                       # 커서가 문서 중간
        n0 = len(self.br.inserted)
        self.widget.make_report("report_event")
        self.assertEqual(len(self.br.inserted) - n0, 1)

    def test_weekly_plan_without_items_still_has_lines(self):
        """일정을 입력하지 않아도 주간업무계획에 항목 틀(제목·일시·장소·주최·내용)이 나온다"""
        from hwpgen.package import ptext, Package
        wt = self.widget
        wt.ui["insert_mode"] = "whole"
        import hwpgen.profile as PRM
        PRM.save_week(__import__("hwpgen.textfmt", fromlist=["x"]).week_monday(__import__("datetime").date.today()), {"items": []})
        n0 = len(self.br.inserted)
        wt.make_week("plan")
        self.assertEqual(len(self.br.inserted) - n0, 1)

    def test_press_one_click_is_frame_only(self):
        from hwpgen.package import Package
        import zipfile
        self.widget.ui["insert_mode"] = "whole"
        n0 = len(self.br.inserted)
        self.widget.make_report("press_release")
        path, size = self.br.inserted[-1]
        self.assertEqual(len(self.br.inserted) - n0, 1)
        self.assertNotIn("사업개요", self.br.last_text)           # 기본 본문 틀(사업개요…)이 아니라 보도자료 틀만

    def test_one_click(self):
        self.widget.ui["insert_mode"] = "whole"
        n0 = len(self.br.inserted)
        for fid in ("report_event", "report_mayor"):
            self.widget.make_report(fid)
        self.widget.make_week("plan")
        self.widget.make_week("schedule")
        self.assertEqual(len(self.br.inserted) - n0, 4)

    def test_report_flow(self):
        rt = self.app.report_tab
        self.assertGreaterEqual(len(rt.form_ids), 2)
        for iid, fid in rt.form_ids.items():
            rt.tree.selection_set(iid)
            rt.on_select()
            self.app.update()
            if "title" in rt.vars:
                rt.vars["title"].set("시험 제목")
            rt.go("insert")
        self.assertGreaterEqual(len(self.br.inserted), len(rt.form_ids))
        for p, size in self.br.inserted:
            self.assertTrue(size > 1000)

    def test_weekly_flow(self):
        wt = self.app.weekly_tab
        wt.data["items"] = [{"title": "개막식", "date": wt.monday.isoformat(), "time": "10:00", "place": "박물관",
                             "dept": "과", "staff": "홍", "phone": "1", "extra": "주최: 시", "important": True}]
        wt.refresh()
        n0 = len(self.br.inserted)
        wt.make("plan", "insert")
        wt.make("schedule", "insert")
        self.assertEqual(len(self.br.inserted) - n0, 2)
        # 계획 글을 한글에서 읽어 다시 가져오기
        self.br.text = ("문화교육국\n\U000f02ce 가져온 행사 (과 홍 1)\n◦ 일    시 : %s 09:30\n◦ 장    소 : 시청\n"
                        % __import__("hwpgen.textfmt", fromlist=["x"]).fmt_date_long(wt.monday))
        wt.import_open()
        self.assertEqual(len(wt.data["items"]), 2)
        self.assertEqual(wt.data["items"][1]["place"], "시청") if wt.data["items"][1]["title"] == "가져온 행사" else None

    def test_added_form_shows_in_detail_window(self):
        """내가 추가한 양식이 상세 창 목록에 나오고, 지우면 빠진다"""
        from hwpgen import registry
        import test_render as TR
        self.dialogs()
        sample = os.path.join(os.environ["APPDATA"], "s.hwpx")
        registry.load_form("report_event", TR.ROOTS).render({"title": "내 제목 XYZ"}, TR.OUTLINE_DEPT).save(sample)
        registry.add_report_form(sample, "u_test1", "시험양식", "내가 추가한 양식", [{"key": "title", "label": "제목", "sample": "내 제목 XYZ"}])
        rt, ft = self.app.report_tab, self.app.forms_tab
        rt.reload()
        ft.refresh()
        self.assertIn("시험양식", [rt.tree.item(i, "text") for i in rt.form_ids])
        ft.tv.selection_set("u_test1")
        ft.remove()
        self.assertNotIn("시험양식", [rt.tree.item(i, "text") for i in rt.form_ids])

    # ------------------------------------------------------------ 일정 목록·상세 창
    def dialogs(self, yes=True, path=""):
        """메시지 창을 띄우지 않고 내용만 모은다(시험이 끝나면 되돌림) → 모은 목록"""
        from tkinter import filedialog, messagebox as mb
        shown = []
        names = ("showinfo", "showwarning", "showerror", "askyesno")
        old = {n: getattr(mb, n) for n in names}
        old_fd = (filedialog.askopenfilename, filedialog.asksaveasfilename)
        for n in names:
            setattr(mb, n, lambda t="", m="", _n=n, **k: shown.append((_n, str(t), str(m))) or (yes if _n == "askyesno" else None))
        filedialog.askopenfilename = filedialog.asksaveasfilename = lambda **k: path

        def back():
            for n in names:
                setattr(mb, n, old[n])
            filedialog.askopenfilename, filedialog.asksaveasfilename = old_fd
        self.addCleanup(back)
        return shown

    def tab_(self, items=()):
        tab = self.gui.WeeklyTab(self.widget, self.widget)
        self.addCleanup(tab.destroy)
        tab.data["items"] = [dict(i) for i in items]
        tab.refresh()
        return tab

    def test_unreadable_date_does_not_lock_the_list(self):
        """날짜 하나가 엉뚱해도(2026-13-45) 목록과 상세 창이 열리고, 적힌 글이 그대로 보인다"""
        tab = self.tab_([{"title": "가", "date": "2026-13-45"}, {"title": "나", "date": "2026-11-10", "time": "10:00"}, {"title": "다"}])
        self.assertEqual([tab.tv.set(i, "title") for i in tab.tv.get_children()], ["나", "가", "다"])
        self.assertIn("2026-13-45", [tab.tv.set(i, "date") for i in tab.tv.get_children()])

    def test_list_is_sorted_by_real_time_and_shows_periods(self):
        tab = self.tab_([{"title": "열시", "date": "2026-11-10", "time": "10:00"}, {"title": "아홉시반", "date": "2026-11-10", "time": "9:30"},
                         {"title": "전시", "date": "2026-11-10", "end_date": "2026-11-15"}])
        self.assertEqual([tab.tv.set(i, "title") for i in tab.tv.get_children()], ["아홉시반", "열시", "전시"])
        self.assertIn("~", tab.tv.set(tab.tv.get_children()[2], "date"))

    def test_checks_do_not_leak_into_another_week(self):
        """체크해 두고 다른 주로 넘어가면 그 주의 일정이 체크된 것처럼 보이거나 지워지면 안 된다"""
        import datetime
        from hwpgen import profile as PR
        tab = self.tab_()
        other = tab.monday + datetime.timedelta(days=7)
        PR.save_week(other, {"items": [{"title": "다음%d" % i, "date": other.isoformat()} for i in range(40)]})
        tab.data["items"] = [{"title": "지금%d" % i, "date": tab.monday.isoformat()} for i in range(40)]
        tab.refresh()
        tab.toggle_all()
        tab.shift(7)
        self.assertEqual({tab.tv.set(i, "chk") for i in tab.tv.get_children()}, {"☐"})
        shown = self.dialogs()
        tab.delete_checked()
        self.assertEqual(len(tab.data["items"]), 40)
        self.assertEqual(shown[-1][0], "showinfo")
        tab.shift(-7)
        PR.save_week(other, {"items": []})

    def test_week_moves_together(self):
        """위젯에서 주를 바꾸면 상세 창도, 상세 창에서 바꾸면 위젯도 같은 주가 된다(다른 주 자료로 만들어지지 않게)"""
        w, wt = self.widget, self.app.weekly_tab
        w.show_tab("week")
        self.assertEqual(w.detail, self.app)
        w.shift_week(1)
        self.assertEqual(wt.monday, w.target_monday())
        wt.shift(-7)
        wt.shift(-7)
        self.assertEqual(wt.monday, w.target_monday())
        w.shift_week(1)
        self.assertEqual(wt.monday, w.target_monday())
        w.show_tab("report")

    def test_item_dialog_keeps_period_and_note(self):
        """기간 일정의 제목만 고쳐도 끝나는 날짜·주석이 사라지지 않는다"""
        import datetime
        mon = datetime.date(2026, 11, 9)
        it = {"title": "전시", "date": "2026-11-14", "end_date": "2026-11-16", "time": "10:00", "end_time": "18:00", "time_split": True,
              "when_note": "*우천 시 취소", "place": "전시관", "extra": "주최: 시"}
        d = self.gui.ItemDialog(self.app, it, mon)
        d.v["title"].set("특별 전시")
        d.ok()
        r = d.result
        self.assertEqual((r["title"], r["date"], r["end_date"], r["time"], r["end_time"], r["when_note"], r["time_split"], r["extra"]),
                         ("특별 전시", "2026-11-14", "2026-11-16", "10:00", "18:00", "*우천 시 취소", True, "주최: 시"))

    def test_item_dialog_reads_free_dates_and_times(self):
        import datetime
        mon = datetime.date(2026, 12, 28)
        shown = self.dialogs()
        d = self.gui.ItemDialog(self.app, None, mon)
        d.v["title"].set("신년 행사")
        d.v["date"].set("1. 2.(토) 오후 2시 ~ 4시")
        d.ok()
        self.assertEqual((d.result["date"], d.result["time"], d.result["end_time"]), ("2027-01-02", "14:00", "16:00"))
        d = self.gui.ItemDialog(self.app, None, mon)
        d.v["title"].set("현장 점검")
        d.v["date"].set("금요일 14:00")                                                      # 요일만 적으면 작성하는 주의 그날
        d.ok()
        self.assertEqual((d.result["date"], d.result["time"]), ("2027-01-01", "14:00"))
        d = self.gui.ItemDialog(self.app, None, mon)
        d.v["title"].set("전시")
        d.v["date"].set("2026-12-29")
        d.v["end_date"].set("1. 3.")
        d.v["time"].set("오전 9시 반")
        d.ok()
        self.assertEqual((d.result["date"], d.result["end_date"], d.result["time"]), ("2026-12-29", "2027-01-03", "09:30"))
        self.assertEqual(shown, [])
        for k, v in (("date", "내일쯤"), ("end_date", "2026. 12. 1.")):                 # 못 읽는 날짜, 시작보다 앞선 끝 날짜는 알려 주고 닫지 않는다
            d = self.gui.ItemDialog(self.app, None, mon)
            d.v["title"].set("행사")
            d.v[k].set(v)
            d.ok()
            self.assertIsNone(d.result)
            self.assertEqual(len(shown), 1, k)
            shown.clear()
            d.destroy()

    def test_editing_the_date_drops_the_old_raw_text(self):
        """여러 날짜가 적힌 글(when_raw)로 읽은 일정의 날짜를 고치면 고친 날짜가 문서에 나온다"""
        import datetime
        from hwpgen import weekly
        it = {"title": "점검", "date": "2026-11-10", "when_raw": "2026. 11. 10.(화), 11. 12.(목)"}
        d = self.gui.ItemDialog(self.app, it, datetime.date(2026, 11, 9))
        d.ok()
        self.assertIn("11. 12.", dict(weekly.item_lines(d.result))["일시"])
        d = self.gui.ItemDialog(self.app, it, datetime.date(2026, 11, 9))
        d.v["date"].set("2026-11-11")
        d.ok()
        self.assertEqual(dict(weekly.item_lines(d.result))["일시"], "2026. 11. 11.(수)")

    def test_import_uses_the_written_week_for_the_year(self):
        """해가 바뀌는 주(12. 28. ~ 1. 3.)의 '1. 2.' 는 다음 해 날짜로 읽는다"""
        import datetime
        tab = self.tab_()
        self.dialogs()
        tab.monday = datetime.date(2026, 12, 28)
        tab._import_lines(["1. 신년 음악회 (문화유산과 홍길동 5708)", "◦ 일시 : 1. 2.(토) 14:00", "◦ 장소 : 예술의전당"])
        self.assertEqual(tab.data["items"][-1]["date"], "2027-01-02")

    def test_import_takes_only_our_bureau(self):
        """시 전체 계획: 국 이름표가 표 안에 있어 본문 훑기에는 안 나와도 우리 국 일정만 가져온다"""
        tab = self.tab_()
        shown = self.dialogs(yes=False)
        items = "1. %s 행사 (문화유산과 홍길동 5708)\r\n◦ 일시 : 2026. 11. 10.(화) 14:00\r\n"
        whole = "복지국\r\n" + items % "복지" + "문화교육국\r\n" + items % "문화" + "건설국\r\n" + items % "건설"
        self.br.text, all_ = "".join(items % x for x in ("복지", "문화", "건설")), self.br.get_all_text
        self.br.get_all_text = lambda: whole
        try:
            tab.import_open()
            self.assertEqual([i["title"] for i in tab.data["items"]], ["문화 행사"])
            tab.data["items"] = []
            self.br.get_all_text = lambda: whole.replace("문화교육국", "안전국")               # 우리 국이 없는 문서: 남의 국 일정을 말없이 넣지 않는다
            tab.import_open()
            self.assertEqual(tab.data["items"], [])
            self.assertIn("문화교육국", shown[-1][2])
        finally:
            self.br.get_all_text = all_
            self.br.text = ""

    def test_import_errors_are_shown(self):
        tab = self.tab_()
        shown = self.dialogs()

        def boom():
            raise RuntimeError("한글이 응답하지 않아요")
        old, old_all = self.br.get_text, self.br.get_all_text
        self.br.get_text = self.br.get_all_text = boom
        try:
            tab.import_open()
        finally:
            self.br.get_text, self.br.get_all_text = old, old_all
        self.assertTrue(shown and "응답하지" in shown[-1][2])

    def test_import_old_encoding_text_file(self):
        """메모장에서 ANSI(cp949)로 저장한 글 파일도 읽는다"""
        text = "1. 가을 음악회 (문화유산과 홍길동 5708)\r\nㅇ 일시 : 2026. 11. 10.(화) 14:00\r\nㅇ 장소 : 시청\r\n"
        for enc in ("cp949", "utf-8-sig", "utf-8", "utf-16"):
            p = os.path.join(tempfile.mkdtemp(), "일정.txt")
            with open(p, "wb") as f:
                f.write(text.encode(enc))
            tab = self.tab_()
            shown = self.dialogs(path=p)
            tab.import_file()
            self.assertEqual([(i["title"], i["place"]) for i in tab.data["items"]], [("가을 음악회", "시청")], (enc, shown))

    def test_switching_forms_keeps_what_was_written(self):
        """상세 입력에서 본문을 쓴 뒤 다른 양식을 눌러도 쓴 글과 제목이 사라지지 않는다(안 고쳤으면 새 양식의 기본 틀)"""
        rt = self.app.report_tab
        by = {fid: iid for iid, fid in rt.form_ids.items()}

        def pick(fid):
            rt.tree.selection_set(by[fid])
            rt.on_select()
            self.app.update()
        pick("report_event")
        self.assertIn("행사개요", rt.body.get("1.0", "end"))
        pick("report_project")
        self.assertIn("사업개요", rt.body.get("1.0", "end"))
        rt.body.delete("1.0", "end")
        rt.body.insert("1.0", "□ 내가 쓴 글\n◦ 일시: 내일")
        rt.vars["title"].set("내 제목")
        pick("report_event")
        self.assertIn("내가 쓴 글", rt.body.get("1.0", "end"))
        self.assertEqual(rt.vars["title"].get(), "내 제목")

    def test_meeting_issue_table_comes_with_its_text(self):
        """간부회의 현안업무: 그냥 누르면 추진방향 표의 고정 내용이, 자료를 골라 누르면 그 자료의 번호·제목·과·표 내용이 제 칸에 들어간다"""
        import test_meeting as M
        from hwpgen.package import Package
        w, br = self.widget, self.br
        made = []
        real, br.insert_file = br.insert_file, lambda path, keep_section=False: made.append(Package.load(path)) or real(path, keep_section)
        w.ui["insert_mode"] = "whole"
        try:
            w.make_report("meeting_issue")
            self.assertEqual(M.table(made[-1]), M.FIXED)
            br.selection = M.SOURCE
            w.make_report("meeting_issue")
            self.assertEqual(M.table(made[-1]), M.BOXES)
            for want in ("현안업무(7)", "가야 옛길 명소화 및 생태쉼터 조성", "(관광과)"):
                self.assertIn(want, br.last_text)
            self.assertEqual(br.last_text.count("현안업무"), 1)
            self.assertEqual(br.last_text.count("추 진 방 향"), 1)
            br.selection = "\r\n".join(M.BODY)
            w.make_report("meeting_issue")
            self.assertEqual(M.table(made[-1]), M.FIXED)
            # 추진방향 표만 골라도 그 표로 들어가고(본문에 또 들어가지 않고) 본문은 양식의 기본 항목 그대로
            import test_tables as TT
            parts = TT.BoxTableTests().parts()[4:5]
            br.hwpml = TT.xml(parts[0])
            br.selection = re.sub(r"<[^>]+>", "", parts[0].replace("</CHAR>", "\r\n"))
            w.make_report("meeting_issue")
            self.assertEqual(M.table(made[-1]), TT.BoxTableTests.BOXES)
            self.assertEqual(br.last_text.count("옛길 활용"), 1)
            self.assertIn("지난주", br.last_text)
        finally:
            br.selection, br.hwpml = "", None
            del br.insert_file

    def test_picked_tables_keep_their_cells(self):
        """고른 글의 표는 칸 그대로 옮긴다: 본문의 표로 · 양식의 같은 표로. 표를 읽지 못하면 글로만 옮기고 까닭을 error.log 에 남긴다"""
        import test_tables as TT
        from hwpgen import hwpml, registry
        from hwpgen.package import HP, Package
        w, br = self.widget, self.br
        made = []
        real, br.insert_file = br.insert_file, lambda path, keep_section=False: made.append(Package.load(path)) or real(path, keep_section)
        w.ui["insert_mode"] = "whole"
        said, old_say = [], w.say
        w.say = lambda msg, ok=True: said.append(msg) or old_say(msg, ok)
        grids = lambda: [TT.shape(hwpml.grid_of(t)) for t in made[-1].section(0).iter(HP + "tbl")]      # noqa: E731
        log = os.path.join(registry.user_dir(), "error.log")
        size = lambda: os.path.getsize(log) if os.path.exists(log) else 0                               # noqa: E731
        t = TT.tbl([TT.cell(0, 0, "구분", rs=2), TT.cell(0, 1, "예산", cs=2)], [TT.cell(1, 1, "국비"), TT.cell(1, 2, "시비")], [TT.cell(2, 0, "석탑"), TT.cell(2, 1, "1"), TT.cell(2, 2, "2")])
        want = [(0, 0, 2, 1, "구분"), (0, 1, 1, 2, "예산"), (1, 1, 1, 1, "국비"), (1, 2, 1, 1, "시비"), (2, 0, 1, 1, "석탑"), (2, 1, 1, 1, "1"), (2, 2, 1, 1, "2")]
        try:
            br.selection = "석탑 정비\r\n□ 예산\r\n구분\r\n예산\r\n국비\r\n시비\r\n석탑\r\n1\r\n2\r\n□ 계획\r\n◦ 착공"
            br.hwpml = TT.xml(TT.p("석탑 정비") + TT.p("□ 예산") + t + TT.p("□ 계획") + TT.p("◦ 착공"))
            n = size()
            w.make_report("report_project")
            self.assertIn(want, grids())
            self.assertEqual(size(), n)
            br.text, br.selection, w.ui["convert"] = br.selection, "", True                         # 문서 전체 바꾸기
            w.single_doc = None
            w.make_report("ref_std")
            self.assertEqual(br.asked[-1], (br.text, True))
            self.assertIn(want, grids())
            br.selection, w.ui["convert"] = br.text, False
            for bad in ("깨진 글", TT.xml(TT.p("석탑 정비")), TT.xml(t + TT.p("고르지 않은 글 " * 90))):      # 읽지 못함 · 글이 모자람 · 고른 곳보다 많음
                br.hwpml, n = bad, size()
                w.make_report("report_project")
                self.assertNotIn(want, grids())
                for x in ("석탑정비", "국비", "착공"):
                    self.assertIn(x, "".join(br.last_text.split()))
                self.assertNotIn("고르지 않은", br.last_text)
                self.assertGreater(size(), n)
            # 틀만 있는 양식: 같은 표에 채우고, 넣을 자리가 없던 줄을 알려 준다
            form = registry.load_form("carry_item")
            src = form.render({"title": "옛길 정비"}, "")
            self.assertGreater(TT.fill_tables(form, src), 10)
            text, br.hwpml = TT.export(src)
            br.selection = text + "\r\n□ 그 밖의 일\r\n◦ 주민 설명회 열기"
            br.hwpml = br.hwpml.replace("</SECTION>", TT.p("□ 그 밖의 일") + TT.p("◦ 주민 설명회 열기") + "</SECTION>")
            w.make_report("carry_item")
            self.assertEqual([x for x in TT.words(made[-1]) if x], [x for x in TT.words(src) if x])
            self.assertRegex(said[-1], r"칸 \d\d곳에 옮겼어요")
            self.assertIn("빠진 글이 2줄", said[-1])
            self.assertIn("◦ 주민 설명회 열기", said[-1])
        finally:
            br.selection = br.text = ""
            br.hwpml = None
            w.ui["convert"] = False
            del br.insert_file, w.say

    def test_meeting_issue_table_can_be_edited(self):
        """상세 입력 창에서 추진방향 표의 글을 고칠 수 있고, 고친 글은 다른 양식을 눌렀다 돌아와도 남는다"""
        import test_meeting as M
        from hwpgen.package import Package
        rt, br = self.app.report_tab, self.br
        by = {fid: iid for iid, fid in rt.form_ids.items()}

        def pick(fid):
            rt.tree.selection_set(by[fid])
            rt.on_select()
            self.app.update()

        def made():
            got = []
            real, br.insert_file = br.insert_file, lambda path, keep_section=False: got.append(Package.load(path)) or real(path, keep_section)
            try:
                rt.go("insert")
            finally:
                del br.insert_file
            return M.table(got[-1])
        pick("meeting_issue")
        self.assertEqual(made(), M.FIXED)
        var = rt.vars["direction"]
        var.set(var.get().replace("- 학술 고증연구\n", "- 옛길 고증\n- 나무 심기\n"))
        pick("report_event")
        pick("meeting_issue")
        want = [(M.FIXED[0][0], [M.FIXED[0][1][0], "옛길 고증", "나무 심기", M.FIXED[0][1][2]])] + M.FIXED[1:]
        self.assertEqual(made(), want)
        rt.vars["direction"].set(M.boxes.to_text(M.FIXED))
        pick("report_event")

    # ------------------------------------------------------------ 위젯 화면
    def test_unexpected_errors_are_logged_and_told(self):
        """단추를 눌러 난 예상 밖의 오류가 말없이 사라지지 않는다"""
        from hwpgen import registry
        w = self.widget
        log = os.path.join(registry.user_dir(), "error.log")
        w.after(1, lambda: 1 / 0)
        import time
        time.sleep(0.05)
        w.update()
        with open(log, encoding="utf-8") as f:
            self.assertIn("ZeroDivisionError", f.read())
        self.assertIn("⚠", w.status.cget("text"))

    def test_failing_to_make_a_form_is_logged(self):
        from hwpgen import registry
        w = self.widget
        shown = self.dialogs()
        old = registry.load_form
        registry.load_form = lambda *a, **k: (_ for _ in ()).throw(ValueError("틀이 깨졌어요 XYZ"))
        try:
            w.make_report("report_event")
            w.make_week("plan")
        finally:
            registry.load_form = old
        self.assertEqual(len(shown), 2)
        with open(os.path.join(registry.user_dir(), "error.log"), encoding="utf-8") as f:
            self.assertGreaterEqual(f.read().count("틀이 깨졌어요 XYZ"), 2)

    def test_save_to_a_locked_file_tells_instead_of_crashing(self):
        from hwpgen.package import Package
        shown = self.dialogs(path=os.path.join(tempfile.mkdtemp(), "없는폴더", "a.hwpx"))
        pkg = __import__("hwpgen.registry", fromlist=["x"]).load_form("report_event").render({}, "")
        self.widget.out.save_as(pkg, "이름")
        self.assertEqual(shown[-1][0], "showerror")

    def test_temp_names_never_collide(self):
        g = self.gui
        got = [g.tmp_hwpx('2026/11: "행사"?') for _ in range(3)]                          # 아직 저장하지 않은 이름도 다른 프로그램이 고르지 않게 맡아 둔다
        self.assertEqual(len(set(got)), 3)
        self.assertNotRegex(os.path.basename(got[0]), r'[\\/:*?"<>|]')
        for p in got:
            os.remove(p)
        self.assertFalse(os.path.exists(g.tmp_hwpx("convert", reserve=False)))            # 한글이 직접 저장할 파일은 이름만

    def test_collapsed_window_is_small(self):
        w = self.widget
        w.deiconify()
        w.update()
        w.toggle()
        w.update()
        self.assertLess(w.winfo_height(), 140)
        w.toggle()
        w.update()
        self.assertGreater(w.winfo_height(), 290)
        self.assertTrue(w.body.winfo_ismapped() and w.undo_bar.winfo_ismapped())

    def test_more_menu_closes_when_another_tab_is_picked(self):
        w = self.widget
        n0 = len(w.bind("<Button-1>") or "")
        for _ in range(3):
            w.head._open_more()
            w.update()
            self.assertIsNotNone(w.head._menu)
            s = w.head.tiles["budget"]
            w.head.event_generate("<ButtonPress-1>", x=s["x"] + 5, y=s["y"] + 5)
            w.update()
            self.assertIsNone(w.head._menu)
            w.head.event_generate("<ButtonRelease-1>", x=s["x"] + 5, y=s["y"] + 5)
            w.update()
        self.assertEqual(len(w.bind("<Button-1>") or ""), n0)                                # 누를 때마다 처리기가 쌓이지 않는다
        w.show_tab("report")

    def test_tooltips_stay_on_the_screen(self):
        w = self.widget
        w.geometry("+%d+%d" % (w.winfo_screenwidth() - self.gui.WIDGET_W, 40))
        w.show_tab("budget")
        w.update()
        tips = []

        def walk(x):
            for c in x.winfo_children():
                if isinstance(c, self.gui.Btn) and c.winfo_ismapped():
                    tips.append(c)
                walk(c)
        walk(w.body)
        self.assertGreater(len(tips), 3)
        for b in tips:
            t = self.gui.Tip(b, "아주 긴 설명입니다 " * 12)
            t.show()
            t.tw.update_idletasks()
            t.tw.update()
            self.assertLessEqual(t.tw.winfo_rootx() + t.tw.winfo_width(), w.winfo_screenwidth())
            self.assertLessEqual(t.tw.winfo_rooty() + t.tw.winfo_height(), w.winfo_screenheight())
            t.leave()
        w.show_tab("report")

    def test_wheel_does_not_move_a_short_tab(self):
        w = self.widget
        w.ui["favorites"] = []
        w.show_tab("fav")
        w.update()
        cv = next(c for c in w.body.winfo_children() if isinstance(c, tk.Canvas) and c.find_all() and c.cget("yscrollcommand"))
        y0 = w.forms_box.winfo_rooty()
        for _ in range(3):
            cv.event_generate("<Button-4>", x=20, y=20, rootx=cv.winfo_rootx() + 20, rooty=cv.winfo_rooty() + 20)
            w.update()
        self.assertEqual(w.forms_box.winfo_rooty(), y0)
        w.show_tab("report")

    def test_settings_are_saved_right_away(self):
        """즐겨찾기·설정이 끌 때만 저장되면 컴퓨터를 그냥 껐을 때 사라진다"""
        from hwpgen import profile as PR
        w = self.widget
        w.ui["favorites"] = []
        w.toggle_fav("report_event")
        self.assertEqual(PR.load_ui().get("favorites"), ["report_event"])
        w.ui["ai_key"] = "abc"
        w.save_settings()
        self.assertEqual(PR.load_ui().get("ai_key"), "abc")
        w.ui["ai_key"] = ""
        w.toggle_fav("report_event")

    def test_date_rolls_over(self):
        """켜 둔 채 날짜가 바뀌면 오늘 날짜 단추와 작성 주가 새 날짜로 바뀐다"""
        import datetime
        w, g = self.widget, self.gui
        w.show_tab("tools")
        real = g.datetime.date

        class Tomorrow(real):
            @classmethod
            def today(cls):
                return real.today() + datetime.timedelta(days=1)
        g.datetime.date = Tomorrow
        try:
            w.check_date()
            t = Tomorrow.today()
            want = "%d년 %d월 %d일" % (t.year, t.month, t.day)
            texts = []

            def walk(x):
                for c in x.winfo_children():
                    texts.append(getattr(c, "text", ""))
                    walk(c)
            walk(w.body)
            self.assertIn(want, texts)
        finally:
            g.datetime.date = real
            w.check_date()
            w.show_tab("report")

    def test_far_week_is_not_remembered(self):
        """지난 주·다다음 주로 옮겨 본 것은 다음에 켤 때 남지 않는다(엉뚱한 주로 만들어지지 않게). 이번 주/다음 주 선택은 남는다"""
        f = self.gui.start_week_offset
        self.assertEqual([f({}), f({"week_offset": 0}), f({"week_offset": 1}), f({"week_offset": 2}), f({"week_offset": -1})], [1, 0, 1, 1, 1])

    def test_weekly_forms_have_preview_too(self):
        w, br = self.widget, self.br
        asked = []
        old = w.show_preview
        w.show_preview = lambda pkg, title: asked.append(title) or False
        try:
            n0 = len(br.inserted)
            for k in ("cover", "plan", "schedule"):
                w.make_week(k, preview=True)
            self.assertEqual((len(asked), len(br.inserted)), (3, n0))
            w.ui["preview_first"] = True
            w.make_week("cover")
            self.assertEqual((len(asked), len(br.inserted)), (4, n0))
        finally:
            w.show_preview = old
            w.ui["preview_first"] = False

    def test_weekly_forms_can_be_favorites(self):
        w = self.widget
        w.ui["favorites"] = ["weekly_plan"]
        w.show_tab("fav")
        w.update()
        btns = [c for c in w.forms_box.winfo_children() if isinstance(c, self.gui.Btn)]
        self.assertEqual(len(btns), 1)
        n0 = len(self.br.inserted)
        btns[0].cmd()
        self.assertGreater(len(self.br.inserted), n0)
        w.ui["favorites"] = []
        w.show_tab("report")

    def test_money(self):
        w = self.widget
        self.assertIn("3천원", w.money_forms(2500))                                           # 반올림(2,500원은 3천원)
        self.assertIn("3백만원", w.money_forms(2500000))
        self.assertIn("1.25억원", w.money_forms(124500000))
        for s, n in (("304,441,020", 304441020), ("3억 5천만", 350000000), ("1.5억", 150000000), ("250백만원", 250000000), ("12,000천원", 12000000),
                     ("1억2천3백만원", 123000000), ("금 5만원", 50000), ("천만원", 10000000), ("", None), ("약 3억쯤", None)):
            self.assertEqual(w.parse_money(s), n, s)

    def test_closing_the_rough_window_cancels(self):
        """보도자료 입력 창을 X 로 닫으면 아무것도 넣지 않는다"""
        w, br = self.widget, self.br
        w.ask_rough = lambda *a, **k: None
        n0 = len(br.inserted)
        w.make_report("press_release")
        self.assertEqual(len(br.inserted), n0)

    def test_not_inserted_when_old_text_cannot_be_deleted(self):
        """바꿔 넣기에서 먼저 쓴 글을 지우지 못하면 겹쳐 넣지 않는다"""
        w, br = self.widget, self.br
        shown = self.dialogs()
        br.selection = "시험 사업\n1. 개요\n  ㅇ 일시: 가나다"
        old = br.clear_target
        br.clear_target = lambda whole: False
        try:
            n0 = len(br.inserted)
            w.make_report("report_project")
        finally:
            br.clear_target = old
            br.selection = ""
        self.assertEqual(len(br.inserted), n0)
        self.assertIn("⚠", w.status.cget("text"))

    # ------------------------------------------------------------ 넣는 중·문서 바뀜·끝내기
    def test_clicks_while_inserting_are_ignored(self):
        """조각조각 넣는 중에 다른 단추를 누르면 두 양식이 섞이므로 끝날 때까지 받지 않는다"""
        w, br = self.widget, self.br
        w.ui["insert_mode"] = "step"
        orig, clicked = br.insert_file, []

        def insert(p, keep_section=False):
            orig(p, keep_section)
            if not clicked:
                clicked.append(1)
                w.make_report("report_mayor")
                w.make_week("cover")
                w.put_symbol("★")
                w.undo_last()
        br.insert_file = insert
        n0, t0 = len(br.inserted), list(getattr(br, "texts", []))
        try:
            w.make_report("report_event")
        finally:
            br.insert_file = orig
        self.assertEqual(len(br.inserted) - n0, w.last_insert["steps"] - 1)            # 행사 보고 조각만(+쪽 설정 1단계)
        self.assertEqual(w.last_insert["fid"], "report_event")
        self.assertEqual(list(getattr(br, "texts", [])), t0)
        self.assertFalse(w._busy)

    def test_quit_waits_until_insert_is_done(self):
        w, br = self.widget, self.br
        w.ui["insert_mode"] = "step"
        orig, gone = br.insert_file, []
        old_destroy, old_single = w.destroy, getattr(w, "_single", None)
        w.destroy = lambda: gone.append(len(br.inserted))

        def insert(p, keep_section=False):
            orig(p, keep_section)
            w.quit_app()
        br.insert_file = insert
        n0 = len(br.inserted)
        try:
            w.make_report("report_event")
        finally:
            br.insert_file, w.destroy = orig, old_destroy
            w._quit_later = False
        self.assertGreater(len(br.inserted) - n0, 5)
        self.assertEqual(gone, [len(br.inserted)])                                        # 다 넣은 뒤 한 번만

    def test_other_document_is_never_overwritten(self):
        """양식을 넣은 뒤 다른 문서로 옮겨 가서 다른 보고서 양식을 눌러도 그 문서를 지우고 바꾸지 않는다"""
        w, br = self.widget, self.br
        for key in ("1:2", None):                                                        # 다른 문서 / 어떤 문서인지 알 수 없음
            w.make_report("report_event")
            br.doc, br.text, br.cleared = key, "전혀 다른 문서의 중요한 글\n□ 개요\n◦ 내용", []
            try:
                w.make_report("report_project")
            finally:
                br.doc, br.text = "1:1", ""
            self.assertEqual(br.cleared, [], key)

    def test_a_few_typed_words_are_kept_when_switching_forms(self):
        """제목만 몇 글자 쓰고 다른 보고서 양식을 눌러도 쓴 글이 사라지지 않는다"""
        w, br = self.widget, self.br
        w.make_report("report_event")
        br.text = w.single_doc["sig"].replace("행사개요", "행사개요\n◦ 특별 초청 손님", 1)
        self.assertIn("특별", br.text)
        n0 = len(br.all_texts)
        try:
            w.make_report("report_project")
        finally:
            br.text = ""
        self.assertIn("특별 초청 손님", "".join(br.all_texts[n0:]))

    def test_window_never_starts_off_screen(self):
        w = self.widget
        old = (w.ui.get("x"), w.ui.get("y"))
        try:
            for x, y in ((-32000, -32000), (99999, 10), (10, 5000), (None, None)):
                w.ui["x"], w.ui["y"] = x, y
                px, py = w._start_pos()
                self.assertTrue(0 <= px < w.winfo_screenwidth() - 100 and 0 <= py < w.winfo_screenheight() - 100, (x, y, px, py))
            w.ui["x"], w.ui["y"] = 300, 120
            self.assertEqual(w._start_pos(), (300, 120))
        finally:
            w.ui["x"], w.ui["y"] = old

    def test_broken_saved_files_are_told_once(self):
        from hwpgen import profile as PR, registry
        w = self.widget
        shown = self.dialogs()
        bad = os.path.join(registry.user_dir(), "forms", "u_bad")
        os.makedirs(bad)
        with open(os.path.join(bad, "form.json"), "wb") as f:
            f.write("{깨짐".encode("cp949"))                              # utf-8 로 읽히지도 않는 파일
        with open(PR.week_file(__import__("datetime").date(2020, 1, 6)), "w", encoding="utf-8") as f:
            f.write("{{")
        try:
            PR.load_week(__import__("datetime").date(2020, 1, 6))
            registry.list_forms()
            w.tell_broken()
            w.tell_broken()
        finally:
            __import__("shutil").rmtree(bad)
            registry.list_forms()
        self.assertEqual(len(shown), 1)
        self.assertIn("u_bad", shown[0][2])
        self.assertIn("2020-01-06.broken", shown[0][2])

    def test_every_tab_fits_the_window(self):
        """어느 탭에서든 아래쪽 되돌리기·상태 줄이 보이고, 긴 탭은 끝까지 내려가 볼 수 있다"""
        w = self.widget
        w.deiconify()
        w.geometry("%dx560" % self.gui.WIDGET_W)
        try:
            for key in w.TAB_LABEL:
                w.show_tab(key)
                for _ in range(3):
                    w.update()
                bottom = w.winfo_rooty() + w.winfo_height()
                for bar in (w.undo_bar, w.status):
                    self.assertTrue(bar.winfo_ismapped() and bar.winfo_height() > 10 and bar.winfo_rooty() + bar.winfo_height() <= bottom + 1, key)
                last = []

                def walk(x):
                    for c in x.winfo_children():
                        if not c.winfo_children() and c.winfo_ismapped():
                            last.append(c)
                        walk(c)
                walk(w.body)
                for c in [c for c in w.body.winfo_children() if isinstance(c, tk.Canvas) and c.cget("yscrollcommand")]:
                    c.yview_moveto(1.0)
                w.update()
                low = max(c.winfo_rooty() + c.winfo_height() for c in last)
                self.assertLessEqual(low, w.undo_bar.winfo_rooty() + 2, key)
        finally:
            w.geometry("%dx700" % self.gui.WIDGET_W)
            w.show_tab("report")


if __name__ == "__main__":
    unittest.main()
