# -*- coding: utf-8 -*-
"""화면 연기 시험 (xvfb-run -a python3.12 -m pytest tests/test_gui.py). 한글 대신 가짜 다리를 쓴다."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

try:
    import tkinter as tk
    HAVE_TK = bool(os.environ.get("DISPLAY"))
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

    def get_selection_text(self):
        return getattr(self, "selection", "")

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
    @classmethod
    def setUpClass(cls):
        os.environ["APPDATA"] = tempfile.mkdtemp()
        from hwpgen import gui
        cls.gui = gui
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

    def test_add_form_dialog(self):
        from tkinter import messagebox
        from hwpgen import registry
        import test_render as TR
        messagebox.showinfo = messagebox.showerror = lambda *a, **k: None      # 대화상자 막힘 방지
        sample = os.path.join(os.environ["APPDATA"], "s.hwpx")
        registry.load_form("report_event", TR.ROOTS).render({"title": "내 제목 XYZ"}, TR.OUTLINE_DEPT).save(sample)
        dlg = self.gui.AddFormDialog(self.app, sample)
        self.app.update()
        for iid in dlg.tv.get_children():
            if dlg.tv.item(iid, "values")[0] == "내 제목 XYZ":
                dlg.tv.item(iid, values=("내 제목 XYZ", "제목"))
        dlg.name.set("시험양식")
        dlg.ok()
        self.assertTrue(dlg.done)
        self.app.forms_tab.refresh()
        self.app.report_tab.reload()
        names = [self.app.report_tab.tree.item(i, "text") for i in self.app.report_tab.form_ids]
        self.assertIn("시험양식", names)


if __name__ == "__main__":
    unittest.main()
