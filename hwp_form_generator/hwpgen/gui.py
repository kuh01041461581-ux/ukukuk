# -*- coding: utf-8 -*-
"""옆 창(사이드 패널) 화면.

한글 창 옆에 붙여 두고: 양식을 고르고 → 칸을 채우고 → [한글에 넣기] 를 누르면
글꼴·글자 크기·자간·들여쓰기·표가 양식 그대로 한꺼번에 들어간다.
탭: ① 보고서  ② 주간 업무(주간업무계획·주요일정)  ③ 양식 관리(내 양식 추가)
"""
import collections
import datetime
import json
import os
import re
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import blocktools as BT
from . import bridge as B
from . import framefill
from . import profile as PR
from . import registry, weekly
from .symbols import SYMBOL_GROUPS
from . import compose as CMP
from . import textfmt as T
from .package import Package, HP, ptext

PANEL_W = 470
FONT = ("맑은 고딕", 10)
FONT_B = ("맑은 고딕", 10, "bold")
FONT_S = ("맑은 고딕", 9)
ACCENT = "#1f4e8c"


def safe_name(text, default="양식"):
    """파일 이름에 못 쓰는 글자(\\ / : * ? " < > | 줄바꿈)를 빼고, 너무 길면 줄인다"""
    s = re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", text or "")).strip(" .")
    return s[:60].strip(" .") or default


def tmp_hwpx(prefix, reserve=True):
    """아직 없는 임시 파일 이름(같은 이름을 쓰면 한글이 붙잡고 있는 앞 파일과 부딪힌다).
    프로그램이 둘 떠 있어도 같은 이름을 고르지 않게 빈 파일을 만들어 맡아 둔다(reserve=False: 이름만 — 한글이 직접 저장할 파일)"""
    d = os.path.join(tempfile.gettempdir(), "HwpFormGenerator")
    os.makedirs(d, exist_ok=True)
    base = os.path.join(d, "%s_%s" % (safe_name(prefix), datetime.datetime.now().strftime("%H%M%S")))
    path, i = base + ".hwpx", 1
    while True:
        try:
            if reserve:
                os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return path
            if not os.path.exists(path):
                return path
        except FileExistsError:
            pass
        i += 1
        path = "%s_%d.hwpx" % (base, i)


def read_text_file(path):
    """글 파일(.txt) 읽기: 메모장의 ANSI(cp949)·UTF-8·유니코드 저장을 모두 알아본다"""
    with open(path, "rb") as f:
        raw = f.read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    for enc in ("utf-8-sig", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("cp949", "replace")


def to_hwpx(app, path):
    """옛 형식(.hwp)이면 열려 있는 한글로 hwpx 로 바꾼 파일 이름을, 아니면 그대로"""
    if not path.lower().endswith(".hwp"):
        return path
    try:
        if not app.bridge.connected:
            app.bridge.connect(launch=False)
        return app.bridge.convert_to_hwpx(path, tmp_hwpx("convert", reserve=False))
    except Exception as e:                               # noqa: BLE001
        write_error_log("convert", e)
        raise ValueError("%s\n\n한글을 열어 둔 상태에서 다시 하시거나, 한글에서 '다른 이름으로 저장 → HWPX' 로 저장한 파일을 고르세요." % e)


def write_error_log(what, exc):
    """오류가 나면 자세한 내용을 %APPDATA%\\HwpFormGenerator\\error.log 에 남긴다(어느 양식·몇 번째 조각에서 어떤 오류인지)"""
    import traceback
    try:
        p = os.path.join(registry.user_dir(), "error.log")
        if os.path.exists(p) and os.path.getsize(p) > 1000000:      # 계속 커지지 않게 1MB 가 넘으면 앞 기록 하나만 남긴다
            os.replace(p, os.path.join(registry.user_dir(), "error_old.log"))
        with open(p, "a", encoding="utf-8") as f:
            f.write("[%s] %s  (버전 %s)\n%s\n" % (datetime.datetime.now().isoformat(timespec="seconds"), what, registry.version(),
                                              "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))))
        return p
    except Exception:                                    # noqa: BLE001
        return ""


OFFICIAL_BODY = ("수신  (수신처)\r\n(경유)\r\n제목  (제목)\r\n\r\n1. 관련: (관련 근거)\r\n\r\n2. (본문 내용)\r\n\r\n"
                 "  가. (세부 내용)\r\n\r\n  나. (세부 내용)\r\n\r\n3. 붙임: 1부.  끝.")
OFFICIAL_REPLY = ("수신  (수신처)\r\n(경유)\r\n제목  (제목) 회신\r\n\r\n1. (문서번호, 날짜)와 관련입니다.\r\n\r\n"
                  "2. 위 호와 관련하여 아래와 같이 회신합니다.\r\n\r\n  가. (회신 내용)\r\n\r\n  나. (회신 내용)\r\n\r\n3. 붙임: 1부.  끝.")


class Output:
    """만든 문서를 어디로 보낼지: 한글에 끼우기 / 새 문서로 열기 / 파일 저장"""

    def __init__(self, app):
        self.app = app

    def insert(self, pkg, prefix, replace=None, fid=None, done=None):
        """열려 있는 한글 문서의 커서 위치에 서식째 넣는다(새 문서는 만들지 않음).
        prefix: 파일 이름·기록에 쓸 이름 / fid: 양식 id(없으면 prefix) / done: 다 넣은 뒤 보여 줄 말
        - 샘플의 쪽 설정(secPr)은 빼서 문서 중간에서 쪽·여백이 바뀌지 않게 한다. 빈 문서일 때만 샘플 용지·여백을 적용.
        - 기본은 문단 단위로 차례대로 넣어 '입력되는' 느낌을 준다(더보기에서 '한 번에'로 바꿀 수 있음)."""
        app, br = self.app, self.app.bridge
        if not br.connected:
            try:
                br.connect(launch=False)
            except Exception:                            # noqa: BLE001
                pass
        if not br.connected:
            messagebox.showwarning("한글에 넣기", "열려 있는 한글에 연결하지 못했어요.\n"
                                   "한글을 열고 문서를 띄운 뒤 다시 눌러 주세요.")
            return
        if getattr(br, "busy", False):               # 저장·찾기 같은 창이 떠 있으면 넣다가 반만 들어갈 수 있다
            app.say("한글에 열려 있는 대화 상자를 닫고 다시 눌러 주세요", ok=False)
            return
        from .package import page_setup_of, strip_section_props, split_chunks, with_lead_blank, with_tail_blank
        if replace and br.clear_target(replace == "all") is False:       # 이미 쓴 글을 이 양식으로 바꿔 넣기: 먼저 그 글(선택 또는 전체)을 지운다
            app.say("먼저 쓴 글을 지우지 못해서 넣지 않았어요 — 글을 지우고 다시 눌러 주세요", ok=False)
            return
        page = page_setup_of(pkg)
        empty = br.is_empty_doc()
        keep_section = False                         # 파일의 구역 설정(secPr)은 가져오지 않는다 — 가져오면 한글이 구역을 나눠 맨 앞에 빈 쪽 한 장이 생긴다
        if empty:                                    # 빈 문서의 첫 양식은 첫 쪽에서 바로 시작(맨 앞 '쪽 나눔' 때문에 한 쪽이 비지 않게)
            for p0 in pkg.section(0).findall(HP + "p")[:2]:
                if p0.get("pageBreak") == "1":
                    p0.set("pageBreak", "0")
        if empty and page and not br.apply_page_setup(page):   # 쪽 여백은 한글의 쪽 설정 명령으로 맞춘다(구역을 나누지 않고)
            app.say("쪽 여백을 맞추지 못했어요 — 한글 파일 > 편집 용지에서 확인해 주세요", ok=False)
        strip_section_props(pkg)                     # 이미 내용이 있는 문서의 쪽 설정도 건드리지 않는다
        from .package import trim_trailing_blanks, trim_leading_pagebreak_blanks, big_tables_own_page, starts_new_page
        from .pagecheck import fit_page_tables
        fit_page_tables(pkg)                         # 제목+큰 표가 한 쪽을 넘으면 표 줄 높이를 줄여 한 쪽에(제목만 한 쪽 차지하는 것 방지)
        big_tables_own_page(pkg)                     # 쪽만 한 큰 표는 새 쪽에서(사이의 빈 줄만 다음 쪽에 남는 빈 쪽 방지)
        trim_trailing_blanks(pkg)                    # 끝의 빈 문단은 빼서 쪽이 넘치지 않게(빈 쪽 방지)
        trim_leading_pagebreak_blanks(pkg)           # '빈 문단 + 쪽 나눔'으로 시작하는 양식의 빈 쪽 방지
        # 차례대로 입력은 커서가 문서 맨 끝일 때(빈 문서 포함)만: 매번 끝에 붙여 순서가 절대 뒤집히지 않게 한다.
        # 문서 중간에 넣을 때는 한 번에 넣어 순서를 지킨다.
        at_end = empty or br.at_doc_end()
        step = app.ui.get("insert_mode", "step") == "step" and at_end
        replace_partial = replace == "selection"
        top = False
        if not empty:
            br.prepare_insert(at_end)                # 앞 내용과 한 줄로 붙지 않게 새 줄에서 시작
            first = pkg.section(0).findall(HP + "p")[:1]
            if first and first[0].get("pageBreak") == "1" and hasattr(br, "at_page_top"):
                top = br.at_page_top()               # 이미 새 쪽 맨 위에 있으면 '쪽 나눔'을 빼서 빈 쪽이 생기지 않게
            if top:
                first[0].set("pageBreak", "0")
            elif not starts_new_page(pkg):
                with_lead_blank(pkg)                 # 첫 문단이 앞 문단의 모양을 물려받지 않게 빈 받침 문단 하나
                                                     # (쪽 나눔으로 시작하는 양식은 새 쪽에서 시작하므로 받침 문단이 필요 없고, 앞 쪽이 꽉 찼을 때 빈 쪽이 되기도 한다)
        from .pagecheck import estimate_height, DEFAULT_BODY
        try:
            full = estimate_height(pkg) >= 0.88 * DEFAULT_BODY[0]
        except Exception:                            # noqa: BLE001
            full = False
        if not full:                                 # 쪽을 거의 채우는 양식 뒤의 빈 줄은 새 쪽으로 넘어가 빈 쪽이 되므로 붙이지 않는다
            with_tail_blank(pkg)                     # 끝에 빈 줄: 커서가 새 줄에 놓여 다음 ◦가 붙지 않는다
        pkg.fix_secpr_refs()
        pkg.prune_header()                           # 안 쓰는 서식을 덜어 낸 뒤 쪼갠다 — 조각마다 큰 서식표를 한글이 다시 읽지 않게
        chunks = split_chunks(pkg) if step else [pkg]
        n = len(chunks)
        i = 0
        try:
            for i, ch in enumerate(chunks, 1):
                if step:
                    br.move_doc_end()                # 매번 문서 끝에 붙인다(앞 조각이 남긴 받침 문단에 합쳐짐)
                self._insert_chunk(ch, prefix, br, keep_section and i == 1)
                if n > 1:
                    app.say("입력 중… %d/%d" % (i, n))
                    app.update()
                    time.sleep(app.ui.get("insert_delay", min(0.45, max(0.12, 3.0 / n))))
            app.say(done or "열려 있는 문서의 커서 위치에 넣었어요")
            # 빈 문서에 양식 하나를 넣은 상태라면 기억해 둔다 → 다른 보고서 양식을 누르면 쓴 내용을 그 양식으로 옮겨 준다
            app.last_insert = {"fid": prefix, "steps": n + (1 if (empty and page) else 0) + (1 if replace else 0), "undone": False}
            sig = re.sub(r"\s+", "", ptext(pkg.section(0)))
            app.single_doc = {"fid": fid or prefix, "key": br.doc_key() if hasattr(br, "doc_key") else None, "sig": sig} if (empty and not replace_partial) else None
        except Exception as e:                       # noqa: BLE001
            log = write_error_log("insert %s chunk %d/%d step=%s" % (prefix, i, n, step), e)
            try:                                     # 실패한 양식 파일을 그대로 남겨 두면 원인을 정확히 볼 수 있다
                d = os.path.dirname(log) if log else tempfile.gettempdir()
                pkg.save(os.path.join(d, "failed_%s.hwpx" % safe_name(prefix)))
                chunks[max(0, i - 1)].save(os.path.join(d, "failed_%s_chunk%d.hwpx" % (safe_name(prefix), i)))
            except Exception:                        # noqa: BLE001
                pass
            left = ""
            if replace:
                left = "먼저 쓴 글은 지워진 상태예요. 한글에서 Ctrl+Z 를 누르면 되살아나요.\n\n"
            elif i > 1:
                left = "양식 앞부분만 들어갔어요. 한글에서 Ctrl+Z 로 지울 수 있어요.\n\n"
            if messagebox.askyesno("한글에 넣기", "%s\n\n(%s)\n\n%s이 양식을 새 문서로 열어 드릴까요?\n오류 기록: %s" % (
                    e, prefix, left, log)):
                try:
                    self.open_new(pkg, prefix)
                except Exception as e2:              # noqa: BLE001
                    write_error_log("open_new %s" % prefix, e2)
                    messagebox.showerror("한글에서 열기", str(e2))

    def _insert_chunk(self, ch, prefix, br, keep_section):
        path = tmp_hwpx(prefix)
        try:
            br.insert_file(ch.save(path), keep_section=keep_section)
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    def open_new(self, pkg, prefix, path=None):
        path = path or pkg.save(tmp_hwpx(prefix))
        br = self.app.bridge
        try:
            if br.connected:
                br.open_file(path)
                self.app.say("새 문서로 열었어요 — '다른 이름으로 저장'으로 저장해 주세요")
                return
        except B.BridgeError as e:
            write_error_log("open_new %s" % prefix, e)
            messagebox.showwarning("한글에서 열기", str(e))
        if hasattr(os, "startfile"):
            os.startfile(path)            # 윈도우: 연결된 프로그램(한글)으로 열기
            self.app.say("한글로 열었어요")
        else:
            messagebox.showinfo("만들었어요", "한글이 없는 환경이라 파일만 만들었어요:\n%s" % path)

    def save_as(self, pkg, prefix):
        path = filedialog.asksaveasfilename(defaultextension=".hwpx", filetypes=[("한글 문서", "*.hwpx")],
                                            initialfile="%s.hwpx" % safe_name(prefix))
        if not path:
            return
        try:
            pkg.save(path)
        except Exception as e:                           # noqa: BLE001
            write_error_log("save_as", e)
            messagebox.showerror("파일로 저장", "저장하지 못했어요.\n(같은 이름의 문서가 한글에 열려 있으면 닫고 다시 해 주세요)\n\n%s" % e)
            return
        self.app.say("저장했어요: %s" % path)


# ===================================================================== 보고서 탭
class LinesVar:
    """여러 줄 칸(추진방향 표처럼 글이 든 표)을 한 줄 칸의 StringVar 처럼 읽고 쓴다"""
    def __init__(self, master, height=7):
        self.box = tk.Text(master, width=34, height=height, wrap="word", font=FONT_S, undo=True)

    def get(self):
        return self.box.get("1.0", "end-1c")

    def set(self, text):
        self.box.delete("1.0", "end")
        self.box.insert("1.0", text)
        self.box.edit_reset()


class ReportTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app
        self.form = None
        self.vars = {}
        self.form_ids = {}
        self._base, self._base_body = {}, ""             # 양식이 처음에 채워 준 값(사용자가 고친 것과 구별하려고)
        self._typed = {}                                 # 사용자가 고친 칸 {key: 값} — 다른 양식을 눌러도 잃지 않게
        ttk.Label(self, text="① 양식을 고르세요", font=FONT_B).pack(anchor="w")
        self.tree = ttk.Treeview(self, show="tree", height=6, selectmode="browse")
        self.tree.pack(fill="x", pady=(2, 6))
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.note = ttk.Label(self, text="", font=FONT_S, foreground="#555", wraplength=PANEL_W - 40, justify="left")
        self.note.pack(anchor="w")
        ttk.Label(self, text="② 칸을 채우세요", font=FONT_B).pack(anchor="w", pady=(6, 0))
        self.fields = ttk.Frame(self)
        self.fields.pack(fill="x")
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(8, 0))
        ttk.Label(bar, text="③ 본문 (□ 제목 · ◦ 항목: 값 · - 세부 · | 표 |)", font=FONT_B).pack(side="left")
        ttk.Button(bar, text="입력 방법", width=8, command=self.help).pack(side="right")
        tools = ttk.Frame(self)
        tools.pack(fill="x", pady=2)
        for txt, ins in (("□ 제목", "\n□ "), ("◦ 항목", "\n◦ "), ("- 세부", "\n  - "), ("일시·장소", "\n◦ 일시: \n◦ 장소: "),
                         ("표 2칸", "\n| 구 분 | 내 용 |\n| | |"), ("표 3칸", "\n| 시 간 | 내 용 | 비 고 |\n| | | |")):
            ttk.Button(tools, text=txt, width=7 if len(txt) < 6 else 8, command=lambda s=ins: self.insert(s)).pack(side="left", padx=1)
        self.body = tk.Text(self, height=14, wrap="word", font=FONT, undo=True)
        self.body.pack(fill="both", expand=True, pady=4)
        btns = ttk.Frame(self)
        btns.pack(fill="x")
        ttk.Button(btns, text="한글에 넣기 (커서 위치)", command=lambda: self.go("insert")).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(btns, text="새 문서로", command=lambda: self.go("open")).pack(side="left", padx=1)
        ttk.Button(btns, text="파일로 저장", command=lambda: self.go("save")).pack(side="left", padx=1)
        self.reload()

    def reload(self):
        cur = self.form.id if self.form else None
        self.tree.delete(*self.tree.get_children())
        self.form_ids.clear()
        groups = {}
        for fid, folder, meta in registry.list_forms():
            if meta["kind"] != "report":
                continue
            g = meta.get("audience", "기타")
            if g not in groups:
                groups[g] = self.tree.insert("", "end", text=g, open=True)
            item = self.tree.insert(groups[g], "end", text=meta["name"])
            self.form_ids[item] = fid
        if self.form_ids:
            pick = next((i for i, fid in self.form_ids.items() if fid == cur), None) or next(iter(self.form_ids))
            self.tree.selection_set(pick)
            self.tree.see(pick)

    def on_select(self, _e=None):
        sel = self.tree.selection()
        if not sel or sel[0] not in self.form_ids:
            return
        form = registry.load_form(self.form_ids[sel[0]])
        self._typed.update({k: v.get() for k, v in self.vars.items() if v.get() != self._base.get(k)})
        body = self.body.get("1.0", "end-1c")
        wrote = bool(self.form) and body.strip() != self._base_body.strip() and bool(body.strip())      # 본문을 고쳐 썼으면 그대로 둔다
        self.form = form
        self.note.config(text=self.form.meta.get("note", ""))
        for w in self.fields.winfo_children():
            w.destroy()
        self.vars, self._base = {}, {}
        prof = PR.load_profile()
        for i, f in enumerate(self.form.fields):
            many = f.get("type") == "boxes"                           # 글이 든 표: 칸 제목 줄 아래에 '- 세부' 줄
            ttk.Label(self.fields, text=f["label"] + ("\n(칸 제목 아래\n '- 세부')" if many else ""), font=FONT_S).grid(row=i, column=0, sticky="nw" if many else "w", pady=1)
            v = LinesVar(self.fields) if many else tk.StringVar()
            val = ""
            dv = f.get("default")
            if dv in ("today", "target_monday"):
                val = self.app.default_value(dv) if hasattr(self.app, "default_value") else datetime.date.today().isoformat()
            elif dv:
                val = dv
            if f.get("profile") and prof.get("autofill", True):
                val = PR.profile_value(prof, f["profile"]) or val
            self._base[f["key"]] = val
            v.set(self._typed.get(f["key"], val))
            self.vars[f["key"]] = v
            (v.box if many else ttk.Entry(self.fields, textvariable=v, width=34)).grid(row=i, column=1, sticky="ew", padx=4, pady=1)
        self.fields.columnconfigure(1, weight=1)
        plain = self.form.meta.get("style", {}).get("body_mode") == "plain"
        self._base_body = "" if plain else (self.form.meta.get("starter") or T.DEFAULT_STARTER)
        if not wrote:
            self.body.delete("1.0", "end")
            self.body.insert("1.0", self._base_body)
            self.body.edit_reset()

    def insert(self, s):
        self.body.insert("insert", s)
        self.body.focus_set()

    def help(self):
        messagebox.showinfo("본문 입력 방법", (
            "□ 행사개요          → 제목 줄 (양식의 □ 모양으로)\n"
            "◦ 일시: 2026. 11. 4.(수) 13:00   → 항목 (이름은 자동으로 '일    시' 처럼 맞춰요)\n"
            "◦ 그냥 글            → 이름 없는 항목\n"
            "- 세부 내용          → 하위 항목\n"
            "| 시 간 | 내 용 |    → 표 (첫 줄이 머리, 줄마다 | 로 칸 나눔)\n"
            "| 등록 및 개회 |      → 한 칸만 쓰면 줄 전체 합친 칸\n"
            "표 칸 안에서 줄 바꿈은 <br>\n\n"
            "※ 표는 양식에 있는 표 모양을 그대로 써요. 양식에 없는 칸 수도 비슷한 모양으로 만들어져요."))

    def values(self):
        return {k: v.get() for k, v in self.vars.items()}

    def go(self, how):
        if not self.form:
            return
        try:
            pkg = self.form.render(self.values(), self.body.get("1.0", "end") if self.form.meta.get("has_body", True) else "")
        except Exception as e:                      # noqa: BLE001
            write_error_log("report_tab %s" % self.form.id, e)
            messagebox.showerror("만들 수 없어요", str(e))
            return
        title = self.vars["title"].get() if "title" in self.vars else ""
        name = safe_name(title, "") [:40].strip() or safe_name(self.form.name)
        out, fid = self.app.out, self.form.id
        {"insert": lambda: self.app.busy(lambda: out.insert(pkg, name, fid=fid)),
         "open": lambda: out.open_new(pkg, name), "save": lambda: out.save_as(pkg, name)}[how]()


# ===================================================================== 주간 업무 탭
class ItemDialog(tk.Toplevel):
    """일정 하나를 적거나 고치는 창. week_start: 작성하는 주의 월요일(연도 없이 적은 날짜를 그 주에 가까운 해로 읽는다)"""

    WHEN = ("date", "end_date", "time", "end_time")

    def __init__(self, master, item=None, week_start=None, org_default=""):
        super().__init__(master)
        self.title("업무 항목")
        self.transient(master)
        self.grab_set()
        self.result = None
        self.item = dict(item or {})
        self.base = week_start
        it = self.item
        prof = PR.load_profile()
        self.v = {}
        rows = [("title", "행사·업무명"), ("date", "날짜 (2026-11-09, 11. 9.)"), ("end_date", "끝나는 날짜 (기간이면)"), ("time", "시작 시각 (10:00)"),
                ("end_time", "끝나는 시각 (선택)"), ("when_note", "일시 뒤에 적을 말 (예정 등)"), ("place", "장소"), ("dept", "부서"), ("staff", "담당자"),
                ("phone", "내선"), ("attend", "국장님 (참석 등)"), ("note", "주요일정 비고")]
        defaults = {"dept": prof.get("dept", ""), "staff": prof.get("staff_name", ""), "phone": prof.get("staff_ext", ""),
                    "date": week_start.isoformat() if week_start else ""}
        for i, (k, lab) in enumerate(rows):
            ttk.Label(self, text=lab).grid(row=i, column=0, sticky="w", padx=8, pady=2)
            var = tk.StringVar(value=it.get(k) or (defaults.get(k, "") if not item else ""))
            self.v[k] = var
            e = ttk.Entry(self, textvariable=var, width=36)
            e.grid(row=i, column=1, padx=8, pady=2)
            e.bind("<Return>", lambda _e: self.ok())
            if i == 0:
                e.focus_set()
        self._first = {k: v.get().strip() for k, v in self.v.items()}
        n = len(rows)
        if it.get("when_raw"):                                    # 날짜가 여럿이라 옮겨 적지 못한 일정: 적힌 글 그대로 나온다
            ttk.Label(self, text="일시는 적힌 글 그대로 나와요: %s\n(위의 날짜·시각을 고치면 고친 값으로 나와요)" % it["when_raw"], font=FONT_S, foreground="#555",
                      wraplength=430, justify="left").grid(row=n, column=0, columnspan=2, sticky="w", padx=8, pady=2)
            n += 1
        ttk.Label(self, text="그 밖의 줄\n(이름: 값, 한 줄씩)").grid(row=n, column=0, sticky="nw", padx=8)
        self.extra = tk.Text(self, width=36, height=6, font=FONT)
        extra = it.get("extra") or "\n".join("%s: %s" % (l, v) for l, v in it.get("lines") or [])
        self.extra.insert("1.0", extra)
        self.extra.grid(row=n, column=1, padx=8, pady=2)
        self.imp = tk.BooleanVar(value=bool(it.get("important")))
        ttk.Checkbutton(self, text="주요일정에서 노랗게 강조 (시장·부시장 참석 등)", variable=self.imp).grid(
            row=n + 1, column=1, sticky="w", padx=8)
        bar = ttk.Frame(self)
        bar.grid(row=n + 2, column=0, columnspan=2, pady=8)
        ttk.Button(bar, text="확인", command=self.ok).pack(side="left", padx=4)
        ttk.Button(bar, text="취소", command=self.destroy).pack(side="left")
        self.bind("<Escape>", lambda _e: self.destroy())

    def _when(self, d):
        """날짜·시각 칸을 읽어 d 를 고른다. 날짜 칸에 '11. 9.(월) 14:00 ~ 16:00' 처럼 한꺼번에 적어도 된다. 읽지 못하면 ValueError"""
        if d["date"]:
            try:
                d0 = T.parse_date(d["date"], self.base)
            except ValueError:
                w = T.read_when(weekly.in_week(d["date"], self.base), self.base)      # '화요일 14:00' 도 그 주의 날로
                if w is None or w["raw"]:
                    raise ValueError("날짜를 읽을 수 없어요: %s\n\n'2026-11-09' 나 '11. 9.' 처럼 적어 주세요" % d["date"])
                d0 = w["date"]
                got = {"end_date": w["end_date"].isoformat() if w["end_date"] else "", "time": w["time"], "end_time": w["end_time"],
                       "when_note": w["note"] or w["rest"], "place": w["place"]}
                for k, val in got.items():                        # 따로 적은 칸이 있으면 그 칸이 먼저
                    d[k] = d[k] or val
                if w["split"]:
                    d["time_split"] = True
            d["date"] = d0.isoformat()
        elif d["end_date"]:
            raise ValueError("시작하는 날짜를 적어 주세요")
        if d["end_date"]:
            try:
                d1 = T.parse_date(d["end_date"], d0)
            except ValueError:
                raise ValueError("끝나는 날짜를 읽을 수 없어요: %s" % d["end_date"])
            if d1 < d0:
                raise ValueError("끝나는 날짜(%s)가 시작하는 날짜(%s)보다 앞이에요" % (T.fmt_date_short(d1), T.fmt_date_short(d0)))
            d["end_date"] = d1.isoformat() if d1 > d0 else ""
        d["time"], d["end_time"] = T.norm_times(d["time"], d["end_time"])
        if not d["end_date"]:
            d.pop("time_split", None)

    def ok(self):
        d = {k: v for k, v in self.item.items() if k != "lines"}   # 화면에 없는 값도 그대로 둔다('그 밖의 줄'은 아래 extra 로)
        d.update({k: v.get().strip() for k, v in self.v.items()})
        if not d["title"]:
            messagebox.showwarning("항목", "행사·업무명을 적어 주세요", parent=self)
            return
        if any(d[k] != self._first[k] for k in self.WHEN):        # 날짜·시각을 고쳤으면 예전에 적힌 글은 버린다
            d.pop("when_raw", None)
        try:
            self._when(d)
        except ValueError as e:
            messagebox.showwarning("날짜", str(e), parent=self)
            return
        d["extra"] = self.extra.get("1.0", "end").strip()
        d["important"] = self.imp.get()
        self.result = d
        self.destroy()


class WeeklyTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app
        tm = getattr(app, "target_monday", None)
        self.monday = tm() if tm else T.week_monday(datetime.date.today())
        self.data = PR.load_week(self.monday)
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Button(top, text="◀", width=3, command=lambda: self.shift(-7)).pack(side="left")
        self.week_lbl = ttk.Label(top, font=FONT_B, anchor="center")
        self.week_lbl.pack(side="left", fill="x", expand=True)
        ttk.Button(top, text="▶", width=3, command=lambda: self.shift(7)).pack(side="left")
        ttk.Label(self, text="이번 주 업무·행사 (여기에 한 번만 적으면 두 문서가 모두 나와요)", font=FONT_S,
                  foreground="#555").pack(anchor="w", pady=(6, 0))
        cols = ("chk", "date", "time", "title", "place")
        self._chk = set()                                         # 체크한 항목(딕셔너리 id) — 여러 개를 한 번에 지우려고
        self.tv = ttk.Treeview(self, columns=cols, show="headings", height=11, selectmode="extended")
        for c, t, w in (("chk", "✓", 28), ("date", "날짜", 108), ("time", "시간", 48), ("title", "행사·업무명", 166), ("place", "장소", 90)):
            self.tv.heading(c, text=t, command=(self.toggle_all if c == "chk" else None) or "")
            self.tv.column(c, width=w, anchor="center" if c == "chk" else "w", stretch=(c != "chk"))
        self.tv.pack(fill="both", expand=True, pady=4)
        self.tv.bind("<Double-1>", self._dbl)
        self.tv.bind("<Button-1>", self._click, add="+")
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        for t, c in (("추가", self.add), ("고치기", self.edit), ("복제", self.dup), ("지우기", self.delete)):
            ttk.Button(bar, text=t, width=7, command=c).pack(side="left", padx=1)
        bar2 = ttk.Frame(self)
        bar2.pack(fill="x", pady=(2, 0))
        ttk.Button(bar2, text="전체 선택/해제", command=self.toggle_all).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(bar2, text="체크한 것 모두 지우기", command=self.delete_checked).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Separator(self).pack(fill="x", pady=6)
        ttk.Label(self, text="주간업무계획에서 가져오기 (시 전체 계획에서 우리 국만)", font=FONT_S).pack(anchor="w")
        imp = ttk.Frame(self)
        imp.pack(fill="x", pady=2)
        ttk.Button(imp, text="열린 한글 문서에서", command=self.import_open).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(imp, text="파일에서", command=self.import_file).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Separator(self).pack(fill="x", pady=6)
        ttk.Label(self, text="문서 만들기", font=FONT_B).pack(anchor="w")
        mk = ttk.Frame(self)
        mk.pack(fill="x", pady=2)
        ttk.Button(mk, text="주간업무계획 → 한글에", command=lambda: self.make("plan", "insert")).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(mk, text="주간 주요일정 → 한글에", command=lambda: self.make("schedule", "insert")).pack(side="left", fill="x", expand=True, padx=1)
        mk2 = ttk.Frame(self)
        mk2.pack(fill="x")
        ttk.Button(mk2, text="계획 새 문서", command=lambda: self.make("plan", "open")).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(mk2, text="일정 새 문서", command=lambda: self.make("schedule", "open")).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(mk2, text="파일 저장", command=lambda: self.make("both", "save")).pack(side="left", padx=1)
        self.refresh()

    # ---- 자료
    def org(self):
        return PR.load_profile().get("org") or "문화교육국"

    def shift(self, days):
        """앞·뒤 주로. 위젯의 '작성하는 주'도 같이 바뀐다(두 창이 다른 주를 보고 있으면 엉뚱한 주로 만들어진다)"""
        self.show_week(self.monday + datetime.timedelta(days=days))
        if hasattr(self.app, "set_week"):
            self.app.set_week(self.monday)

    def show_week(self, monday):
        if monday == self.monday:
            return
        self.save()
        self.monday = monday
        self.data = PR.load_week(monday)
        self._chk.clear()                                         # 체크는 그 주에서만
        self.refresh()

    def save(self):
        try:
            PR.save_week(self.monday, self.data)
        except OSError as e:
            write_error_log("save_week", e)
            messagebox.showerror("일정 저장", "일정을 저장하지 못했어요.\n%s" % e)

    def refresh(self):
        end = self.monday + datetime.timedelta(days=6)
        self.week_lbl.config(text="%s ~ %s" % (T.fmt_date_long(self.monday), T.fmt_date_short(end)))
        self.tv.delete(*self.tv.get_children())
        items = sorted(self.data["items"], key=weekly.item_key)
        self.data["items"] = items
        self._chk &= {id(it) for it in items}
        for idx, it in enumerate(items):
            self.tv.insert("", "end", iid=str(idx), values=("☑" if id(it) in self._chk else "☐", self._date_text(it), it.get("time") or "",
                                                            it.get("title") or "", it.get("place") or ""))

    @staticmethod
    def _date_text(it):
        """목록에 보일 날짜: '11.14.(토)' · 기간이면 '11.14.(토)~11.16.' · 못 읽은 날짜는 적힌 글 그대로"""
        d = weekly.safe_date(it.get("date"))
        if d is None:
            return it.get("date") or ""
        shown = "%d.%d.(%s)" % (d.month, d.day, T.weekday_ko(d))
        d1 = weekly.safe_date(it.get("end_date"))
        return shown + ("~%d.%d." % (d1.month, d1.day) if d1 is not None and d1 > d else "")

    def sel(self):
        s = self.tv.selection()
        return int(s[0]) if s else None

    def add(self):
        dlg = ItemDialog(self, None, self.monday)
        self.wait_window(dlg)
        if dlg.result:
            self.data["items"].append(dlg.result)
            self.save()
            self.refresh()

    def edit(self):
        i = self.sel()
        if i is None:
            return
        old = self.data["items"][i]
        dlg = ItemDialog(self, old, self.monday)
        self.wait_window(dlg)
        if dlg.result:
            self.data["items"][i] = dlg.result
            if id(old) in self._chk:                              # 고친 뒤에도 체크는 그대로
                self._chk.add(id(dlg.result))
            self.save()
            self.refresh()

    def dup(self):
        i = self.sel()
        if i is not None:
            self.data["items"].append(dict(self.data["items"][i]))
            self.save()
            self.refresh()

    def _click(self, e):
        """맨 앞 ✓ 칸을 누르면 그 줄을 체크/해제"""
        if self.tv.identify_region(e.x, e.y) == "cell" and self.tv.identify_column(e.x) == "#1":
            row = self.tv.identify_row(e.y)
            if row != "":
                it = self.data["items"][int(row)]
                self._chk.symmetric_difference_update({id(it)})
                self.refresh()
            return "break"

    def _dbl(self, e):
        if self.tv.identify_column(e.x) != "#1":
            self.edit()

    def toggle_all(self):
        ids = {id(i) for i in self.data["items"]}
        if ids and ids <= self._chk:
            self._chk -= ids
        else:
            self._chk |= ids
        self.refresh()

    def delete_checked(self):
        """체크한 항목을 한 번에 지운다(체크가 없으면 선택(Ctrl/Shift 로 여러 줄)한 줄들)"""
        items = self.data["items"]
        targets = [i for i in items if id(i) in self._chk]
        if not targets:
            targets = [items[int(r)] for r in self.tv.selection()]
        if not targets:
            messagebox.showinfo("지우기", "지울 항목을 체크(✓ 칸)하거나 줄을 선택해 주세요")
            return
        if not messagebox.askyesno("지우기", "%d개 항목을 지울까요?" % len(targets)):
            return
        gone = {id(t) for t in targets}
        self.data["items"] = [i for i in items if id(i) not in gone]
        self._chk -= gone
        self.save()
        self.refresh()

    def delete(self):
        self.delete_checked()

    # ---- 가져오기
    def _import_lines(self, lines):
        items, others = weekly.read_plan(lines, self.org(), self.monday)
        if others:                                             # 다른 국 이름표만 있는 문서: 남의 국 일정을 말없이 섞지 않는다
            if not messagebox.askyesno("가져오기", "이 문서에서 '%s' 이름표를 찾지 못했어요.\n(찾은 이름표: %s)\n\n다른 국 일정까지 모두 가져올까요?" % (
                    self.org(), ", ".join(others))):
                return
            items, _ = weekly.read_plan(lines, self.org(), self.monday, every=True)
        if not items:
            messagebox.showinfo("가져오기", "일정 제목을 찾지 못했어요. 제목 줄 앞에 1 · 2 · ① 같은 번호 기호를 달고, 아래 줄에 일시·장소를 적어 주세요\n"
                                "(주요일정 표는 '날짜 · 시간 · 일정명 · 장소' 머리줄까지 있어야 읽을 수 있어요)")
            return
        have = {(i.get("date"), i.get("time"), i.get("title")) for i in self.data["items"]}
        added = 0
        for it in items:
            if (it.get("date"), it.get("time"), it.get("title")) in have:
                continue
            it["extra"] = "\n".join("%s: %s" % (l, v) for l, v in it.pop("lines", []))
            self.data["items"].append(it)
            added += 1
        self.save()
        self.refresh()
        self.app.say("%d개 가져왔어요 (이미 있던 %d개는 건너뜀)" % (added, len(items) - added))
        nodate = [i["title"] for i in items if not i.get("date")]
        if nodate:                                             # 일시를 못 읽은 항목은 주간 주요일정 표에 들어가지 못한다 — 알려 준다
            messagebox.showinfo("가져오기", "일시를 읽지 못한 일정 %d개가 있어요.\n(주요일정 표에는 일시가 있어야 들어가요. 목록에서 날짜를 적어 주세요)\n\n%s" % (
                len(nodate), "\n".join("· " + t for t in nodate[:8])))

    def import_open(self):
        got, err = {}, None
        for name in ("get_text", "get_all_text"):              # 본문만 훑은 글 + 표 안까지 읽은 글(국 이름표는 표 안에 있다)
            try:
                got[name] = getattr(self.app.bridge, name)() or ""
            except Exception as e:                             # noqa: BLE001
                write_error_log("import_open %s" % name, e)
                err = e
        if not any(t.strip() for t in got.values()):
            if err is not None:
                messagebox.showwarning("한글 문서", str(err))
            else:
                messagebox.showinfo("가져오기", "열려 있는 한글 문서에 글이 없어요")
            return
        self._import_lines(weekly.doc_lines(got.get("get_text"), got.get("get_all_text"), self.org()))

    def import_file(self):
        path = filedialog.askopenfilename(filetypes=[("한글 문서·글 파일", "*.hwpx *.hwp *.txt"), ("모든 파일", "*.*")])
        if not path:
            return
        try:
            if path.lower().endswith(".txt"):
                lines = read_text_file(path).splitlines()
            else:
                lines = weekly.plan_text_lines(Package.load(to_hwpx(self.app, path)))
        except Exception as e:                           # noqa: BLE001
            write_error_log("import_file", e)
            messagebox.showerror("가져오기", str(e))
            return
        self._import_lines(lines)

    # ---- 만들기
    def make(self, which, how):
        self.save()
        org = self.org()
        items = self.data["items"]
        try:
            docs = []
            if which in ("plan", "both"):
                f = registry.load_form("weekly_plan")
                docs.append((f.render({"org": org, "items": [i for i in items]}), weekly.plan_file_name(self.monday), f.id))
            if which in ("schedule", "both"):
                f = registry.load_form("weekly_schedule")
                evs = week_events(items, self.monday)
                docs.append((f.render({"org": org, "start": self.monday.isoformat(), "events": evs}),
                             weekly.schedule_file_name(org, self.monday), f.id))
        except Exception as e:                           # noqa: BLE001
            write_error_log("weekly_tab %s" % which, e)
            messagebox.showerror("만들 수 없어요", str(e))
            return
        out = self.app.out
        for pkg, name, fid in docs:
            {"insert": lambda: self.app.busy(lambda: out.insert(pkg, name, fid=fid)),
             "open": lambda: out.open_new(pkg, name), "save": lambda: out.save_as(pkg, name)}[how]()


def week_events(items, monday):
    """일정 목록 → 그 주(월~일) 주요일정 표에 들어갈 것. 못 들어가는 일정은 말없이 빼지 않고 알려 준다"""
    evs, out_w, nodate = weekly.week_events(items, monday)
    msg = []
    if out_w:
        end = monday + datetime.timedelta(days=6)
        msg.append("이 주(%s ~ %s) 밖의 일정 %d개: %s" % (monday.strftime("%m.%d."), end.strftime("%m.%d."), len(out_w), ", ".join(
            "%s %s" % (e["date"][5:].replace("-", "."), e["title"]) for e in out_w[:5]) + (" …" if len(out_w) > 5 else "")))
    if nodate:
        msg.append("일시를 알 수 없는 일정 %d개: %s" % (len(nodate), ", ".join(nodate[:5]) + (" …" if len(nodate) > 5 else "")))
    if msg:
        messagebox.showinfo("주요일정에서 빠진 일정", "\n\n".join(msg) + "\n\n(주를 바꾸거나 날짜를 적으면 들어가요)")
    return evs


# ===================================================================== 양식 관리 탭
class AddFormWizard(tk.Toplevel):
    """새 양식 추가 마법사: ① 파일·이름·묶음 → ② 샘플의 어느 쪽을 양식으로 → ③ 바뀌는 칸 이름 → ④ 등록하고 미리보기
    (본문 □ 제목·◦ 항목·표 모양은 자동으로 견본이 만들어지고, □ 제목이 없는 틀만 있는 샘플도 틀 양식으로 등록돼요)"""

    def __init__(self, master, app, path=None):
        super().__init__(master)
        self.app = app
        self.title("새 양식 추가 마법사")
        self.geometry("580x560")
        self.configure(bg=C_BG)
        self.transient(master)
        self.done = False
        self.path = path
        self.pkg = None
        self.segs = []
        self.step = 0
        self.name = tk.StringVar()
        self.aud = tk.StringVar(value="내가 추가한 양식")
        self.hdr = tk.Label(self, bg=C_BG, fg=C_TEXT, font=(FONT[0], 12, "bold"), anchor="w")
        self.hdr.pack(fill="x", padx=16, pady=(14, 2))
        self.sub = tk.Label(self, bg=C_BG, fg=C_SUB, font=FONT_S, anchor="w", justify="left", wraplength=540)
        self.sub.pack(fill="x", padx=16)
        self.body = tk.Frame(self, bg=C_BG)
        self.body.pack(fill="both", expand=True, padx=16, pady=8)
        bar = tk.Frame(self, bg=C_BG)
        bar.pack(fill="x", padx=16, pady=(0, 12))
        self.btn_next = Btn(bar, "다음 ›", self.next, kind="accent", h=36, w=110, anchor="c")
        self.btn_next.pack(side="right")
        self.btn_back = Btn(bar, "‹ 이전", self.back, kind="flat", h=36, w=90, anchor="c")
        self.btn_back.pack(side="right", padx=6)
        Btn(bar, "닫기", self.destroy, kind="flat", h=36, w=70, anchor="c").pack(side="left")
        self.show()

    # ---- 화면 만들기
    def clear(self):
        for w in self.body.winfo_children():
            w.destroy()

    def show(self):
        self.clear()
        steps = (self.step1, self.step2, self.step3, self.step4)
        steps[self.step]()
        self.btn_back.pack_forget() if self.step == 0 else self.btn_back.pack(side="right", padx=6)
        self.btn_next.text = "양식 등록" if self.step == 2 else ("끝" if self.step == 3 else "다음 ›")
        self.btn_next.draw()

    def step1(self):
        self.hdr.config(text="① 어떤 파일로 양식을 만들까요?")
        self.sub.config(text="그 양식으로 쓴 한글 파일(.hwpx)을 고르세요. 글꼴·글자 크기·자간·들여쓰기·표 모양을 그대로 읽어 가요.")
        row = tk.Frame(self.body, bg=C_BG)
        row.pack(fill="x", pady=4)
        self.file_lbl = tk.Label(row, text=self.path or "아직 고르지 않았어요", bg=C_BG, fg=C_TEXT, font=FONT_S, anchor="w", wraplength=380, justify="left")
        self.file_lbl.pack(side="left", fill="x", expand=True)
        Btn(row, "파일 고르기", self.pick, kind="card", h=34, w=110, anchor="c").pack(side="right")
        for lab, var, vals in (("양식 이름", self.name, None), ("묶음 (같은 종류끼리 모여요)", self.aud, self.audiences())):
            tk.Label(self.body, text=lab, bg=C_BG, fg=C_SUB, font=FONT_S, anchor="w").pack(fill="x", pady=(12, 2))
            if vals:
                ttk.Combobox(self.body, textvariable=var, values=vals, font=FONT).pack(fill="x", ipady=3)
            else:
                tk.Entry(self.body, textvariable=var, font=FONT, relief="flat", highlightthickness=1, highlightbackground=C_LINE, highlightcolor=C_ACC).pack(fill="x", ipady=5)

    def audiences(self):
        seen = []
        for _f, _d, meta in registry.list_forms():
            a = meta.get("audience")
            if a and meta.get("kind") == "report" and a not in seen:
                seen.append(a)
        return ["내가 추가한 양식"] + seen

    def step2(self):
        self.hdr.config(text="② 샘플의 어느 부분을 양식으로 쓸까요?")
        self.sub.config(text="샘플이 여러 쪽이면 양식으로 쓸 쪽(덩어리)을 고르세요. 이어진 덩어리를 여러 개 고를 수도 있어요(Ctrl·Shift 클릭).")
        box = tk.Frame(self.body, bg=C_BG)
        box.pack(fill="both", expand=True)
        self.lb = tk.Listbox(box, selectmode="extended", font=FONT, activestyle="none", relief="flat", highlightthickness=1, highlightbackground=C_LINE)
        self.lb.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(box, command=self.lb.yview)
        sb.pack(side="right", fill="y")
        self.lb.config(yscrollcommand=sb.set)
        for i, sg in enumerate(self.segs, 1):
            self.lb.insert("end", "%d. %s%s" % (i, sg["label"], ("  [표 %d]" % sg["tables"]) if sg["tables"] else ""))
        if len(self.segs) == 1:
            self.lb.selection_set(0)

    def step3(self):
        from . import report
        pk = Package.load(self.path)
        self.sec = report._cut_section(pk, 0, self.slice, None)
        self.bodyr = report.detect_body(self.sec)
        self.hdr.config(text="③ 매번 바뀌는 글자를 알려 주세요")
        self.sub.config(text=("본문(□ 제목 줄)을 찾았어요 — 본문 모양은 자동으로 견본이 만들어져요." if self.bodyr else
                              "□ 제목 줄이 없어서 '틀만 있는 양식'으로 등록해요.") +
                        "\n제목·날짜·담당자처럼 매번 바뀌는 글자는 두 번 클릭해 이름을 적으세요. 안 고른 글자는 고정 글자로 남아요.")
        self.tv = ttk.Treeview(self.body, columns=("text", "label"), show="headings", height=14)
        self.tv.heading("text", text="샘플의 글자")
        self.tv.heading("label", text="입력 칸 이름")
        self.tv.column("text", width=360)
        self.tv.column("label", width=150)
        self.tv.pack(fill="both", expand=True)
        from . import wizard
        self.rows = {}
        for _i, text in report.frame_texts(self.sec, self.bodyr):
            iid = self.tv.insert("", "end", values=(text.strip(), wizard.suggest_label(text)))
            self.rows[iid] = text
        self.tv.bind("<Double-1>", self.label_row)

    def label_row(self, _e):
        sel = self.tv.selection()
        if not sel:
            return
        cur = self.tv.item(sel[0], "values")
        lab = simpledialog.askstring("입력 칸 이름", "이 글자가 바뀔 때 부를 이름 (비우면 고정 글자)\n예: 제목, 날짜, 담당자", initialvalue=cur[1], parent=self)
        if lab is not None:
            self.tv.item(sel[0], values=(cur[0], lab.strip()))

    def step4(self):
        self.hdr.config(text="④ 등록했어요")
        self.sub.config(text="'양식' 탭의 '%s' 묶음에 나와요. 단추를 오른쪽 클릭하면 미리보기와 즐겨찾기를 쓸 수 있어요." % (self.aud.get().strip() or "내가 추가한 양식"))
        tk.Label(self.body, text=self.summary, bg=C_BG, fg=C_TEXT, font=FONT, anchor="nw", justify="left", wraplength=520).pack(fill="x", pady=8)
        if getattr(self, "preview_img", None) is not None:
            self.pv = _pil_photo(self.preview_img)
            tk.Label(self.body, image=self.pv, bg="#d9dce3").pack(pady=4)

    # ---- 동작
    def pick(self):
        path = filedialog.askopenfilename(title="양식으로 쓸 한글 파일", filetypes=[("한글 문서", "*.hwpx *.hwp")], parent=self)
        if not path:
            return
        name = os.path.splitext(os.path.basename(path))[0]
        try:
            path = to_hwpx(self.app, path)                   # 옛 형식(.hwp)은 열려 있는 한글이 hwpx 로 바꿔 준다
            Package.load(path)
        except Exception as e:                               # noqa: BLE001
            messagebox.showerror("양식 추가", str(e), parent=self)
            return
        self.path = path
        self.file_lbl.config(text=path)
        if not self.name.get().strip():
            self.name.set(name[:30])

    def back(self):
        if self.step > 0:
            self.step -= 1
            self.show()

    def next(self):
        from . import wizard
        if self.step == 0:
            if not self.path:
                messagebox.showinfo("양식 추가", "먼저 한글 파일을 골라 주세요", parent=self)
                return
            if not self.name.get().strip():
                messagebox.showinfo("양식 추가", "양식 이름을 적어 주세요", parent=self)
                return
            self.pkg = Package.load(self.path)
            self.segs = wizard.segments(self.pkg)
            if not self.segs:
                messagebox.showerror("양식 추가", "샘플에서 글이나 표를 찾지 못했어요", parent=self)
                return
            self.step = 1
        elif self.step == 1:
            rng = wizard.contiguous(self.segs, list(self.lb.curselection()))
            if rng is None:
                messagebox.showinfo("양식 추가", "양식으로 쓸 덩어리를 하나 이상, 이어서 골라 주세요", parent=self)
                return
            self.slice = rng
            self.step = 2
        elif self.step == 2:
            if not self.register():
                return
            self.step = 3
        else:
            self.destroy()
            return
        self.show()

    def register(self):
        fields = []
        for n, iid in enumerate(self.tv.get_children(), 1):
            text, lab = self.tv.item(iid, "values")
            if not lab:
                continue
            f = {"key": "f%d" % n, "label": lab, "sample": text}
            if re.search(r"\d{4}\.\s*\d{1,2}\.\s*\d{1,2}", text):
                f["type"] = "date"
                f["fmt"] = "long" if re.search(r"\([월화수목금토일]\)", text) else ("dot" if text.rstrip().endswith(".") else "ymd")
                f["default"] = "today"
            if lab.strip() in ("제목", "사업명") and not any(x["key"] == "title" for x in fields):
                f["key"] = "title"
            fields.append(f)
        name = self.name.get().strip()
        fid = "u_" + re.sub(r"\W+", "_", name).strip("_")[:24] + datetime.datetime.now().strftime("%H%M%S")
        frame_only = self.bodyr is None
        try:
            res = registry.add_report_form(self.path, fid, name, self.aud.get().strip() or "내가 추가한 양식", fields,
                                           slice_=self.slice, allow_no_body=frame_only, frame_only=frame_only)
        except Exception as e:                               # noqa: BLE001
            write_error_log("add_form", e)
            messagebox.showerror("양식 추가", str(e), parent=self)
            return False
        self.summary = "‘%s’ 양식을 만들었어요.\n본문 견본: %s / 표: %s / 입력 칸 %d개" % (
            name, ", ".join(res["protos"]) or "없음(틀만)", res["tables"] or "없음", len(fields))
        self.preview_img = None
        try:
            from . import preview, report
            f = registry.load_form(fid)
            pages = preview.render_pages(f.render(report.example_values(f), f.meta.get("starter", "")))
            if pages:
                from PIL import Image
                im = pages[0]
                self.preview_img = im.resize((300, int(im.height * 300.0 / im.width)), Image.LANCZOS)
        except Exception:                                    # noqa: BLE001
            pass
        self.done = True
        return True


class FormsTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app
        ttk.Label(self, text="설치된 양식", font=FONT_B).pack(anchor="w")
        self.tv = ttk.Treeview(self, columns=("kind", "src"), show="tree headings", height=10)
        self.tv.heading("#0", text="이름")
        self.tv.heading("kind", text="종류")
        self.tv.heading("src", text="출처")
        self.tv.column("#0", width=250)
        self.tv.column("kind", width=80)
        self.tv.column("src", width=70)
        self.tv.pack(fill="both", expand=True, pady=4)
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Button(bar, text="양식 추가 (한글 파일 선택)", command=self.add).pack(side="left", fill="x", expand=True, padx=1)
        ttk.Button(bar, text="내 양식 지우기", command=self.remove).pack(side="left", padx=1)
        ttk.Separator(self).pack(fill="x", pady=8)
        ttk.Button(self, text="내 정보 (국·과·담당자) 설정", command=self.profile).pack(fill="x")
        ttk.Button(self, text="내 양식 폴더 열기", command=self.open_dir).pack(fill="x", pady=2)
        ttk.Label(self, wraplength=PANEL_W - 40, justify="left", font=FONT_S, foreground="#555", text=(
            "새 보고 양식은 그 양식으로 쓴 한글 파일(.hwpx) 하나만 주면 돼요.\n"
            "한글에서 '다른 이름으로 저장 → hwpx' 로 저장한 파일을 고르면, 글꼴·글자 크기·자간·들여쓰기·표 모양을 "
            "그대로 읽어 양식으로 만들어요. 내 정보는 이 PC 에만 저장돼요.")).pack(anchor="w", pady=6)
        self.refresh()

    def refresh(self):
        self.tv.delete(*self.tv.get_children())
        user_root = os.path.join(registry.user_dir(), "forms")
        names = {"report": "보고서", "weekly_plan": "주간계획", "weekly_schedule": "주요일정"}
        for fid, folder, meta in registry.list_forms():
            mine = os.path.abspath(folder).startswith(os.path.abspath(user_root))
            self.tv.insert("", "end", iid=fid, text=meta["name"], values=(names.get(meta["kind"], meta["kind"]), "내 양식" if mine else "기본"))

    def add(self):
        dlg = AddFormWizard(self, self.app)
        self.wait_window(dlg)
        if dlg.done:
            self.refresh()
            self.app.report_tab.reload()

    def remove(self):
        s = self.tv.selection()
        if not s:
            return
        if self.tv.item(s[0], "values")[1] != "내 양식":
            messagebox.showinfo("지우기", "기본 양식은 지울 수 없어요 (내가 추가한 양식만)")
            return
        if messagebox.askyesno("지우기", "'%s' 양식을 지울까요?" % self.tv.item(s[0], "text")):
            try:
                registry.remove_user_form(s[0])
            except OSError as e:
                write_error_log("remove_form", e)
                messagebox.showerror("지우기", "지우지 못했어요.\n%s" % e)
            self.refresh()
            self.app.report_tab.reload()

    def open_dir(self):
        d = os.path.join(registry.user_dir(), "forms")
        os.makedirs(d, exist_ok=True)
        if hasattr(os, "startfile"):
            os.startfile(d)
        else:
            messagebox.showinfo("폴더", d)

    def profile(self):
        ProfileDialog(self)


class ProfileDialog(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("내 정보")
        self.transient(master)
        self.grab_set()
        cur = PR.load_profile()
        self.v = {}
        for i, (k, lab, _d) in enumerate(PR.PROFILE_FIELDS):
            ttk.Label(self, text=lab).grid(row=i, column=0, sticky="w", padx=8, pady=2)
            self.v[k] = tk.StringVar(value=cur.get(k, ""))
            ttk.Entry(self, textvariable=self.v[k], width=26).grid(row=i, column=1, padx=8, pady=2)
        self.auto = tk.BooleanVar(value=cur.get("autofill", True))
        n = len(PR.PROFILE_FIELDS)
        ttk.Checkbutton(self, text="양식에 이름·전화를 자동으로 채우기\n(끄면 담당자 칸을 빈칸으로 만들어요)", variable=self.auto).grid(
            row=n, column=0, columnspan=2, sticky="w", padx=8, pady=(8, 0))
        ttk.Button(self, text="저장", command=self.ok).grid(row=n + 1, column=0, columnspan=2, pady=8)

    def ok(self):
        data = {k: v.get().strip() for k, v in self.v.items()}
        data["autofill"] = bool(self.auto.get())
        PR.save_profile(data)
        self.destroy()


# ===================================================================== 본체 (상세 입력 창)
class DetailWindow(tk.Toplevel):
    """칸을 직접 채워서 만들 때 쓰는 상세 창 (위젯의 [상세 입력])"""

    def __init__(self, widget):
        super().__init__(widget)
        self.title("한글 양식 생성기 - 상세 입력")
        self.bridge = widget.bridge
        self.out = widget.out
        self.say = widget.say
        self.target_monday = widget.target_monday
        self.set_week = widget.set_week
        self.default_value = widget.default_value
        self.busy = widget.busy
        self.geometry("%dx%d+%d+%d" % (PANEL_W, 720, 60, 40))
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)
        self.report_tab = ReportTab(self.nb, self)
        self.weekly_tab = WeeklyTab(self.nb, self)
        self.forms_tab = FormsTab(self.nb, self)
        self.nb.add(self.report_tab, text=" 보고서 ")
        self.nb.add(self.weekly_tab, text=" 주간 업무 ")
        self.nb.add(self.forms_tab, text=" 양식 관리 ")
        widget.detail = self
        self.protocol("WM_DELETE_WINDOW", self.close)
        self._wd = widget

    def close(self):
        self._wd.detail = None
        self._wd.rebuild()
        self.destroy()


# ===================================================================== 옆에 뜨는 위젯
WIDGET_W = 264
# 팔레트: Linear(절제된 인디고) + Notion(차분한 회색 글자) + 윈도우 11 유리(옅은 반투명 흰색)
C_BG = "#f4f4f2"          # 따뜻한 중성 회색(노션 느낌) — 번쩍이는 유리·네온 없이 차분한 무광 면
C_G1 = "#3f4a8a"          # 포인트(깊은 남색) — 그라데이션 없이 단색으로만 쓴다
C_G2 = "#566099"
C_CARD = "#ffffff"
C_LINE = "#e4e4df"
C_HOVER = "#ecece8"
C_PRESS = "#e0e0da"
C_TEXT = "#26272b"
C_SUB = "#80827f"
C_ACC = "#3f4a8a"
C_OK = "#2a9461"
C_BAD = "#c94848"
ICON_DIR = os.path.join(registry.app_dir(), "assets", "icons")
FONT_FILES = ("NotoSansKR-Regular.otf", "NotoSansKR-Bold.otf")


FONT_BTN = ("맑은 고딕", 11)


def init_fonts(root):
    """노토 산스(SIL OFL)를 프로그램 안에서만 등록해 쓰고, 못 쓰면 맑은 고딕"""
    global FONT, FONT_B, FONT_S
    fam = "맑은 고딕"
    try:
        if sys.platform == "win32":
            import ctypes
            d = os.path.join(registry.app_dir(), "assets", "fonts")
            for fn in FONT_FILES:
                p = os.path.join(d, fn)
                if os.path.exists(p):
                    ctypes.windll.gdi32.AddFontResourceExW(p, 0x10, 0)      # FR_PRIVATE
        from tkinter import font as tkfont
        fams = set(tkfont.families(root))
        for cand in ("Noto Sans CJK KR", "Noto Sans KR", "맑은 고딕", "Malgun Gothic"):
            if cand in fams:
                fam = cand
                break
    except Exception:                                    # noqa: BLE001
        pass
    FONT, FONT_B, FONT_S = (fam, 10), (fam, 10, "bold"), (fam, 9)
    global FONT_BTN
    FONT_BTN = (fam, 11)
    return fam


_ICONS = {}


def icon(name, white=False):
    key = (name, white)
    if key not in _ICONS:
        p = os.path.join(ICON_DIR, "%s_%s.png" % (name, "w" if white else "b"))
        try:
            _ICONS[key] = tk.PhotoImage(file=p)
        except tk.TclError:
            _ICONS[key] = None
    return _ICONS[key]


_TILES = {}


def tile_icon(name, color, size=28, bg="#ffffff"):
    """색 바탕(모서리만 둥근 네모) 한가운데에 흰 선 그림을 얹은 이미지. 그림은 미리 잘라 한가운데로 맞춰 둔 *_g.png 를 쓴다."""
    key = (name, color, size, bg)
    if key in _TILES:
        return _TILES[key]
    img = None
    try:
        import base64
        import io
        from PIL import Image, ImageDraw
        k = 4
        W = size * k
        base = Image.new("RGB", (W, W), bg)
        mask = Image.new("L", (W, W), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, W - 1), radius=7 * k, fill=255)
        base.paste(Image.new("RGB", (W, W), color), (0, 0), mask)
        g = Image.open(os.path.join(ICON_DIR, "%s_g.png" % name)).convert("RGBA")
        gs = int(W * 0.56)
        g = g.resize((gs, gs), Image.LANCZOS)
        base.paste(g, ((W - gs) // 2, (W - gs) // 2), g)
        base = base.resize((size, size), Image.LANCZOS)
        bio = io.BytesIO()
        base.save(bio, "PNG")
        img = tk.PhotoImage(data=base64.b64encode(bio.getvalue()))
    except Exception:                                    # noqa: BLE001
        img = None
    _TILES[key] = img
    return img


def _mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


_AA = {}


def aa_shape(w, h, r, fill, outline=None, bg=None, grad=None, vfill=None):
    """안티앨리어싱된 둥근 도형 이미지(Pillow 로 3배 크기로 그려 줄임). Pillow 가 없으면 None → 호출한 쪽이 기본 도형으로 그림.
    grad=(색1, 색2): 왼쪽 위→오른쪽 아래 그라데이션으로 채움."""
    key = (w, h, r, fill, outline, bg, grad, vfill)
    if key in _AA:
        return _AA[key]
    img = None
    try:
        import base64
        import io
        from PIL import Image, ImageDraw
        k = 3
        W, H = max(2, int(w)) * k, max(2, int(h)) * k
        bgc = bg or C_BG
        base = Image.new("RGB", (W, H), bgc)
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), radius=r * k, fill=255)
        if grad:
            c1 = tuple(int(grad[0][i:i + 2], 16) for i in (1, 3, 5))
            c2 = tuple(int(grad[1][i:i + 2], 16) for i in (1, 3, 5))
            gi = Image.new("RGB", (W, H))
            px = gi.load()
            den = float(W + H)
            for y in range(H):
                for x in range(W):
                    t = (x + y) / den
                    px[x, y] = (int(c1[0] + (c2[0] - c1[0]) * t), int(c1[1] + (c2[1] - c1[1]) * t), int(c1[2] + (c2[2] - c1[2]) * t))
            base.paste(gi, (0, 0), mask)
        else:
            if vfill:                                        # 위→아래로 아주 살짝 어두워지는 유리 카드 느낌
                v1 = tuple(int(vfill[0][i:i + 2], 16) for i in (1, 3, 5))
                v2 = tuple(int(vfill[1][i:i + 2], 16) for i in (1, 3, 5))
                vi = Image.new("RGB", (W, H))
                vd = ImageDraw.Draw(vi)
                for y in range(H):
                    tt = y / max(1, H - 1)
                    vd.line((0, y, W, y), fill=tuple(int(v1[i] + (v2[i] - v1[i]) * tt) for i in range(3)))
                base.paste(vi, (0, 0), mask)
            else:
                base.paste(Image.new("RGB", (W, H), fill), (0, 0), mask)
            if outline:
                inner = Image.new("L", (W, H), 0)
                ImageDraw.Draw(inner).rounded_rectangle((k, k, W - 1 - k, H - 1 - k), radius=max(1, r * k - k), fill=255)
                ring = Image.new("L", (W, H), 0)
                ring.paste(mask, (0, 0))
                ring.paste(0, (0, 0), inner)
                base.paste(Image.new("RGB", (W, H), outline), (0, 0), ring)
        base = base.resize((int(w), int(h)), Image.LANCZOS)
        bio = io.BytesIO()
        base.save(bio, "PNG")
        img = tk.PhotoImage(data=base64.b64encode(bio.getvalue()))
    except Exception:                                    # noqa: BLE001
        img = None
    if len(_AA) > 400:
        _AA.clear()
    _AA[key] = img
    return img


def flat_img(w, h, r, fill="#ffffff", border="#e4e4df", shadow=1.0, pad=4):
    """무광 카드(투명 PNG): 단색 면 + 가는 테두리 + 아주 옅은 아래 그림자. 유리·광택·그라데이션 없음."""
    key = ("flat", w, h, r, fill, border, round(shadow, 2), pad)
    if key in _AA:
        return _AA[key]
    im = None
    try:
        from PIL import Image, ImageDraw, ImageFilter
        k = 3
        W3, H3 = (w + 2 * pad) * k, (h + 2 * pad) * k
        x0, y0, x1, y1 = pad * k, pad * k, (pad + w) * k - 1, (pad + h) * k - 1
        base = Image.new("RGBA", (W3, H3), (0, 0, 0, 0))
        if shadow > 0:
            sh = Image.new("RGBA", (W3, H3), (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle((x0 + k, y0 + int(1.5 * k), x1 - k, y1 + int(1.5 * k)), radius=r * k, fill=(30, 30, 20, int(26 * shadow)))
            base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(1.6 * k)))
        body = Image.new("RGBA", (W3, H3), (0, 0, 0, 0))
        ImageDraw.Draw(body).rounded_rectangle((x0, y0, x1, y1), radius=r * k, fill=fill, outline=border, width=k)
        out = Image.alpha_composite(base, body).resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)
        im = _pil_photo(out)
    except Exception:                                    # noqa: BLE001
        im = None
    _AA[key] = im
    return im


def liquid_img(w, h, r, base=(235, 160), tint=None, t=0.0, pressed=False, pad=5, hover_rim=True):
    """리퀴드 글래스 알약(투명 PNG): 위가 밝은 반투명 몸체 + 모서리를 따라 도는 빛 테두리(왼쪽 위는 밝고 오른쪽 아래는 옅게) +
    가장자리 안쪽 번짐 + 윗면 반사광 + 아래쪽 두께감 + 색 번진 그림자. t=올림 정도, pressed=눌림, tint=(색1,색2) 면 색 입힌 유리."""
    key = ("liq", w, h, r, base, tint, _q(t), pressed, pad, hover_rim)
    if key in _AA:
        return _AA[key]
    im = None
    try:
        from PIL import Image, ImageChops, ImageDraw, ImageFilter
        k = 3
        W3, H3 = (w + 2 * pad) * k, (h + 2 * pad) * k
        x0, y0, x1, y1 = pad * k, pad * k, (pad + w) * k - 1, (pad + h) * k - 1
        rad = min(r * k, (y1 - y0) // 2)
        t = _q(t)
        lift = 0 if pressed else int(2 * t * k)
        sy = (3 if not pressed else 1) * k                            # 그림자 아래로 처지는 정도(누르면 납작)
        # 그림자(색 번진)
        sh = Image.new("RGBA", (W3, H3), (0, 0, 0, 0))
        sa = 10 if pressed else int(22 + 34 * t)
        scol = (70, 84, 190) if not tint else (60, 70, 210)
        ImageDraw.Draw(sh).rounded_rectangle((x0 + 2 * k, y0 + sy - lift, x1 - 2 * k, y1 + sy - lift), radius=rad, fill=scol + (sa,))
        sh = sh.filter(ImageFilter.GaussianBlur(3.2 * k))
        # 몸체 마스크
        M = Image.new("L", (W3, H3), 0)
        ImageDraw.Draw(M).rounded_rectangle((x0, y0 - lift, x1, y1 - lift), radius=rad, fill=255)
        top, bot = base
        if pressed:
            top, bot = min(255, top), min(255, bot + 30)
        top = min(255, int(top + 18 * t))
        bot = min(255, int(bot + 40 * t))
        body = Image.new("RGBA", (W3, H3), (0, 0, 0, 0))
        bd = ImageDraw.Draw(body)
        c1 = tuple(int(tint[0][i:i + 2], 16) for i in (1, 3, 5)) if tint else (255, 255, 255)
        c2 = tuple(int(tint[1][i:i + 2], 16) for i in (1, 3, 5)) if tint else (246, 248, 255)
        span = max(1, y1 - y0)
        for yy in range(y0 - lift, y1 - lift + 1):
            f = (yy - (y0 - lift)) / float(span)
            col = tuple(round(c1[i] + (c2[i] - c1[i]) * f) for i in range(3)) + (round(top + (bot - top) * f),)
            bd.line((x0, yy, x1, yy), fill=col)
        if pressed and not tint:
            body.alpha_composite(Image.new("RGBA", (W3, H3), (196, 204, 246, 70)))
        body.putalpha(ImageChops.multiply(body.getchannel("A"), M))
        # 가장자리 안쪽 번짐(유리 두께에서 빛이 모이는 느낌)
        blur = M.filter(ImageFilter.GaussianBlur(2.6 * k))
        inner = ImageChops.subtract(M, blur).point(lambda v: min(255, v * 2))
        glow = Image.new("RGBA", (W3, H3), (255, 255, 255, 0))
        glow.putalpha(inner.point(lambda v: int(v * (0.55 if not tint else 0.42))))
        # 아래쪽 안쪽 어두운 띠(두께감)
        up = ImageChops.offset(M, 0, -2 * k)
        band = ImageChops.subtract(M, up).filter(ImageFilter.GaussianBlur(0.8 * k))
        dark = Image.new("RGBA", (W3, H3), (60, 70, 160, 0))
        dark.putalpha(band.point(lambda v: int(v * (0.22 if not tint else 0.30))))
        # 윗면 반사광
        sp = Image.new("L", (W3, H3), 0)
        ImageDraw.Draw(sp).rounded_rectangle((x0 + (x1 - x0) * 0.10, y0 - lift + 2 * k, x1 - (x1 - x0) * 0.10, y0 - lift + (y1 - y0) * 0.46),
                                             radius=max(2, rad // 2), fill=int((78 if not tint else 92) * (0.5 if pressed else 1)))
        sp = ImageChops.multiply(sp.filter(ImageFilter.GaussianBlur(1.6 * k)), M)
        spec = Image.new("RGBA", (W3, H3), (255, 255, 255, 0))
        spec.putalpha(sp)
        # 빛 테두리: 왼쪽 위는 밝고 오른쪽 아래는 옅은 그라데이션 (+ 올리면 인디고 기운)
        ring = ImageChops.subtract(M, M.filter(ImageFilter.MinFilter(2 * k + 1)))
        rg = Image.new("RGBA", (W3, H3), (255, 255, 255, 0))
        rgd = ImageDraw.Draw(rg)
        for i in range(W3 + H3):
            f = i / float(W3 + H3)
            a = int(250 - 190 * f) if not pressed else int(150 - 80 * f)
            rgd.line((i, 0, 0, i), fill=(255, 255, 255, max(0, a)))
        rg.putalpha(ImageChops.multiply(rg.getchannel("A"), ring))
        out = Image.alpha_composite(sh, body)
        out = Image.alpha_composite(out, glow)
        out = Image.alpha_composite(out, dark)
        out = Image.alpha_composite(out, spec)
        out = Image.alpha_composite(out, rg)
        if hover_rim and t and not tint:                              # 올리면 테두리에 인디고 기운이 은은히
            tr = Image.new("RGBA", (W3, H3), (100, 114, 235, 0))
            tr.putalpha(ring.point(lambda v: int(v * 0.42 * t)))
            out = Image.alpha_composite(out, tr)
        out = out.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)
        im = _pil_photo(out)
    except Exception:                                    # noqa: BLE001
        im = None
    if len(_AA) > 600:
        _AA.clear()
    _AA[key] = im
    return im


def _q(t):
    """애니메이션 값을 7단계로 끊어 이미지 캐시가 늘어나지 않게"""
    return round(t * 6) / 6.0


def vgradient_image(w, h, c1, c2):
    img = tk.PhotoImage(width=w, height=h)
    for y in range(h):
        img.put(_mix(c1, c2, y / max(1, h - 1)), to=(0, y, w, y + 1))
    return img


def gradient_image(w, h, c1, c2):
    img = tk.PhotoImage(width=w, height=h)
    for x in range(w):
        img.put(_mix(c1, c2, x / max(1, w - 1)), to=(x, 0, x + 1, h))
    return img


def screen_area(w):
    """모든 모니터를 합친 화면 (왼쪽, 위, 너비, 높이)"""
    return w.winfo_vrootx(), w.winfo_vrooty(), max(w.winfo_vrootwidth(), w.winfo_screenwidth()), max(w.winfo_vrootheight(), w.winfo_screenheight())


class Tip:
    """마우스를 올리면 잠깐 뜨는 설명"""

    def __init__(self, widget, text):
        self.w, self.text, self.tw, self.job = widget, text, None, None
        widget.bind("<Enter>", self.enter, add="+")
        widget.bind("<Leave>", self.leave, add="+")
        widget.bind("<ButtonPress>", self.leave, add="+")

    def enter(self, _e=None):
        if self.job:
            self.w.after_cancel(self.job)
        self.job = self.w.after(450, self.show)

    def show(self):
        self.job = None
        if self.tw or not self.text:
            return
        w = self.w
        self.tw = tk.Toplevel(w)
        self.tw.wm_overrideredirect(True)
        self.tw.attributes("-topmost", True)
        tk.Label(self.tw, text=self.text, bg="#2b3040", fg="white", font=FONT_S, padx=8, pady=4, wraplength=280, justify="left").pack()
        self.tw.update_idletasks()
        tw, th = self.tw.winfo_reqwidth(), self.tw.winfo_reqheight()
        vx, vy, vw, vh = screen_area(w)
        x = max(vx, min(w.winfo_rootx() + 10, vx + vw - tw - 4))                     # 오른쪽 끝에 붙은 창에서도 글이 잘리지 않게
        y = w.winfo_rooty() + w.winfo_height() + 4
        if y + th > vy + vh:                                                         # 아래에 자리가 없으면 위에
            y = max(vy, w.winfo_rooty() - th - 4)
        self.tw.geometry("+%d+%d" % (x, y))

    def leave(self, _e=None):
        if self.job:
            self.w.after_cancel(self.job)
            self.job = None
        if self.tw:
            self.tw.destroy()
            self.tw = None


def round_rect(cv, x0, y0, x1, y1, r, **kw):
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r,
           x0, y0 + r, x0, y0]
    return cv.create_polygon(pts, smooth=True, **kw)


SHOW_BTN_ICONS = True         # 단추 왼쪽에 문서 종류별 색 아이콘 — 보고 체계·문서 구별이 한눈에 되게
# 분류(탭)·묶음·양식마다 색을 달리해 문서 종류를 구별한다
TAB_COLOR = {"report": "#c4675c", "week": "#6f5bb5", "budget": "#2f8a7e", "assembly": "#3d73b0", "audit": "#b45873",
             "press": "#b9568b", "nat": "#c4821f", "fav": "#c9a227", "tools": "#3b8cb8", "sym": "#7c8497", "more": "#6b7280"}
GROUP_COLOR = {"문화유산과 보고": "#c4675c", "시장님 보고": "#3d73b0", "간부회의": "#6f5bb5", "예산 설명자료": "#2f8a7e",
               "참고자료(백데이터)": "#4a8c58", "이월 조서": "#c4821f", "보도자료": "#b9568b", "국회단계 서면질의서": "#3d73b0",
               "국회단계 정책질의서": "#5361b8", "국회단계 질의서": "#3d73b0", "행정사무감사": "#b45873", "감사자료 항목": "#b45873", "국가예산 신규사업": "#c4821f",
               "주간업무": "#6f5bb5"}
FORM_COLOR = {"report_event": "#c4675c", "report_project": "#c4821f", "report_mayor": "#3d73b0",
              "meeting_cover": "#8a76c9", "meeting_issue": "#6f5bb5", "meeting_card": "#5a469e",
              "issue_list": "#8a76c9", "issue_card": "#6f5bb5", "issue_ref": "#a898d6"}


def _lighter(hexcol, t=0.45):
    c = [int(hexcol[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (255 - x) * t) for x in c)


class _Anim:
    """호버·눌림을 부드럽게 오가게 하는 보간기: t(0=평소 → 1=올림)가 목표값으로 천천히 다가간다."""

    def _anim_init(self):
        self.t, self.target, self._job, self.pressed = 0.0, 0.0, None, False

    def _go(self, target):
        self.target = target
        if self._job is None:
            self._step()

    def _step(self):
        d = self.target - self.t
        if abs(d) < 0.03:
            self.t, self._job = self.target, None
            self.draw()
            return
        self.t += d * 0.32
        self.draw()
        self._job = self.after(16, self._step)

    def _bind_anim(self):
        self.bind("<Enter>", lambda e: self._go(1.0))
        self.bind("<Leave>", lambda e: (setattr(self, "pressed", False), self._go(0.0)))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)

    def _press(self, _e):
        self.pressed = True
        self.draw()

    def _release(self, e):
        was = self.pressed
        self.pressed = False
        self.draw()
        if was and 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
            self.cmd()


def pill(cv, x0, y0, x1, y1, **kw):
    return round_rect(cv, x0, y0, x1, y1, (y1 - y0) / 2, **kw)


class Btn(_Anim, tk.Canvas):
    """알약(pill) 모양 단추. 마우스를 올리면 테두리·배경·아이콘 원·화살표가 부드럽게 바뀌고 눌리면 살짝 눌림.
    kind: card(흰 알약) / accent(그라데이션 알약) / flat(투명)"""

    def __init__(self, master, text, command, kind="card", font=None, tip=None, icon_name=None, w=None, h=42,
                 anchor="w", radius=None, color=None, badge=None, on_right=None):
        super().__init__(master, height=h, width=w or 10, bg=C_BG, highlightthickness=0, bd=0, cursor="hand2")
        self.color = color
        self.badge = badge                                   # 오른쪽 끝 표시(즐겨찾기 ★ 등) — 있으면 화살표 대신
        if on_right:                                         # 오른쪽 단추: 즐겨찾기·미리보기 메뉴
            self.bind("<Button-3>", on_right)
            self.bind("<Button-2>", on_right)
        self.kind, self.cmd, self.text, self.fnt, self.anchor = kind, command, text, font, anchor
        self.icon_name = icon_name
        self._anim_init()
        if w is None:
            self.pack_propagate(False)
        self.bind("<Configure>", lambda e: self.draw())
        self._bind_anim()
        if tip:
            Tip(self, tip)

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4:
            return
        t, acc = _q(self.t), self.kind == "accent"
        dy = 1 if self.pressed else 0
        pad = 4
        r = 8                                                # 네모 바탕 + 모서리만 둥글게
        if acc:
            fillc = _mix(C_ACC, "#ffffff", 0.10 * t) if not self.pressed else _mix(C_ACC, "#000000", 0.15)
            im = flat_img(w - 2 * pad, h - 2 * pad, r, fill=fillc, border=fillc, shadow=0 if self.pressed else 0.7, pad=pad)
            fg = "white"
        elif self.kind == "flat" and t == 0 and not self.pressed:
            im = None
            fg = C_TEXT
        else:
            card = self.kind == "card"
            fillc = C_PRESS if self.pressed else _mix("#ffffff" if card else C_BG, "#f7f7f4" if card else C_HOVER, t)
            borderc = _mix("#e4e4df" if card else C_BG, "#c2c2ba", t)
            im = flat_img(w - 2 * pad, h - 2 * pad, r, fill=fillc, border=borderc, shadow=(0 if self.pressed else (0.5 + 0.5 * t)) if card else 0, pad=pad)
            fg = _mix(C_TEXT, "#111111", t)
        if im is not None:
            self.create_image(0, 0, image=im, anchor="nw")
        ic = icon(self.icon_name, white=acc) if (self.icon_name and SHOW_BTN_ICONS) else None
        x = 10
        if self.anchor == "w":
            if ic is not None:
                d = h - 14
                cy = h // 2 + dy
                tile = tile_icon(self.icon_name, self.color, 28) if (self.color and not acc) else None
                self.create_image(x + d // 2, cy, image=tile if tile is not None else ic)
                x += d + 10
            else:
                x = 18 if w > 140 else 10                      # 두 칸짜리 좁은 단추는 여백을 줄여 글자를 더 보인다
            fnt = self.fnt or FONT_BTN
            room = w - x - (12 if w > 140 else 6)
            if self.badge:
                room -= 18
            import tkinter.font as tkf
            label, tw = self.text, tkf.Font(font=fnt).measure(self.text)
            if tw > room:                                      # 넘치면 글자를 조금 줄여 보고, 그래도 넘치면 …로 줄인다
                small = [(fnt[0], z) + tuple(fnt[2:]) for z in range(fnt[1] - 1, 8, -1)] or [fnt]
                fnt = next((f for f in small if tkf.Font(font=f).measure(label) <= room), small[0])
                tw = tkf.Font(font=fnt).measure(label)
            arrow = tw + 34 <= w - x                           # 글자와 화살표가 같이 들어갈 때만 화살표를 그린다(좁은 칸에서 겹쳐 깨져 보이던 것)
            if self.badge:
                self.create_text(w - 12, h // 2 + dy, text=self.badge, anchor="e", fill="#c9a227", font=(FONT[0], 11))
                arrow = False
            if tw > room:
                while len(label) > 1 and tkf.Font(font=fnt).measure(label + "…") > room:
                    label = label[:-1]
                label += "…"
            self.create_text(x, h // 2 + dy, text=label, anchor="w", fill=fg, font=fnt)
            if arrow:
                # 올리면 오른쪽에서 슬며시 나타나는 화살표
                self.create_text(w - 18 - (1 - t) * 8, h // 2 + dy, text="›", anchor="e",
                                 fill=_mix(C_CARD if self.kind == "card" else C_BG, C_ACC, t), font=(FONT[0], 14, "bold"))
        else:
            if ic is not None:
                self.create_image(w // 2, h // 2 + dy, image=ic)
            else:
                self.create_text(w // 2, h // 2 + dy, text=self.text, fill=fg, font=self.fnt or FONT_BTN)


class Chip(_Anim, tk.Canvas):
    """작은 둥근 단추(기호·숫자): 올리면 테두리가 인디고로, 살짝 커지는 느낌"""

    def __init__(self, master, text, command, tip=None, size=34, font=None, badge=None):
        super().__init__(master, width=size, height=size, bg=C_BG, highlightthickness=0, bd=0, cursor="hand2")
        self.text, self.cmd, self.size, self.fnt = text, command, size, font
        self.badge = badge            # (숫자, 속이 찼는지) — 원 숫자는 글꼴마다 크기가 달라 직접 그린다
        self._anim_init()
        self._bind_anim()
        self.draw()
        if tip:
            Tip(self, tip)

    def draw(self):
        self.delete("all")
        s, t = self.size, self.t
        t = _q(t)
        fill = C_PRESS if self.pressed else _mix(C_CARD, C_HOVER, t)
        im = aa_shape(s - 2, s - 2, 8, fill, outline=_mix(C_LINE, C_ACC, t))
        if im is not None:
            self.create_image(1, 1, image=im, anchor="nw")
        else:
            round_rect(self, 1, 1, s - 2, s - 2, 8, fill=fill, outline=_mix(C_LINE, C_ACC, t))
        c = s // 2
        if self.badge:
            n, solid = self.badge
            r = 11
            col = _mix(C_TEXT, C_ACC, t)
            self.create_oval(c - r, c - r, c + r, c + r, outline=col, width=1.6, fill=col if solid else "")
            self.create_text(c, c, text=str(n), fill="white" if solid else col,
                             font=(FONT[0], 9 if n < 10 else 8, "bold"))
            return
        self.create_text(c, c, text=self.text, fill=_mix(C_TEXT, C_ACC, t), font=self.fnt or FONT)


def grad_round(cv, x0, y0, x1, y1, r, c1, c2):
    """둥근 모서리 안을 c1→c2 로 비스듬히(왼쪽 위→오른쪽 아래) 채우는 그라데이션"""
    w = x1 - x0
    for x in range(int(w)):
        edge = max(0.0, r - min(x, w - 1 - x))
        inset = r - (r * r - edge * edge) ** 0.5 if edge > 0 else 0
        col = _mix(c1, c2, x / max(1, w - 1))
        cv.create_line(x0 + x, y0 + inset, x0 + x, y1 - inset, fill=col)


CAP = "#f9f9f7"           # 제목줄·머리 색(윈도우 제목줄 색과 같게 맞춰 창이 끊김 없이 이어지게)


def make_aurora(w, h):
    """머리 배경: 단색(CAP)에서 본문 바탕색으로 아주 살짝만 이어지는 무광 면 — 오로라·네온 번짐 없음"""
    from PIL import Image, ImageDraw
    top = tuple(int(CAP[i:i + 2], 16) for i in (1, 3, 5))
    bot = tuple(int(C_BG[i:i + 2], 16) for i in (1, 3, 5))
    base = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(base)
    for y in range(h):
        t = min(1.0, max(0.0, (y - h * 0.55) / (h * 0.45)))
        d.line((0, y, w, y), fill=tuple(round(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    return base


class _Chip:
    """머리 안 글자(연결 상태) — 예전 Label 처럼 config(text=, fg=) 로 바꿀 수 있게"""

    def __init__(self, cv, item, on_click):
        self.cv, self.item = cv, item
        cv.tag_bind(item, "<Button-1>", lambda e: on_click())

    def config(self, **kw):
        if "text" in kw:
            self.cv.itemconfig(self.item, text=kw["text"])
        if "fg" in kw:
            self.cv.itemconfig(self.item, fill=kw["fg"])

    configure = config


class GlassHeader(tk.Canvas):
    """윈도우 11 · 리니어 · 노션 느낌의 머리: 오로라 배경 위에 유리 알약 타일을 얹고, 제목줄과 한 덩어리로 이어진다.
    타일은 마우스를 올리면 부드럽게 밝아지고, 선택된 타일은 포인트 그라데이션으로 채워진다."""

    FULL_H, MIN_H = 134, 56
    PAD = 8
    PRIMARY = ("report", "week", "budget", "assembly", "audit")
    SECOND = ("press", "nat", "fav")                  # 둘째 줄: 보도·국가예산(국비) — 그 밖에 도구·기호·설정은 '⋯' 메뉴
    OVERFLOW = ("tools", "sym", "more")

    def __init__(self, master, tabs, icons, labels, on_pick, buttons, on_chip):
        W = WIDGET_W
        self.colors = TAB_COLOR
        super().__init__(master, width=W, height=self.FULL_H, highlightthickness=0, bd=0, bg=C_BG)
        self.W, self.tabs, self.icons, self.labels, self.on_pick = W, tabs, icons, labels, on_pick
        self.active, self.tiles, self._job, self.collapsed = None, {}, None, False
        self._bgpil = None
        try:
            self._bgpil = make_aurora(W, self.FULL_H)
            self._draw_logo(self._bgpil)
            self._bgimg = _pil_photo(self._bgpil)
            self.create_image(0, 0, image=self._bgimg, anchor="nw")
        except Exception:                                  # noqa: BLE001
            self._bgpil = None
            self.configure(bg=CAP)
        self._menu = None
        self._build_top(buttons, on_chip)
        self._build_tiles()
        self.winfo_toplevel().bind("<ButtonPress-1>", self._click_outside, add="+")          # '⋯' 메뉴는 바깥을 누르면 닫힌다(한 번만 단다)

    @staticmethod
    def _draw_logo(img):
        """로고: 단색 남색 둥근 네모(광택 없음)"""
        from PIL import Image, ImageDraw
        k, s = 4, 30
        m = Image.new("L", (s * k, s * k), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, s * k - 1, s * k - 1), radius=8 * k, fill=255)
        col = Image.new("RGB", (s, s), tuple(int(C_ACC[i:i + 2], 16) for i in (1, 3, 5)))
        img.paste(col, (14, 12), m.resize((s, s), Image.LANCZOS))

    # --- 맨 위: 로고·제목·연결 상태·창 단추
    def _build_top(self, buttons, on_chip):
        gl = icon("doc", white=True)
        if gl is not None:
            self.create_image(29, 27, image=gl)
        self.create_text(54, 19, text="양식 도우미", anchor="w", fill=C_TEXT, font=(FONT[0], 11, "bold"))
        st = self.create_text(54, 38, text="", anchor="w", fill=C_SUB, font=(FONT[0], 8), tags=("chip",))
        self.chip = _Chip(self, st, on_chip)
        self.tag_bind("chip", "<Enter>", lambda e: self.config(cursor="hand2"))
        self.tag_bind("chip", "<Leave>", lambda e: self.config(cursor=""))
        for i, (glyph, cmd, tip) in enumerate(buttons):
            cx = self.W - 20 - i * 28
            tag = "hb%d" % i
            ov = self.create_oval(cx - 12, 27 - 12, cx + 12, 27 + 12, fill="", outline="", tags=(tag,))
            tx = self.create_text(cx, 27, text=glyph, fill=C_SUB, font=(FONT[0], 11 if glyph != "▭" else 9, "bold"), tags=(tag,))
            self.tag_bind(tag, "<Button-1>", lambda e, c=cmd: c())
            self.tag_bind(tag, "<Enter>", lambda e, o=ov, t=tx: (self.itemconfig(o, fill="#ffffff", outline="#dfe3f5"), self.itemconfig(t, fill=C_ACC), self.config(cursor="hand2")))
            self.tag_bind(tag, "<Leave>", lambda e, o=ov, t=tx: (self.itemconfig(o, fill="", outline=""), self.itemconfig(t, fill=C_SUB), self.config(cursor="")))

    # --- 유리 타일
    def _build_tiles(self):
        """한 줄짜리 글자 알약 탭: 자주 쓰는 5개 + '⋯'(나머지는 작은 메뉴로) — 아이콘 없이 단정하게"""
        names = {k: n for n, k in self.tabs}
        rows = (([(k, names[k]) for k in self.PRIMARY]),
                ([(k, names[k]) for k in self.SECOND] + [("__more", "⋯")]))
        tw, th, gap = 38, 30, 4
        x0 = (self.W - (len(rows[0]) * tw + (len(rows[0]) - 1) * gap)) // 2
        for r, items in enumerate(rows):
            y = 58 + r * (th + 6)
            for idx, (key, name) in enumerate(items):
                x = x0 + idx * (tw + gap)
                tag = "tile_" + key
                st = {"x": x, "y": y, "w": tw, "h": th, "t": 0.0, "target": 0.0, "tag": tag, "name": name}
                self.tiles[key] = st
                st["img"] = self.create_image(x - self.PAD, y - self.PAD, anchor="nw", tags=(tag,))
                st["txt"] = self.create_text(x + tw // 2, y + th // 2, text=name, tags=(tag,), font=(FONT[0], 10))
                self.tag_bind(tag, "<Enter>", lambda e, k=key: self._hover(k, 1.0))
                self.tag_bind(tag, "<Leave>", lambda e, k=key: self._hover(k, 0.0))
                self.tag_bind(tag, "<ButtonPress-1>", lambda e, k=key: self._press(k, True))
                self.tag_bind(tag, "<ButtonRelease-1>", lambda e, k=key: self._release(k, e))
                self._paint(key)

    def _open_more(self):
        """'⋯' 메뉴: 도구·기호·설정"""
        if self._menu:
            self._close_more()
            return
        s = self.tiles["__more"]
        m = self._menu = tk.Toplevel(self)
        m.wm_overrideredirect(True)
        m.attributes("-topmost", True)
        m.configure(bg=C_LINE)
        inner = tk.Frame(m, bg="#ffffff")
        inner.pack(padx=1, pady=1)
        for key in self.OVERFLOW:
            row = tk.Label(inner, text=self.labels[key], bg="#ffffff", fg=C_TEXT, font=FONT, anchor="w", padx=14, pady=7, cursor="hand2", width=18)
            row.pack(fill="x")
            row.bind("<Enter>", lambda e, w=row: w.config(bg=C_HOVER, fg=C_ACC))
            row.bind("<Leave>", lambda e, w=row: w.config(bg="#ffffff", fg=C_TEXT))
            row.bind("<Button-1>", lambda e, k=key: (self._close_more(), self.on_pick(k)))
        x = self.winfo_rootx() + s["x"] + s["w"] - 150
        m.geometry("+%d+%d" % (max(0, x), self.winfo_rooty() + s["y"] + s["h"] + 4))
        m.bind("<Escape>", lambda e: self._close_more())
        m.bind("<FocusOut>", lambda e: self.after(150, lambda: self._left_app(m)))
        m.focus_force()

    def _left_app(self, m):
        """다른 프로그램(한글)을 누르면 메뉴를 닫는다"""
        try:
            if self._menu is m and self.focus_displayof() is None:
                self._close_more()
        except (tk.TclError, KeyError):
            pass

    def _click_outside(self, e):
        if self._menu is None:
            return
        s = self.tiles["__more"]
        if e.widget is self and s["x"] <= e.x <= s["x"] + s["w"] and s["y"] <= e.y <= s["y"] + s["h"]:
            return                                             # '⋯' 를 다시 누른 것 — 손을 뗄 때 _open_more 가 닫는다
        self._close_more()

    def _close_more(self):
        m, self._menu = self._menu, None
        if m:
            try:
                m.destroy()
            except tk.TclError:
                pass

    def _press(self, key, v):
        self.tiles[key]["p"] = v
        self._paint(key)

    def _release(self, key, e):
        s = self.tiles[key]
        was = s.get("p")
        s["p"] = False
        self._paint(key)
        if was and s["x"] - 4 <= e.x <= s["x"] + s["w"] + 4 and s["y"] - 4 <= e.y <= s["y"] + s["h"] + 4:
            if key == "__more":
                self._open_more()
            else:
                self.on_pick(key)

    def _hover(self, key, v):
        self.tiles[key]["target"] = v
        if not v:
            self.tiles[key]["p"] = False
        self.config(cursor="hand2" if v else "")
        if self._job is None:
            self._step()

    def _step(self):
        busy = False
        for k, s in self.tiles.items():
            d = s["target"] - s["t"]
            if abs(d) > 0.03:
                s["t"] += d * 0.38
                busy = True
            else:
                s["t"] = s["target"]
            self._paint(k)
        self._job = self.after(16, self._step) if busy else None

    def set_active(self, key):
        self.active = key
        for k in self.tiles:
            self._paint(k)

    def _paint(self, key):
        s = self.tiles[key]
        on = (key == self.active) or (key == "__more" and self.active in self.OVERFLOW)
        t, p = _q(s["t"]), bool(s.get("p"))
        im = self._glass(key, t, on, p)
        self.itemconfigure(s["img"], image=im if im is not None else "")
        dy = (1.5 if p else (-1 * t))
        self.coords(s["txt"], s["x"] + s["w"] // 2, s["y"] + s["h"] // 2 + dy)
        tc = self.colors.get(key if key != "__more" else self.active, C_ACC) if key != "__more" or on else C_SUB
        col = _mix(tc, "#000000", 0.12) if on else (_mix(C_SUB, C_TEXT, 0.35 + 0.4 * t) if key != "__more" else _mix(C_SUB, C_ACC, t))
        self.itemconfigure(s["txt"], fill=col, font=(FONT[0], 10, "bold" if on else "normal"))

    def _glass(self, key, t, on, p=False):
        """무광 탭: 평소엔 바탕 없음, 올리면 옅은 회색 면, 선택되면 그 분류 색을 옅게 깐 면(글자는 분류 색)"""
        s = self.tiles[key]
        if on:
            cc = self.colors.get(key if key != "__more" else self.active, C_ACC)
            fill = _mix("#ffffff", cc, 0.16 if not p else 0.24)
            return flat_img(s["w"], s["h"], 8, fill=fill, border=_mix("#ffffff", cc, 0.30), shadow=0, pad=self.PAD)
        if t == 0 and not p:
            return None
        return flat_img(s["w"], s["h"], 8, fill=C_PRESS if p else _mix(C_BG, "#e8e8e3", t), border=_mix(C_BG, "#dcdcd5", t), shadow=0, pad=self.PAD)


def _pil_photo(img):
    import base64
    import io
    bio = io.BytesIO()
    img.save(bio, "PNG")
    return tk.PhotoImage(data=base64.b64encode(bio.getvalue()))


class PillScroll(tk.Canvas):
    """가는 알약 모양 스크롤바 (평소엔 옅게, 마우스를 올리면 진하게)"""

    def __init__(self, master, command):
        super().__init__(master, width=10, bg=C_BG, highlightthickness=0, bd=0)
        self.command, self.first, self.last, self.hot, self.drag = command, 0.0, 1.0, False, None
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<Enter>", lambda e: self._hot(True))
        self.bind("<Leave>", lambda e: self._hot(False))
        self.bind("<ButtonPress-1>", self._down)
        self.bind("<B1-Motion>", self._move)

    def _hot(self, v):
        self.hot = v
        self.draw()

    def set(self, first, last):
        self.first, self.last = float(first), float(last)
        self.draw()

    def draw(self):
        self.delete("all")
        h = self.winfo_height()
        if self.last - self.first >= 0.999 or h < 20:
            return
        y0, y1 = 2 + self.first * (h - 4), 2 + self.last * (h - 4)
        y1 = max(y1, y0 + 24)
        round_rect(self, 2, y0, 8, y1, 3, fill="#b4b9c4" if self.hot else "#d3d6de", outline="")

    def _down(self, e):
        h = self.winfo_height()
        top, bot = self.first * h, self.last * h
        if top <= e.y <= bot:
            self.drag = e.y - top
        else:
            self.drag = (bot - top) / 2
            self._move(e)

    def _move(self, e):
        h = max(1, self.winfo_height())
        if self.drag is not None:
            self.command("moveto", max(0.0, min(1.0, (e.y - self.drag) / h)))


def start_week_offset(ui):
    """켤 때의 작성 주: 저장해 둔 것이 '이번 주(0)'·'다음 주(1)'일 때만 잇고, 그 밖에는 다음 주.
    (지난 주나 다다음 주를 잠깐 본 채로 껐다고 다음에 켰을 때 엉뚱한 주로 만들어지면 안 된다)"""
    off = ui.get("week_offset", 1)
    return off if off in (0, 1) else 1


class Widget(tk.Tk):
    """한글 옆에 떠 있는 양식 단추 모음. 단추를 누르면 열려 있는 한글 문서에 바로 만들어 넣는다."""

    WEEK_FORMS = {"weekly_cover": "cover", "weekly_plan": "plan", "weekly_schedule": "schedule"}     # 양식 id → make_week 의 종류

    TAB_LABEL = {"report": "보고", "week": "주간업무 · 간부회의", "budget": "예산 · 이월 조서", "press": "보도자료",
                 "assembly": "국회단계 질의서", "audit": "행정사무감사", "nat": "국가예산 신규사업", "tools": "도구 (표·날짜·문구)",
                 "sym": "기호 · 글자 겹치기", "more": "설정 · 더보기", "fav": "즐겨찾기"}
    TAB_ICON = {"report": "doc", "week": "schedule", "budget": "calc", "press": "text", "assembly": "mayor", "audit": "plan",
                "nat": "nation", "tools": "table", "sym": "swap", "more": "sliders", "fav": "doc"}
    TABS = [("보고", "report"), ("주간", "week"), ("예산", "budget"), ("보도", "press"),
            ("국회", "assembly"), ("감사", "audit"), ("국비", "nat"), ("★", "fav"), ("도구", "tools"), ("기호", "sym"),
            ("설정", "more")]
    # 양식 묶음(audience) → 탭. 사용자가 추가한 양식은 '보고' 탭에 들어간다
    AUDIENCE_TAB = {"문화유산과 보고": "report", "시장님 보고": "report", "간부회의": "week", "예산 설명자료": "budget", "참고자료(백데이터)": "budget",
                    "보도자료": "press", "국회단계 질의서": "assembly", "국회단계 서면질의서": "assembly",
                    "국회단계 정책질의서": "assembly", "행정사무감사": "audit", "감사자료 항목": "audit", "이월 조서": "budget",
                    "국가예산 신규사업": "nat"}
    GROUP_ORDER = ["문화유산과 보고", "시장님 보고", "간부회의", "예산 설명자료", "참고자료(백데이터)", "보도자료", "국회단계 서면질의서",
                   "국회단계 정책질의서", "국회단계 질의서", "행정사무감사", "감사자료 항목", "이월 조서", "국가예산 신규사업"]
    FORM_ORDER = ["report_event", "report_project", "report_mayor", "meeting_cover", "meeting_issue", "meeting_card", "issue_list", "issue_card", "issue_ref", "ref_std", "nbud_meet_list", "nbud_meet_item",
                  "budget_cover", "budget_project", "budget_ref_cover", "budget_ref_detail", "budget_ref_return", "press_release",
                  "written_cover", "written_list", "written_item", "policy_cover", "policy_list", "policy_item",
                  "policy_ref", "audit_cover", "audit_toc", "audit_common", "audit_divider", "carry_item", "carry_acc", "nbud_main", "nbud_ref1", "nbud_ref2"]
    FORM_ICONS = {"report_event": "event", "report_project": "project", "report_mayor": "mayor",
                  "meeting_cover": "cover", "meeting_issue": "event", "meeting_card": "project", "issue_list": "plan", "issue_card": "event", "issue_ref": "clip", "ref_std": "clip", "nbud_meet_list": "table", "nbud_meet_item": "nation",
                  "audit_cover": "cover", "audit_toc": "plan", "audit_common": "plan", "audit_divider": "cover", "audit_req": "project", "carry_item": "project", "carry_acc": "project",
                  "nbud_main": "nation", "nbud_ref1": "table", "nbud_ref2": "doc",
                  "weekly_cover": "cover", "weekly_plan": "plan", "weekly_schedule": "schedule",
                  "budget_cover": "cover", "budget_project": "project", "budget_ref_cover": "cover",
                  "budget_ref_detail": "project", "budget_ref_return": "plan"}

    def __init__(self, bridge=None):
        super().__init__()
        init_fonts(self)
        self.title("양식 도우미")
        self.bridge = bridge or B.HwpBridge()
        self.out = Output(self)
        self.detail = None
        self.ui = PR.load_ui()
        self._saved_ui = self._ui_text()
        self.ui["week_offset"] = start_week_offset(self.ui)
        self.tab = self.ui.get("tab", "report")
        if self.tab not in self.TAB_LABEL:
            self.tab = "report"
        self.collapsed = False
        self.docked = False
        self.last_insert = self.single_doc = None
        self._busy = self._quit_later = False
        self._today = datetime.date.today()
        self._told_broken = set()
        self._msg_job = None
        self.configure(bg=C_BG)
        try:                                             # 창·작업 표시줄 아이콘
            self._app_icon = tk.PhotoImage(file=os.path.join(registry.app_dir(), "assets", "app_256.png"))
            self.iconphoto(True, self._app_icon)
        except Exception:                                # noqa: BLE001
            pass
        self.attributes("-topmost", True)
        self.alpha = float(self.ui.get("alpha", 0.9))
        self.sharp_hover = bool(self.ui.get("sharp_hover", True))
        self.apply_alpha(self.alpha)
        self.bind("<Enter>", lambda e: self._hover_alpha(True))
        self.bind("<Leave>", lambda e: self._hover_alpha(False))
        self.resizable(False, True)
        self.minsize(WIDGET_W, 300)
        self.geometry("%dx%d+%d+%d" % ((WIDGET_W, 700) + self._start_pos()))
        try:
            ttk.Style().theme_use("vista" if sys.platform == "win32" else "clam")
        except tk.TclError:
            pass
        self.shape = tk.IntVar(value=self.ui.get("shape", 0) if 0 <= self.ui.get("shape", 0) < len(CMP.SHAPES) else 0)
        self.cmp_text = tk.StringVar()
        self.q = tk.StringVar()
        self._build_frame()
        self.show_tab(self.tab)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self.win11_style)
        self.after(300, self.auto_connect)
        self.after(1500, self.tick)

    def _start_pos(self):
        """저장해 둔 창 자리. 화면 밖이면(모니터를 뺐거나 최소화한 채 끝냈을 때) 오른쪽 위 기본 자리"""
        x, y = self.ui.get("x"), self.ui.get("y")
        vx, vy, vw, vh = screen_area(self)
        if x is None or y is None or not (vx - 60 <= x <= vx + vw - 100 and vy - 10 <= y <= vy + vh - 100):
            return max(0, self.winfo_screenwidth() - WIDGET_W - 10), 60
        return x, y

    def report_callback_exception(self, exc, val, tb):
        """단추·화면 동작 중에 난 예상 밖의 오류: 기록을 남기고 알려 준다(말없이 아무 일도 안 일어난 것처럼 보이지 않게)"""
        write_error_log("화면 동작", val)
        if sys.stderr is not None:
            import traceback
            traceback.print_exception(exc, val, tb)
        try:
            self.say("예상하지 못한 오류가 났어요 (%s) — 설정의 '오류 기록 폴더 열기'에 자세한 내용이 있어요" % (str(val)[:60] or exc.__name__), ok=False)
        except Exception:                                # noqa: BLE001
            pass

    # ---------------------------------------------------------------- 설정 저장
    def _ui_text(self):
        return json.dumps(self.ui, ensure_ascii=False, sort_keys=True, default=str)

    def save_settings(self):
        """바뀐 설정(즐겨찾기·API 키·체크 표시 …)을 바로 저장한다 — 끌 때만 저장하면 컴퓨터를 그냥 껐을 때 사라진다"""
        text = self._ui_text()
        if text != self._saved_ui and PR.save_ui(self.ui):
            self._saved_ui = text

    def apply_alpha(self, a):
        try:
            self.attributes("-alpha", max(0.4, min(1.0, a)))
        except tk.TclError:
            pass

    def _hover_alpha(self, inside):
        """창 위에 마우스가 있으면 선명하게, 벗어나면 설정한 투명도로"""
        if not self.sharp_hover:
            return
        if inside:
            self.apply_alpha(1.0)
        else:
            x, y = self.winfo_pointerxy()
            w = self.winfo_containing(x, y)
            if w is None or w.winfo_toplevel() is not self:
                self.apply_alpha(self.alpha)

    def set_alpha(self, pct):
        self.alpha = float(pct) / 100.0
        self.ui["alpha"] = self.alpha
        self.apply_alpha(self.alpha)

    def set_sharp(self):
        self.sharp_hover = bool(self._sharp_var.get())
        self.ui["sharp_hover"] = self.sharp_hover
        self.apply_alpha(self.alpha)

    def win11_style(self):
        """윈도우 11: 둥근 창 모서리 + 어두운 제목줄 (되는 경우에만)"""
        if sys.platform != "win32":
            return
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            dwm = ctypes.windll.dwmapi.DwmSetWindowAttribute
            dwm(hwnd, 33, ctypes.byref(ctypes.c_int(2)), 4)         # DWMWA_WINDOW_CORNER_PREFERENCE = ROUND
            rgb = int(CAP[1:], 16)
            bgr = ((rgb & 0xff) << 16) | (rgb & 0xff00) | (rgb >> 16)
            dwm(hwnd, 35, ctypes.byref(ctypes.c_int(bgr)), 4)             # 제목줄 색 = 머리 맨 위 색(창이 끊김 없이 이어짐)
            dwm(hwnd, 34, ctypes.byref(ctypes.c_int(bgr)), 4)             # 창 테두리 색도 같게
            dwm(hwnd, 36, ctypes.byref(ctypes.c_int(0x0029231f)), 4)  # 제목줄 글자 진한 회색
        except Exception:                                # noqa: BLE001
            pass

    # ---------------------------------------------------------------- 뼈대
    def _build_frame(self):
        buttons = (("⌄", self.to_tray, "트레이로 보내기"), ("–", self.toggle, "접기·펴기"))
        self.head = GlassHeader(self, self.TABS, self.TAB_ICON, self.TAB_LABEL, self.show_tab, buttons,
                                lambda: self.connect() if not self.bridge.connected else None)
        self.head.pack(fill="x")
        self.chip = self.head.chip
        self.tiles = self.head.tiles
        self.body = tk.Frame(self, bg=C_BG)
        self.status = tk.Label(self, text="", bg=C_BG, fg=C_SUB, font=FONT_S, anchor="w", padx=14, pady=7,
                               wraplength=WIDGET_W - 28, justify="left")
        self.status.pack(fill="x", side="bottom")
        tk.Frame(self, bg=C_LINE, height=1).pack(fill="x", side="bottom")
        undo_bar = self.undo_bar = tk.Frame(self, bg=C_BG)
        undo_bar.pack(fill="x", side="bottom", padx=10, pady=(2, 3))
        for txt, cmd, tip in (("↶ 방금 넣은 양식 되돌리기", self.undo_last, "방금 한글에 넣은 양식을 한 번에 취소해요(여러 조각으로 넣었어도)"),
                              ("↷ 다시 넣기", self.redo_last, "되돌린 양식을 다시 넣어요")):
            b = tk.Label(undo_bar, text=txt, bg=C_BG, fg=C_SUB, font=FONT_S, cursor="hand2", padx=6, pady=3)
            b.pack(side="left" if "되돌리기" in txt else "right")
            b.bind("<Button-1>", lambda e, c=cmd: c())
            b.bind("<Enter>", lambda e, w=b: w.config(fg=C_ACC))
            b.bind("<Leave>", lambda e, w=b: w.config(fg=C_SUB))
            Tip(b, tip)
        self.body.pack(fill="both", expand=True, padx=10, pady=6)      # 맨 나중에: 내용이 길어도 아래쪽 줄(되돌리기·상태)이 밀려나지 않는다
        self.hint()
        self.update_conn()

    def show_tab(self, key):
        self.tab = key
        self.head.set_active(key)
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        for w in self.body.winfo_children():
            w.destroy()
        {"week": self.build_week, "sym": self.build_symbols, "more": self.build_more, "tools": self.build_tools}.get(
            key, lambda parent, k=key: self.build_forms_tab(parent, k))(self.body)
        self.ui["tab"] = key

    def section(self, parent, text, color=None):
        row = tk.Frame(parent, bg=C_BG)
        row.pack(fill="x", pady=(14, 3), padx=4)
        if color:                                           # 묶음마다 색 점 + 같은 색 글자로 문서 종류 구별
            dot = tk.Canvas(row, width=10, height=10, bg=C_BG, highlightthickness=0, bd=0)
            dot.create_oval(1, 1, 9, 9, fill=color, outline="")
            dot.pack(side="left", padx=(0, 6), pady=(2, 0))
        tk.Label(row, text=text, bg=C_BG, fg=(_mix(color, "#3a4058", 0.35) if color else C_SUB), font=(FONT[0], 9, "bold" if color else "normal"),
                 anchor="w", justify="left", wraplength=WIDGET_W - 60).pack(side="left")

    def rebuild(self):
        self.show_tab(self.tab)

    # ---------------------------------------------------------------- 알림
    def hint(self):
        self.status.config(text="양식을 누르면 열려 있는 한글에 만들어져요", fg=C_SUB)

    def say(self, msg, ok=True):
        self.status.config(text=("✔  " if ok else "⚠  ") + msg, fg=C_OK if ok else C_BAD)
        if self._msg_job:
            self.after_cancel(self._msg_job)
        self._msg_job = self.after(3500 if ok and "\n" not in msg else 8000, self.hint)      # 안 된 까닭이나 두 줄짜리 말은 읽을 시간을 더 준다

    # ---------------------------------------------------------------- 양식 탭(보고·예산설명·보도자료·국회질의·행정감사)
    def tab_forms(self, tab):
        """이 탭에 들어갈 보고서류 양식 {묶음: [(id, meta)]} (순서 고정)"""
        groups = {}
        for fid, folder, meta in registry.list_forms():
            if meta["kind"] != "report":
                continue
            aud = meta.get("audience", "기타")
            if self.AUDIENCE_TAB.get(aud, "report") == tab:
                groups.setdefault(aud, []).append((fid, meta))
        key = lambda kv: self.GROUP_ORDER.index(kv[0]) if kv[0] in self.GROUP_ORDER else 99      # noqa: E731
        fkey = lambda it: (self.FORM_ORDER.index(it[0]) if it[0] in self.FORM_ORDER else 99, it[0])       # noqa: E731
        return {k: sorted(v, key=fkey) for k, v in sorted(groups.items(), key=key)}

    def build_forms_tab(self, parent, tab):
        if tab == "fav":
            box = self.scroll_area(parent)
            self.forms_box = box
            self.section(box, "★ 즐겨찾기", TAB_COLOR["fav"])
            metas = {fid: meta for fid, _f, meta in registry.list_forms() if meta["kind"] == "report" or fid in self.WEEK_FORMS}
            favs = [f for f in self.favorites() if f in metas]
            if not favs:
                tk.Label(box, text="자주 쓰는 양식을 오른쪽 단추로 눌러\n'즐겨찾기에 넣기'를 고르면 여기 모여요", bg=C_BG, fg=C_SUB,
                         font=FONT_S, justify="left").pack(pady=14, padx=8, anchor="w")
            for f in favs:
                self._form_btn(metas[f], f)
            return
        if tab == "report":
            prof = PR.load_profile()
            if not (prof.get("dept") or prof.get("staff_name")):
                Btn(parent, "내 정보 입력 (자동 채우기)", self.open_profile, kind="flat", h=34, anchor="w").pack(fill="x", pady=(2, 0))
        box = self.scroll_area(parent)
        self.forms_box = box
        groups = self.tab_forms(tab)
        if not groups:
            tk.Label(box, text="이 탭에 양식이 없어요", bg=C_BG, fg=C_SUB, font=FONT_S).pack(pady=10)
        for g, lst in groups.items():
            self.section(box, g, GROUP_COLOR.get(g))
            for fid, meta in lst:
                self._form_btn(meta, fid)
            if any(f == "report_mayor" for f, _ in lst):
                Btn(box, "참고자료 쪽 추가", self.make_reference, kind="flat", icon_name="clip", h=32,
                    tip="보고 1장 뒤에 새 쪽과 '참고자료' 제목을 붙여요").pack(fill="x", pady=2)

    def _form_btn(self, meta, fid, parent=None, tip=None):
        label = meta["name"] if meta.get("audience") == "감사자료 항목" else meta["name"].split(" (")[0]
        for pre in ("행정사무감사 ", "간부회의 "):          # 묶음 이름과 겹치는 앞말은 뺀다(좁은 창에서 안 잘리게)
            if label.startswith(pre) and len(label) > len(pre):
                label = label[len(pre):]
        color = GROUP_COLOR["주간업무"] if fid in self.WEEK_FORMS else FORM_COLOR.get(fid) or GROUP_COLOR.get(meta.get("audience"))
        Btn(parent or self.forms_box, label, lambda f=fid: self.make_form(f),
            tip="\n".join(x for x in (meta["name"], tip or meta.get("note", ""), "(오른쪽 단추: 미리보기 · 즐겨찾기)") if x), icon_name=self.FORM_ICONS.get(fid, "doc"),
            color=color,
            badge="★" if fid in self.favorites() else None,
            on_right=lambda e, f=fid: self.form_menu(e, f)).pack(fill="x", pady=4)

    # ---------------------------------------------------------------- 즐겨찾기·오른쪽 단추 메뉴
    def favorites(self):
        return [f for f in self.ui.get("favorites", []) if isinstance(f, str)]

    def toggle_fav(self, fid):
        fav = self.favorites()
        if fid in fav:
            fav.remove(fid)
            self.say("즐겨찾기에서 뺐어요")
        else:
            fav.append(fid)
            self.say("즐겨찾기에 넣었어요 (위쪽 ★ 탭)")
        self.ui["favorites"] = fav
        self.save_settings()
        self.rebuild()

    def form_menu(self, event, fid):
        m = tk.Menu(self, tearoff=0, font=FONT)
        m.add_command(label="미리보기", command=lambda: self.preview_form(fid))
        m.add_command(label=("★ 즐겨찾기에서 빼기" if fid in self.favorites() else "☆ 즐겨찾기에 넣기"), command=lambda: self.toggle_fav(fid))
        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            m.grab_release()

    def preview_form(self, fid):
        self.make_form(fid, preview=True)

    def make_form(self, fid, preview=False):
        """양식 단추: 주간업무 세 가지는 저장해 둔 일정으로, 나머지는 보고서 양식으로 만든다"""
        if fid in self.WEEK_FORMS:
            self.make_week(self.WEEK_FORMS[fid], preview=preview)
        else:
            self.make_report(fid, preview=preview)

    def show_preview(self, pkg, title):
        """양식 앞쪽을 대략 그려 보여 주고 '이 양식 넣기'를 누르면 True. 그리지 못하면 그냥 넣도록 True"""
        try:
            from . import preview
            pages = preview.render_pages(pkg)
        except Exception as e:                            # noqa: BLE001
            write_error_log("preview", e)
            self.say("미리보기를 그리지 못해 바로 넣어요", ok=False)
            return True
        dlg = tk.Toplevel(self)
        dlg.title("미리보기 — %s" % title)
        dlg.configure(bg=C_BG)
        dlg.attributes("-topmost", True)
        res = {"ok": False}
        tk.Label(dlg, text="대략의 모양이에요(글자 모양·표 배치를 가늠하는 용도, 한글 화면과 조금 달라요)", bg=C_BG, fg=C_SUB, font=FONT_S).pack(anchor="w", padx=12, pady=(8, 2))
        wrap = tk.Frame(dlg, bg=C_BG)
        wrap.pack(fill="both", expand=True, padx=8)
        cv = tk.Canvas(wrap, width=530, height=max(300, min(640, self.winfo_screenheight() - 220)), bg="#d9dce3", highlightthickness=0)      # 낮은 화면에서 '이 양식 넣기' 단추가 가려지지 않게
        sb = ttk.Scrollbar(wrap, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True)
        keep, y = [], 10
        from PIL import Image
        for i, im in enumerate(pages, 1):
            sc = 510.0 / im.width
            sm = im.resize((510, int(im.height * sc)), Image.LANCZOS)
            ph = _pil_photo(sm)
            keep.append(ph)
            cv.create_image(10, y, image=ph, anchor="nw")
            cv.create_text(520, y + sm.height + 2, text="%d쪽" % i, anchor="ne", fill=C_SUB, font=FONT_S)
            y += sm.height + 22
        cv.configure(scrollregion=(0, 0, 530, y))
        cv.bind("<MouseWheel>", lambda e: cv.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        cv.bind("<Button-4>", lambda e: cv.yview_scroll(-1, "units"))
        cv.bind("<Button-5>", lambda e: cv.yview_scroll(1, "units"))
        row = tk.Frame(dlg, bg=C_BG)
        row.pack(fill="x", padx=12, pady=10)

        def ok():
            res["ok"] = True
            dlg.destroy()
        Btn(row, "이 양식 넣기", ok, kind="accent", h=36, w=140, anchor="c").pack(side="right")
        Btn(row, "닫기", dlg.destroy, kind="flat", h=36, w=80, anchor="c").pack(side="right", padx=6)
        dlg.protocol("WM_DELETE_WINDOW", dlg.destroy)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self.beside(dlg, 0)
        dlg.grab_set()
        self.wait_window(dlg)
        return res["ok"]

    # ---------------------------------------------------------------- 주간 탭
    def target_monday(self):
        """작성할 주의 월요일. 기본은 '다음 주'(보통 다음 주 계획을 이번 주에 쓰므로) — ◀ ▶ 로 바꿀 수 있다"""
        off = int(self.ui.get("week_offset", 1))
        return T.week_monday(datetime.date.today()) + datetime.timedelta(days=7 * off)

    def shift_week(self, d):
        self.set_week(self.target_monday() + datetime.timedelta(days=7 * d))
        self.show_tab("week")

    def set_week(self, monday):
        """작성하는 주를 바꾼다. 위젯과 상세 창이 늘 같은 주를 보게 한다"""
        self.ui["week_offset"] = (monday - T.week_monday(datetime.date.today())).days // 7
        if self.detail is not None:
            self.detail.weekly_tab.show_week(monday)
        if self.tab == "week":
            self.rebuild()

    def check_date(self):
        """켜 둔 채 날짜가 바뀌면 '오늘 날짜' 단추와 작성 주를 새 날짜로 다시 그린다"""
        today = datetime.date.today()
        if today == self._today:
            return
        self._today = today
        if self.detail is not None:
            self.detail.weekly_tab.show_week(self.target_monday())
        if self.tab in ("week", "tools"):
            self.rebuild()

    def default_value(self, token):
        """양식 칸의 기본값 약속어: today(오늘) / target_monday(작성 대상 주의 월요일)"""
        if token == "today":
            return datetime.date.today().isoformat()
        if token == "target_monday":
            return self.target_monday().isoformat()
        return ""

    def build_week(self, parent):
        monday = self.target_monday()
        end = monday + datetime.timedelta(days=6)
        off = int(self.ui.get("week_offset", 1))
        name = {-1: "지난 주", 0: "이번 주", 1: "다음 주", 2: "다다음 주"}.get(off, "%+d주" % off)
        bar = tk.Frame(parent, bg=C_BG)
        bar.pack(fill="x", pady=(6, 0))
        Chip(bar, "◀", lambda: self.shift_week(-1), size=30, tip="앞 주").pack(side="left")
        mid = tk.Frame(bar, bg=C_BG)
        mid.pack(side="left", fill="x", expand=True)
        tk.Label(mid, text="%s 작성" % name, bg=C_BG, fg=C_ACC, font=FONT_B).pack()
        tk.Label(mid, text="%s ~ %s" % (T.fmt_date_short(monday), T.fmt_date_short(end)), bg=C_BG, fg=C_SUB,
                 font=FONT_S).pack()
        Chip(bar, "▶", lambda: self.shift_week(1), size=30, tip="다음 주").pack(side="right")
        n = len(PR.load_week(monday).get("items", []))
        tk.Label(parent, text="입력한 일정 %d건" % n, bg=C_BG, fg=C_SUB, font=FONT_S, anchor="w").pack(fill="x", pady=(4, 0))
        box = self.scroll_area(parent)
        self.section(box, "주간업무", GROUP_COLOR["주간업무"])
        for txt, fid, tip in (("주간업무계획 표지", "weekly_cover", "날짜 상자·제목 배너·순서 목차 (대상 주 날짜 자동)"),
                              ("주간업무계획", "weekly_plan", "대상 주 일정을 ❶ 행사명 + ◦ 일시/장소로"),
                              ("주간 주요일정", "weekly_schedule", "월~일 표에 시간·일정명·장소")):
            self._form_btn({"name": txt}, fid, box, tip)
        Btn(box, "일정 입력·가져오기", lambda: self.open_detail("weekly"), kind="flat", icon_name="plus", h=32,
            tip="한 번 적으면 계획과 주요일정이 같이 나와요").pack(fill="x", pady=2)
        for g, lst in self.tab_forms("week").items():
            self.section(box, g, GROUP_COLOR.get(g))
            for fid, meta in lst:
                self._form_btn(meta, fid, box)

    # ---------------------------------------------------------------- 기호 탭
    def scroll_area(self, parent):
        """길어지는 탭용 스크롤 영역 (마우스 휠 지원) → 안쪽 프레임"""
        cv = tk.Canvas(parent, bg=C_BG, highlightthickness=0)
        sb = PillScroll(parent, cv.yview)
        inner = tk.Frame(cv, bg=C_BG)
        win = cv.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", padx=(2, 0))
        cv.pack(side="left", fill="both", expand=True)

        def wheel(e):
            first, last = cv.yview()
            if last - first >= 1.0:                         # 다 보이는 짧은 탭은 움직이지 않는다(움직이면 위에 빈틈이 생긴다)
                return
            try:
                if e.widget.winfo_toplevel() is not self:   # 미리보기·마법사 같은 다른 창 위에서 굴린 휠
                    return
            except AttributeError:
                return
            cv.yview_scroll(-1 if (e.delta > 0 or e.num == 4) else 1, "units")
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            cv.bind_all(ev, wheel)
        return inner

    def build_symbols(self, parent):
        parent = self.scroll_area(parent)
        self.build_compose(parent)                        # 글자 겹치기(네모·원 안 숫자)를 맨 위에
        recent = self.ui.get("recent_syms", [])
        if recent:
            self.section(parent, "최근")
            self._sym_grid(parent, [(c, "") for c in recent[:12]])
        for name, items in SYMBOL_GROUPS:
            self.section(parent, name)
            self._sym_grid(parent, items)

    def _sym_grid(self, parent, items):
        import unicodedata
        grid = tk.Frame(parent, bg=C_BG)
        grid.pack(anchor="w")
        for i, (ch, tip) in enumerate(items):
            badge = None
            name = unicodedata.name(ch, "")
            if "CIRCLED DIGIT" in name or "CIRCLED NUMBER" in name or "NEGATIVE CIRCLED" in name or "DINGBAT" in name and "CIRCLED" in name:
                num = unicodedata.numeric(ch, None)
                if num is not None and 1 <= num <= 20:
                    badge = (int(num), "NEGATIVE" in name)
            Chip(grid, ch, lambda c=ch, t=tip: self.put_symbol(c, t), tip=tip or None, size=34,
                 font=(FONT[0], 12), badge=badge).grid(row=i // 6, column=i % 6, padx=2, pady=2)

    # ---------------------------------------------------------------- 도구 탭 (행정에서 자주 쓰는 것)
    def build_tools(self, parent):
        parent = self.scroll_area(parent)
        self.section(parent, "표 만들기")
        row = tk.Frame(parent, bg=C_BG)
        row.pack(fill="x")
        self._tb_rows = tk.IntVar(value=max(1, min(30, self.ui.get("tb_rows", 3))))
        self._tb_cols = tk.IntVar(value=max(1, min(30, self.ui.get("tb_cols", 3))))
        for lab, var in (("줄", self._tb_rows), ("칸", self._tb_cols)):
            tk.Label(row, text=lab, bg=C_BG, fg=C_SUB, font=FONT_S).pack(side="left", padx=(0, 3))
            Chip(row, "−", lambda v=var: v.set(max(1, int(v.get()) - 1)), size=26, font=(FONT[0], 11, "bold")).pack(side="left")
            tk.Label(row, textvariable=var, bg=C_BG, fg=C_TEXT, font=FONT_B, width=3).pack(side="left")
            Chip(row, "+", lambda v=var: v.set(min(30, int(v.get()) + 1)), size=26, font=(FONT[0], 11, "bold")).pack(side="left", padx=(0, 10))
        Btn(parent, "표 넣기", self.put_table, icon_name="table", tip="커서 위치에 줄×칸 표를 만들어요").pack(fill="x", pady=4)
        self.section(parent, "오늘 날짜")
        today = datetime.date.today()
        wd = "월화수목금토일"[today.weekday()]
        for txt in ("%d. %d. %d." % (today.year, today.month, today.day),
                    "%d. %d. %d.(%s)" % (today.year, today.month, today.day, wd),
                    "%d년 %d월 %d일" % (today.year, today.month, today.day),
                    "’%02d. %d. %d." % (today.year % 100, today.month, today.day)):
            Btn(parent, txt, lambda t=txt: self.put_text(t), kind="flat", icon_name="date", h=34).pack(fill="x", pady=2)
        self.section(parent, "쪽")
        Btn(parent, "쪽 나누기", self.put_pagebreak, icon_name="pagebreak", tip="커서 위치에서 다음 쪽으로").pack(fill="x", pady=4)
        self.section(parent, "자주 쓰는 문구")
        grid = tk.Frame(parent, bg=C_BG)
        grid.pack(fill="x")
        phrases = ["붙임 ", "끝.", "※ ", "(단위 : 천원)", "(단위 : 원)", "<참고>", "(참고)", "해당없음", "- 이하 여백 -", "추진실적", "향후계획", "기대효과"]
        for i, ph in enumerate(phrases):
            Btn(grid, ph.strip() or ph, lambda p=ph: self.put_text(p), kind="flat", h=32).grid(
                row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)
        self.section(parent, "금액 바꿔 쓰기")
        self._money = tk.StringVar()
        ent = tk.Entry(parent, textvariable=self._money, font=FONT, relief="flat", highlightthickness=1,
                       highlightbackground=C_LINE, highlightcolor=C_ACC)
        ent.pack(fill="x", ipady=5)
        ent.bind("<KeyRelease>", lambda e: self.refresh_money())
        tk.Label(parent, text="304441020 · 3억 5천만 · 250백만원처럼 쓰면 쓰는 방식별로 바꿔줘요. 누르면 한글에 넣어요", bg=C_BG, fg=C_SUB, font=FONT_S,
                 anchor="w", wraplength=WIDGET_W - 40, justify="left").pack(fill="x")
        self._money_box = tk.Frame(parent, bg=C_BG)
        self._money_box.pack(fill="x")
        self.section(parent, "글자 모양")
        self.cmd_grid(parent, (
            ("자간 좁게", lambda: self.cmd("자간 좁게", "CharShapeSpacingDecrease")),
            ("자간 넓게", lambda: self.cmd("자간 넓게", "CharShapeSpacingIncrease")),
            ("자간·장평 기본", lambda: self.char_fmt("자간·장평 기본", Spacing=0, Ratio=100)),
            ("글자 크게", lambda: self.cmd("글자 크게", "CharShapeHeightIncrease")),
            ("글자 작게", lambda: self.cmd("글자 작게", "CharShapeHeightDecrease")),
            ("굵게", lambda: self.cmd("굵게", "CharShapeBold")),
            ("빨간 글자", lambda: self.char_fmt("빨간 글자", TextColor=(255, 0, 0))),
            ("파란 글자", lambda: self.char_fmt("파란 글자", TextColor=(0, 0, 255))),
            ("검은 글자", lambda: self.char_fmt("검은 글자", TextColor=(0, 0, 0))),
        ))
        self.section(parent, "이동")
        self.cmd_grid(parent, (
            ("문서 처음", lambda: self.cmd("문서 처음", "MoveDocBegin")),
            ("문서 끝", lambda: self.cmd("문서 끝", "MoveDocEnd")),
            ("위로 5줄", lambda: self.cmd("위로 5줄", *(["MoveUp"] * 5), many=True)),
            ("아래로 5줄", lambda: self.cmd("아래로 5줄", *(["MoveDown"] * 5), many=True)),
        ))
        self.section(parent, "쪽 번호")
        self.cmd_grid(parent, (
            ("가운데 아래", lambda: self.pagenum("가운데 아래", 5)),
            ("오른쪽 아래", lambda: self.pagenum("오른쪽 아래", 6)),
            ("가운데 위", lambda: self.pagenum("가운데 위", 2)),
            ("쪽 번호 없애기", lambda: self.pagenum("쪽 번호 없애기", 0)),
            ("현재 쪽 번호 넣기", lambda: self.cmd("현재 쪽 번호", "InsertCpNo")),
            ("전체 쪽수 넣기", lambda: self.cmd("전체 쪽수", "InsertTpNo")),
        ))
        self.section(parent, "표 다듬기 (표 안에 커서·블록)")
        self.cmd_grid(parent, (
            ("블록 합계", lambda: self.cmd("블록 합계", "TableFormulaSumAuto")),
            ("블록 평균", lambda: self.cmd("블록 평균", "TableFormulaAvgAuto")),
            ("블록 곱", lambda: self.cmd("블록 곱", "TableFormulaProAuto")),
            ("셀 합치기", lambda: self.cmd("셀 합치기", "TableMergeCell")),
            ("셀 좌우 둘로", lambda: self.split("셀 좌우 둘로", 1, 2)),
            ("셀 위아래 둘로", lambda: self.split("셀 위아래 둘로", 2, 1)),
            ("셀 회색 바탕", lambda: self.fill("셀 회색 바탕", 217, 217, 217)),
            ("셀 하늘색 바탕", lambda: self.fill("셀 하늘색 바탕", 221, 235, 247)),
            ("너비 같게", lambda: self.cmd("너비 같게", "TableDistributeCellWidth", "TableEqualCellWidth")),
            ("높이 같게", lambda: self.cmd("높이 같게", "TableDistributeCellHeight", "TableEqualCellHeight")),
            ("아래에 줄 추가", lambda: self.cmd("아래에 줄 추가", "TableAppendRow")),
            ("가운데 정렬", lambda: self.cmd("셀 가운데 정렬", "TableCellAlignCenterCenter")),
        ))
        self.section(parent, "공문 틀")
        self.cmd_grid(parent, (
            ("공문 본문 틀", lambda: self.put_text(OFFICIAL_BODY)),
            ("회신 공문 틀", lambda: self.put_text(OFFICIAL_REPLY)),
        ))
        self.section(parent, "선택한 글 다듬기")
        tk.Label(parent, text="한글에서 글을 블록으로 선택하고 누르면 그 글이 바로 바뀌어요 (되돌리기: Ctrl+Z)", bg=C_BG, fg=C_SUB,
                 font=FONT_S, anchor="w", wraplength=WIDGET_W - 40, justify="left").pack(fill="x")
        tg = tk.Frame(parent, bg=C_BG)
        tg.pack(fill="x", pady=(2, 0))
        for i, (name, tip, fn) in enumerate(BT.TOOLS):
            Btn(tg, name, lambda n=name, f=fn: self.tidy(n, f), kind="flat", h=32, tip=tip).grid(
                row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
        tg.columnconfigure(0, weight=1)
        tg.columnconfigure(1, weight=1)
        n0 = (len(BT.TOOLS) + 1) // 2
        Btn(tg, "앞뒤에 붙이기", self.tidy_around, kind="flat", h=32, tip="줄마다 앞·뒤에 글을 붙여요").grid(
            row=n0, column=0, sticky="ew", padx=2, pady=2)
        Btn(tg, "찾아 바꾸기", self.tidy_replace, kind="flat", h=32, tip="선택한 글 안에서만 찾아 바꿔요").grid(
            row=n0, column=1, sticky="ew", padx=2, pady=2)

    def cmd_grid(self, parent, items):
        g = tk.Frame(parent, bg=C_BG)
        g.pack(fill="x", pady=(2, 0))
        for i, (name, fn) in enumerate(items):
            Btn(g, name, fn, kind="flat", h=32).grid(row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
        g.columnconfigure(0, weight=1)
        g.columnconfigure(1, weight=1)

    def cmd(self, name, *actions, many=False):
        """한글 명령 실행(되는 이름 하나) — many=True 면 같은 명령을 모두 차례로"""
        if not self._need_hwp(name):
            return
        try:
            if many:
                for a in actions:
                    self.bridge.run_action(a)
            else:
                self.bridge.run_action(*actions)
            self.say("%s" % name)
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    def char_fmt(self, name, **kw):
        if not self._need_hwp(name):
            return
        try:
            self.bridge.char_shape(**kw)
            self.say("%s: 글자 모양을 바꿨어요" % name)
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    def split(self, name, rows, cols):
        if not self._need_hwp(name):
            return
        try:
            self.bridge.split_cell(rows, cols)
            self.say(name)
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    def fill(self, name, r, g, b):
        if not self._need_hwp(name):
            return
        try:
            self.bridge.cell_fill(r, g, b)
            self.say(name)
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    def pagenum(self, name, pos):
        if not self._need_hwp("쪽 번호"):
            return
        try:
            self.bridge.page_number(pos)
            self.say("쪽 번호: %s" % name)
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    def tidy(self, name, fn):
        if not self._need_hwp(name):
            return
        try:
            sel = self.bridge.get_selection_text().replace("\r", "")
            if not sel.strip():
                self.say("바꿀 글을 먼저 선택(블록)해 주세요", ok=False)
                return
            new = fn(sel.rstrip("\n"))
            if new == sel.rstrip("\n"):
                self.say("%s: 바꿀 것이 없어요" % name)
                return
            self.bridge.replace_selection(new)
            self.say("%s: 선택한 글을 바꿨어요" % name)
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    def ask_pair(self, title, labels, hints=("", "")):
        """입력칸 둘이 있는 작은 창 → (값1, 값2) 또는 None"""
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.configure(bg=C_BG)
        dlg.attributes("-topmost", True)
        ents = []
        for lab in labels:
            tk.Label(dlg, text=lab, bg=C_BG, fg=C_TEXT, font=FONT, anchor="w").pack(fill="x", padx=14, pady=(10, 0))
            e = tk.Entry(dlg, width=34, font=FONT, relief="flat", highlightthickness=1, highlightbackground=C_LINE, highlightcolor=C_ACC)
            e.pack(padx=14, ipady=5, fill="x")
            ents.append(e)
        res = {"v": None}

        def ok():
            res["v"] = tuple(e.get() for e in ents)
            dlg.destroy()
        row = tk.Frame(dlg, bg=C_BG)
        row.pack(fill="x", padx=14, pady=12)
        Btn(row, "바꾸기", ok, kind="accent", h=36, w=110, anchor="c").pack(side="right")
        Btn(row, "취소", dlg.destroy, kind="flat", h=36, w=80, anchor="c").pack(side="right", padx=6)
        self.beside(dlg, 120)
        ents[0].focus_set()
        ents[-1].bind("<Return>", lambda _e: ok())
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.grab_set()
        self.wait_window(dlg)
        return res["v"]

    def tidy_around(self):
        r = self.ask_pair("앞뒤에 붙이기", ("줄 앞에 붙일 글", "줄 뒤에 붙일 글"))
        if r and (r[0] or r[1]):
            self.tidy("앞뒤에 붙이기", lambda t: BT.add_around(t, r[0], r[1]))

    def tidy_replace(self):
        r = self.ask_pair("찾아 바꾸기 (선택한 글 안에서)", ("찾을 글", "바꿀 글"))
        if r and r[0]:
            self.tidy("찾아 바꾸기", lambda t: BT.replace_all(t, r[0], r[1]))

    parse_money = staticmethod(BT.parse_money)

    @staticmethod
    def money_forms(won):
        """원 단위 정수 → 여러 표기 (천원·백만원·억원은 반올림)"""
        out = ["{:,}원".format(won)]
        if won >= 1000:
            out.append("{:,}천원".format((won + 500) // 1000))
        if won >= 1000000:
            out.append("{:,}백만원".format((won + 500000) // 1000000))
        if won >= 10000:
            eok, rest = divmod(won, 100000000)
            jo, eok = divmod(eok, 10000)
            man, wn = divmod(rest, 10000)
            parts = []
            if jo:
                parts.append("{:,}조".format(jo))
            if eok:
                parts.append("{:,}억".format(eok))
            if man:
                parts.append("{:,}만".format(man))
            if wn:
                parts.append("{:,}".format(wn))
            out.append(" ".join(parts) + "원")
        if won >= 100000000:
            n = (won + 500000) // 1000000                                             # 백만 단위 = 0.01억
            out.append("%s.%02d억원" % ("{:,}".format(n // 100), n % 100))
        if 0 < won < 10 ** 16:                                                         # 공문서의 금액 적기(행정업무규정 시행규칙 제2조)
            out.append("금{:,}원(금{}원)".format(won, BT.num_to_korean(won)))
        return out

    def refresh_money(self):
        for w in self._money_box.winfo_children():
            w.destroy()
        raw = self._money.get().strip()
        if not raw:
            return
        won = self.parse_money(raw)
        if won is None:
            tk.Label(self._money_box, text="금액으로 읽을 수 없어요", bg=C_BG, fg=C_BAD, font=FONT_S, anchor="w").pack(fill="x")
            return
        for txt in self.money_forms(won):
            Btn(self._money_box, txt, lambda t=txt: self.put_text(t), kind="flat", h=32, icon_name="calc").pack(fill="x", pady=2)

    def put_text(self, text):
        if not self._need_hwp("문구"):
            return
        try:
            self.bridge.insert_text(text)
            self.say("넣었어요: %s" % text.strip())
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    def put_table(self):
        if not self._need_hwp("표"):
            return
        try:
            r, c = int(self._tb_rows.get()), int(self._tb_cols.get())
        except (ValueError, tk.TclError):
            self.say("줄·칸은 숫자로 넣어 주세요", ok=False)
            return
        self.ui["tb_rows"], self.ui["tb_cols"] = r, c
        try:
            self.bridge.insert_table(r, c)
            self.say("%d줄 × %d칸 표를 넣었어요" % (r, c))
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    def put_pagebreak(self):
        if not self._need_hwp("쪽 나누기"):
            return
        try:
            self.bridge.break_page()
            self.say("쪽을 나눴어요")
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    # ---------------------------------------------------------------- 겹치기 탭
    def build_compose(self, parent):
        self.section(parent, "글자 겹치기 모양")
        for i, (name, _t, _n) in enumerate(CMP.SHAPES):
            tk.Radiobutton(parent, text=name, variable=self.shape, value=i, bg=C_BG, font=FONT, anchor="w", fg=C_TEXT,
                           activebackground=C_BG, selectcolor=C_CARD, highlightthickness=0,
                           command=lambda: self.ui.__setitem__("shape", self.shape.get())).pack(fill="x", pady=1)
        self.section(parent, "숫자")
        grid = tk.Frame(parent, bg=C_BG)
        grid.pack(anchor="w")
        for n in range(1, 21):
            Chip(grid, str(n), lambda t=str(n): self.put_compose(t), size=40, font=FONT_B).grid(
                row=(n - 1) // 5, column=(n - 1) % 5, padx=2, pady=2)
        self.section(parent, "다른 글자")
        row = tk.Frame(parent, bg=C_BG)
        row.pack(fill="x")
        e = tk.Entry(row, textvariable=self.cmp_text, width=7, font=FONT, relief="flat", highlightthickness=1,
                     highlightbackground=C_LINE, highlightcolor=C_ACC, bg="white")
        e.pack(side="left", ipady=6)
        e.bind("<Return>", lambda ev: self.put_compose(self.cmp_text.get()))
        Btn(row, "넣기", lambda: self.put_compose(self.cmp_text.get()), kind="accent", anchor="c", w=84, h=34).pack(
            side="left", padx=6)

    # ---------------------------------------------------------------- 더보기 탭
    def build_more(self, parent):
        parent = self.scroll_area(parent)
        self.section(parent, "상세 입력")
        Btn(parent, "상세 입력 창", self.open_detail, icon_name="sliders", tip="칸을 직접 채워 만들기·본문 입력").pack(fill="x", pady=4)
        Btn(parent, "새 양식 추가 마법사", self.open_form_wizard, icon_name="plus",
            tip="양식으로 쓴 한글 파일(.hwpx)을 골라 단계별로 새 양식을 만들어요").pack(fill="x", pady=4)
        self.section(parent, "서식 바꾸기")
        tk.Label(parent, text="글을 선택하고 양식을 누르면 그 글이 양식으로 바뀌어요", bg=C_BG, fg=C_SUB, font=FONT_S, anchor="w",
                 wraplength=WIDGET_W - 24, justify="left").pack(fill="x", padx=4)
        self._convert_var = tk.IntVar(value=1 if self.ui.get("convert") else 0)
        tk.Checkbutton(parent, text="선택 없으면 문서 전체 변환", variable=self._convert_var, bg=C_BG, fg=C_TEXT, font=FONT_S,
                       activebackground=C_BG, selectcolor=C_CARD, highlightthickness=0, anchor="w",
                       command=lambda: self.ui.__setitem__("convert", bool(self._convert_var.get()))).pack(fill="x", padx=2, pady=(2, 0))
        self.section(parent, "설정")
        Btn(parent, "한글 옆에 붙이기", self.dock, kind="flat", icon_name="dock").pack(fill="x", pady=2)
        Btn(parent, "내 정보 (과·담당자)", self.open_profile, icon_name="user").pack(fill="x", pady=4)
        Btn(parent, "한글에 다시 연결", self.connect, kind="flat", icon_name="link").pack(fill="x", pady=4)
        Btn(parent, "오류 기록 폴더 열기", self.open_log_dir, kind="flat", icon_name="doc",
            tip="양식 넣기가 실패하면 자세한 내용이 error.log 에 남아요").pack(fill="x", pady=4)
        Btn(parent, "프로그램 완전 종료", self.quit_app, kind="flat", icon_name="tray",
            tip="창을 닫으면 트레이로 가요. 아예 끄려면 여기 또는 트레이 아이콘 메뉴의 '종료'").pack(fill="x", pady=4)
        self.section(parent, "넣는 방식")
        self._mode_var = tk.StringVar(value=self.ui.get("insert_mode", "step"))
        for val, txt in (("step", "차례대로 입력 (문서 끝에서, 기본)"), ("whole", "한 번에 넣기")):
            tk.Radiobutton(parent, text=txt, variable=self._mode_var, value=val, bg=C_BG, font=FONT, anchor="w",
                           fg=C_TEXT, activebackground=C_BG, selectcolor=C_CARD, highlightthickness=0,
                           command=lambda: self.ui.__setitem__("insert_mode", self._mode_var.get())).pack(fill="x")
        self._pv_var = tk.IntVar(value=1 if self.ui.get("preview_first") else 0)
        tk.Checkbutton(parent, text="양식을 넣기 전에 항상 미리보기", variable=self._pv_var, bg=C_BG, fg=C_TEXT, font=FONT_S,
                       activebackground=C_BG, selectcolor=C_CARD, highlightthickness=0, anchor="w",
                       command=lambda: self.ui.__setitem__("preview_first", bool(self._pv_var.get()))).pack(fill="x", padx=2, pady=(6, 0))
        self.section(parent, "AI 작성 (보도자료)")
        tk.Label(parent, text="Anthropic API 키를 넣으면 보도자료를 프롬프트처럼 적어서 AI가 써 줘요. 인터넷이 필요하고, 적은 글은 AI 서버로 전송돼요. 키는 이 PC 설정 파일에만 저장돼요.",
                 bg=C_BG, fg=C_SUB, font=FONT_S, anchor="w", wraplength=WIDGET_W - 40, justify="left").pack(fill="x", padx=4)
        self._ai_key = tk.StringVar(value=self.ui.get("ai_key", ""))
        ke = tk.Entry(parent, textvariable=self._ai_key, show="•", font=FONT, relief="flat", highlightthickness=1,
                      highlightbackground=C_LINE, highlightcolor=C_ACC)
        ke.pack(fill="x", ipady=5, pady=(4, 0))
        self._ai_key.trace_add("write", lambda *a: self.ui.__setitem__("ai_key", self._ai_key.get().strip()))
        self.section(parent, "엔진 실험 (양식 만들기에는 쓰지 않아요)")
        tk.Label(parent, text="한글 명령으로 직접 만드는 엔진을 다듬는 중이에요. 아래 검증은 새 문서에서 시험만 하고, 양식 만들기 결과에는 영향이 없어요.",
                 bg=C_BG, fg=C_SUB, font=FONT_S, anchor="w", wraplength=WIDGET_W - 40, justify="left").pack(fill="x", padx=4)
        Btn(parent, "엔진 검증 (모든 양식)", self.run_engine_check, icon_name="calc",
            tip="새 문서에서 모든 양식을 명령으로 만들어 원본과 비교해요. 결과 파일을 보내 주시면 엔진을 고쳐요").pack(fill="x", pady=(6, 2))
        Btn(parent, "검증 결과 보기", self.open_engine_report, kind="flat", icon_name="doc").pack(fill="x", pady=2)
        self.section(parent, "창 투명도")
        row = tk.Frame(parent, bg=C_BG)
        row.pack(fill="x")
        sc = tk.Scale(row, from_=50, to=100, orient="horizontal", showvalue=True, command=self.set_alpha, bg=C_BG,
                      troughcolor=C_LINE, highlightthickness=0, bd=0, fg=C_SUB, font=FONT_S, length=WIDGET_W - 40,
                      activebackground=C_ACC)
        sc.set(int(self.alpha * 100))
        sc.pack(fill="x")
        self._sharp_var = tk.IntVar(value=1 if self.sharp_hover else 0)
        tk.Checkbutton(parent, text="마우스를 올리면 선명하게", variable=self._sharp_var, command=self.set_sharp, bg=C_BG,
                       font=FONT_S, fg=C_TEXT, activebackground=C_BG, selectcolor=C_CARD, highlightthickness=0,
                       anchor="w").pack(fill="x")
        tk.Label(parent, justify="left", anchor="w", bg=C_BG, fg=C_SUB, font=FONT_S, wraplength=WIDGET_W - 36, text=(
            "\n· 양식을 누르면 한글에서 커서가 있는 곳에 들어가요\n· 한글을 먼저 열어 두세요\n"
            "· 모양이 어긋나면 한글에서 Ctrl+Z 로 되돌릴 수 있어요\n\n버전 %s" % registry.version())).pack(fill="x", pady=8)

    # ---------------------------------------------------------------- 동작
    def _locked(self):
        """양식을 조각조각 넣는 중에는 다른 것을 넣지 않는다(두 양식이 서로 섞여 들어간다)"""
        if self._busy:
            self.say("아직 넣는 중이에요 — 끝난 뒤에 눌러 주세요", ok=False)
        return self._busy

    def make_report(self, fid, preview=False):
        if self._locked():
            return
        done = None                                      # 다 넣은 뒤 보여 줄 말
        try:
            f = registry.load_form(fid)
            prof = PR.load_profile()
            vals = {}
            for fl in f.fields:
                v = ""
                d = fl.get("default")
                if d in ("today", "target_monday"):
                    v = self.default_value(d)
                elif d:
                    v = d
                if fl.get("profile") and prof.get("autofill", True):
                    v = PR.profile_value(prof, fl["profile"]) or v
                vals[fl["key"]] = v
            plain = f.meta.get("style", {}).get("body_mode") == "plain"      # 보도자료처럼 본문을 직접 쓰는 양식은 틀만
            outline = "" if (plain or not f.meta.get("has_body", True)) else (f.meta.get("starter") or T.DEFAULT_STARTER)
            replace, source = None, ""                   # source: 이 양식으로 옮길 글(선택한 글 또는 문서 전체)
            if plain:                                    # 보도자료: 대략 적은 글(선택한 글 또는 입력창)을 흔한 보도자료 구성의 초안으로
                rough, sel_used = "", False
                if self.bridge.connected:
                    sel = self.bridge.get_selection_text()
                    if sel.strip():
                        rough, sel_used = sel, True
                use_ai = bool(self.ui.get("ai_key"))
                if not rough:
                    if use_ai:
                        rough = self.ask_rough("보도자료 작성 (AI)", "만들고 싶은 보도자료를 프롬프트처럼 자유롭게 적어 주세요.\n"
                                               "(행사명·일시·장소·대상·내용·강조할 점 등. 적은 글은 AI 서버로 전송돼요)",
                                               "예)\n11월 20일 금요일 오후 2시 중앙체육관에서 열리는 익산 푸드 페스티벌 보도자료. 시민 누구나 참여,\n"
                                               "먹거리 부스 30개와 체험행사, 지역 가수 공연. 담당 문화관광과")
                    else:
                        rough = self.ask_rough("보도자료 초안", "제목, 일시·장소·주최·대상·내용을 대략 적으면 보도자료 문단으로 정리해 드려요.\n"
                                               "(비워 두면 틀만 넣어요. AI로 쓰려면 더보기에서 API 키를 넣으세요)",
                                               "예)\n익산 푸드 페스티벌\n일시: 2026. 11. 20.(금) 14:00\n장소: 중앙체육관\n"
                                               "주최: 익산시\n대상: 시민 누구나\n내용: 먹거리 부스 운영\n내용: 체험 행사")
                    if rough is None:                    # 창을 그냥 닫았다 = 그만두기
                        self.say("보도자료 만들기를 그만뒀어요")
                        return
                if rough.strip():
                    from . import press
                    dept0, tel0 = prof.get("dept", ""), PR.profile_value(prof, "staff_tel")
                    r0 = None
                    if use_ai:
                        from . import ai
                        key0, model0 = self.ui.get("ai_key", ""), self.ui.get("ai_model") or None
                        how, r0 = self.wait_ai(lambda: ai.generate_press(rough, press.ORG, dept0, tel0, key0, model0))
                        if how == "stop":
                            self.say("보도자료 만들기를 그만뒀어요")
                            return
                        if how == "error":
                            write_error_log("ai", r0)
                            messagebox.showwarning("AI 작성", "%s\n\n기본 초안(규칙 방식)으로 대신 만들어요." % (
                                r0 if isinstance(r0, ai.AIError) else "예상하지 못한 오류가 났어요 (%s)" % r0))
                            r0 = None
                    if r0 is None:
                        r0 = press.draft_full(rough, dept=dept0, tel=tel0)
                    for k0 in ("title", "sub1", "sub2"):
                        if r0[k0] and any(x["key"] == k0 for x in f.fields):
                            vals[k0] = r0[k0]
                    outline = "\n".join(r0["paras"])
                    if sel_used and self.bridge.get_selection_text() == rough:
                        replace = "selection"
                    elif sel_used:                       # AI 가 쓰는 사이 한글에서 다른 곳을 골랐다 → 그 글을 지우면 안 된다
                        done = "선택한 곳이 바뀌어서, 지우지 않고 커서가 있는 곳에 넣었어요"
            if outline and not plain and self.bridge.connected:
                # ① 글을 선택해 두고 양식을 누르면 그 글이 그 양식으로 바뀐다(서식 무시하고 쓴 글도 됨).
                # ② 방금 이 문서에 보고서 양식 하나를 넣고 내용을 써 둔 상태에서 다른 보고서 양식을 누르면,
                #    머리 표의 값(제목·부서·보고일·담당자)과 본문을 그대로 새 양식으로 옮긴다(물어보지 않음, 한글에서 Ctrl+Z 로 되돌림).
                # ③ 그 밖의 경우 '문서 전체' 설정을 켠 때만, 물어본 뒤 전체를 바꾼다.
                sel = self.bridge.get_selection_text()
                src, whole, moved = (sel if sel.strip() else ""), False, False
                sd = self.single_doc
                if not src.strip() and sd and sd.get("fid") != fid and self._is_report_body(sd.get("fid")) and self._same_doc(sd):
                    src = self.bridge.get_all_text()
                    if src.strip() and self._unchanged(sd, src):
                        # 방금 넣은 양식에서 아무것도 쓰지 않았다 → 옮길 내용이 없으니 그 양식을 지우고 누른 양식을 처음 모양 그대로 넣는다
                        replace = "all"
                        done = "아직 쓴 내용이 없어서 '%s' 양식으로 새로 넣었어요" % f.meta["name"].split(" (")[0]
                        src = ""
                    else:
                        whole = moved = bool(src.strip())
                elif not src.strip() and self.ui.get("convert"):
                    src = self.bridge.get_all_text()
                    whole = bool(src.strip())
                    if whole and not messagebox.askyesno(
                            "서식 바꾸기", "문서 전체를 '%s' 양식으로 바꿔 넣을까요?\n(한글에서 Ctrl+Z 로 되돌릴 수 있어요)" % f.meta["name"].split(" (")[0]):
                        return
                if src.strip():
                    source, replace = src, "all" if whole else "selection"
                    if moved:
                        done = "쓴 내용을 ‘%s’ 양식으로 옮겼어요 (되돌리기: Ctrl+Z)" % f.meta["name"].split(" (")[0]
            if not plain and not f.meta.get("has_body", True) and self.bridge.connected:
                # 틀만 있는 양식(이월 조서·국가예산 신규사업 등): 글을 선택하고 누르면 같은 표·항목 칸·제목 아래에 값을 채워 넣는다
                sel_f = self.bridge.get_selection_text()
                if sel_f.strip():
                    source, replace = sel_f, "selection"
            if source:
                pkg, filled, lost = self._from_text(f, vals, outline, source, replace == "all")
                if not f.meta.get("has_body", True):
                    done = "선택한 글을 '%s' 양식 칸 %d곳에 옮겼어요 (되돌리기: Ctrl+Z)" % (f.meta["name"].split(" (")[0], filled)
                    if lost:
                        done += "\n넣을 자리가 없어 빠진 글이 %d줄 있어요 — %s" % (len(lost), " / ".join(x[:24] for x in lost[:2]))
            else:
                pkg = f.render(vals, outline)
        except Exception as e:                           # noqa: BLE001
            write_error_log("make_report %s" % fid, e)
            messagebox.showerror("만들 수 없어요", str(e))
            return
        if not self._ask_preview(pkg, f.meta["name"].split(" (")[0], preview, replace):
            return
        PR.push_recent(self.ui, "recent_forms", fid, 5)
        self.busy(lambda: self.out.insert(pkg, f.id, replace, done=done))

    def _from_text(self, f, vals, starter, src, whole=False):
        """선택한 글(whole=True 면 문서 전체) src 를 양식 f 로 → (만든 문서, 글을 넣은 칸 수, 넣을 자리가 없어 빠진 줄들).
        starter: 양식의 기본 본문 — 제목이나 양식의 표만 골라 본문에 넣을 글이 없을 때 쓴다.
        표는 한글에서 칸까지 읽어 옮기고, 그렇게 읽히지 않으면 글로만 옮긴다(까닭은 error.log 에)"""
        def make(blocks):
            doc = framefill.read_doc(f, src, blocks)          # 제목 상자·머리 표의 값, 추진방향 표의 글, 본문, 표
            pkg = f.render({**vals, **doc.vals}, doc.outline.strip() and doc.outline or starter, doc.tables)
            if f.meta.get("has_body", True):
                return pkg, 0, []
            n = framefill.fill_frame(pkg, doc.rest) + doc.tables.moved
            return pkg, n, framefill.left_out(pkg, doc.rest)
        try:
            blocks = self.bridge.get_blocks(src, whole)
            if blocks:
                return make(blocks)
        except Exception as e:                           # noqa: BLE001
            write_error_log("표 읽기 %s" % f.id, e)
        return make(None)

    def _ask_preview(self, pkg, title, preview, replace):
        """넣기 전 미리보기(오른쪽 단추 ▸ 미리보기, 또는 설정의 '넣기 전에 항상 미리보기') → 넣어도 되면 True.
        미리보기를 보는 사이 한글에서 다른 글·다른 문서로 옮겨 갔으면, 엉뚱한 글을 지우지 않게 넣지 않는다"""
        if not (preview or self.ui.get("preview_first")):
            return True

        def target():
            br = self.bridge
            return (br.doc_key() if hasattr(br, "doc_key") else None, br.get_all_text() if replace == "all" else br.get_selection_text()) if replace else None
        before = target()
        if not self.show_preview(pkg, title):
            return False
        if target() != before:
            self.say("그사이 한글에서 고른 글이나 문서가 바뀌어 넣지 않았어요 — 다시 눌러 주세요", ok=False)
            return False
        return True

    def beside(self, dlg, dy=60):
        """작은 창을 위젯 왼쪽 옆에(자리가 없으면 오른쪽에) 붙인다 — 위젯을 가리지 않고 화면 밖으로 나가지 않게"""
        dlg.withdraw()
        dlg.update_idletasks()
        x0, y0, sw, sh = screen_area(self)
        w, h = dlg.winfo_reqwidth(), dlg.winfo_reqheight()
        x = self.winfo_x() - w - 10
        if x < x0:
            x = max(x0, min(self.winfo_x() + self.winfo_width() + 10, x0 + sw - w))
        dlg.geometry("+%d+%d" % (x, max(y0, min(self.winfo_y() + dy, y0 + sh - h - 80))))
        dlg.deiconify()

    def wait_ai(self, fn):
        """AI 답(fn)을 뒤에서 기다리는 동안 작은 창에 지난 시간을 보여 준다(창이 멈추지 않게).
        → ("ok", 결과) · ("error", 예외) · ("skip", None) 기본 초안으로 · ("stop", None) 그만두기"""
        got = {}

        def work():
            try:
                got["end"] = ("ok", fn())
            except Exception as e:                       # noqa: BLE001
                got["end"] = ("error", e)
        dlg = tk.Toplevel(self)
        dlg.title("AI 작성")
        dlg.configure(bg=C_BG)
        dlg.attributes("-topmost", True)
        lbl = tk.Label(dlg, bg=C_BG, fg=C_TEXT, font=FONT, justify="left", anchor="w", width=40)
        lbl.pack(fill="x", padx=14, pady=(14, 6))

        def close(how):
            got["end"] = (how, None)                     # 늦게 온 답은 쓰지 않는다
            dlg.destroy()
        dlg.close = close
        row = tk.Frame(dlg, bg=C_BG)
        row.pack(fill="x", padx=14, pady=(4, 12))
        Btn(row, "기본 초안으로", lambda: close("skip"), kind="accent", h=36, w=130, anchor="c").pack(side="right")
        Btn(row, "그만두기", lambda: close("stop"), kind="flat", h=36, w=100, anchor="c").pack(side="right", padx=6)
        dlg.protocol("WM_DELETE_WINDOW", lambda: close("stop"))
        dlg.bind("<Escape>", lambda e: close("stop"))
        t0 = time.time()

        def poll():
            if "end" in got:
                dlg.destroy()
                return
            lbl.config(text="AI가 보도자료를 쓰고 있어요… %d초\n기다리지 않으려면 '기본 초안으로' 를 누르세요." % (time.time() - t0))
            dlg.after(100, poll)
        threading.Thread(target=work, daemon=True).start()
        poll()
        if dlg.winfo_exists():
            self.beside(dlg)
            dlg.grab_set()
            self.wait_window(dlg)
        return got.get("end") or ("stop", None)

    def _is_report_body(self, fid):
        """내용을 옮겨 줄 수 있는 보고서 양식(행사·사업·시장님 보고)인지"""
        return fid in ("report_event", "report_project", "report_mayor")

    @staticmethod
    def _unchanged(sd, text):
        """문서 글이 방금 넣은 양식의 글 그대로인지(빈 틀) — 새로 쓴 글자가 없으면 그대로로 본다.
        띄어쓰기·기호·읽는 순서는 한글이 글을 내보내는 방식에 따라 달라질 수 있어 한글·숫자·영문 글자 수만 비교한다"""
        def count(x):
            return collections.Counter(re.sub(r"[^가-힣A-Za-z0-9]", "", x or ""))
        a, b = count(sd.get("sig")), count(text)
        return bool(a) and sum((b - a).values()) <= 1

    def _same_doc(self, sd):
        """기억해 둔 문서가 지금 열린 문서인지. 확실하지 않으면 아니라고 본다(남의 문서를 지우고 바꾸면 안 된다)"""
        k0, k1 = sd.get("key"), self.bridge.doc_key() if hasattr(self.bridge, "doc_key") else None
        return k0 is not None and k0 == k1

    def ask_rough(self, title, msg, hint=""):
        """대략 적은 글을 입력받는 작은 창 → 글(비어 있으면 ''), 닫으면 None"""
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.configure(bg=C_BG)
        dlg.attributes("-topmost", True)
        tk.Label(dlg, text=msg, bg=C_BG, fg=C_TEXT, font=FONT, justify="left", anchor="w", wraplength=360).pack(fill="x", padx=14, pady=(12, 6))
        box = tk.Text(dlg, width=46, height=12, font=FONT, relief="flat", highlightthickness=1, highlightbackground=C_LINE,
                      highlightcolor=C_ACC, wrap="word", padx=8, pady=6)
        box.pack(padx=14)
        if hint:
            box.insert("1.0", hint)
            box.config(fg=C_SUB)

            def clear(_e=None):
                if box.cget("fg") == C_SUB:
                    box.delete("1.0", "end")
                    box.config(fg=C_TEXT)
            for ev in ("<Button-1>", "<Key>", "<<Paste>>"):      # 창이 뜨면 바로 입력칸에 커서가 가므로, 커서가 갈 때 지우면 예시를 볼 수 없다
                box.bind(ev, clear)
            box.mark_set("insert", "1.0")
        res = {"v": None}
        row = tk.Frame(dlg, bg=C_BG)
        row.pack(fill="x", padx=14, pady=10)
        def ok():
            res["v"] = "" if box.cget("fg") == C_SUB else box.get("1.0", "end").strip()
            dlg.destroy()
        Btn(row, "초안 만들기", ok, kind="accent", h=36, w=130, anchor="c").pack(side="right")
        Btn(row, "틀만 넣기", lambda: (res.__setitem__("v", ""), dlg.destroy()), kind="flat", h=36, w=100, anchor="c").pack(side="right", padx=6)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        self.beside(dlg)
        box.focus_set()
        dlg.grab_set()
        self.wait_window(dlg)
        return res["v"]

    def make_reference(self):
        """시장님 보고(1장) 뒤에 새 쪽 + 참고자료 제목을 붙인다"""
        if self._locked():
            return
        try:
            pkg = registry.load_form("report_mayor").render_fragment("---\n□ 참고자료\n◦ ")
        except Exception as e:                           # noqa: BLE001
            write_error_log("make_reference", e)
            messagebox.showerror("만들 수 없어요", str(e))
            return
        self.busy(lambda: self.out.insert(pkg, "참고자료"))

    def make_week(self, which, preview=False):
        """주간업무 세 가지: cover(표지) · plan(주간업무계획) · schedule(주간 주요일정 표)"""
        if self._locked():
            return
        monday = self.target_monday()
        replace = None
        try:
            data = PR.load_week(monday)
            prof = PR.load_profile()
            org = prof.get("org") or "문화교육국"
            if which == "cover":
                fid, title, name = "weekly_cover", "주간업무계획 표지", "주간업무계획표지"
                pkg = registry.load_form(fid).render({"start": monday.isoformat()})
            elif which == "plan":
                fid, title, name = "weekly_plan", "주간업무계획", weekly.plan_file_name(monday)
                items = []
                sel = self.bridge.get_selection_text() if self.bridge.connected else ""
                if sel.strip():                          # 아무렇게나 쓴 글을 선택하고 누르면 그 글이 주간업무계획 서식으로
                    items = weekly.parse_rough_plan(sel, prof.get("dept", ""), prof.get("staff_name", ""), prof.get("staff_ext", ""), monday)
                    replace = "selection" if items else None
                items = items or data["items"] or [{"title": "(행사·업무명)", "dept": prof.get("dept", ""), "staff": prof.get("staff_name", ""),
                                                    "phone": prof.get("staff_ext", ""),
                                                    "lines": [("일시", ""), ("장소", ""), ("주최", ""), ("내용", "")]}]
                pkg = registry.load_form(fid).render({"org": org, "items": items})
            else:
                fid, title, name = "weekly_schedule", "주간 주요일정", weekly.schedule_file_name(org, monday)
                evs = week_events(data["items"], monday)
                pkg = registry.load_form(fid).render({"org": org, "start": monday.isoformat(), "events": evs})
        except Exception as e:                           # noqa: BLE001
            write_error_log("make_week %s" % which, e)
            messagebox.showerror("만들 수 없어요", str(e))
            return
        if not self._ask_preview(pkg, title, preview, replace):
            return
        self.busy(lambda: self.out.insert(pkg, name, replace, fid=fid))

    def busy(self, fn):
        """한글에 넣는 동안: 마우스를 기다림 모양으로 하고 다른 단추는 막는다"""
        if self._locked():
            return
        self._busy = True
        self.config(cursor="watch")
        self.update_idletasks()
        try:
            fn()
        finally:
            self._busy = False
            self.config(cursor="")
            if self._quit_later:
                self.quit_app()

    def undo_last(self):
        """방금 넣은 양식을 한 번에 되돌린다(넣을 때 쓴 조각 수만큼 실행 취소). 어긋나면 한글에서 Ctrl+Z 로 한 단계씩"""
        li = self.last_insert
        if not li or li.get("undone"):
            self.say("되돌릴 방금 넣은 양식이 없어요 (한글에서는 Ctrl+Z)", ok=False)
            return
        if not self._need_hwp("되돌리기"):
            return
        try:
            n = self.bridge.undo(li["steps"])
            li["undone"] = True
            self.say("‘%s’ 넣은 것을 되돌렸어요 (%d단계)" % (li["fid"], n))
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    def redo_last(self):
        li = self.last_insert
        if not li or not li.get("undone"):
            self.say("다시 넣을 것이 없어요", ok=False)
            return
        if not self._need_hwp("다시 넣기"):
            return
        try:
            n = self.bridge.redo(li["steps"])
            li["undone"] = False
            self.say("‘%s’를 다시 넣었어요 (%d단계)" % (li["fid"], n))
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    def _need_hwp(self, title):
        if self._locked():
            return False
        br = self.bridge
        if not br.connected:
            try:
                br.connect(launch=False)
            except Exception:                            # noqa: BLE001
                pass
        if not br.connected:
            self.say("한글에 연결되지 않았어요. 한글을 먼저 열어 주세요", ok=False)
            self.update_conn()
            return False
        if getattr(br, "busy", False):
            self.say("한글에 열려 있는 대화 상자를 닫고 다시 눌러 주세요", ok=False)
            return False
        return True

    def put_symbol(self, ch, tip=""):
        if not self._need_hwp("기호"):
            return
        try:
            self.bridge.insert_text(ch)
            PR.push_recent(self.ui, "recent_syms", ch, 12)
            self.say("%s 넣음%s" % (ch, " (%s)" % tip if tip else ""))
        except B.BridgeError as e:
            self.say(str(e), ok=False)

    def put_compose(self, text):
        text = (text or "").strip()
        if not text or not self._need_hwp("글자 겹치기"):
            return
        name, ctype, shape_no = CMP.SHAPES[self.shape.get()]
        try:                                             # 1) 한글의 '글자 겹치기' 명령을 직접 실행
            self.bridge.compose_chars(text, shape_no)
            self.say("%s: %s" % (name, text))
            return
        except B.BridgeError as e1:
            err = str(e1)
        path = None
        try:                                             # 2) 명령이 안 되면 겹침 글자 조각을 끼워 넣기
            pkg = CMP.compose_package(text, ctype, CMP.base_template())
            path = pkg.save(tmp_hwpx("compose"))
            self.bridge.insert_file(path)
            self.say("%s: %s (조각)" % (name, text))
        except Exception as e2:                          # noqa: BLE001
            write_error_log("compose %s / %s" % (text, err), e2)
            messagebox.showerror("글자 겹치기", "%s\n%s" % (err, e2))
        finally:
            if path and os.path.exists(path):
                os.remove(path)

    def open_form_wizard(self):
        dlg = AddFormWizard(self, self)
        self.wait_window(dlg)
        if dlg.done:
            self.rebuild()

    def open_detail(self, tab=None):
        if self.detail is None:
            DetailWindow(self)
        self.detail.lift()
        if tab:
            self.detail.nb.select({"weekly": 1, "forms": 2}.get(tab, 0))

    def open_profile(self):
        d = ProfileDialog(self)
        self.wait_window(d)
        self.rebuild()

    # ---------------------------------------------------------------- 창·연결
    def toggle(self):
        self.collapsed = not self.collapsed
        self.head._close_more()
        if self.collapsed:
            self._h = self.winfo_height()
            self.body.pack_forget()
            self.undo_bar.pack_forget()
            self.head.configure(height=GlassHeader.MIN_H)
            self.minsize(WIDGET_W, GlassHeader.MIN_H + 44)           # 최소 높이를 같이 낮춰야 실제로 접힌다
            self.geometry("%dx%d" % (WIDGET_W, GlassHeader.MIN_H + 44))
        else:
            self.head.configure(height=GlassHeader.FULL_H)
            self.undo_bar.pack(fill="x", side="bottom", padx=10, pady=(2, 3))
            self.body.pack(fill="both", expand=True, padx=10, pady=6)
            self.minsize(WIDGET_W, 300)
            self.geometry("%dx%d" % (WIDGET_W, max(300, getattr(self, "_h", 700))))

    # ---------------------------------------------------------------- 트레이
    def _tray_image(self):
        from PIL import Image
        try:
            return Image.open(os.path.join(registry.app_dir(), "assets", "app_256.png")).convert("RGBA").resize((64, 64), Image.LANCZOS)
        except Exception:                                # noqa: BLE001
            return Image.new("RGBA", (64, 64), (0x4a, 0x5b, 0xd8, 255))

    def to_tray(self):
        """창을 숨기고 알림 영역(트레이)에 아이콘만 남긴다. 아이콘을 누르면 다시 나타남."""
        if getattr(self, "_tray", None) is not None:
            return True
        try:
            import pystray
            import queue
            self._tray_q = queue.Queue()
            q = self._tray_q
            menu = pystray.Menu(
                pystray.MenuItem("열기", lambda icon, item: q.put("show"), default=True),
                pystray.MenuItem("종료", lambda icon, item: q.put("quit")))
            self._tray = pystray.Icon("hwpforms", self._tray_image(), "양식 도우미", menu)
            self._tray.run_detached()
        except Exception:                                # noqa: BLE001
            self._tray = None
            return False
        self.withdraw()
        self.after(250, self._poll_tray)
        try:                                             # 처음 숨길 때 한 번 알려 준다(트레이 아이콘 말풍선)
            if not self.ui.get("tray_told"):
                self._tray.notify("창을 닫아도 계속 실행돼요. 이 아이콘을 누르면 다시 열려요.", "양식 도우미")
                self.ui["tray_told"] = True
        except Exception:                                # noqa: BLE001
            pass
        return True

    def _poll_tray(self):
        q = getattr(self, "_tray_q", None)
        if q is None:
            return
        try:
            while True:
                cmd = q.get_nowait()
                if cmd == "show":
                    self.from_tray()
                    return
                if cmd == "quit":
                    self.from_tray()
                    self.quit_app()
                    return
        except Exception:                                # noqa: BLE001
            pass
        self.after(250, self._poll_tray)

    def from_tray(self):
        t, self._tray = getattr(self, "_tray", None), None
        self._tray_q = None
        if t is not None:
            try:
                t.stop()
            except Exception:                            # noqa: BLE001
                pass
        self.deiconify()
        self.attributes("-topmost", True)
        self.lift()

    def auto_connect(self):
        if B.IS_WIN:
            try:
                self.bridge.connect(launch=False)
            except Exception:                            # noqa: BLE001
                pass
            self.dock()
        self.update_conn()

    def update_conn(self):
        ok = self.bridge.connected
        self.chip.config(text=("●  한글에 연결됨" if ok else "●  한글 연결 안 됨 — 눌러서 연결"),
                         fg=C_OK if ok else C_BAD)

    def run_engine_check(self):
        if not self._need_hwp("엔진 검증"):
            return
        from . import enginecheck
        ids = [fid for fid, _f, meta in registry.list_forms()]
        if not messagebox.askyesno("엔진 검증", "양식 %d개를 새 문서에서 한글 명령으로 만들어 원본과 비교해요.\n"
                                   "문서가 잠깐씩 열렸다 닫히고 몇 분 걸려요(지금 열어 둔 문서는 그대로예요).\n계속할까요?" % len(ids)):
            return

        def prog(i, n, fid):
            self.say("엔진 검증 %d/%d  %s" % (i, n, fid))
            self.update()
        res = {}

        def check():
            try:
                res.update(enginecheck.run_all(self.bridge, ids, tempfile.gettempdir(), prog))
            except Exception as e:                       # noqa: BLE001
                write_error_log("engine_check", e)
                messagebox.showerror("엔진 검증", str(e))
        self.busy(check)
        if not res:
            return
        ok = sum(1 for v in res.values() if v[0])
        self.say("엔진 검증 끝: 통과 %d / 다름 %d" % (ok, len(res) - ok))
        if messagebox.askyesno("엔진 검증", "통과 %d개 / 원본과 다름 %d개\n\n(양식 만들기 결과에는 영향이 없어요. 어긋난 곳을 보고 엔진을 고칩니다)\n"
                               "어긋난 곳 목록을 열어 볼까요?" % (ok, len(res) - ok)):
            self.open_engine_report()

    def open_engine_report(self):
        p = os.path.join(registry.user_dir(), "engine_check.txt")
        if os.path.exists(p) and hasattr(os, "startfile"):
            os.startfile(p)
        elif os.path.exists(p):
            messagebox.showinfo("엔진 검증", p)
        else:
            messagebox.showinfo("엔진 검증", "아직 검증한 기록이 없어요")

    def open_log_dir(self):
        d = registry.user_dir()
        try:
            os.startfile(d)
        except Exception:                                # noqa: BLE001
            self.say("기록 폴더: %s" % d)

    def connect(self):
        try:
            self.bridge.connect()
            self.say("한글에 연결했어요")
        except B.BridgeError as e:
            self.say(str(e), ok=False)
        self.update_conn()

    def tick(self):
        """3초마다: 한글 연결 확인·설정 저장·날짜 바뀜·읽지 못한 파일 알림"""
        try:
            if not self._busy:
                if B.IS_WIN and not self.bridge.connected:
                    try:
                        self.bridge.connect(launch=False)
                    except Exception:                    # noqa: BLE001
                        pass
                self.update_conn()
                self.check_date()
                self.tell_broken()
            self.save_settings()
        finally:                                         # 한 번 잘못돼도 확인은 계속한다
            self.after(3000, self.tick)

    def tell_broken(self):
        """읽지 못해 건너뛴 자료·양식이 있으면 한 번만 알려 준다(말없이 사라진 것처럼 보이지 않게)"""
        files, forms = list(PR.PROBLEMS), {k: v for k, v in registry.broken_forms().items() if k not in self._told_broken}
        del PR.PROBLEMS[:]
        self._told_broken.update(forms)
        msg = []
        if files:
            msg.append("저장해 둔 파일을 읽지 못해서 새로 시작했어요. 예전 파일은 이름을 바꿔 남겨 뒀어요.\n" + "\n".join("· " + f for f in files))
        if forms:
            msg.append("읽지 못해서 뺀 양식이 있어요.\n" + "\n".join("· %s — %s" % (os.path.basename(k), v) for k, v in forms.items()))
        if msg:
            messagebox.showwarning("양식 도우미", "\n\n".join(msg) + "\n\n폴더: " + registry.user_dir())

    def dock(self):
        if not B.IS_WIN:
            self.say("한글 옆 붙이기는 Windows 에서만 돼요", ok=False)
            return
        x, y, w, h = B.dock_beside(WIDGET_W + 6)
        self.geometry("%dx%d+%d+%d" % (WIDGET_W, h, x, y))
        self.docked = True

    def attach_single(self, single):
        """다른 실행이 '열어 줘' 신호를 보내면 (트레이에 있어도) 창을 앞으로 가져온다"""
        self._single = single

        def poll():
            try:
                while True:
                    word = single.q.get_nowait()
                    if word == "show":
                        self.bring_front()
                    elif word == "quit":                   # 다른 버전을 열면서 '이것을 끄고 바꾸기'를 골랐다
                        self.quit_app()
                        return
            except Exception:                              # noqa: BLE001
                pass
            self.after(300, poll)
        poll()

    def bring_front(self):
        if getattr(self, "_tray", None) is not None:
            self.from_tray()
        self.deiconify()
        self.attributes("-topmost", True)
        self.lift()

    def on_close(self):
        """창 닫기(X) = 트레이로 보내기. 트레이를 쓸 수 없으면 그냥 종료한다. 완전 종료는 트레이 메뉴 '종료' 또는 더보기."""
        if not self.to_tray():
            self.quit_app()

    def quit_app(self):
        if self._busy:                                   # 넣는 중에 끄면 양식이 반만 들어간다 — 다 넣고 끈다
            self._quit_later = True
            self.say("넣던 것을 마치고 끝낼게요")
            return
        if getattr(self, "_single", None) is not None:
            self._single.close()
        if getattr(self, "_tray", None) is not None:
            try:
                self._tray.stop()
            except Exception:                            # noqa: BLE001
                pass
        if self.state() == "normal":                     # 최소화된 창의 자리(-32000)를 저장하면 다음에 화면 밖에서 뜬다
            self.ui["x"], self.ui["y"] = self.winfo_x(), self.winfo_y()
        self.ui["shape"] = self.shape.get()
        self.save_settings()
        self.destroy()

    def destroy(self):
        self._gone = True
        super().destroy()

    def wait_window(self, window=None):
        super().wait_window(window)
        if getattr(self, "_gone", False):                # 작은 창이 떠 있는 채로 프로그램을 끝냈다 — 하던 일을 이어서 하지 않는다
            raise SystemExit


App = Widget


def ask_replace(single):
    """켜져 있던 다른 버전을 끄고 지금 연 버전으로 바꿀지 묻는다 → 이어서 열면 True"""
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        if not messagebox.askyesno("양식 도우미", "다른 버전의 양식 도우미가 이미 켜져 있어요.\n(창을 닫아도 작업 표시줄 오른쪽 트레이에 남아 있어요)\n\n"
                                   "· 켜져 있는 버전: %s\n· 지금 연 버전: %s\n\n켜져 있는 것을 끄고 지금 연 버전으로 바꿀까요?" % (
                                       single.version_running or "버전 표시가 없는 예전 버전", single.version), parent=root):
            single.show()
            return False
        if single.replace():
            return True
        messagebox.showwarning("양식 도우미", "켜져 있는 양식 도우미를 끄지 못했어요.\n작업 표시줄 오른쪽 트레이에서 '양식 도우미' 아이콘을 "
                               "마우스 오른쪽 단추로 눌러 '종료' 한 뒤 다시 실행해 주세요.", parent=root)
        return False
    finally:
        root.destroy()


def run():
    from .single import SingleInstance
    single = SingleInstance(version=registry.version())
    if not single.acquire() and (single.other == "same" or single.other == "other" and not ask_replace(single)):
        return                             # 이미 실행 중이면 그 창을 불러오고 이 실행은 끝낸다
    w = Widget()
    w.attach_single(single)
    w.mainloop()
