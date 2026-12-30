# -*- coding: utf-8 -*-
"""한글 연결부: 한글 흉내(FakeHwp)로 '쓰던 문서를 건드리지 않는지·두 번 넣지 않는지·기호를 잃지 않는지' 본다.
(진짜 한글이 있어야 알 수 있는 모양·속도는 여기서 확인하지 못한다)"""
import os
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from hwpgen import bridge as B  # noqa: E402

PLAN = "문화교육국\r\n❶ 가을 음악회 (문화유산과 홍길동 5708)\r\n◦ 일시 : 2026. 11. 10.\r\n▸ 장소 : 시청\r\n"


class Doc:
    def __init__(self, app, no, lines=("",), ctrls=(), name=""):
        self.app, self.DocumentID, self.lines, self.ctrls, self.FullName = app, no, list(lines), ["secd", "cold"] + list(ctrls), name

    def SetActive_XHwpDocument(self):
        self.app.act = self

    def Close(self, dirty):
        self.app.docs.remove(self)
        self.app.log.append(("close", self.DocumentID))
        self.app.act = self.app.docs[-1] if self.app.docs else None


class FakeHwp:
    """문서 여러 개, 본문 줄, 표 같은 개체, 커서(list, para, pos), 선택"""
    Version = "11, 0, 0, 1"

    def __init__(self, lines=("",), ctrls=(), **kw):
        self.log, self.docs, self.sel, self.pos, self.kw = [], [], "", (0, 0, 0), kw
        self.docs.append(Doc(self, 7, lines, ctrls, "내 문서.hwpx"))
        self.act = self.docs[0]
        self.HAction = types.SimpleNamespace(Run=self.run, GetDefault=lambda *a: True, Execute=self.execute)
        blank = lambda: types.SimpleNamespace(HSet=types.SimpleNamespace(SetItem=lambda *a: None))      # noqa: E731
        self.HParameterSet = types.SimpleNamespace(HInsertFile=blank(), HInsertText=blank(), HChCompose=blank(), HSecDef=blank())
        app = self

        class Docs:
            Count = property(lambda s: len(app.docs))
            Active_XHwpDocument = property(lambda s: app.act)

            def Add(s, tab):
                if kw.get("no_new"):
                    return app.act
                if kw.get("add_fails"):
                    raise RuntimeError("지원하지 않음")
                d = Doc(app, 100 + len(app.log))
                app.log.append(("new", d.DocumentID))
                app.docs.append(d)
                if not kw.get("add_stays"):                 # 새 탭을 만들어도 앞으로 나오지 않는 경우
                    app.act = d
                return d

            def FindItem(s, no):
                return next(d for d in app.docs if d.DocumentID == no)
        self.XHwpDocuments = Docs()

    # ---- 글 읽기
    def GetTextFile(self, fmt, opt):
        if fmt == "HWPML2X":
            got = self.kw.get("hwpml")
            return got(opt) if callable(got) else got
        t = self.sel if opt == "saveblock" else "\r\n".join(self.act.lines) + self.act.__dict__.get("cells", "")
        if fmt == "TEXT":                                   # 완성형에 없는 기호는 사라진다
            return "".join(c if len(c.encode("cp949", "ignore")) else "?" for c in t)
        u = self.kw.get("unicode", lambda x: "\ufeff" + x)
        return u(t)

    def InitScan(self, *a):
        self.log.append(("scan", a[0]))
        self.chunks = list(self.kw.get("chunks") or [(2, x + "\r\n") for x in self.act.lines] + [(1, "")])
        return True

    def GetText(self):
        r = self.chunks.pop(0) if len(self.chunks) > 1 else self.chunks[0]
        if isinstance(r, Exception):
            raise r
        return r

    def ReleaseScan(self):
        self.log.append(("release",))

    @property
    def HeadCtrl(self):
        if self.kw.get("no_ctrl"):
            raise RuntimeError("HeadCtrl 없음")
        c = None
        for cid in reversed(self.act.ctrls):
            c = types.SimpleNamespace(CtrlID=cid, Next=c)
        return c

    # ---- 커서·명령
    def GetPos(self):
        return self.pos

    def SetPos(self, *p):
        self.pos = tuple(p)

    def end(self):
        return 0, len(self.act.lines) - 1, len(self.act.lines[-1])

    def run(self, name):
        self.log.append(("run", name))
        if name in self.kw.get("dead", ()):
            return False
        if name == "MoveDocEnd":
            self.pos = self.end()
        elif name == "MoveDocBegin":
            self.pos = (0, 0, 0)
        elif name == "SelectAll":
            self.sel = "모두" if self.pos[0] == 0 else "칸"           # 표 칸 안에서 '모두 선택'은 그 칸만 잡는다
        elif name == "Delete":
            if self.sel == "모두":
                self.act.lines, self.act.ctrls, self.pos = [""], ["secd", "cold"], (0, 0, 0)
            elif self.typed:
                self.act.lines[-1] = self.act.lines[-1][:-len(self.typed)]
            self.sel = self.typed = ""
        elif name == "FileNew":
            self.XHwpDocuments.__class__.Add(self.XHwpDocuments, 0) if not self.kw.get("add_fails") else self._new()
        elif name == "Undo" and self.typed:
            self.act.lines[-1] = self.act.lines[-1][:-len(self.typed)]
            self.typed = ""
        return True

    typed = ""

    def _new(self):
        d = Doc(self, 200)
        self.docs.append(d)
        self.act = d

    def put(self, text):
        self.act.lines[-1] += text
        self.act.lines += [""]

    def execute(self, name, hset):
        self.log.append(("exec", name))
        if name == "InsertFile":
            if self.kw.get("insert", "ok") in ("ok", "falsy"):
                self.put("넣은 글")
            return self.kw.get("insert", "ok") == "ok"
        if name == "InsertText":
            self.act.lines[-1] += self.HParameterSet.HInsertText.Text
        return True

    def CreateAction(self, name):
        app = self

        class Act:
            def CreateSet(s):
                if name == "ComposeChars" and app.kw.get("compose") == "raise":
                    raise RuntimeError("없는 명령")
                s.items = {}
                s.SetItem = s.items.__setitem__
                return s

            def GetDefault(s, st):
                return True

            def Execute(s, st):
                app.log.append(("act", name))
                if name == "InsertFile":
                    if app.kw.get("insert") == "dead":
                        return False
                    app.put("넣은 글")
                if name == "InsertText":
                    app.typed = s.items["Text"]
                    app.act.lines[-1] += app.typed
                    app.pos = (0, app.pos[1], app.pos[2] + len(app.typed))
                    return not app.kw.get("text_falsy")
                if name == "ComposeChars":
                    app.typed = ""
                return True
        return Act()

    def Insert(self, path, fmt, arg):
        self.log.append(("Insert", fmt))
        self.put("넣은 글")

    def Open(self, path, fmt, arg):
        self.log.append(("open", self.act.DocumentID, fmt))
        if self.kw.get("open_fails"):
            return False
        self.act.lines, self.act.FullName = ["연 파일"], path
        return True

    def SaveAs(self, path, fmt, arg):
        self.log.append(("save", self.act.DocumentID, fmt))
        with open(path, "w") as f:
            f.write("x")
        return True

    def Clear(self, opt):
        self.log.append(("clear", self.act.DocumentID))
        self.act.lines = [""]


def bridge(*a, **kw):
    b = B.HwpBridge()
    b.hwp = FakeHwp(*a, **kw)
    return b, b.hwp


class ReadTests(unittest.TestCase):
    def test_symbols_survive(self):
        """TEXT 로 읽으면 ◦ ▸ ❶ 이 사라진다 → 같은 글일 때 UNICODE 쪽을 쓴다"""
        b, h = bridge(PLAN.split("\r\n"))
        self.assertEqual(b.get_all_text(), PLAN)
        h.sel = "◦ 일시 : 11. 10."
        self.assertEqual(b.get_selection_text(), "◦ 일시 : 11. 10.")

    def test_broken_unicode_reading_is_not_used(self):
        want = PLAN.replace("❶", "?").replace("◦", "?").replace("▸", "?")
        for u in (lambda t: "", lambda t: t[:5], lambda t: "\u1234" * len(t), lambda t: "\x00".join(t)[:7], lambda t: 1 / 0):
            b, h = bridge(PLAN.split("\r\n"), unicode=u)
            self.assertEqual(b.get_all_text(), want)

    def test_table_cells(self):
        """표는 HWPML 로 칸까지 읽는다(고른 곳 · 문서 전체). 표가 없으면 None, 읽히지 않으면 오류(부르는 쪽에서 글로만 옮긴다)"""
        from test_tables import cell, p, tbl, xml
        asked, t = [], tbl([cell(0, 0, "가"), cell(0, 1, "나")], [cell(1, 0, "다", cs=2)])
        b, h = bridge(hwpml=lambda opt: asked.append(opt) or xml(p("글") + t))
        got = b.get_blocks("글\r\n가\r\n나\r\n다")
        self.assertEqual((got[0], [(c.r, c.c, c.cs, c.lines) for c in got[1].cells]), ("글", [(0, 0, 1, ["가"]), (0, 1, 1, ["나"]), (1, 0, 2, ["다"])]))
        b.get_blocks("글 가 나 다", True)
        self.assertEqual(asked, ["saveblock", ""])
        self.assertIsNone(bridge(hwpml=xml(p("글")))[0].get_blocks("글"))
        for bad in (None, "", "글", lambda opt: 1 / 0):
            with self.assertRaises((ValueError, ZeroDivisionError)):
                bridge(hwpml=bad)[0].get_blocks("글")

    def test_no_selection(self):
        b, h = bridge(["글"], chunks=[(101, "")])
        self.assertEqual(b.get_selection_text(), "")

    def test_scan_always_ends(self):
        for chunks, want in (([(2, "가\r\n"), (3, "나\r\n"), (1, "다"), (2, "x")], "가\r\n나\r\n다"), ([(2, "가"), (0, "")], "가"),
                             ([(101, "")], ""), ([(2, "가"), (102, "")], "가"), ([(2, "")], "")):
            b, h = bridge(chunks=chunks)
            self.assertEqual(b.get_text(), want, chunks)
            self.assertEqual(h.log[-1], ("release",))
        b, h = bridge(chunks=[(2, "가"), RuntimeError("끊김")])
        with self.assertRaises(B.BridgeError):
            b.get_text()
        self.assertEqual(h.log[-1], ("release",))

    def test_scanned_selection_has_single_line_breaks(self):
        b, h = bridge(chunks=[(2, "가"), (3, "나\r\n"), (3, "다"), (0, "")])
        self.assertEqual(b.get_selection_text(), "가나\r\n다\r\n")


class EmptyDocTests(unittest.TestCase):
    def test_document_with_only_a_table_is_not_empty(self):
        """'시장님 보고'처럼 글이 표 안에만 있는 양식을 넣은 문서를 빈 문서로 보면 쪽 여백을 바꾸고 붙여 넣어 버린다"""
        for lines, ctrls, want in (([""], (), True), (["", "", " "], (), True), (["글"], (), False), ([""], ("tbl",), False), ([""], ("tbl ",), False),
                                   ([""], ("gso",), False), ([""], ("pgnp", "head", "foot"), True), ([""], ("pgnp", "eqed"), False)):
            b, h = bridge(lines, ctrls)
            self.assertEqual(b.is_empty_doc(), want, (lines, ctrls))

    def test_text_alone_decides_when_controls_are_unknown(self):
        self.assertTrue(bridge([""], no_ctrl=True)[0].is_empty_doc())
        self.assertFalse(bridge(["글"], no_ctrl=True)[0].is_empty_doc())

    def test_clear_whole_document_from_inside_a_cell(self):
        b, h = bridge(["글", "글"], ("tbl",))
        h.pos = (12, 0, 0)                                      # 커서가 표 칸 안
        self.assertTrue(b.clear_target(True))
        self.assertEqual((h.act.lines, h.act.ctrls), ([""], ["secd", "cold"]))

    def test_clear_reports_failure(self):
        b, h = bridge(["글"], dead=("Delete",))
        self.assertFalse(b.clear_target(True))


class InsertTests(unittest.TestCase):
    def count(self, h):
        return sum(x.count("넣은 글") for x in h.act.lines)

    def test_inserted_once(self):
        for how, want in (("ok", 1), ("falsy", 1), ("no", 1), ("dead", 1)):     # 성공/들어갔는데 거짓값/첫 방법이 안 됨/두 방법이 안 됨
            for lines, pos in (([""], (0, 0, 0)), (["앞 글", "뒤 글"], (0, 0, 0)), (["앞 글"], (0, 0, 3))):
                b, h = bridge(lines, insert=how)
                h.pos = pos
                b.insert_file("a.hwpx")
                self.assertEqual(self.count(h), want, (how, lines))

    def test_real_failure_after_success_is_retried(self):
        b, h = bridge([""], insert="ok")
        b.insert_file("a.hwpx")
        h.kw["insert"] = "no"
        b.insert_file("a.hwpx")
        self.assertEqual(self.count(h), 2)

    def test_text_is_typed_once(self):
        b, h = bridge([""], text_falsy=True)
        b.insert_text("★")
        self.assertEqual(h.act.lines, ["★"])

    def test_compose_reports_when_typing_fails(self):
        b, h = bridge(["앞"])

        def no(*a):
            raise RuntimeError("안 됨")
        h.CreateAction = no
        h.HAction.GetDefault = no
        with self.assertRaises(B.BridgeError):
            b.compose_chars("12", 3)
        self.assertEqual(h.act.lines, ["앞"])

    def test_compose_failure_leaves_no_text(self):
        b, h = bridge(["앞"], compose="raise")
        b.compose_chars("12", 3)
        self.assertEqual(h.act.lines, ["앞"])                    # 겹치기용으로 써 넣은 '12' 가 남지 않는다
        self.assertIn(("exec", "ComposeChars"), h.log)


class OtherDocumentTests(unittest.TestCase):
    """새 문서로 열기 · .hwp 변환 · 엔진 검증은 쓰던 문서를 절대 건드리지 않는다"""

    def setUp(self):
        self.dst = os.path.join(tempfile.mkdtemp(), "out.hwpx")

    def mine(self, h):
        d = h.docs[0]
        self.assertEqual((d.DocumentID, d.lines, d.FullName), (7, ["쓰던 글"], "내 문서.hwpx"))
        for x in h.log:
            if x[0] in ("open", "save", "clear", "close"):
                self.assertNotEqual(x[1], 7, h.log)

    def test_open_file_in_a_new_document(self):
        for kw in ({}, {"add_stays": True}, {"add_fails": True}):
            b, h = bridge(["쓰던 글"], **kw)
            b.open_file("a.hwpx")
            self.mine(h)
            self.assertEqual((len(h.docs), h.act.lines), (2, ["연 파일"]), kw)

    def test_nothing_is_opened_over_my_document(self):
        for f in (lambda b: b.open_file("a.hwpx"), lambda b: b.convert_to_hwpx("a.hwp", self.dst), lambda b: b.scratch_build({"blocks": []}, {}, None, self.dst)):
            b, h = bridge(["쓰던 글"], no_new=True)
            with self.assertRaises(B.BridgeError):
                f(b)
            self.mine(h)

    def test_failed_open_leaves_no_blank_document(self):
        b, h = bridge(["쓰던 글"], open_fails=True)
        with self.assertRaises(B.BridgeError):
            b.open_file("a.hwpx")
        self.mine(h)
        self.assertEqual((len(h.docs), h.act.DocumentID), (1, 7))

    def test_convert_returns_to_my_document(self):
        for kw in ({}, {"open_fails": True}):
            b, h = bridge(["쓰던 글"], **kw)
            h.docs.append(Doc(h, 8, ["다른 문서"]))
            if kw:
                with self.assertRaises(B.BridgeError):
                    b.convert_to_hwpx("a.hwp", self.dst)
            else:
                self.assertEqual(b.convert_to_hwpx("a.hwp", self.dst), os.path.abspath(self.dst))
                self.assertTrue(os.path.exists(self.dst))
            self.mine(h)
            self.assertEqual(([d.DocumentID for d in h.docs], h.act.DocumentID), ([7, 8], 7))

    def test_document_key_changes_with_connection(self):
        """한글을 껐다 켜면 문서 번호가 같아도 다른 문서다"""
        b, h = bridge(["글"])
        k = b.doc_key()
        self.assertTrue(k)
        self.assertEqual(b.doc_key(), k)
        self.reconnect(b, FakeHwp(["글"]))
        self.assertNotEqual(b.doc_key(), k)
        b.hwp = None
        self.assertIsNone(b.doc_key())

    def test_busy_is_not_disconnected(self):
        """한글에 대화 상자가 떠 있어 잠깐 거절한 것은 끊긴 것이 아니다(문서 번호가 그대로여야 쓴 글을 옮길 수 있다)"""
        class Busy(Exception):
            hresult = -2147418111

        class Gone(Exception):
            hresult = -2147023174

        class H(FakeHwp):
            err = None

            @property
            def Version(self):
                if self.err:
                    raise self.err
                return "11"
        b = B.HwpBridge()
        b.hwp = h = H(["글"])
        key = b.doc_key()
        H.err = Busy()
        self.assertTrue(b.connected and b.busy)
        with self.assertRaises(B.BridgeError) as c:
            b.insert_file("a.hwpx")
        self.assertIn("대화 상자", str(c.exception))
        H.err = None
        self.assertTrue(b.connected and not b.busy)
        self.assertEqual((b.doc_key(), h.act.lines), (key, ["글"]))
        H.err = Gone()
        self.assertFalse(b.connected)

    def reconnect(self, b, hwp):
        """가짜 pywin32 로 connect() 를 그대로 돌린다"""
        hwp.XHwpWindows = types.SimpleNamespace(Item=lambda i: types.SimpleNamespace(Visible=False))
        hwp.modules = []
        hwp.RegisterModule = lambda kind, name: hwp.modules.append((kind, name)) or name == "내모듈"
        mk = types.SimpleNamespace(GetDisplayName=lambda *a: "!HwpObject.110.1")
        rot = types.SimpleNamespace(EnumRunning=lambda: [mk], GetObject=lambda m: types.SimpleNamespace(QueryInterface=lambda i: hwp))
        pc = types.SimpleNamespace(GetRunningObjectTable=lambda: rot, CreateBindCtx=lambda n: None, IID_IDispatch=0)
        wc = types.ModuleType("win32com.client")
        wc.Dispatch = lambda o: o
        top = types.ModuleType("win32com")
        top.client = wc
        old, old_win, old_mods = dict(sys.modules), B.IS_WIN, B.security_modules
        sys.modules.update({"pythoncom": pc, "win32com": top, "win32com.client": wc})
        B.IS_WIN, B.security_modules = True, lambda: ["없는모듈", "내모듈", "그다음"]
        try:
            b.connect(launch=False)
        finally:
            B.IS_WIN, B.security_modules = old_win, old_mods
            for n in ("pythoncom", "win32com", "win32com.client"):
                sys.modules.pop(n, None)
                if n in old:
                    sys.modules[n] = old[n]
        return hwp

    def test_security_module_is_registered_the_documented_way(self):
        """보안 승인 창을 없애는 모듈 등록: RegisterModule("FilePathCheckDLL", 등록된 이름)"""
        h = self.reconnect(B.HwpBridge(), FakeHwp())
        self.assertEqual(h.modules, [("FilePathCheckDLL", "없는모듈"), ("FilePathCheckDLL", "내모듈")])


if __name__ == "__main__":
    unittest.main()
