# -*- coding: utf-8 -*-
"""프로그램 점검: 빌드한 exe 안에 필요한 것이 다 들어 있는지(모듈·양식·글꼴·그림), 모든 양식과 화면이 열리는지 본다.
한글에는 연결하지 않고, 사용자의 설정·일정 파일은 건드리지 않는다(임시 폴더에서 한다)."""
import importlib
import json
import os
import sys
import tempfile
import traceback

MODULES = ["ssl", "http.client", "lxml.etree", "PIL.PngImagePlugin", "PIL.JpegImagePlugin", "PIL.BmpImagePlugin", "PIL.GifImagePlugin",
           "tkinter.ttk", "hwpgen.ai", "hwpgen.press", "hwpgen.preview", "hwpgen.framefill", "hwpgen.hwpml", "hwpgen.tablefill", "hwpgen.wizard", "hwpgen.pagecheck", "hwpgen.enginecheck"]
WIN_MODULES = ["pythoncom", "win32com.client", "pystray", "pystray._win32"]


def run(out=None, screen=True):
    """→ 문제 목록(없으면 빈 목록). out 에 결과를 JSON 으로 남긴다"""
    os.environ["APPDATA"] = tempfile.mkdtemp(prefix="hwpforms_check_")
    bad, done = [], {"forms": 0, "tabs": 0}

    def step(name, fn):
        try:
            fn()
        except Exception:                                  # noqa: BLE001
            bad.append("%s\n%s" % (name, traceback.format_exc()))
    for m in MODULES + (WIN_MODULES if sys.platform == "win32" else []):
        step("모듈 %s" % m, lambda m=m: importlib.import_module(m))
    from . import registry
    step("양식", lambda: _forms(done))
    if screen:
        step("화면", lambda: _screen(done, bad))
    report = dict(done, version=registry.version(), python=sys.version.split()[0], problems=bad)
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
    return bad


def _forms(done):
    """모든 양식을 만들어 저장하고 다시 읽고, 미리보기까지 그린다"""
    from . import preview, registry, report
    from .package import Package
    d = tempfile.mkdtemp(prefix="hwpforms_check_")
    for fid, _folder, meta in registry.list_forms():
        f = registry.load_form(fid)
        if meta["kind"] == "report":
            pkg = f.render(report.example_values(f), f.meta.get("starter", ""))
        elif meta["kind"] == "weekly_schedule":
            pkg = f.render({"org": "문화교육국", "start": "2026-11-09", "events": [{"date": "2026-11-10", "time": "10:00", "title": "회의", "place": "시청", "dept": "문화유산과"}]})
        elif meta["kind"] == "weekly_cover":
            pkg = f.render({"start": "2026-11-09"})
        else:
            pkg = f.render({"org": "문화교육국", "items": [{"title": "회의", "dept": "문화유산과", "staff": "", "phone": "", "lines": [["일시", "2026. 11. 10."], ["장소", "시청"]]}]})
        path = os.path.join(d, fid + ".hwpx")
        pkg.save(path)
        if not preview.render_pages(Package.load(path)):
            raise RuntimeError("%s: 미리보기가 비었어요" % fid)
        os.remove(path)
        done["forms"] += 1
    if done["forms"] < 70:
        raise RuntimeError("양식이 %d개뿐이에요" % done["forms"])


def _screen(done, bad):
    """위젯과 상세 창의 모든 탭을 연다"""
    from . import gui
    w = gui.Widget()
    try:
        w.report_callback_exception = lambda e, v, tb: bad.append("화면 동작\n" + "".join(traceback.format_exception(e, v, tb)))
        for _label, key in w.TABS:
            w.show_tab(key)
            w.update()
            done["tabs"] += 1
        w.open_detail()
        w.update()
        for t in w.detail.nb.tabs():
            w.detail.nb.select(t)
            w.update()
            done["tabs"] += 1
    finally:
        w.destroy()
